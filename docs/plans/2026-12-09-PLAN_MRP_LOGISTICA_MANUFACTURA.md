# Plan consolidado — MRP, Manufactura y Logística/WMS (Ecuador)

**Fecha:** 2026-12-09 · **Versión:** 1.0 · **Estado:** 📋 PLAN DOCUMENTADO —
entrada del RFP-EC-001 (docs/ISO/18). FREEZE de código vigente hasta
aprobación del usuario.
**Fuentes:** BM-L10N-EC-MRP-LOG-2026-001 (`docs/ISO/annexes/`, aprobado),
ISO-EC-15 Parte B (manufactura EC), ISO-EC-14 (brechas), ISO-EC-17 (features
por módulo), ISO-EC-16 (IA + law packs).

## 1. Diagnóstico consolidado
El repo es fuerte en fiscal/RRHH (SRI, IESS, nómina) pero su capa
logística/MRP/manufactura es ~30% del benchmark: **no existe `l10n_ec_mrp`**,
`l10n_ec_quality` es declarativo (sin auto-ejecución de triggers), no hay
waves/POD/3PL, ni costeo NIIF-PCGE conectado al libro fiscal. El benchmark
BM-L10N fija el listón funcional (SAP B1/Softland/Epicor/NetSuite) y las
mejoras IA/MCP como moat.

## 2. Paquetes de trabajo (WBS) — alcance del RFP-EC-001
| WP | Módulo | Contenido | Sprints |
|---|---|---|---|
| WP1 | `l10n_ec_mrp` (nuevo) | M-01…M-11 + F-01…F-15 (overlays EC: genealogía, costos NIIF/PCGE, recetas/alérgenos, FEFO, OEE, subcontratación, PLM/ECO) + ISO-EC-15 B (Estado de Costos, variaciones, lote ARCSA, rendimiento/subproductos NIC 2, RGD, básculas, maquila SENAE) | MRP-0, MRP-1 |
| WP2 | `l10n_ec_wms` (nuevo) + `l10n_ec_stock` | L-01…L-12 (waves, cross-dock, POD, 3PL, SSCC, ciclo de conteo) + T-01…T-07 (guía 06 multi-destino/vehículo, carrier registry, rutas GPS/ETA) | LOG-1 |
| WP3 | `l10n_ec_quality` + `l10n_ec_maintenance` | F-07 auto-triggers de calidad, F-08 recall/blast radius, F-10 TPM, F-14 rework | MRP-1 |
| WP4 | `mcp_server/` (IA) | A-01…A-08 (create_mo/po, forecast_demand, emit_guia_remision, trace_lots, blast_radius, recall_risk, scan_anomalies, simulate_cost, generate_report) | AI-1 |

## 3. Hitos con Definition of Done
- **MRP-0:** `l10n_ec_mrp` instala limpio en Docker con tests; BOM con
  versiones/efectividad + co-productos/scrap %/alérgenos; modelo
  `l10n_ec.mrp.genealogy`; cost rollup material+MOH+MOD con asientos de
  variación. DoD: suite green en Docker + demo de costeo.
- **MRP-1:** auto-triggers de calidad en recepción/inicio/fin de MO; OEE +
  reloj de planta; subcontratación con costos; FEFO en consumo de
  componentes. DoD: tests de triggers + FEFO rechaza lotes vencidos.
- **LOG-1:** waves/cross-dock/POD/adapter 3PL; guía 06 multi-destino y
  multi-vehículo con tests T-04. DoD: guía emitida por picking múltiple en
  pruebas SRI.
- **AI-1:** tools A-01…A-05 + forecast/anomaly. DoD: tools idempotentes con
  `client_ref`, 0 duplicados bajo tormenta (harness), honestidad IA (sin
  datos = "sin datos suficientes").

## 4. Reglas heredadas (ground rules)
Sin dependencias pip/npm nuevas; tests obligatorios (≥85% código nuevo);
ejecución Docker (`odoo-ec-odoo-1`); toda regla **[EC]** verificada de fuente
primaria antes de codificar (evidencia archivada); sin stubs/TODOs/fakes;
datos medidos nunca reescritos; SLOs medidos con harness real
(`tests/perf/load_ingest.py`); commits con identidad del usuario.

## 5. Estado
BACKLOG CONSOLIDADO → RFP-EC-001 (`docs/ISO/18_RFP_MRP_LOGISTICA_MANUFACTURA.md`).
Pendiente: selección de proponente / asignación a agente de código, según
decida el usuario.
