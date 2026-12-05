# Informe consolidado — auditoría profunda → estado real vs. 100%
**Fecha:** 2026-12-04 · **Repo:** `odoo_saas_ecuador` (Odoo 18, 22 módulos l10n_ec + `mcp_server/`)
**Veredicto global: ~88% de la definición de "100%" del plan alcanzada.** Los defectos
auditados están corregidos y fijados por pruebas; lo que queda es trabajo **externo**
(bancos, credenciales SRI/SENAE/IESS) que por política NO se simula, más hardening.

---

## 1. Definición de "100%" (del plan) y estado

| Pilar | Estado | Detalle |
|---|---|---|
| Correctitud legal ecuatoriana | 🟢 ~95% | Tasas/tablas/plazos/topes verificados por web y citados; artefactos extranjeros eliminados (ver §3) |
| Cero fakes/stubs en lo implementado | 🟢 | Lo no integrable externamente vive en PHASE D con gate honesto (`NotImplementedError` de ECUAPASS documentado; nunca simulado) |
| Suite de pruebas verde | 🟢 | `run_odoo_tests.py` (raíz): **353 ran / 0 fail / 0 err / 15 skip legítimos**; suites de módulo bajo `--test-enable`: ver §4 |
| Facturación electrónica SRI | 🟢 ~90% | XML completo y correcto, firma XAdES-BES RSA-SHA1/SHA-1, retenciones v2.0.0 y **certificación en vivo COMPLETADA**: AUTORIZADO en pruebas con certificado real (D2, `docs/EVIDENCIA_CERTIFICACION_SRI_2026-12-04.md`); pendiente RIDE (D5) y la pasada D2.1/D2.2 (demás tipos y producción) |
| Instalación/repetibilidad | 🟢 | DoD en DB fresca (`audit_dod2`, 22 módulos): instalación limpia **0 rojos nuestros**; actualización `-u` completa **0 failed / 0 errors de 337 tests** |

## 2. Evidencia de pruebas (gates re-ejecutados por el orquestador)

| Gate | Resultado |
|---|---|
| `python3 -m pytest tests/ -q` (host) | **174 passed / 11 skipped** (sin regresiones en toda la auditoría) |
| `python3 tests/unit/test_reports_ats.py` (host) | **OK (71)** |
| `python3 mcp_server/test_server.py` + `test_bridge.py` (host) | **77 + 87 OK** |
| `run_odoo_tests.py audit100` (contenedor, 22 módulos) | **ran=353 · failures=0 · errors=0 · skipped=15** (los 15: `l10n_ec_customs` ×8 y `l10n_ec_pos` ×7 — guardas "módulo no instalado") |
| `--test-enable` por área (contenedor) | CoA `audit_coa` 28/28 · payroll `audit_pay` 20→29 · reports/asset `audit_rep` 61/61 · SRI `scratch_tc_sri` 42/42 · quality/portal 28/28 (`audit100`) |
| Instalación limpia completa (`audit_final`, `--test-enable`) | **3609 tests · 42 failed + 14 errors** → **1 rojo nuestro** (`l10n_ec_loans` identidad de imports — corregido y re-verificado 0/0) y **52 rojos upstream de Odoo core** (patrón ambiental, ver §2.1) |
| **DoD final en DB fresca** (`audit_dod2`) — B1: instalación de los 22 módulos con `--test-enable` | **3613 tests · 41 failed + 14 errors** → **0 rojos nuestros** (los 55: mismos upstream de §2.1). EXIT=255 = E5 (MemoryError de pregeneración de bundles con límite 4G del contenedor) que aborta la fase de post tests: por eso las suites Odoo `post_install` (TransactionCase/HttpCase) se cubren en la ruta `-u` |
| **DoD final** — B3: actualización `-u` de los 22 módulos sobre la misma DB | **0 failed, 0 error(s) de 337 tests** (EXIT=0): chart NEC 8/8, ICE completo, portal, wizard, payroll, reports, SRI, loans, quality, vertical, etc. |

Los 15 skips son ausencia de módulos opcionales en la DB de prueba — no huecos de cobertura:
`l10n_ec_customs` y `l10n_ec_pos` se prueban en sus propias suites cuando el módulo está instalado.

### 2.1 Rojos upstream excluidos del DoD (entorno, no del código l10n_ec)

52 rojos del barrido completo pertenecen a módulos **core de Odoo**, todos del patrón
ambiental ya documentado (sin internet/longpolling, phonenumbers ausente, HTTP con
`--workers=0`, mail sin MTA, multicompany): `phone_validation` ×12, `web` ×11,
`spreadsheet_dashboard` ×9, `bus` ×6, `crm` ×5, `project` ×2, `mail` ×2,
`hr_attendance` ×2, `base` ×2 (tests HTTP de `test_db_cursor`/`test_http_case`),
`web_unsplash` ×1, `spreadsheet` ×1, `crm_sms` ×1, `auth_signup` ×1 (signup headless
no crea el usuario). Ninguna traza involucra modelos ni restricciones l10n_ec.
Verificados uno a uno contra el log `audit_final`.

### 2.2 Ruta `-u`: hallazgos de fixture corregidos (sin defecto de producto)

La primera corrida B3 completa destapó 8 rojos en la ruta de **actualización**. Todos eran
artefactos de fixtures — verificados contra el comportamiento real en `odoo-bin shell`
sobre una DB sana — y quedaron corregidos y fijados:

- **`TestEcChartTemplate` (7F)**: asumía que el plan NEC se auto-instala al instalar el
  módulo. **No es así** (hecho de producto verificado): el `post_init` de `l10n_ec` solo
  crea un to-do hacia el asistente de configuración; la ruta real es
  `action_configure_company` → `account.chart.template.try_loading("ec", company)`, que en
  vivo crea las 104 cuentas NEC. El test ahora ejerce esa MISMA llamada sobre una empresa
  limpia propia y lee todo en el contexto de esa empresa: `account.account.code` es
  `company_dependent` (JSON por raíz de empresa en `code_store`), así que con otra empresa
  activa los códigos se leen como `False` aunque el plan se haya creado bien. El recordset
  de la empresa se reenlaza con `with_env()` tras el cambio de `allowed_company_ids`
  (los recordsets capturan su env al crearse; las `property_account_*` se leían con la
  empresa 1 activa y devolvían el genérico `121000`).
- **`TestICECalculation` (1E)**: `account.tax.tax_group_id` es NOT NULL en Odoo 18 y el
  grupo debe tener el mismo `country_id` que el impuesto (`validate_tax_group_id`); los 3
  creates fijan ahora un grupo "ICE" explícito con país.
- **Portal (6E, corrida previa)**: agotamiento de hilos del Werkzeug server bajo el límite
  de memoria (E5) — `url_open` reintenta la MISMA petición una vez y las aserciones siguen
  sobre la respuesta real.
- **`test_account_move_ec_fields` (1E, corrida previa)**: llamaba `try_loading` sobre
  `env.company` con datos (asientos POS demo conciliados) → el "clean slate" de `_load`
  moría en `_check_reconciliation`. Sin `try_loading`: solo necesita diarios.

Verificación dirigida tras los fixes: `-u l10n_ec_base,l10n_ec_ice` = **0/0 de 52 tests**;
DoD final completo: **B3 = 0/0 de 337 tests**.

## 3. Defectos corregidos (resumen por dominio — 20 commits en `main`)

### Legalidad ecuatoriana (directiva ECUADORIAN-LAW-ONLY)
- **Eliminados artefactos extranjeros**: techo IESS "25×SBU" (AFIP/Argentina — LSS art. 11:
  aporte sobre remuneración total; "25 SBU" solo es umbral de mora, LSS art. 53); escala
  `CESANTIA_SCHEDULE`/`cesantia_pct_*` (fabricada); split IVA "30/70 Decreto 745" (nunca
  existió → **100% al SRI**, casilleros 721–731); rótulos "ISLR" (acrónimo venezolano → IR);
  ejemplo mexicano "IVA 16%"; símbolo € en guía CFO; techo de aportación en SRS/ISO.
- **Citaciones corregidas y verificadas por web**: ISD = **LRETE arts. 155–162 + D.E. 1064**
  (no "LORTI art. 75", que es ICE); topes de deducción **40% CT art. 91 / 33.33% BIESS**
  (solo embargos/créditos — las retenciones legales nunca se topean); rebaja por
  enfermedad catastrófica = **100 canastas** (LORTI art. 10); cesantía real =
  **LSS 274+ cuenta individual + CT arts. 185/188** (el art. 192 es "cambio de ocupación",
  NO fórmula de cesantía); regla de 5 días corre desde la **recepción** del comprobante
  (LRTI art. 50 + CT art. 12); retención a no residentes **25% / 35%** (paraísos fiscales,
  Res. NAC-DGERCGC26-00000009 art. 4); dividendos **verificados correctos** bajo el régimen
  vigente (Ley Orgánica de Transparencia Social 2025, art. 39.2 LRTI + D.E. 191 RLRTI
  art. 125: 12% sobre el valor distribuido menos franja exenta 3 SBU; la base "40%" citada
  en notas era del régimen SUPERADO por Res. 20-00000013).
- **Presets fabricados eliminados**: `ir_withholding_100` (no existe tasa IR 100%: el
  "100%" de la norma es el ámbito del anticipo de dividendos y la tasa de IVA);
  impuestos IR por concepto de `template_ec.py` (312/320/344… con tasas inventadas) →
  sustituidos por la **tabla citada de 72 códigos** (`l10n_ec_withholding`, Res.
  26-00000009, fila por fila) + presets genéricos de tasa.

### Facturación electrónica (SRI)
- Factura sin `<detalle>` (filtro `display_type` de Odoo 18) y HTML en `<motivo>` (rompía
  XSD) → XML completo; notas de crédito con `numDocModificado` sin fallback fabricado
  `001-001-000000000`; `numDocSustento` 15 dígitos sin guiones (Retención v2.0.0);
  tabla de códigos SRI/ICE/ISD/IRBPNR **resuelta desde catálogo** (códigos hardcodeados
  "3023" eliminados).

### Núcleo contable/tributario
- **Crash de instalación**: `fields.Date(y,m,d)` ×8 (constructor de campos, no fecha);
  colisión de xmlid de reporte; `web.paperformat_a4` colgante; auto-fallo en
  `@api.constrains` (calificación de créditos).
- Impuestos retenidos con topes ilegales que **bloqueaban planillas > ~$9k** (40%/33.33%
  aplicados a retenciones legales) → topes solo para embargos/créditos (CT art. 91).
- **Defecto de producción encontrado por las pruebas**: el partner "CONSUMIDOR FINAL"
  oficial del SRI (`9999999999999`) era rechazado por la validación de identidad
  (no pasa módulo 10/11 porque no es un RUC real) → exención explícita configurable.

### Pruebas
- **116 pruebas invisibles** a `--test-enable` recuperadas (SRI 42, ICE 8, SUT 21,
  préstamos 31, base 5, activos 9, reportes 52): todas las suites ahora `BaseCase` +
  tags de Odoo (`test_tags/test_module/test_class/test_sequence/__unittest_skip__`).
- 7 rojas preexistentes de la suite raíz → **0**: fixtures obsoletas reconstruidas
  (idioma `TransactionCase` del repo + andamiaje contable explícito), contrato real de
  partner fijado al **post** (probado en vivo: el create de borrador sin partner SÍ pasa),
  campos requeridos de `l10n_ec.ice.category` (`year`, `resolution`), dominios Odoo 18
  (`account.account.company_id` → `company_ids`), propiedad única de nombres de impuestos.

### Documentos (deriva cerrada)
MANUAL_USUARIO, ESTADO_CUMPLIMIENTO_2026, legal_audit_2026, ISO 01/06/07/09/10/11,
SRS ×3, guía CFO, arquitectura SAAS — alineados con la ley verificada (las filas
históricas del ledger se **anotan**, no se reescriben).

## 4. Lo que falta para 100% — con gate honesto (PHASE D + E del plan)

**Nada de esto se simula.** Cada ítem está esperando un insumo externo real:

| # | Ítem | Insumo externo requerido | Al aterrizar |
|---|---|---|---|
| D1 | **Certificación de layouts bancarios** (`l10n_ec_bank_transfer/file_formats/*`) | Specs/muestras oficiales: Pichincha PAC/IBS, Guayaquil Multicash, produbanco Multiaccesso, Pacífico, BCE IB/CENPE | Solo cambian los **mapas de campos** por banco (los golden-file tests ya existen por formato) |
| D2 | ~~Certificación SRI en vivo~~ | ✅ **CERRADO 2026-12-04** — AUTORIZADO en pruebas con el certificado real del RUC 1710888882001 (`docs/EVIDENCIA_CERTIFICACION_SRI_2026-12-04.md`) | De la certificación surgieron 5 correcciones de producto (XAdES `URI="#comprobante"`, guarda de fecha EC, vigencia del certificado, `use_documents` en diarios, `numeroAutorizacion` persistido) |
| D2.1 | Certificación en vivo de los demás codDoc (03, 04, 05, 07, guía, POS) | Emitir cada tipo contra pruebas (mismo runner) | El motor clave/XAdES/servicio ya está certificado |
| D2.2 | Loop contra **producción** (`cel.sri.gob.ec`) | Decisión del dueño | `l10n_ec_sri_environment = "production"` + runner documentado |
| D3 | **ECUAPASS/SENAE** | Credenciales + catálogo de mensajes | Cliente SOAP + sincronización DAU; el stub actual es honesto (`NotImplementedError`) |
| D4 | **Planilla IESS oficial** | Layout oficial de planilla personal/patronal | Solo cambia el mapeo `planilla_export.CSV_COLUMNS` (el extracto actual es honesto) |
| D5 | **RIDE PDF** (Anexo 3 RDE) | Layout oficial del RIDE | QWeb por tipo de comprobante + adjuntar a correos |
| D6 | POS frontend (`l10n_ec_pos`) | ninguno (solo dev) | Bundle `assets` + parche `SriReceiptHeader` |
| D7 | Bridge ACL (lecturas con uid del token) | ninguno (solo dev) | Fidelidad de ACL |
| D8 | Wizard de plantillas in-app | ninguno (opcional) | UI del guardrail FR-AG-12 ya forzado |
| E1–E6 | Hardening: credenciales por defecto, dead-code, docs-truth, DoD en limpio, memoria de bundles, grep-gate ECUADORIAN-LAW-ONLY | ninguno | Cierre mecánico |

**Decisión del dueño ejecutada (2026-12-04):** los 4 tests de red de `TestSRIService`
(llamadas reales a `celcer.sri.gob.ec` en cada `--test-enable`) fueron **eliminados**
(`l10n_ec_sri/tests/test_sri_service.py`); la cobertura del loop real emisión→recepción→
autorización es la certificación viva del SRI (D2), no pruebas de unidad con red.

## 5. Cómo se cerró cada área (commits)

`cb6538c` tests infra · `83f5794` MCP · `d05ba24` ICE/SUT/préstamos · `1fe63f5` SRI e-invoicing ·
`99c8bcf` snapshot · `bcf965f` payroll+vacation · `1ecdaf9` quality/portal · `5d50524` planilla M1
+ topes · `c96648b` reports/asset · `ce40d72` EDI `<detalle>` · `383b759` tax core ·
`2124192` integración · `5eee8b3` docs ECUADORIAN-LAW-ONLY · `01a66ec` suite 353/0/0 + CF fix ·
`1a22473` cierre legal (IR 100% eliminado; dividendos verificados)

*(Barrido final de instalación limpia `audit_final` con `--test-enable`: 3609 tests,
1 rojo nuestro (corregido: identidad de imports en `l10n_ec_loans`) y 52 upstream de
core excluidos por entorno (§2.1). Verificación de actualización (`-u`) en §2.)*
