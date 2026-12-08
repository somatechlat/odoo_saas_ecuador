# tests/perf — harness de carga y SLO del camino de ingesta

Mide la capacidad real del camino de escritura del agente (gateway MCP →
Odoo → PostgreSQL) contra el stack Docker, en vez de afirmarla. Todo el
diseño de escala vive en dos piezas:

1. **`l10n_ec_outbox`** (Odoo) — outbox transaccional: cada escritura
   queda encolada con `idem_key` único por empresa (un reintento NUNCA
   puede doble-registrar) y un worker la ejecuta con backoff. El
   encolado es la operación rápida; el trabajo pesado es async.
2. **Este harness** — convierte los SLO en evidencia reproducible.

## SLO (contrato de capacidad — una sola fuente: `load_ingest.py`)

| SLO | Valor | Qué lo prueba |
|---|---|---|
| p95 de encolado/escritura | ≤ 100 ms | fase de latencia |
| Tasa sostenida agregada | ≥ 500 escrituras/s | fase de carga sostenida |
| Tormenta de reintentos | 0 creaciones dobles | fase de reintentos |
| Filas dobles por clave | 0 | verificación independiente en Odoo |
| Tasa de error | 0 % | ambas fases |

Los valores son el objetivo del proyecto. El harness sale con código ≠ 0
si un SLO medido se incumple (`--no-slo` solo reporta).

## Cómo se ejecuta

**Nunca contra la BD productiva.** Crear una BD de rendimiento:

```sh
docker exec odoo-ec-odoo-1 python3 /opt/odoo/odoo-bin \
    -c /var/lib/odoo/odoo.conf -d perf_test \
    -i l10n_ec_agro,l10n_ec_outbox --stop-after-init \
    --http-port=8079 --workers=0 --max-cron-threads=0
```

Fijar la contraseña del usuario de prueba en esa BD (vía `odoo shell`,
jamás en la línea de comandos ni en git) y luego:

```sh
set -a; . ./.env; set +a        # ODOO_PASSWORD jamás se imprime
python3 tests/perf/load_ingest.py \
    --db perf_test --tool register_production_lot \
    --workers 8 --duration 30
```

`--batch-size N` fija las transacciones por llamada (1..200, contrato
`BATCH_MAX_ITEMS`).  Por defecto: 1 en la herramienta legada, 200 en las
de lote.  La tasa reportada se mide en **transacciones/s** (`created` /
ventana); `calls_per_sec` es el número de llamadas a herramienta por
segundo — con lotes de 200 son cosas muy distintas y ambas se reportan.

Al terminar: `DROP DATABASE perf_test` (o `WITH (FORCE)` si el pooler
mantiene una conexión idle).

## Qué mide cada fase

- **Carga sostenida** — N procesos gateway MCP en paralelo (el transporte
  stdio es mono-hilo *por proceso*; la escala horizontal real es N
  procesos, que es lo que se levanta aquí). Cada worker mantiene su
  sesión viva toda la ventana y escribe claves frescas; se reportan
  p50/p95/p99, media, máximo y escrituras/s agregadas.
- **Tormenta de reintentos** — las MISMAS claves `client_ref`/`idem_key`
  se reenvían bajo concurrencia. Esperado: respuesta `duplicate` en todas
  y **cero** registros nuevos. Es la prueba de que reintentar es seguro,
  la propiedad que hace posible correr a tasa alta.
- **Verificación independiente** — se cuentan las filas por clave
  directamente en Odoo (`search_count`): una fila por clave, siempre.
  La prueba no confía en las respuestas de las herramientas.

## Resultados medidos (2026-12-08, stack Docker real, nodo único 8 GB)

**Baseline — camino legado directo** (`register_production_lot`, 8 procesos
gateway, ventana 30 s, BD de rendimiento `perf_test`):

| Métrica | Medido |
|---|---|
| Escrituras creadas | 227 en 30,8 s → **7,4 escrituras/s** agregadas |
| Latencia cálida (p50 / p95) | 866 ms / 1143 ms (herramienta = 6 roundtrips Odoo) |
| Establecimiento de sesión | 6,6 s por proceso gateway (spawn + imports + login) |
| Tormenta de reintentos | 227 reenvíos → 227 `duplicate`, **0 creaciones dobles** |
| Verificación independiente | 227 claves = 227 filas (0 duplicados) |
| Errores | 0 |

Un roundtrip directo a Odoo mide 55–85 ms; el cuello de botella del camino
legado son los ~6 roundtrips por escritura — **7,4/s es exactamente por qué
existe el outbox + lotes** (1 roundtrip por hasta 200 transacciones: el SLO
de 500/s aplica a ese camino, y se mide con `--tool enqueue_txns` /
`record_trace_events` / `record_lab_analyses` cuando el outbox está
instalado). La idempotencia bajo concurrencia ya está PROBADA: reintentar
es seguro hoy.

## Cómo se interpreta (honestidad de medición)

- El rendimiento agregado **escala linealmente con los procesos gateway**
  hasta el techo de PostgreSQL/Odoo; si N=8 no alcanza el SLO, el cuello
  de botella es la BD o el worker del outbox, no el transporte.
- El **SRI es un techo legal, no técnico**: `post_invoice` se serializa
  contra la recepción del SRI (throttle AGT-04). Las facturas no "se
  escalan"; se encolan. El SLO de ingesta aplica al encolado, no al envío
  al SRI.
- Con `pool_mode = session` (ver `config/pgbouncer.ini`) el pooler corta
  el pico de conexiones, no la latencia por escritura.
- Estos números son de un solo nodo (cluster tope 8 GB). Más allá: réplica
  de lectura para las consultas, `pgbouncer` para el cap de conexiones y
  más nodos Odoo apuntando al mismo PostgreSQL.

## Modos por herramienta

| `--tool` | Camino medido | Clave de idempotencia |
|---|---|---|
| `register_production_lot` | escritura directa (baseline, disponible hoy) | nombre del lote |
| `enqueue_txns` | outbox (el camino de escala) | `idem_key` |
| `record_trace_events` | lote de eventos de trazabilidad | `client_ref` por evento |
| `record_lab_analyses` | lote de análisis de laboratorio | `client_ref` por análisis |
