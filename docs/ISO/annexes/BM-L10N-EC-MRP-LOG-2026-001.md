# BENCHMARK — Logística, MRP y Manufactura para Ecuador (Odoo 18)

**Document ID:** BM-L10N-EC-MRP-LOG-2026-001
**Version:** 1.0 · **Date:** 2026-12-09 · **Status:** Approved — feeds coder agent backlog
**Audience:** coding agent (implementation-ready spec, not marketing text)
**Baseline audited:** `somatechlat/odoo_saas_ecuador` @ main (56 modules `l10n_ec*`, 2026-12-09 clone)
**Normative:** DEVELOPMENT_PLAN.md ground rules (no new pip/npm deps, tests mandatory, Docker-exec, ISO [VERIFY] policy)

---

## 0. How to use this document (read first)

1. This is a **feature-extraction benchmark**: every row marked **COPY** is a proven feature of a
   market-leading ERP active in Ecuador; implement it in our Odoo 18 codebase. Rows marked
   **COPY+IMPROVE** must ship with a documented efficiency gain (fewer clicks, automation,
   AI/MCP-operable). Rows marked **SKIP** are intentionally out of scope.
2. Priority legend: **P0** = legal/compliance blocker · **P1** = core operational flow ·
   **P2** = differentiator · **P3** = nice-to-have.
3. Every new capability lands in one of the modules planned in §6 with an SRS stub + tests.
4. Ecuadorian-law requirements are marked **[EC]** and must be validated against the official
   norm (SRI, ARCSA, INEN, MAGAP, SENAE, COPCI, LOTTTSV) before coding — `[VERIFY]` policy.

---

## 1. Market landscape — best-rated ERP software in Ecuador (2025-2026)

| ERP | Local presence / partners (EC) | Strength (Logistics/MRP/Manufacturing) | Typical segment |
|---|---|---|---|
| **SAP Business One** | Heinsohn (SAP partner, EC), Ramo Ecuador (Gold, Quito), EXXIS (regional Premier), H&CO | MRP wizard, production orders, BOM, pick/pack, bin locations, LOTS/serial, WMS core | Mid-market industrial, agroindustry |
| **Softland ERP** | Softland Ecuador / SoftMiners (facturación electrónica SRI integrada) | ERP+MRP module (producción, listas técnicas, órdenes), multibodega/multicompañía | PYMES industriales, alimentos, distribución |
| **Epicor Kinetic** | Regional partners (LATAM) | Manufacturing-first: APS, MES, advanced costing, PLM, quality, multi-site | Discrete manufacturing, maquila |
| **Oracle NetSuite** | Partners cloud | WMS, advanced manufacturing, supply planning, multi-subsidiary | Retail/distribution, food |
| **Microsoft Dynamics 365 BC/SCM** | Partners LATAM | Warehouse management, master planning, shop floor, quality orders | Mid/enterprise mixed |
| **Odoo 18 (our base)** | SomaTech LAT (ourselves) + OCA | MRP (MO, BOM, work orders), Inventory (routes, barcode, putaway), Quality, Maintenance, PLM | PYME → mid-market, AI-first |

**Decision for this project:** Odoo 18 is our platform (already chosen, AI/MCP-oriented, SaaS).
The benchmark below **copies the proven feature sets** of SAP B1 / Softland / Epicor / NetSuite
and **improves** them with AI-agent operability (MCP tools) and Ecuadorian compliance depth that
no competitor fully covers out of the box (guía de remisión electrónica + ARCSA/traceability + NEC
costing).

---

## 2. LOGISTICS — feature catalog to copy

### 2.1 Warehouse operations (WMS)

| # | Feature (source ERP) | Verdict | Priority | Target module | Acceptance criteria |
|---|---|---|---|---|---|
| L-01 | Multi-warehouse, multi-location, bin/shelf/level addressing (SAP B1, NetSuite WMS) | COPY | P1 | `stock` + `l10n_ec_stock` | Location hierarchy per establishment **[EC: bodega ↔ establecimiento SRI]** |
| L-02 | Putaway rules + removal strategies (FIFO/FEFO/FIFO-lot) (all) | COPY | P1 | `stock` config | FEFO mandatory for perishables **[EC: ARCSA-DE-067 vencimientos]** |
| L-03 | Barcode/QR scanning: receipt, delivery, internal transfer, inventory count (SAP B1, Odoo Barcode) | COPY | P1 | `stock_barcode` | Scan-driven flow works offline-tolerant |
| L-04 | Wave/batch picking + cluster picking (NetSuite WMS) | COPY+IMPROVE | P2 | `l10n_ec_wms` | AI-sequenced picking route per courier/zone |
| L-05 | Cross-docking & flow-through (Epicor) | COPY | P3 | `l10n_ec_wms` | Direct receipt→delivery without putaway |
| L-06 | Cycle counting (ABC classification, scheduled counts) (SAP B1) | COPY | P1 | `stock` + `l10n_ec_stock` | Auto-schedule by ABC + zero-discrepancy reporting |
| L-07 | Inventory valuation per NIIF: standard/AVCO/FIFO real-time (Softland multibodega) | COPY | P0 | `l10n_ec_reports` | Perpetual valuation, Libro de Inventarios y Balances **[EC: NEC/NIIF]** |
| L-08 | Landed costs (freight, insurance, AD VALOREM, FODINFA) (NetSuite) | COPY | P0 | `stock_landed_costs` + `l10n_ec_customs` | Cost split on import receipts **[EC: SENAE]** |
| L-09 | Replenishment: min/max, reordering rules, make-to-order (all) | COPY | P1 | `stock` | Per-warehouse + per-location rules |
| L-10 | Packaging, kits, delivery packaging hierarchy (SAP B1) | COPY | P2 | `stock` | Package levels with SSCC **[EC: GS1 Ecuador]** |
| L-11 | 3PL / carrier integration & rate shopping (NetSuite, Epicor) | COPY+IMPROVE | P2 | `l10n_ec_stock` | Carrier adapters (urban EC couriers) + auto label |
| L-12 | Proof of delivery (photo/signature + timestamp/geo) (Epicor) | COPY | P1 | `l10n_ec_stock` | POD attached to picking, feeds invoice |

### 2.2 Transport & Guía de Remisión **[EC]**

| # | Feature | Verdict | Priority | Target module | Acceptance criteria |
|---|---|---|---|---|---|
| T-01 | Guía de Remisión Electrónica (codDoc 06) XML + XAdES-BES + SRI handshake | COPY (already exists, extend) | P0 | `l10n_ec_stock` + `l10n_ec_edi` | 49-digit clave, RIDE PDF, vigencia 24h/72h **[EC: COPCI Art. 142, NAC-DGERCGC25-17, LOTTTSV Art. 45]** |
| T-02 | Motivos de traslado catalog (01 venta…21 otros) | EXISTS | P0 | `l10n_ec_stock` | All 8 SRI codes + validation |
| T-03 | Carrier registry: RUC, vehículo (placa, TUC, clase), conductor (licencia, tipo) | EXISTS (extend) | P0 | `l10n_ec_stock` | Validate RUC/cédula mod-10, license classes **[EC: LOTTTSV, ANT]** |
| T-04 | Multi-destino & multi-vehículo guía (split shipment) | COPY+IMPROVE | P1 | `l10n_ec_stock` | One picking → N guías, one guía → N vehículos |
| T-05 | Route planning & tracking (GPS ping, ETA) (Epicor) | COPY+IMPROVE | P2 | `l10n_ec_wms` | AI ETA + exception alerts |
| T-06 | Fleet maintenance (taller, consumo combustible, vencimiento TUC/seguros) (SAP Fleet) | COPY | P2 | `l10n_ec_maintenance` | Alerts before document expiry **[EC: ANT/SUT]** |
| T-07 | Consulta pública RUC/autorización guía vía SRI MCP tool | IMPROVE (AI) | P1 | `mcp_server` | `validate_ruc`, `verify_guia` tools |

---

## 3. MRP — feature catalog to copy

| # | Feature (source ERP) | Verdict | Priority | Target module | Acceptance criteria |
|---|---|---|---|---|---|
| M-01 | Multi-level BOM (lista técnica) with versions/effectivity dates (SAP B1, Epicor) | COPY | P0 | `mrp` + `l10n_ec_mrp` | BOM versioning, ECO-linked, uom conversions |
| M-02 | MRP run: net requirements explosion, lead times, safety stock (all) | COPY | P0 | `mrp` + `l10n_ec_mrp` | Scheduled MRP + manual run, draft PO/MO proposals |
| M-03 | Master Production Schedule (MPS) by period (Epicor APS) | COPY | P1 | `l10n_ec_mrp` | Weekly/monthly buckets, forecast vs actual |
| M-04 | Reorder point + min/max + forecast-driven replenishment (NetSuite) | COPY | P1 | `stock`/`purchase` | Demand forecast feed (AI-enhanced, see §5) |
| M-05 | Subcontracting (external processing, component issue/receipt) (SAP B1) | COPY | P1 | `mrp_subcontracting` + `l10n_ec_mrp` | Outsourced operation costs roll into product cost |
| M-06 | By-products / co-products / scrap % (Softland MRP, Epicor) | COPY | P1 | `l10n_ec_mrp` | Joint cost allocation **[EC: NIIF costos]** |
| M-07 | Cost rollup: material + labor + overhead (standard & actual) (SAP B1) | COPY | P0 | `l10n_ec_mrp` + `l10n_ec_reports` | Cost sheet per BOM level, variance analysis |
| M-08 | Capacity planning: work-center calendar, CRP feasibility (Epicor) | COPY | P1 | `mrp` + `l10n_ec_mrp` | Finite capacity scheduling with overload alerts |
| M-09 | Replenishment in transit / planned transfer orders (NetSuite) | COPY | P2 | `l10n_ec_wms` | Inter-warehouse planned moves |
| M-10 | Demand forecasting (seasonality, safety-stock calc) (Epicor Demand+) | COPY+IMPROVE (AI) | P2 | `l10n_ec_mrp` | AI forecast tool exposed via MCP, human-approvable |
| M-11 | What-if simulation / MRP exceptions (Epicor) | COPY+IMPROVE | P2 | `l10n_ec_mrp` | Scenario compare (lead-time shock, demand spike) |

---

## 4. MANUFACTURING — feature catalog to copy

| # | Feature (source ERP) | Verdict | Priority | Target module | Acceptance criteria |
|---|---|---|---|---|---|
| F-01 | Manufacturing Order lifecycle (draft→confirmed→done), components availability check (all) | COPY | P0 | `mrp` + `l10n_ec_mrp` | MO blocked if components short; auto-reservation |
| F-02 | Work orders + routings (operation steps, time study) (SAP B1, Epicor) | COPY | P0 | `mrp` + `mrp_workorder` | Per-operation durations, queue/setup/run times |
| F-03 | Work centers: capacity, cost/hour, OEE (Epicor MES) | COPY | P1 | `l10n_ec_mrp` | OEE = availability × performance × quality |
| F-04 | Shop-floor tablet/kiosk: clock-in/out, qty produced, scrap (Epicor MES) | COPY | P1 | `mrp` + `l10n_ec_mrp` | Barcode/RFID terminal support |
| F-05 | Lot/serial traceability end-to-end (input lot → output lot) (SAP B1, food ERP) | COPY | P0 | `l10n_ec_mrp` + `l10n_ec_agro` | Full forward/backward trace graph **[EC: ARCSA-DE-067, FSMA-204/GS1]** |
| F-06 | Shelf-life / expiry management, FEFO enforcement (food) | COPY | P0 | `stock` + `l10n_ec_quality` | Auto-reject expired lots at consumption |
| F-07 | Quality checks at triggers (receipt, start, finish production) — plan + result + nonconformance (Epicor, SAP QM) | COPY | P0 | `l10n_ec_quality` | Declarative today → **implement auto-trigger execution** (gap, §6) |
| F-08 | Recall / withdrawal management: blast radius, affected lots, channel notice (NetSuite) | COPY+IMPROVE | P1 | `l10n_ec_quality` + `l10n_ec_agro` | One-click recall simulation + consumer story |
| F-09 | PLM / ECO: engineering change orders, revision control (Epicor) | COPY | P2 | `mrp` + `l10n_ec_mrp` | ECO with approve/reject, BOM revision diff |
| F-10 | Maintenance (TPM): preventive plan by machine-hours/calendar, breakdowns, spare parts (SAP PM, Epicor) | COPY | P2 | `l10n_ec_maintenance` | Auto MO-linked downtime costing **[EC: SST]** |
| F-11 | Batch/recipe management (formulas, % composition, allergens) (food ERP) | COPY | P1 | `l10n_ec_mrp` | Recipe scaling, allergen labeling **[EC: ARCSA etiquetado, INEN 1597]** |
| F-12 | Serial genealogy / cradle-to-grave dossier (pharma/food) | COPY | P1 | `l10n_ec_mrp` | Dossier export per lot (PDF/JSON) |
| F-13 | Yield variance & scrap analytics (Epicor) | COPY | P2 | `l10n_ec_reports` | Control charts, alert on yield drift |
| F-14 | Rework / repair orders linked to quality NC | COPY | P2 | `l10n_ec_quality` | NC → rework MO chain |
| F-15 | Environmental / waste records (residuos peligrosos) | COPY | P3 | `l10n_ec_environmental` | **[EC: MAATE licencias]** `[VERIFY]` |

---

## 5. AI-ORIENTED DIFFERENTIATORS (COPY+IMPROVE — our moat)

These do not exist as complete packages in SAP B1/Softland deployments in Ecuador; they are our
"more efficient ones". All must be exposed through the MCP gateway (agent-operable Odoo).

| # | Capability | Description | MCP tool(s) | Priority |
|---|---|---|---|---|
| A-01 | Conversational MO/PO creation | Agent creates production/purchase orders from natural language, asking only for missing legal data | `create_mo`, `create_po`, `confirm_mo` | P1 |
| A-02 | AI demand forecast | Time-series forecast (seasonality/trend) feeding reorder rules; human-approvable | `forecast_demand`, `approve_forecast` | P2 |
| A-03 | Guía de remisión auto-emission | Agent picks pickings ready to ship, builds XML, signs, transmits, returns authorization | `emit_guia_remision` | P1 |
| A-04 | Traceability Q&A | "Which lots reached client X between dates?" answered from lot genealogy | `trace_lots`, `blast_radius` | P1 |
| A-05 | Recall risk analysis | Ranked next actions, affected channels, consumer story (aligns with SomaFoodTracking CTE/KDE + FSMA-204) | `recall_risk` | P1 |
| A-06 | Anomaly detection | Yield drift, stock discrepancies, overdue maintenance, expired lots → proactive alert | `scan_anomalies` | P2 |
| A-07 | Cost what-if | Simulate BOM change / supplier price change / FX impact on product cost | `simulate_cost` | P2 |
| A-08 | Auto-reporting | Libro de Inventarios, costo de producción, OEE dashboards generated on request | `generate_report` | P2 |

---

## 6. GAP ANALYSIS — current repo vs benchmark

| Domain | Current state in repo | Gap to close | New/extended module |
|---|---|---|---|
| Logistics core | `l10n_ec_stock` (354 ln `stock_picking.py`, guía template, vehicles/drivers) | T-04 multi-destino/vehículo, L-04/L-05/L-11/L-12 (waves, cross-dock, 3PL, POD) | `l10n_ec_wms` (new) |
| Quality | `l10n_ec_quality` (points + checks, **declarative triggers only**) | F-07 auto-trigger execution at receipt/start/finish; F-08 recall | extend `l10n_ec_quality` |
| MRP | **No `l10n_ec_mrp` module exists** (SRS_ERP_REGULATION_MATRIX already plans it) | M-01…M-11 entire domain | `l10n_ec_mrp` (new, P0) |
| Manufacturing | Odoo core `mrp` only; no EC overlay | F-01…F-15 EC overlays (traceability, costos NIIF, recetas, OEE) | `l10n_ec_mrp` + `l10n_ec_maintenance` (new) |
| Customs/landed | `l10n_ec_customs` exists | L-08 landed-cost wiring to receipts | extend `l10n_ec_customs` |
| MCP/agent | `mcp_server/` + `l10n_ec_base/mcp` (invoice, payroll, stock tools) | §5 tools A-01…A-08 | extend `mcp_server/` |

**Bottom line:** the repo is strong on fiscal/HR compliance (SRI, IESS, payroll) but its
logistics/MRP/manufacturing layer is ~30% of the benchmark. The single biggest hole is
`l10n_ec_mrp` (traceable production + NIIF costing + quality auto-checks).

---

## 7. BACKLOG FOR THE CODER AGENT (ordered, ready to execute)

### Sprint MRP-0 (P0, foundation)
1. Create `l10n_ec_mrp` module skeleton: manifest (depends: `mrp`, `stock`, `l10n_ec_base`, `l10n_ec_quality`),
   security, tests bootstrap. *(DoD: installs clean in Docker with `--test-enable`.)*
2. BOM extensions: version/effectivity, co-products/by-products, scrap %, recipe/allergen fields.
3. Lot genealogy model: `l10n_ec.mrp.genealogy` linking input lots ↔ output lots ↔ MO.
4. NIIF costing: cost rollup (material+labor+overhead), variance account postings.

### Sprint MRP-1 (P0/P1, operations)
5. Quality auto-triggers: extend `l10n_ec_quality` so checks spawn automatically at
   receipt / MO start / MO finish (currently declarative-only).
6. Work-center OEE + shop-floor clocking (mrp_workorder integration).
7. Subcontracting flow + external operation costing.
8. Expiry/FEFO enforcement at component consumption (ARCSA).

### Sprint LOG-1 (P1, logistics)
9. `l10n_ec_wms`: wave picking, cross-dock, POD, 3PL carrier adapter interface.
10. Guía de remisión: multi-destino/multi-vehículo split + T-04 acceptance tests.

### Sprint AI-1 (P1/P2, AI differentiators)
11. MCP tools A-01…A-05 (create_mo, emit_guia_remision, trace_lots, blast_radius, recall_risk).
12. Forecast engine + anomaly scanner (A-02, A-06).

**Ground rules (inherited):** every fix gets a test in `tests/`; run inside Docker; no docs-only
changes in code sprints; validate every **[EC]** rule against the official norm `[VERIFY]`.

---

## 8. Legal anchors to verify before coding **[EC]**

| Domain | Norm | Requirement summary |
|---|---|---|
| Guía de remisión | COPCI Art. 142; NAC-DGERCGC25-17; LOTTTSV Art. 45 | Electronic waybill required for goods in transit; 24h/72h validity |
| Food traceability | ARCSA-DE-067 (BPM); ARCSA etiquetado | Lot + manufacturing/expiry dates, recall traceability |
| Labeling | INEN 1597 / ARCSA | Allergens, ingredients, nutrition |
| Costing/reporting | NEC/NIIF; SUPERCIAS libros | Inventarios y Balances book, cost of production disclosure |
| Imports | SENAE: AD VALOREM, FODINFA 0.5%, ISD 5% | Landed cost composition |
| Vehicle docs | ANT (TUC, licencias), SUT | Fleet compliance alerts |
| Environment | MAATE (residuos peligrosos) | Waste records `[VERIFY]` |

---

## 9. Sources

- Repo audit: `somatechlat/odoo_saas_ecuador` (clone 2026-12-09, 56 modules, docs/srs/*).
- Market: SAP partner directory (Heinsohn, Ramo Ecuador, EXXIS, H&CO), Softland/SoftMiners
  (EC facturación electrónica + ERP+MRP), Epicor Kinetic (manufacturing-first), Oracle NetSuite,
  Microsoft Dynamics 365, Moonflow "Top 10 ERP LATAM 2025", Comparasoftware Ecuador.
- Feature catalogs: vendor documentation (SAP B1, Epicor, NetSuite, Softland) — features verified
  as market-standard, prices/timelines intentionally NOT asserted.
