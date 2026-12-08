#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Load / SLO harness for the high-volume ingest path (mcp_server).

Mide — no afirma — la capacidad del camino de escritura del agente:

  1. LATENCIA      : p50/p95/p99 de un `tools/call` de un solo gateway MCP
                     (una sesión de agente, la unidad real de uso).
  2. RENDIMIENTO   : escrituras/seg agregadas sobre N procesos gateway en
                     paralelo (el transporte stdio es mono-hilo POR
                     PROCESO; la escala horizontal es N procesos — este
                     harness lo prueba en vez de suponerlo).
  3. IDEMPOTENCIA  : tormenta de reintentos — las mismas claves se envían
                     dos veces bajo concurrencia; SLO = CERO duplicados
                     (un registro por clave, siempre).
  4. SLO GLOBAL    : tasa sostenida + p95 de encolado; sale con código != 0
                     si algún SLO medido se incumple.

Los SLO viven en SLO_* abajo (una sola fuente). Los valores son el
objetivo contractual del proyecto; el harness los convierte en evidencia
reproducible contra el stack Docker real (Odoo + PostgreSQL).

Uso (BD de RENDIMIENTO, jamás la productiva — ver README.md):

    python3 tests/perf/load_ingest.py \
        --url http://localhost:8069 --db perf_test --user admin \
        --password-env ODOO_PASSWORD \
        --tool register_production_lot --workers 8 --duration 20

Solo stdlib (Python 3).  Sin TODOs, sin stubs: cada modo ejecuta el
camino real contra Odoo.
"""
import argparse
import collections
import json
import os
import random
import statistics
import string
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid

# ---------------------------------------------------------------------------
# SLO — contrato de capacidad (una sola fuente, medidos por este harness)
# ---------------------------------------------------------------------------
SLO_ENQUEUE_P95_MS = 100.0        # p95 de un encolado/escritura individual
SLO_SUSTAINED_WRITES_PER_SEC = 500.0  # agregado sobre todos los workers
SLO_DUPLICATE_WRITES = 0          # reintentos con la misma clave -> 0 dobles
SLO_ERROR_RATE_MAX = 0.0          # 0 errores tolerados en la ventana limpia
BATCH_MAX_ITEMS = 200             # contrato congelado (mcp_server/tools.py y
                                  # l10n_ec_outbox/outbox_contract.py)

# Clases de herramienta — los SLO de RENDIMIENTO aplican al camino de
# escala (outbox/lotes: 1 roundtrip Odoo por llamada).  La herramienta
# legada de registro directo N herramientas roundtrips por escritura se
# mide como BASELINE honesta (reporte, sin SLO de tasa): pretender 500/s
# por esa vía sería una afirmación falsa, no un objetivo.
SLO_BY_TOOL = {
    "enqueue_txns": {"p95_ms": SLO_ENQUEUE_P95_MS,
                     "writes_per_sec": SLO_SUSTAINED_WRITES_PER_SEC},
    "record_trace_events": {"p95_ms": SLO_ENQUEUE_P95_MS,
                            "writes_per_sec": SLO_SUSTAINED_WRITES_PER_SEC},
    "record_lab_analyses": {"p95_ms": SLO_ENQUEUE_P95_MS,
                            "writes_per_sec": SLO_SUSTAINED_WRITES_PER_SEC},
    # Baseline legado: solo idempotencia + tasa de error son SLO.
    "register_production_lot": {"p95_ms": None, "writes_per_sec": None},
}

MCP_SERVER = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "mcp_server", "server.py")

IDEM_ALPHABET = string.ascii_letters + string.digits + ".:-_"


# ---------------------------------------------------------------------------
# Cliente JSON-RPC 2.0 sobre stdio (transporte MCP documentado)
# ---------------------------------------------------------------------------
class McpStdioClient:
    """Un proceso gateway MCP = una sesión de agente (transporte stdio).

    El gateway stdio procesa requests en serie dentro del proceso; la
    escala horizontal real = un proceso por worker (lo que este harness
    levanta).  stdout es el canal MCP; el logging del server va a stderr.
    """

    def __init__(self, env, name=""):
        self.proc = subprocess.Popen(
            [sys.executable, MCP_SERVER],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, env=env, text=True, bufsize=1)
        self.name = name
        self._lock = threading.Lock()
        self._id = 0
        self._initialized = False
        # Drenamos stderr en un hilo: el logging del gateway va ahí, y si el
        # proceso muere necesitamos ver POR QUÉ (nunca un error mudo).
        self._stderr_tail = collections.deque(maxlen=20)
        self._stderr_thread = threading.Thread(
            target=self._drain_stderr, daemon=True)
        self._stderr_thread.start()

    def _drain_stderr(self):
        for line in self.proc.stderr:
            self._stderr_tail.append(line.rstrip())

    def stderr_tail(self):
        return "\n".join(self._stderr_tail)

    def _rpc(self, method, params=None, timeout=60.0):
        with self._lock:
            self._id += 1
            rid = self._id
            msg = {"jsonrpc": "2.0", "id": rid, "method": method}
            if params is not None:
                msg["params"] = params
            self.proc.stdin.write(json.dumps(msg) + "\n")
            self.proc.stdin.flush()
            deadline = time.monotonic() + timeout
            while True:
                line = self.proc.stdout.readline()
                if line == "":
                    raise RuntimeError(
                        "gateway MCP %s cerró stdout (fin de proceso)%s"
                        % (self.name,
                           ("\n--- stderr ---\n" + self.stderr_tail())
                           if self.stderr_tail() else ""))
                if time.monotonic() > deadline:
                    raise TimeoutError("respuesta MCP > %.0fs" % timeout)
                try:
                    out = json.loads(line)
                except ValueError:
                    continue          # nunca escribimos basura al canal MCP
                if out.get("id") == rid:
                    return out

    def initialize(self):
        if self._initialized:
            return
        self._rpc("initialize", {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "load-ingest-harness", "version": "1.0"},
        })
        self.proc.stdin.write(json.dumps(
            {"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
        self.proc.stdin.flush()
        self._initialized = True

    def list_tools(self):
        self.initialize()
        return self._rpc("tools/list", {})["result"]["tools"]

    def call_tool(self, name, arguments, timeout=60.0):
        self.initialize()
        out = self._rpc("tools/call",
                        {"name": name, "arguments": arguments},
                        timeout=timeout)
        if "error" in out:
            return {"status": "error", "hint": out["error"].get("message", "")}
        content = out["result"].get("content") or []
        for item in content:
            if item.get("type") == "text":
                try:
                    return json.loads(item["text"])
                except ValueError:
                    return {"status": "ok", "raw": item["text"]}
        return {"status": "error", "hint": "respuesta MCP sin contenido"}

    def close(self):
        try:
            self.proc.stdin.close()
        finally:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()


class OdooJsonRpc:
    """Cliente mínimo de Odoo (endpoint /jsonrpc) para la verificación final."""

    def __init__(self, url, db, user, password):
        self.url, self.db, self.user, self.password = url, db, user, password
        self.uid = None

    def _call(self, service, method, *args):
        payload = {"jsonrpc": "2.0", "method": "call",
                   "params": {"service": service, "method": method, "args": list(args)},
                   "id": random.randint(1, 2 ** 31)}
        req = urllib.request.Request(
            self.url.rstrip("/") + "/jsonrpc",
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=60) as resp:
            out = json.loads(resp.read())
        if out.get("error"):
            raise RuntimeError(json.dumps(out["error"])[:300])
        return out["result"]

    def login(self):
        self.uid = self._call("common", "login", self.db, self.user, self.password)
        return self.uid

    def execute(self, model, method, *args, **kw):
        return self._call("object", "execute_kw", self.db, self.uid,
                          self.password, model, method, list(args), kw)


# ---------------------------------------------------------------------------
# Generadores de carga por herramienta (claves idempotentes reales)
# ---------------------------------------------------------------------------
def make_idem_key(prefix):
    return "%s-%s" % (prefix, uuid.uuid4().hex[:24])


def build_args(tool, keys, fixture):
    """Argumentos reales de la herramienta, anclados en las claves `keys`.

    `keys` es el lote de UNA llamada (1..BATCH_MAX_ITEMS).  Cada clave es
    la clave de idempotencia de un ítem: `client_ref` en los lotes de
    eventos/análisis, `idem_key` en el outbox.
    """
    if tool == "register_production_lot":
        key = keys[0]
        return {"lot_name": "PERF-%s" % key,
                "product_id": fixture["product_id"],
                "crop_code": "cacao", "qty": 1}
    if tool == "enqueue_txns":
        return {"txns": [{"txn_type": "register_trace_event",
                          "idem_key": key,
                          "payload": {"stage": "processing",
                                      "event_date": "2026-12-08",
                                      "lot_id": fixture["lot_id"]}}
                         for key in keys]}
    if tool == "record_trace_events":
        return {"events": [{"stage": "processing",
                            "event_date": "2026-12-08",
                            "lot_id": fixture["lot_id"],
                            "client_ref": key} for key in keys]}
    if tool == "record_lab_analyses":
        return {"analyses": [{"analyte": "humedad", "value": 6.8,
                              "analysis_date": "2026-12-08",
                              "lot_id": fixture["lot_id"],
                              "client_ref": key} for key in keys]}
    raise ValueError("sin generador para la herramienta %r" % tool)


def classify(result):
    """(creados, duplicados, errores) de una respuesta de herramienta.

    Formas congeladas del gateway: los lotes devuelven `summary` con
    conteos y por ítem `status` created|duplicate|error; las unitarias
    `created` bool; un llamado inválido `status` error/needs_data.
    """
    if not isinstance(result, dict):
        return (0, 0, 1)
    status = result.get("status")
    if status in ("error", "needs_data"):
        return (0, 0, 1)
    summary = result.get("summary")
    if isinstance(summary, dict) and all(
            k in summary for k in ("created", "duplicate", "error")):
        return (int(summary["created"]), int(summary["duplicate"]),
                int(summary["error"]))
    items = result.get("results")
    if isinstance(items, list) and items:
        created = duplicate = error = 0
        for it in items:
            st = it.get("status")
            if st == "created":
                created += 1
            elif st == "duplicate":
                duplicate += 1
            else:
                error += 1
        return (created, duplicate, error)
    if result.get("created") is False:
        return (0, 1, 0)
    return (1, 0, 0)


def ensure_fixture(odoo, tool):
    """Precondiciones de la carga: producto rastreable y lote compartido.

    El harness es autocontenido: crea su propio fixture en la BD de
    rendimiento (nunca en la productiva).  El lote es UNO compartido para
    todos los ítems porque los resolvers del gateway jamás inventan lotes:
    un lote que no existe es un error honesto, no un registro fantasma.
    """
    fixture = {}
    if tool in ("register_production_lot", "record_trace_events",
                "record_lab_analyses", "enqueue_txns"):
        existing = odoo.execute("product.product", "search",
                                [("name", "=", "PERF-CACAO")], limit=1)
        if existing:
            fixture["product_id"] = existing[0]
        else:
            template_id = odoo.execute("product.template", "create", [{
                "name": "PERF-CACAO", "type": "consu",
                "is_storable": True, "tracking": "lot"}])
            rows = odoo.execute("product.template", "search_read",
                                [("id", "=", template_id)],
                                fields=["product_variant_id"], limit=1)
            fixture["product_id"] = rows[0]["product_variant_id"][0]
    if tool in ("record_trace_events", "record_lab_analyses", "enqueue_txns"):
        fixture["lot_name"] = "PERF-BATCH-LOT"
        existing = odoo.execute("stock.lot", "search",
                                [("name", "=", fixture["lot_name"])], limit=1)
        if not existing:
            crops = odoo.execute("l10n_ec.agro.crop", "search",
                                 [("code", "=", "cacao")], limit=1)
            vals = {"name": fixture["lot_name"],
                    "product_id": fixture["product_id"]}
            if crops:
                vals["l10n_ec_crop_type"] = crops[0]
            existing = [odoo.execute("stock.lot", "create", [vals])]
        fixture["lot_id"] = existing[0]
    return fixture


# ---------------------------------------------------------------------------
# Fases de medición
# ---------------------------------------------------------------------------
class Recorder:
    def __init__(self):
        self._lock = threading.Lock()
        self.samples = []   # (latencia_s, (creados, duplicados, errores), cold)

    def add(self, latency, counts, cold=False):
        with self._lock:
            self.samples.append((latency, counts, cold))

    @staticmethod
    def _stats(lat):
        lat = sorted(lat)
        pct = lambda p: lat[min(len(lat) - 1, int(len(lat) * p))] * 1000.0 if lat else 0.0
        return {
            "calls": len(lat),
            "p50_ms": round(pct(0.50), 2),
            "p95_ms": round(pct(0.95), 2),
            "p99_ms": round(pct(0.99), 2),
            "mean_ms": round(statistics.mean(lat) * 1000.0, 2) if lat else 0.0,
            "max_ms": round(max(lat) * 1000.0, 2) if lat else 0.0,
        }

    def report(self):
        warm = [s for s, _, cold in self.samples if not cold]
        cold = [s for s, _, c in self.samples if c]
        counts = [c for _, c, _ in self.samples]
        out = self._stats(warm)
        out.update({
            # Conteos por TRANSACCIÓN (los lotes suman N ítems por llamada):
            # la tasa de escritura se mide en transacciones, no en roundtrips.
            "created": sum(c for c, _, _ in counts),
            "duplicate": sum(d for _, d, _ in counts),
            "error": sum(e for _, _, e in counts),
            "cold_start_calls": len(cold),
            # El establecimiento de sesión (spawn del gateway + import +
            # login Odoo) es costo de CONEXIÓN, no del camino de escritura:
            # se reporta aparte para no mentir con el p95.
            "cold_start_mean_ms": round(statistics.mean(cold) * 1000.0, 2) if cold else 0.0,
        })
        return out


def run_sustained(env, tool, workers, duration, fixture, batch_size):
    """`workers` sesiones gateway de larga duración, cada una escribiendo
    lotes de claves frescas en serie hasta cerrar la ventana.

    Los clientes viven toda la ventana (como una sesión real de agente):
    lo medido es el camino de escritura, no el arranque del proceso.
    """
    recorder = Recorder()
    keys_lock = threading.Lock()
    all_keys = []

    def worker(idx):
        client = McpStdioClient(env, name="w%d" % idx)
        local = []
        first = True
        try:
            while True:
                keys = [make_idem_key("perf") for _ in range(batch_size)]
                args = build_args(tool, keys, fixture)
                t0 = time.monotonic()
                try:
                    result = client.call_tool(tool, args)
                    counts = classify(result)
                except Exception as exc:                    # noqa: BLE001
                    counts = (0, 0, 1)
                recorder.add(time.monotonic() - t0, counts, cold=first)
                first = False
                local.extend(keys)
                if time.monotonic() >= deadline:
                    break
        finally:
            client.close()
            with keys_lock:
                all_keys.extend(local)

    deadline = time.monotonic() + duration
    threads = []
    t0 = time.monotonic()
    for idx in range(workers):
        th = threading.Thread(target=worker, args=(idx,), daemon=True)
        threads.append(th)
        th.start()
    for th in threads:
        th.join()
    wall = time.monotonic() - t0
    return all_keys, recorder, wall


def verify_unique(odoo, tool, keys):
    """Verificación independiente vía Odoo: CERO filas dobles por clave."""
    if tool == "register_production_lot":
        model, field = "stock.lot", "name"
        values = ["PERF-%s" % k for k in keys]
    elif tool == "enqueue_txns":
        model, field = "l10n_ec.txn.outbox", "idem_key"
        values = keys
    elif tool in ("record_trace_events", "register_trace_event"):
        model, field = "l10n_ec.agro.trace_event", "client_ref"
        values = keys
    elif tool in ("record_lab_analyses", "record_lab_analysis"):
        model, field = "l10n_ec.agro.analysis", "client_ref"
        values = keys
    else:
        return {"checked": 0, "duplicates": 0, "note": "sin verificador para %s" % tool}
    duplicates = 0
    checked = 0
    for start in range(0, len(values), 100):
        chunk = values[start:start + 100]
        rows = odoo.execute(model, "search_count",
                            [(field, "in", chunk)])
        checked += len(chunk)
        duplicates += max(0, rows - len(chunk))
    return {"checked": checked, "duplicates": duplicates}


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Load/SLO harness del camino de ingesta (mcp_server)")
    ap.add_argument("--url", default="http://localhost:8069")
    ap.add_argument("--db", required=True, help="BD de rendimiento (ej. perf_test)")
    ap.add_argument("--user", default="admin")
    ap.add_argument("--password-env", default="ODOO_PASSWORD",
                    help="nombre de la variable de entorno con la contraseña "
                         "(jamás la contraseña en línea de comandos)")
    ap.add_argument("--tool", default="register_production_lot",
                    choices=["register_production_lot", "enqueue_txns",
                             "record_trace_events", "record_lab_analyses"])
    ap.add_argument("--workers", type=int, default=8,
                    help="procesos gateway MCP en paralelo (escala horizontal)")
    ap.add_argument("--batch-size", type=int, default=None,
                    help="transacciones por llamada (1..200). Por defecto: "
                         "200 en herramientas de lote, 1 en la legada")
    ap.add_argument("--duration", type=float, default=20.0,
                    help="segundos de la ventana de carga sostenida")
    ap.add_argument("--no-slo", action="store_true",
                    help="solo reportar, sin fallar por SLO")
    args = ap.parse_args(argv)
    if args.batch_size is None:
        args.batch_size = (1 if args.tool == "register_production_lot"
                           else BATCH_MAX_ITEMS)
    if not 1 <= args.batch_size <= BATCH_MAX_ITEMS:
        print("ERROR: --batch-size debe estar en 1..%d" % BATCH_MAX_ITEMS,
              file=sys.stderr)
        return 2

    password = os.environ.get(args.password_env)
    if not password:
        print("ERROR: la variable %s no está definida — la contraseña nunca "
              "va por línea de comandos" % args.password_env, file=sys.stderr)
        return 2

    env = dict(os.environ,
               ODOO_URL=args.url, ODOO_DB=args.db, ODOO_USER=args.user,
               ODOO_PASSWORD=password)

    odoo = OdooJsonRpc(args.url, args.db, args.user, password)
    if not odoo.login():
        print("ERROR: login Odoo falló (db=%s user=%s)" % (args.db, args.user),
              file=sys.stderr)
        return 2

    probe = McpStdioClient(env, name="probe")
    try:
        names = {t["name"] for t in probe.list_tools()}
    finally:
        probe.close()
    if args.tool not in names:
        print("ERROR: la herramienta %r no está registrada en el gateway "
              "(disponibles: %s)" % (args.tool, ", ".join(sorted(names))),
              file=sys.stderr)
        return 2

    print("== carga sostenida: %s | workers=%d | lote=%d | ventana=%.0fs =="
          % (args.tool, args.workers, args.batch_size, args.duration))
    fixture = ensure_fixture(odoo, args.tool)
    total_keys, rec, wall = run_sustained(env, args.tool, args.workers,
                                          args.duration, fixture,
                                          args.batch_size)
    rep = rec.report()
    throughput = rep["created"] / wall if wall else 0.0

    print(json.dumps(dict(rep, wall_s=round(wall, 2),
                          batch_size=args.batch_size,
                          writes_per_sec=round(throughput, 1),
                          calls_per_sec=round(rep["calls"] / wall, 1)
                          if wall else 0.0), indent=2))

    print("== tormenta de reintentos: %d claves reenviadas bajo concurrencia =="
          % len(total_keys))
    rec2 = Recorder()

    def replay():
        clients = [McpStdioClient(env, name="replay%d" % i)
                   for i in range(args.workers)]
        try:
            chunks = [total_keys[i::args.workers] for i in range(args.workers)]
            threads = []

            def worker(client, my_keys):
                first = True
                for start in range(0, len(my_keys), args.batch_size):
                    keys = my_keys[start:start + args.batch_size]
                    t0 = time.monotonic()
                    try:
                        counts = classify(client.call_tool(
                            args.tool, build_args(args.tool, keys, fixture)))
                    except Exception:                       # noqa: BLE001
                        counts = (0, 0, 1)
                    rec2.add(time.monotonic() - t0, counts, cold=first)
                    first = False

            for client, chunk in zip(clients, chunks):
                th = threading.Thread(target=worker, args=(client, chunk),
                                      daemon=True)
                threads.append(th)
                th.start()
            for th in threads:
                th.join()
        finally:
            for client in clients:
                client.close()

    replay()
    rep2 = rec2.report()
    unexpected = rep2["created"] + rep2["error"]
    print(json.dumps(dict(rep2, unexpected_creates=unexpected), indent=2))

    verify = verify_unique(odoo, args.tool, total_keys)
    print("== verificación independiente (Odoo) ==")
    print(json.dumps(verify, indent=2))

    duplicates = verify.get("duplicates", 0)
    slo = SLO_BY_TOOL.get(args.tool, {"p95_ms": None, "writes_per_sec": None})
    checks = []                      # (etiqueta, True/False/None=reporte)
    if slo["p95_ms"] is not None:
        checks.append(("p95 cálido <= %.0f ms" % slo["p95_ms"],
                       rep["p95_ms"] <= slo["p95_ms"]))
    else:
        checks.append(("p95 cálido — baseline legado (sin SLO de latencia)",
                       None))
    if slo["writes_per_sec"] is not None:
        checks.append(("tasa sostenida >= %.0f escrituras/s"
                       % slo["writes_per_sec"],
                       throughput >= slo["writes_per_sec"]))
    else:
        checks.append(("tasa sostenida — baseline legado (sin SLO de tasa)",
                       None))
    checks.append(("tormenta de reintentos: 0 creaciones inesperadas",
                   unexpected == SLO_DUPLICATE_WRITES))
    checks.append(("verificación independiente: 0 filas dobles",
                   duplicates == SLO_DUPLICATE_WRITES))
    checks.append(("tasa de error = %.0f%%" % (SLO_ERROR_RATE_MAX * 100),
                   rep["error"] == 0))
    print("== SLO ==")
    failed = 0
    for label, ok in checks:
        mark = " — " if ok is None else ("PASS" if ok else "FAIL")
        print("  [%s] %s" % (mark, label))
        failed += 0 if ok in (True, None) else 1
    if failed and args.no_slo:
        print("(%d SLO incumplidos — ignorado por --no-slo)" % failed)
        return 0
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
