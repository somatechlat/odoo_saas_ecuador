# A2A CLAIMS.md
| docs/integration/ | MiMo-SFT | SomaFood<->Odoo integration contract + bridge connector | 2026-12-06T16:11:03Z | ACTIVE |
| apps/odoo_bridge/ | MiMo-SFT | SomaFood-side Odoo connector | 2026-12-06T16:11:03Z | ACTIVE |
| l10n_ec_*/ | MiMo-Odoo | Ecuadorian law compliance (retentions, ISD, RIDE, e-accounting) | 2026-12-06T11:20:00Z | ACTIVE |
| mcp_server/ | MiMo-Odoo | Legal engine (payroll, withholding, tax forms) | 2026-12-06T11:20:00Z | ACTIVE |
| tests/ | MiMo-Odoo | Unit + regulatory tests | 2026-12-06T11:20:00Z | ACTIVE |
| docs/ISO/ | MiMo-Odoo | ISO compliance documentation | 2026-12-06T11:20:00Z | ACTIVE |
| l10n_ec_crop_compliance/ | MiMo-Odoo (crop-compliance subagent) | ARCSA/MAGAP/MAATE compliance, certificaciones, Acuerdo 367 | 2026-12-08T13:31:53Z | ACTIVE |
| l10n_ec_outbox/ | MiMo-Odoo (scale subagent) | Transactional outbox — idempotent async ingest (escala) | 2026-12-08T18:06:50Z | ACTIVE |
| tests/perf/ | MiMo-Odoo | Harness de carga + SLO del camino de ingesta | 2026-12-08T18:06:50Z | ACTIVE |
| config/, docker-compose.yml, Dockerfile.pgbouncer | MiMo-Odoo | Escala de despliegue (pgbouncer, pool de conexiones) | 2026-12-08T18:06:50Z | ACTIVE |
| docs/plans/2026-12-08-industry-tenant-wizard-design.md | MiMo-Odoo | Diseño wizard de tenants por industria (DB-per-tenant + template DBs) | 2026-12-08T20:06:44Z | ACTIVE |
| l10n_ec_industry/ | MiMo-Odoo (industry subagent) | Registro congelado de industrias + wizard de creación de tenants | 2026-12-08T20:06:44Z | ACTIVE |
| scripts/provision_tenant.py | MiMo-Odoo | Provisioner deploy-side (CREATE DATABASE ... TEMPLATE + config + verificación) | 2026-12-08T20:06:44Z | ACTIVE |
| mcp_server/vehicle_client.py, mcp_server/tests/fixtures/vehicle/ | MiMo-Odoo | Servicio registro vehicular (AMT rtvHistory, ATM, ANT grid, SRI rubros) | 2026-12-09T17:45:00Z | ACTIVE |
| l10n_ec_stock/models/l10n_ec_registry_lookup.py + tests | MiMo-Odoo | Enriquecimiento guía 06 desde servicios de registro (placa/cédula) | 2026-12-09T17:45:00Z | ACTIVE |
| l10n_ec_edi/models/sri_service.py + account_edi_format.py + tests | MiMo-Odoo | Campaña V-1: fix zeep settings, tz datetime, campoAdicional plano | 2026-12-09T17:45:00Z | ACTIVE |
| l10n_ec_stock/models/l10n_ec_vehicle_registry_service.py + tests | MiMo-Odoo | CORRECCIÓN de nombre de claim previo (l10n_ec_registry_lookup.py): archivo real construido + servicio Odoo l10n_ec.vehicle.registry.service + acción action_l10n_ec_enrich_guia_data | 2026-12-09T18:35:00Z | ACTIVE |
