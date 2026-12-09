# -*- coding: utf-8 -*-
"""
vehicle_client — consultas vehiculares gratuitas de Ecuador (ISO-EC-24
FLEET-07, ISO-EC-19 §12.3).  Mismo contrato de honestidad que sri_client:
caché + control de tasa + kill-switch + retries, jamás inventa datos y
reporta "sin datos" explícito cuando la fuente no responde.

Fuentes REALES verificadas en vivo (2026-12-09), sin scraping inventado:

* **AMT Quito — rtvHistory API** (la que usa web.amt.gob.ec/web/historialRtv):
  ``POST https://apis.amt.gob.ec/api-gateway/public-api/rtvHistory/vehiculo/getData``
  body ``{"dato": "<placa|chasis|dui>", "tipo": "0"|"1"|"2"}`` (0=placa,
  1=chasis, 2=DUI — codes tomados del bundle JS real del SPA).
  Respuesta JSON: vehiculo (placa, chasis*, dui*, anio, motor*, marca,
  modelo, tipo, subTipo) + revisiones RTV (estado, fechas, codRevision).
  Endpoints adicionales: ``revision/getCabecera`` (detalle de la revisión:
  defectos mecatrónicos/visuales/medibles) y ``reporte/generar`` (PDF).
  *Los campos chasis/dui/motor vienen enmascarados por el propio AMT.*

* **ATM Guayaquil — consultarPlaca** (público, sin login):
  ``GET https://consultas.atm.gob.ec/servicio-placas/consultarPlaca?placa=X``
  HTML.  Mensaje real capturado cuando la placa no existe: "La placa
  ingresada X, no ha sido emitida por la ANT."

* **ANT — clp_grid_citaciones** (citaciones/multas por placa o cédula):
  ``GET https://consultaweb.ant.gob.ec/PortalWEB/paginas/clientes/
  clp_grid_citaciones.jsp?ps_identificacion=X&ps_tipo_identificacion=PLA|CED``
  HTML deep-link.  En el momento de la captura la fuente respondía 502
  (caída) — el cliente lo reporta como tal, sin datos inventados.

* **SRI — consultaRubros** (valores a pagar por matrícula: IPVM, tasas
  ANT, SPPAT, JB):
  ``GET https://srienlinea.sri.gob.ec/sri-en-linea/SriVehiculosWeb/
  ConsultaValoresPagarVehiculo/Consultas/consultaRubros?placa=X``
  En 2026-12 la página es un SPA Angular cuyo backend real
  (``/sri-matriculacion-vehicular-recaudacion-servicio-internet/rest/
  privado/consultaRubrosMatriculacion/...``) exige Keycloak (401 sin
  token).  El cliente lo reporta honestamente como fuente autenticada
  no automatizable públicamente.

Uso MCP: las tools lookup_plate / lookup_vehicle_taxes / lookup_fines /
verify_certificate de tools.py envuelven este cliente.
"""
from __future__ import annotations

import json
import os
import re
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

ENV = os.environ.get

AMT_BASE = (
    "https://apis.amt.gob.ec/api-gateway/public-api/rtvHistory"
)
ATM_PLACA_URL = "https://consultas.atm.gob.ec/servicio-placas/consultarPlaca"
ANT_CITACIONES_URL = (
    "https://consultaweb.ant.gob.ec/PortalWEB/paginas/clientes/"
    "clp_grid_citaciones.jsp"
)
SRI_RUBROS_URL = (
    "https://srienlinea.sri.gob.ec/sri-en-linea/SriVehiculosWeb/"
    "ConsultaValoresPagarVehiculo/Consultas/consultaRubros"
)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; SomaEC-VehicleLookup/1.0)",
    "Accept": "application/json, text/html;q=0.9,*/*;q=0.8",
}


def _int_env(name: str, default: int) -> int:
    try:
        return int(ENV(name, default))
    except ValueError:
        return default


MIN_INTERVAL_MS = _int_env("VEHICLE_MIN_INTERVAL_MS", 1500)
MAX_PER_MIN = _int_env("VEHICLE_MAX_PER_MIN", 10)
TIMEOUT = _int_env("VEHICLE_TIMEOUT", 20)
CACHE_TTL_S = _int_env("VEHICLE_CACHE_TTL", 12 * 3600)
DISABLED = ENV("VEHICLE_DISABLED", "0") == "1"
RETRIES = _int_env("VEHICLE_RETRIES", 2)


def _cache_dir():
    from pathlib import Path

    d = Path(ENV("VEHICLE_CACHE_DIR", Path.home() / ".cache" / "ec-vehicle"))
    d.mkdir(parents=True, exist_ok=True)
    return d


CACHE_DIR = _cache_dir()


class RateLimiter:
    """Límite de tasa en proceso: intervalo mínimo + ventana de 60 s."""

    def __init__(self, min_interval_ms: int, max_per_min: int):
        self.min_interval = min_interval_ms / 1000.0
        self.max_per_min = max_per_min
        self._lock = threading.Lock()
        self._last = 0.0
        self._window_start = 0.0
        self._window_count = 0

    def acquire(self) -> float:
        waited = 0.0
        with self._lock:
            while True:
                now = time.monotonic()
                if now - self._window_start >= 60.0:
                    self._window_start = now
                    self._window_count = 0
                if self._window_count < self.max_per_min:
                    gap = now - self._last
                    if gap >= self.min_interval:
                        self._last = now
                        self._window_count += 1
                        return waited
                    waited = self.min_interval - gap
                else:
                    waited = 60.0 - (now - self._window_start)
                time.sleep(min(waited, 2.0))


_limiter = RateLimiter(MIN_INTERVAL_MS, MAX_PER_MIN)


def _ssl_context():
    import ssl

    for cafile in (ENV("VEHICLE_CA_BUNDLE", ""), "/etc/ssl/cert.pem"):
        if cafile and os.path.exists(cafile):
            try:
                return ssl.create_default_context(cafile=cafile)
            except Exception:
                continue
    try:
        import certifi

        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()


def _http(method: str, url: str, body: dict | None = None):
    """HTTP real con retry.  Devuelve (status:int, text:str).  status 0 =
    error de conexión (nunca se disfraza de 200)."""
    data = json.dumps(body).encode("utf-8") if body is not None else None
    last_status, last_text = 0, ""
    for attempt in range(RETRIES + 1):
        _limiter.acquire()
        req = urllib.request.Request(url, data=data, method=method, headers=HEADERS)
        if data is not None:
            req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(
                req, timeout=TIMEOUT, context=_ssl_context()
            ) as resp:
                return resp.status, resp.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as exc:
            body_txt = exc.read().decode("utf-8", "replace") if exc.fp else ""
            if exc.code in (502, 503, 504) and attempt < RETRIES:
                last_status, last_text = exc.code, body_txt
                continue
            return exc.code, body_txt
        except urllib.error.URLError as exc:
            last_status, last_text = 0, f"connection error: {exc.reason}"
            if attempt < RETRIES:
                continue
            return 0, last_text
    return last_status, last_text


def _cached(key: str):
    def deco(fn):
        def wrapper(*args, **kwargs):
            if DISABLED:
                return {"success": False, "error": "vehicle lookup disabled "
                        "(VEHICLE_DISABLED=1)", "source": "kill-switch"}
            import hashlib
            from pathlib import Path

            ident = hashlib.sha256(
                (key + "|" + "|".join(str(a) for a in args)).encode()
            ).hexdigest()[:24]
            f = Path(CACHE_DIR) / f"{ident}.json"
            if f.exists():
                age = time.time() - f.stat().st_mtime
                if age < CACHE_TTL_S:
                    try:
                        return json.loads(f.read_text())
                    except Exception:
                        pass
            result = fn(*args, **kwargs)
            try:
                f.write_text(json.dumps(result, ensure_ascii=False, default=str))
            except Exception:
                pass
            return result

        return wrapper

    return deco


# ---------------------------------------------------------------------------
# Normalización
# ---------------------------------------------------------------------------

def normalize_placa(raw: str) -> str:
    """Normaliza placa ecuatoriana al formato de 7 caracteres.

    Regla documentada (ISO-EC-19 §12.1): placas con secuencia < 1000 se
    anteponen ceros — ABC123 -> ABC0123.  Mayúsculas, sin espacios ni
    guiones.  Si no calza el patrón se devuelve tal cual (sin inventar).
    """
    if not raw:
        return ""
    p = re.sub(r"[\s\-]", "", str(raw)).upper()
    m = re.fullmatch(r"([A-Z]{3})(\d{1,3})", p)
    if m:
        return m.group(1) + m.group(2).zfill(4)
    return p


# ---------------------------------------------------------------------------
# 1) AMT Quito — rtvHistory (vehiculo/getData, revision/getCabecera)
# ---------------------------------------------------------------------------

def _amt_get_data(dato: str, tipo: str = "0"):
    status, text = _http("POST", f"{AMT_BASE}/vehiculo/getData",
                         {"dato": dato, "tipo": tipo})
    return status, text


def _parse_amt_data(status: int, text: str) -> dict:
    """Parsea la respuesta JSON real de AMT.  Contrato verificado:
    {ok, codRetorno, message, retorno: {vehiculo, revisiones}}."""
    out = {"success": False, "source": "amt", "http_status": status}
    if status != 200:
        out["error"] = f"AMT HTTP {status}: {text[:200]}"
        return out
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        out["error"] = f"AMT JSON inválido: {exc}"
        return out
    if data.get("codRetorno") != "0001":
        # AMT responde ok=false con mensaje cuando no hay datos
        out["error"] = data.get("message") or f"codRetorno={data.get('codRetorno')}"
        out["sin_datos"] = True
        return out
    ret = data.get("retorno") or {}
    veh = ret.get("vehiculo") or {}
    out["success"] = True
    out["data"] = {
        "placa": veh.get("placa"),
        "marca": veh.get("marca"),
        "modelo": veh.get("modelo"),
        "anio": veh.get("anio"),
        "tipo": veh.get("tipo"),
        "subtipo": veh.get("subTipo"),
        "num_vehiculo": veh.get("numVehiculo"),
        "chasis_enmascarado": veh.get("chasis"),
        "dui_enmascarado": veh.get("dui"),
        "motor_enmascarado": veh.get("motor"),
        "revisiones": [
            {
                "cod_revision": r.get("codRevision"),
                "estado": r.get("estadoRevision"),
                "fecha_presentacion": r.get("fechaPresentacion"),
                "fecha_vencimiento": r.get("fechaVencimiento"),
            }
            for r in (ret.get("revisiones") or [])
        ],
    }
    return out


@_cached("amt_data")
def consultar_placa(placa: str) -> dict:
    """Consulta vehicular por PLACA vía AMT (rtvHistory).

    Devuelve {success, source:'amt', data:{placa,marca,modelo,anio,...,
    revisiones:[{estado RTV}]}, http_status} o {success:False, error}.
    """
    norm = normalize_placa(placa)
    if not re.fullmatch(r"[A-Z0-9]{6,7}", norm):
        return {"success": False, "source": "amt",
                "error": f"placa inválida: {placa!r}"}
    status, text = _amt_get_data(norm, "0")
    return _parse_amt_data(status, text)


@_cached("amt_dui")
def consultar_por_dui(dui: str) -> dict:
    """Consulta vehicular por DUI (identificación del vehículo, AMT tipo 2)."""
    if not dui:
        return {"success": False, "source": "amt", "error": "dui vacío"}
    status, text = _amt_get_data(str(dui).strip().upper(), "2")
    return _parse_amt_data(status, text)


@_cached("amt_rev")
def consultar_revision(num_vehiculo: str, cod_revision: str) -> dict:
    """Detalle de revisión RTV (defectos mecatrónicos/visuales/medibles)."""
    status, text = _http("POST", f"{AMT_BASE}/revision/getCabecera",
                         {"numVehiculo": str(num_vehiculo),
                          "codRevision": str(cod_revision)})
    out = {"success": False, "source": "amt", "http_status": status}
    if status != 200:
        out["error"] = f"AMT HTTP {status}: {text[:200]}"
        return out
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        out["error"] = f"AMT JSON inválido: {exc}"
        return out
    if data.get("codRetorno") != "0001":
        out["error"] = data.get("message") or f"codRetorno={data.get('codRetorno')}"
        return out
    ret = data.get("retorno") or {}
    out["success"] = True
    out["data"] = {
        "revision": ret.get("revision"),
        "defectos_mecatronicos": ret.get("defectosMecatronicos") or [],
        "defectos_visuales": ret.get("defectosVisuales") or [],
        "defectos_medibles": ret.get("defectosMedibles") or [],
        "total": ret.get("total") or {},
    }
    return out


# ---------------------------------------------------------------------------
# 2) ATM Guayaquil — consultarPlaca (HTML público)
# ---------------------------------------------------------------------------

_ATM_NO_EXISTE = re.compile(
    r"La placa ingresada\s+([A-Z0-9]+),\s*no ha sido emitida por la ANT", re.I
)


@_cached("atm")
def consultar_atm_placa(placa: str) -> dict:
    """Ficha ATM Guayaquil por placa.  Respuesta real capturada cuando no
    existe: 'La placa ingresada X, no ha sido emitida por la ANT' — eso se
    reporta como sin_datos=true, jamás como éxito."""
    norm = normalize_placa(placa)
    status, text = _http("GET", f"{ATM_PLACA_URL}?placa={norm}")
    out = {"success": False, "source": "atm", "http_status": status}
    if status != 200:
        out["error"] = f"ATM HTTP {status}: {text[:200]}"
        return out
    m = _ATM_NO_EXISTE.search(text)
    if m:
        out["sin_datos"] = True
        out["error"] = m.group(0)
        return out
    # HTML de ficha: se extrae el texto visible sin inventar campos.
    visible = re.sub(r"<[^>]+>", " ", text)
    visible = re.sub(r"\s+", " ", visible).strip()
    out["success"] = True
    out["data"] = {"placa": norm, "texto_ficha": visible[:2000]}
    return out


# ---------------------------------------------------------------------------
# 3) ANT — citaciones/multas por placa o cédula (deep-link JSP)
# ---------------------------------------------------------------------------

@_cached("ant_cit")
def consultar_citaciones(identificacion: str, tipo: str = "PLA") -> dict:
    """Citaciones ANT.  tipo: 'PLA' (placa) o 'CED' (cédula).

    Fuente deep-linkable por GET (ISO-EC-19 §12.1).  Si la fuente está
    caída (502/timeout) se reporta tal cual — jamás se inventan multas y
    jamás se consulta una sola fuente (el llamador debe agregar GAD/ATM).
    """
    tipo = (tipo or "PLA").upper()
    if tipo not in ("PLA", "CED"):
        return {"success": False, "source": "ant",
                "error": f"tipo inválido: {tipo!r} (use PLA o CED)"}
    idn = re.sub(r"[\s\-]", "", str(identificacion or "")).upper()
    if not idn:
        return {"success": False, "source": "ant", "error": "identificación vacía"}
    status, text = _http(
        "GET",
        f"{ANT_CITACIONES_URL}?ps_identificacion={idn}&ps_tipo_identificacion={tipo}",
    )
    out = {"success": False, "source": "ant", "http_status": status}
    if status != 200:
        out["error"] = (f"ANT HTTP {status} (fuente caída o bloqueada): "
                        f"{text[:150]}")
        out["fuente_caida"] = True
        return out
    visible = re.sub(r"<[^>]+>", " ", text)
    visible = re.sub(r"\s+", " ", visible).strip()
    if not visible:
        out["sin_datos"] = True
        out["error"] = "ANT respondió vacío"
        return out
    out["success"] = True
    out["data"] = {"identificacion": idn, "tipo": tipo,
                   "texto_resultado": visible[:4000]}
    return out


# ---------------------------------------------------------------------------
# 4) SRI — consultaRubros (valores a pagar por matrícula)
# ---------------------------------------------------------------------------

@_cached("sri_rubros")
def consultar_rubros_matricula(placa: str) -> dict:
    """Rubros de matrícula (IPVM, tasas ANT, SPPAT, JB) del SRI.

    Estado real 2026-12: la página pública es SPA Angular y su backend
    (/sri-matriculacion-vehicular-recaudacion-servicio-internet/rest/
    privado/consultaRubrosMatriculacion) exige Keycloak — responde 401
    sin token.  Se intenta el deep-link público y se reporta el estado
    honesto: datos si responde, 'requiere autenticación' si no.
    """
    norm = normalize_placa(placa)
    status, text = _http("GET", f"{SRI_RUBROS_URL}?placa={norm}")
    out = {"success": False, "source": "sri", "http_status": status}
    if status == 401:
        out["error"] = ("SRI consultaRubros requiere autenticación "
                        "(Keycloak/SPA): no automatizable públicamente")
        out["requiere_auth"] = True
        return out
    if status != 200:
        out["error"] = f"SRI HTTP {status}: {text[:200]}"
        return out
    if re.search(r"main\.[0-9a-f]+\.js", text) or "Validación de navegadores" in text:
        out["error"] = ("SRI devolvió el shell del SPA sin datos "
                        "(requiere navegador/autenticación)")
        out["requiere_auth"] = True
        return out
    visible = re.sub(r"<[^>]+>", " ", text)
    visible = re.sub(r"\s+", " ", visible).strip()
    out["success"] = True
    out["data"] = {"placa": norm, "texto_rubros": visible[:4000]}
    return out


# ---------------------------------------------------------------------------
# 5) Certificado de revisión vehicular (RTV) — AMT revision/getCabecera
# ---------------------------------------------------------------------------

@_cached("amt_cert")
def validar_certificado(placa: str) -> dict:
    """Valida el certificado RTV vigente vía AMT (la fuente que lo emite).

    Flujo real: vehiculo/getData -> última revision -> revision/getCabecera
    (numCertificado, estado, vencimiento, defectos).  Sin datos del
    vehículo no hay certificado: error honesto, jamás inventado.
    """
    norm = normalize_placa(placa)
    lookup = consultar_placa(norm)
    if not lookup.get("success"):
        return {"success": False, "source": "amt",
                "error": "sin datos del vehículo %s: %s"
                         % (norm, lookup.get("error") or "sin datos")}
    revisiones = (lookup.get("data") or {}).get("revisiones") or []
    if not revisiones:
        return {"success": False, "source": "amt", "sin_datos": True,
                "error": "vehículo %s sin revisiones RTV registradas" % norm}
    ultima = revisiones[0]  # contrato AMT: la primera es la última convocatoria
    status, text = _http("POST", f"{AMT_BASE}/revision/getCabecera",
                         {"numVehiculo": lookup["data"]["num_vehiculo"],
                          "codRevision": ultima["cod_revision"]})
    out = {"success": False, "source": "amt", "http_status": status}
    if status != 200:
        out["error"] = f"AMT HTTP {status}: {text[:200]}"
        return out
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        out["error"] = f"AMT JSON inválido: {exc}"
        return out
    if data.get("codRetorno") != "0001":
        out["error"] = data.get("message") or f"codRetorno={data.get('codRetorno')}"
        return out
    ret = data.get("retorno") or {}
    rev = ret.get("revision") or {}
    out["success"] = True
    out["data"] = {
        "placa": norm,
        "num_certificado": rev.get("numCertificado"),
        "estado": rev.get("estadoRevision"),
        "fecha_vencimiento": rev.get("fechaVencimientoRt"),
        "fecha_presentacion": rev.get("fechaPrimeraRevision"),
        "institucion": rev.get("institucion"),
        "kilometraje": rev.get("kilometraje"),
        "defectos_mecatronicos": ret.get("defectosMecatronicos") or [],
        "defectos_visuales": ret.get("defectosVisuales") or [],
        "defectos_medibles": ret.get("defectosMedibles") or [],
        "total_defectos": ret.get("total") or {},
    }
    return out


# ---------------------------------------------------------------------------
# Agregador para guía / flota: una llamada, todas las fuentes, cada una con
# su estado honesto.  ISO-EC-19: citaciones SIEMPRE ANT + fuentes GAD.
# ---------------------------------------------------------------------------

def lookup_vehicle(placa: str) -> dict:
    """Resumen vehicular multi-fuente para guía de remisión / flota.

    Ejecuta AMT (datos del vehículo + RTV) y reporta el estado de cada
    fuente sin ocultar fallas.  No consulta ANT/SRI automáticamente si el
    llamador solo pidió datos del vehículo; para citaciones usar
    consultar_citaciones (que exige agregar también la fuente GAD).
    """
    placa_norm = normalize_placa(placa)
    amt = consultar_placa(placa_norm)
    atm = consultar_atm_placa(placa_norm)
    fuentes = {
        "amt": {"ok": amt.get("success", False),
                "error": amt.get("error")},
        "atm": {"ok": atm.get("success", False),
                "error": atm.get("error")},
    }
    data = dict(amt.get("data") or {})
    if atm.get("success") and atm.get("data", {}).get("texto_ficha"):
        data.setdefault("fuentes_adicionales", {})["atm"] = atm["data"]
    ok = bool(data)
    return {
        "success": ok,
        "placa": placa_norm,
        "data": data or None,
        "fuentes": fuentes,
        "error": None if ok else "ninguna fuente devolvió datos del vehículo",
        "consulted_at": datetime.now(timezone.utc).isoformat(),
    }
