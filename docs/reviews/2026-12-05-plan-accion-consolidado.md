# Plan de acción consolidado — Auditoría + Arquitectura + Seguridad (2026-12-05)

Consolidación de los tres informes de revisión paralela (solo lectura):

* `docs/reviews/2026-12-05-audit-codigo.md` — corrección legal/cálculos
* `docs/reviews/2026-12-05-arquitectura.md` — estructura/deuda técnica
* `docs/reviews/2026-12-05-seguridad.md` — seguridad/secretos

Estado de base: suite contenedor 140/140 verde (`audit_dod2`), certificación SRI
en vivo AUTORIZADA (D2 cerrado), XAdES-BES conforme a Ficha Técnica SRI,
inyección SQL/XML sin hallazgos, git-higiene verificada limpia (0 tokens en
historial), deriva ECUADORIAN-LAW-ONLY sin hallazgos activos.

---

## P0 — Dinero legal / seguridad crítica (ejecutar esta semana)

| # | Hallazgo | Fuente | Ubicación | Acción |
|---|---|---|---|---|
| P0-1 | Fondos de reserva calculados con 1/12 (8,3333%) en vez de 8,33% legal; pagados como efectivo sin exigir 13 meses ni distinguir mensualizado/acumulado | auditoría C | `mcp_server/rules.py:818-822` | Corregir tasa y reglas; alinear con `l10n_ec_liquidacion_wizard.py:327-357` |
| P0-2 | El test congela el defecto (aserta 40.17 = 482/12) | auditoría C | `mcp_server/test_server.py:274` | Pasar a 40.15 junto a P0-1 (mismo commit: test+fix) |
| P0-3 | Clave privada reconstruible: `.p12` como attachment + contraseña en texto plano + `pg_dump` sin cifrar | seguridad C-01 | `l10n_ec_edi/models/l10n_ec_certificate.py:51-62`, `docker-compose.yml:153-165` | Cifrar contraseña (o flujo externo), proteger attachment, cifrar/limitar backups |
| P0-4 | Dos modelos de retención; `l10n_ec.retention` no alimenta ATS/libros → retenciones desaparecen de reportes legales | arquitectura C1 | `account.retention` vs `l10n_ec.retention` | Consolidar en UN modelo (o redirigir el segundo) antes de emitir retenciones reales |
| P0-5 | Tabla de retenciones sin arrendamiento, construcción, honorarios, consultoría, importación de servicios, combustibles; `resolve()` cae a "bienes" | auditoría A | `l10n_ec_retention_tariff.py:49-55,142-183` | Completar tabla con los conceptos reales del SRI (70/30/100%) |
| P0-6 | PII real del cliente (nombre/cédula/RUC) commiteada en demo/tests — riesgo LOPDP | seguridad A-03 | `l10n_ec_base/demo/l10n_ec_demo_partners.xml:14,56-75` + 3 ficheros | Sustituir por datos ficticios; evaluar purga del historial |
| P0-7 | `.p12` + contraseña reales del cliente dentro del árbol (`secrets/`, gitignored pero fuera de política) | seguridad A-05 | `secrets/` | Mover a `~/.secrets/sri/` (ya existe) y eliminar del árbol |

## P1 — Antes de usuarios reales

| # | Hallazgo | Fuente | Ubicación | Acción |
|---|---|---|---|---|
| P1-1 | `l10n_ec.certificate` CRUD para `base.group_user`; `.p12` legible por cualquier interno; sin `ir.rule` multiempresa | seguridad A-01 | `l10n_ec_edi/security/ir.model.access.csv:2` | ACL mínima (solo admin/contabilidad) + record rule por empresa |
| P1-2 | Nómina abierta: `l10n_ec.payslip` CRUD para todos los internos | seguridad A-02 | `l10n_ec_hr_payroll/security/ir.model.access.csv:2` | Restringir a HR/contabilidad |
| P1-3 | MCP sin auth propia; create/post invoice, pagos y retenciones corren como cuenta de servicio | seguridad A-04 | `mcp_server/server.py:159-171`, `tools.py:440,617,1267` | Authn/authz del MCP + usuario dedicado de menor privilegio; bloquear `MCP_TRANSPORT=http` |
| P1-4 | `check_authorization` resuelve ambiente con `env.company` en vez de la empresa del documento → polling al WSDL equivocado en multiempresa/cron | arquitectura A-1 | `sri_service.py:116-117` | Resolver ambiente/empresa desde el documento |
| P1-5 | IR aproximado de la tool ignora `extra_income` y rebaja LORTI | auditoría A | `mcp_server/tools.py:1125-1131` | Incluir ambos; test espejo vs `l10n_ec_income_tax` |
| P1-6 | Credenciales por defecto `change-me-*`/`odoo` en compose/entrypoint | seguridad A-05/06 | `docker-compose.yml`, entrypoint | Exigir credenciales explícitas (fallar al arranque si no) |
| P1-7 | Cert expirado puede quedar `active` por el fallback de fechas | seguridad M | `l10n_ec_certificate.py:185-206` | Vigencia = requisito, no fallback silencioso |

## P2 — Consolidación de deuda arquitectónica

| # | Hallazgo | Fuente | Acción |
|---|---|---|---|
| P2-1 | 5 loops de transmisión SRI duplicados con semántica divergente (error 43/EN PROCESO solo en 2 de 5) | arquitectura | Un transmisor único reutilizado por factura/retención/guía/POS |
| P2-2 | 4+ generadores de clave de acceso con secuenciales incompatibles y fallbacks fabricados (`"001","001",id`) | arquitectura | Un generador con secuencial real (`ir.sequence` por estab/pto) |
| P2-3 | 3 implementaciones divergentes de `progressive_tax` sin contrato de espejo | auditoría | Un módulo canónico + test espejo entre las 3 rutas |
| P2-4 | `_post_invoice_edi` probablemente código muerto; dos implementaciones de emisión de factura | arquitectura A-2 | Eliminar o unificar |
| P2-5 | Crons incompletos: retenciones/guías sin polling automático; expiración de certificados sin cron | arquitectura | Añadir crons faltantes |
| P2-6 | Casilleros F104 no oficiales + etiquetado erróneo (retenciones "practicadas en ventas" = recibidas) | auditoría M | Corregir según formulario oficial; actualizar SRS |
| P2-7 | MCP `rules.py` duplica normas sin leer config real de Odoo | arquitectura | Single source of truth (leer de Odoo o generar desde él) |
| P2-8 | Código muerto en validación de RUC (`pass`) | auditoría M | Eliminar o implementar |

## P3 — Infraestructura, CI y tests

| # | Hallazgo | Fuente | Acción |
|---|---|---|---|
| P3-1 | `verify_container_suite.sh` no propaga el exit code del runner (último comando `echo`) | arquitectura | Propagar código real; hacer verde/rojo automatizable |
| P3-2 | Sin CI (`.github/` ausente) | arquitectura | CI con pytest host + suite contenedor |
| P3-3 | Gaps de tests: `l10n_ec_income_tax` sin suite, `l10n_ec_stock` sin tests, sin espejo fondos de reserva ni `progressive_tax` | auditoría | Cubrir P0-1/P1-5/P2-3 con esos tests |
| P3-4 | Dependencias `>=` sin fijar, ausentes del Dockerfile | seguridad M | Pinned requirements + imagen completa |
| P3-5 | `random` no criptográfico en clave de acceso; PII en logs y `~/.cache/ec-sri`; `xml_huge_tree=True` + WSDL configurable (SSRF/DoS) | seguridad M | `secrets`/`random.SystemRandom`, redactar logs, limitar tamaño XML, allowlist de WSDL |
| P3-6 | `test_key.pem`/`test_certificate.p12` sin cifrar en historial remoto (cert de PRUEBA autofirmado, no del cliente) | seguridad M-03 | Evaluar purga de historial o aceptar documentado |
| P3-7 | Fallback de clave con `record.id` como secuencial; cap de feriados sin implementar; planilla IESS pendiente de layout oficial | auditoría B | Endurecer fallback; D4 con layout real |
| P3-8 | DB larga `audit_dod2` como única señal; script no corre `tests/run_odoo_tests.py` | arquitectura | DB de verificación efímera por corrida |

---

## Verificado SIN defectos (no tocar)

* XAdES-BES conforme a Ficha Técnica SRI (RSA-SHA1/SHA-1 por mandato, C14N, anti-XXE).
* Tabla IR 2026, rebaja LORTI, ICE (incl. tarifa mixta USD 4,72/L), décimos, utilidades, vacaciones 1/24, ISD: cálculos correctos.
* Inyección: SQL parametrizado, cero `t-raw`, mod-10/mod-11 robusto.
* Git-higiene: 0 tokens `ghp_`/`gho_`/`github_pat_` en todo el historial.
* ECUADORIAN-LAW-ONLY: sin deriva activa (solo notas de migración documentadas).
* Topología de módulos en DAG sin ciclos; núcleo "pure python" bien testeable.
