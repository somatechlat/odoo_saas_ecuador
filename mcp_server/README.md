# mcp_server — Gateway MCP para Odoo Ecuador (pure Python, cero dependencias)

Servidor **MCP (Model Context Protocol)** sobre transporte `stdio` implementado
directamente con la librería estándar de Python 3 (JSON-RPC 2.0 sobre JSON
delimitado por newlines en stdin/stdout). Traduce llamadas MCP del agente a
**JSON-RPC 2.0 sobre HTTP** contra Odoo, aplicando en el camino el motor de
reglas ecuatoriano (`rules.py`): RUC/cédula mod-11/mod-10, tipo de persona
jurídica/natural, Consumidor Final ≤ $50, anulación día 7, retención 5 días
hábiles con feriados (LRTI art. 50, desde la recepción del comprobante),
tablas IR/IVA, IESS sobre la totalidad de la remuneración (LSS art. 11,
sin techo de aportación).

> **stdout es exclusivamente el canal MCP.** Todo el logging va a stderr.

## Archivos

| Archivo | Rol |
|---|---|
| `server.py` | Entrada: loop stdio JSON-RPC (`initialize`, `tools/*`, `resources/*`, `ping`) |
| `odoo_client.py` | Cliente JSON-RPC 2.0 de Odoo (`service/db|common|object`, auth por `session_id`); credenciales obligatorias (`OdooConfigError` fail-fast) |
| `tools.py` | 25 herramientas MCP + handlers; todo error vuelve estructurado |
| `rules.py` | Motor de reglas ecuatoriano, **sin imports de Odoo** (unit-testeable offline) |
| `sri_client.py` | Consulta DIRECTA al SRI (catastro) con caché, control de tasa 2 s/5-min, reintentos y kill-switch (`SRI_DISABLED`) — control AGT-04. Integrado a las tools con `via="sri"` (no es código muerto) |
| `test_server.py` | `unittest` stdlib: handshake real por subprocess + reglas (157 tests) |
| `bridge.py` | **SOMATECH-ODOO-BRIDGE P1**: tokens HMAC-SHA256, RBAC Odoo→rol→entidades (deny-by-default), lecturas `kpis/list/detail` con registry de entidades |
| `bridge_http.py` | API HTTP/JSON stdlib del bridge (`/auth/login`, `/api/...`, `/healthz`) + conector Odoo JSON-RPC |
| `test_bridge.py` | Contract tests del bridge: token/RBAC/aislamiento de tenant/contratos + capa HTTP real en puerto efímero (87 tests) |

### Decisión sobre `sri_client.py` (D-05): **integrado, no borrado**

Evidencia: (1) `docs/ISO/09_ARQUITECTURA_VERTICALES_WIZARD.md` asigna el
control **AGT-04** (rate-limit 2 s / 5 por min, caché, kill-switch) a este
archivo — borrarlo dejaría la arquitectura ISO sin implementación; (2) el
servicio Odoo `l10n_ec.sri.ruc.service` replica el mismo mapeo pero vive
dentro del ERP y no cubre el uso del gateway sin Odoo; (3) la integración es
real y testeada: `detect_taxpayer` / `validate_ruc` / `get_client_data` /
`create_partner` aceptan `via="sri"` y consultan por `sri_client`
(tests `TestSriDirectConsult`, HTTP falso en memoria + kill-switch).

## Requisitos

- Python ≥ 3.9 (probado con 3.12). **Sin pip, sin npm, sin `requests`.**
- Un Odoo 18 con los módulos `l10n_ec*` instalados (opcional para arrancar:
  si Odoo está caído el servidor arranca igual y las herramientas devuelven
  `{"status":"error", "hint": ...}` o degradan con `sri.available=false`).

## Registro en OpenCode

Agregue este bloque en `~/.config/opencode/opencode.json` (o `opencode.json`
del proyecto), ajustando la ruta absoluta:

```json
{
  "mcp": {
    "odoo": {
      "type": "local",
      "command": ["python3", "/Users/macbookpro201916i964gb1tb/Documents/GitHub/odoo_saas_ecuador/mcp_server/server.py"],
      "environment": {
        "ODOO_URL": "http://localhost:8069",
        "ODOO_DB": "odooec",
        "ODOO_USER": "<usuario Odoo>",
        "ODOO_PASSWORD": "<clave o clave de aplicación>",
        "ODOO_TIMEOUT": "30"
      }
    }
  }
}
```

`ODOO_URL`, `ODOO_USER` y `ODOO_PASSWORD` son **obligatorias** (argumentos o
variables de entorno): sin ellas `OdooClient` lanza `OdooConfigError` al
construirse (fail-fast; no existen credenciales por defecto tipo
`admin/admin`). `ODOO_DB` (default `odooec`) y `ODOO_TIMEOUT` son opcionales.

Este gateway **no es un servicio de `docker-compose.yml`**: usa transporte
`stdio` y lo spawnea OpenCode como proceso local — el propio
`docker-compose.yml` lo documenta en el bloque de comentarios
**"AI AGENT GATEWAY"** (`# mcp: -> proceso local (python3 mcp_server/server.py)
via OpenCode MCP`). Para probar a mano el transporte:

```bash
python3 mcp_server/server.py
# y luego escribir líneas JSON, p.ej.:
# {"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05"}}
```

## Bridge SOMATECH (P1) — API HTTP/JSON

Capa L1 del puente (`SRS_SOMATECH_ODOO_BRIDGE`, Option A): extiende esta misma
carpeta con una API HTTP/JSON **stdlib** (sin dependencias nuevas) para
lecturas `kpis → list → detail` con sesión y RBAC por token.

```bash
export BRIDGE_TOKEN_SECRET="$(openssl rand -hex 32)"   # SEC-01: sólo por env, nunca en repo
export ODOO_URL=http://localhost:8069 ODOO_DB=odooec ODOO_USER=admin ODOO_PASSWORD=...
python3 mcp_server/bridge_http.py --port 8090
```

| Endpoint | Body/Query | Respuesta |
|---|---|---|
| `POST /auth/login` | `{"db","login","password"}` | `{token, role, entities, uid, name}` (+`needs_data` si falta RUC — FR-BR-07) |
| `GET /api/kpis/<ent>` | — | KPIs agregados de la entidad |
| `GET /api/list/<ent>` | `?limit&offset&<filtros>` | `{items, total, limit, offset}` (whitelist de campos, tope 100) |
| `GET /api/detail/<ent>/<id>` | — | `{record}`; en `lotes` incluye sub-drill `analisis` |
| `POST /api/chat` | `{"message"}` | chat semilla con motor `rules.py` (RUC/cédula) + pie de atribución; LLM = P3 |
| `GET /healthz` | — | `{"status":"ok"}` |
| `GET /` · `/app.html` | — | **UI** vanilla (login + 2 dashboards + lotes/detalle + chat; tokens D-10, sin CDN/build, whitelist anti-traversal) |

Auth: `Authorization: Bearer <token>` (HMAC-SHA256, 8 h). El token porta el
**tenant (`db`)** — toda lectura va a ese db (FR-BR-03). Roles por grupo Odoo
(`DEFAULT_ROLE_MAP` en `bridge.py`): admin/gerente → 3 entidades, produccion →
lotes+ciclos, bodega → lotes, operario → **nada** (deny-by-default). Entidades
P1: `lotes`, `ciclos`, `analisis`.

```bash
T=$(curl -s -XPOST localhost:8090/auth/login -H 'Content-Type: application/json' \
  -d '{"db":"odooec","login":"admin","password":"..."}' | python3 -c 'import json,sys;print(json.load(sys.stdin)["token"])')
curl -s localhost:8090/api/kpis/lotes -H "Authorization: Bearer $T"
curl -s localhost:8090/api/detail/lotes/45 -H "Authorization: Bearer $T"
```

## Variables de entorno

| Var | Default | Descripción |
|---|---|---|
| `ODOO_URL` | — (**obligatoria**) | URL base de Odoo (Docker: `http://odoo:8069`; local: `http://localhost:8069`) |
| `ODOO_DB` | `odooec` | Base de datos |
| `ODOO_USER` | — (**obligatoria**) | Usuario |
| `ODOO_PASSWORD` | — (**obligatoria**) | Contraseña o clave de aplicación |
| `ODOO_TIMEOUT` | `30` | Timeout HTTP (s) |
| `BRIDGE_TOKEN_SECRET` | — (**obligatorio**) | Secreto HMAC de los tokens del bridge (SEC-01/02) |
| `BRIDGE_HOST` | `127.0.0.1` | Bind del bridge HTTP |
| `BRIDGE_PORT` | `8090` | Puerto del bridge HTTP |
| `SRI_DISABLED` | `0` | `1` = kill-switch de la consulta directa al SRI (`sri_client`, AGT-04; modo sólo-caché) |

Sin `ODOO_URL`/`ODOO_USER`/`ODOO_PASSWORD` el cliente Odoo **no se construye**
(`OdooConfigError`, fail-fast): no hay credenciales por defecto.

## Herramientas

| Tool | Qué hace (reglas aplicadas) |
|---|---|
| `detect_taxpayer` | CI/RUC, natural/jurídica (3er dígito), obligado contabilidad, contribuyente especial, agente de retención, RIMPE, checksum + estado SRI (`via=odoo\|sri`; degrada si el SRI no responde) |
| `validate_ruc` | módulo-11/módulo-10 + consulta SRI (`via=odoo\|sri`) |
| `get_client_data` | Set legal completo de la factura + `missing_for_invoice` |
| `create_partner` | Prefill vía SRI (`via=odoo\|sri`); devuelve `missing_from_sri` |
| `create_invoice` | Detección de contribuyente, CF ≤ $50, `needs_data` + `question` si falta dato legal, codDoc 01/03 |
| `post_invoice` | `action_post` + `action_send_sri` (l10n_ec_edi); devuelve clave 49 díg. + estado SRI; **se niega** si la transmisión va fuera del momento de generación (Res. NAC-DGERCGC25-00000017) |
| `create_credit_note` | codDoc 04; regla única `rules.credit_note_ok` antes de crear nada: causal legal obligatoria `nc_reason` (RCV Art. 15: solo `annulment`/`return`/`discount`), CF sin NC (Res. NAC-DGERCGC25-00000017), comerciales negociables negociadas sin NC, sustento devolución de impuestos sin NC; `rules.annulment_ok` (día 7 del mes siguiente) SOLO para `nc_reason='annulment'` |
| `calculate_withholding` | IR Tabla 19 / IVA casilleros 721-731 (sin % se deriva de la escala legal Res. 61; % explícito validado); plazo 5 días hábiles desde la recepción (`receipt_date`) |
| `create_withholding` | `account.retention` (codDoc 07) con `l10n_ec.withholding.tax`; plazo 5 días hábiles (acepta `receipt_date`) |
| `generate_payslips` | `l10n_ec.payslip` para contratos activos + `action_confirm` |
| `generate_iess_planilla` | Agrega aportes personal/patronal de payslips confirmados |
| `calculate_liquidation` | Décimo 13/14, fondos 8.33%, IESS 9,45%/11,15% sobre toda la remuneración (sin techo), renta progresiva opcional |
| `generate_ats` | `l10n_ec.ats.wizard.action_generate_ats` → XML ATS |
| `get_sales_summary` | Ventas + NC por periodo, top clientes, estados SRI |
| `get_ar_aging` | Buckets 0-30/31-60/61-90/90+ |
| `record_payment` | `account.payment` + `action_post` contra factura |
| `send_ride` | Reporte/URL si existe, clave de acceso, estado SRI, XML |
| `get_stock_level` | Existencias por producto |
| `register_production_lot` | `stock.lot` + atributos agro; idempotente por `lot_name`; `crop_code` se resuelve en Python sobre `l10n_ec.agro.crop` (coincidencia exacta gana, fallback sin distinguir mayúsculas, ambiguo/inexistente = error honesto; jamás `ilike` con input del caller) |
| `record_lab_analysis` | `l10n_ec.agro.analysis` con contrato LAB congelado (`lab_codes.py`); thc aplica el límite legal 1% peso seco con frontera estricta |
| `register_trace_event` | `l10n_ec.agro.trace_event` append-only (inmutable) |
| `record_trace_events` | Lote de eventos de trazabilidad (ver Escala abajo) |
| `record_lab_analyses` | Lote de análisis de laboratorio (ver Escala abajo) |
| `enqueue_txns` | Encola transacciones en `l10n_ec.txn.outbox` (ver Escala abajo) |
| `get_txn_status` | Estado de una transacción de la cola por `idem_key` (ver Escala abajo) |

## Escala: idempotencia y lotes

### `client_ref` — clave de idempotencia opcional

Las tools de escritura aceptan un parámetro opcional **`client_ref`**
(patrón estricto `^[A-Za-z0-9._:-]{1,128}$`, **sin recortes en silencio**: un
valor con espacios, comodines o >128 caracteres se rechaza con hint claro).
Si ya existe un registro que carga esa clave, la tool devuelve **exactamente**
la respuesta congelada de duplicado y **nunca** crea un segundo registro:

```json
{"status": "ok", "created": false, "id": 123,
 "note": "duplicado — client_ref ya registrado"}
```

El alta exitosa con `client_ref` añade `"created": true` a la respuesta.
Sin `client_ref` el comportamiento es idéntico al de siempre.

| Tool | Campo donde se guarda la clave | Notas |
|---|---|---|
| `create_partner` | `res.partner.ref` | duplicado → respuesta congelada |
| `create_invoice` | `account.move.ref` (dominio `move_type=out_invoice`) | duplicado → respuesta congelada |
| `create_credit_note` | `account.move.ref` (dominio `move_type=out_refund`) | duplicado → respuesta congelada |
| `record_lab_analysis` | `l10n_ec.agro.analysis.client_ref` | duplicado → respuesta congelada |
| `register_trace_event` | `l10n_ec.agro.trace_event.client_ref` | duplicado → respuesta congelada |
| `register_production_lot` | `stock.lot.client_ref` **solo si el modelo expone el campo** (sonda `fields_get`) | si no lo expone, se acepta pero NO se guarda y la respuesta lleva `warnings`; la **clave de idempotencia del lote es `lot_name`** |
| `create_withholding` | **sin `client_ref` en v1** — la retención se identifica 1:1 por su factura origen (`account.move` + codDoc 07) y el contrato congelado no define campo de referencia en `account.retention`; no se inventa ninguno | |
| `record_payment` | **sin `client_ref` en v1** — el pago se identifica por factura + importe + fecha y `account.payment` no tiene campo de referencia congelado; no se inventa ninguno | |

### Lotes de escritura

- `record_trace_events` `{events: [...], client_ref_prefix?: string}` — cada
  ítem acepta los argumentos de `register_trace_event` (más `client_ref`).
- `record_lab_analyses` `{analyses: [...], client_ref_prefix?: string}` — cada
  ítem acepta los argumentos de `record_lab_analysis` (más `client_ref`).
- Los ítems sin `client_ref` propio con `client_ref_prefix` derivan la clave
  `"<prefijo>-<índice>"` (índice base 0 del array).
- **`BATCH_MAX_ITEMS = 200`** (exportado desde `tools.py`): un lote mayor se
  rechaza **completo** con `code=INVALID_PARAMS` y hint claro — nunca se
  procesa parcialmente en silencio.
- Dedup por `client_ref` por ítem (una sola consulta `client_ref in [...]`
  para todo el lote, contra Odoo y dentro del propio lote); los ítems nuevos
  se crean en **una sola llamada** a Odoo (`create` con lista de dicts) cuando
  es posible. Un ítem con error (validación o `ValidationError` del modelo) es
  el error de **ese** ítem y jamás bloquea a los demás. Coste de RPC de un
  lote de N ítems sobre L lotes distintos: **2 + L** (1 dedup + L resoluciones
  de lote memoizadas por invocación + 1 create), independientemente de N.
- Respuesta: `{"status": "ok"|"ok_with_errors", "results": [...],
  "summary": {"total", "created", "duplicate", "error"}}`, con un resultado
  por ítem `{"client_ref", "status": "created"|"duplicate"|"error", "id"?,
  "error"?}` en el mismo orden del lote.

### Cola de transacciones (`l10n_ec.txn.outbox`)

- `enqueue_txns` `{txns: [{txn_type, idem_key, payload}]}`: cada ítem se
  valida contra el **contrato congelado** `l10n_ec_outbox/outbox_contract.py`
  (`validate_idem_key` + `validate_payload`; sus mensajes se superfician tal
  cual) — si el contrato no se puede cargar la tool **falla cerrado** (error
  de llamado completa, jamás omite la validación). Lookup de duplicados por
  `(company_id, idem_key)` en **una sola consulta** para todo el lote
  (`idem_key in [...]`) — duplicado devuelve la fila existente
  (`created: false`); los ítems nuevos se crean en **un solo** `create`
  (lista de dicts, `state=pending`, `attempts=0`, `payload` serializado como
  JSON). Si el create masivo falla (carrera de restricción única con un
  escritor concurrente) se reintenta por ítem: clave ya existente →
  `duplicate` con su id (sin pérdida de datos); si no, `error` honesto.
  `txn_type` debe ser uno de los tipos congelados: `register_trace_event`,
  `record_trace_events`, `record_lab_analysis`, `record_lab_analyses`,
  `register_production_lot` — un tipo desconocido es **error por ítem**
  (nunca se adivina). Respuesta por ítem: `{"idem_key", "status":
  "created"|"duplicate"|"error", "created", "id"?, "error"?}` + el mismo
  `summary` de conteos.
- `get_txn_status` `{idem_key}` → exactamente
  `{"state", "attempts", "result_ref"?, "error"?, "received_at",
  "processed_at"?}` (`received_at` = `create_date`; `processed_at` solo
  cuando la transmisión terminó). Si el `idem_key` no existe responde
  `{"status": "error", "hint": "idem_key no registrado"}` — nunca inventa
  estado.

## Ejemplos de prompts (en español, para el agente)

- *«Detecta el contribuyente del RUC 1792088887001 y dime si es agente de
  retención.»* → `detect_taxpayer`
- *«Hazme una factura para este cliente»* → el agente debe primero
  `get_client_data` (o `detect_taxpayer` con el RUC que le dio el usuario) y
  luego `create_invoice`; si el sistema responde
  `{"status":"needs_data","question":"..."}`, el agente repite la pregunta al
  usuario y vuelve a llamar con los datos faltantes.
- *«Ponle IVA 15% y factura 3 unidades del producto X a $20»* →
  `create_invoice` con `lines:[{...,"tax_rate":15}]`.
- *«Envíala al SRI y pásame la clave»* → `post_invoice`.
- *«Anula la factura 5 con nota de crédito por producto dañado»* →
  `create_credit_note` (el motor responde con la regla del día 7 o CF si aplica).
- *«¿Cuánto le retenemos a esta factura de servicios?»* →
  `calculate_withholding` (muestra base, %, monto y vencimiento del plazo).

## Verificación

```bash
python3 mcp_server/test_server.py     # 157 tests, sin Odoo (3 se saltan sin stdnum)
python3 mcp_server/test_bridge.py     # 87 tests (bridge P1+P2+P3), sin Odoo
```

El test de handshake arranca `server.py` como subprocess, habla MCP real por
stdio (initialize → initialized → tools/list → ping → resources/read →
tools/call con Odoo caído) y verifica que stdout contenga **solo** JSON válido.
