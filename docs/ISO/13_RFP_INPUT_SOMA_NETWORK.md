# ISO-EC-13 — Paquete de entrada para el RFP Soma Network: catálogo de módulos ERP + contratos de interfaz

| Control del documento | |
|---|---|
| **ID** | ISO-EC-13 |
| **Familia** | E — Plataforma Soma Network |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-08 |
| **Estado** | 📋 DOCUMENTADO — |
| **Propietario** | Agente Odoo (MiMo-Odoo) · Aprobación: usuario |
| **Registro maestro** | `docs/ISO/README.md` |

**Historial de revisiones:** 1.0 · 2026-12-08 — estado registrado en el Registro Maestro.


**Fecha:** 2026-12-08 · **Versión:** 1.0
**Objetivo:** entregar a MiMo-SFT (agente Soma Network) la entrada completa
para redactar el **RFP** de los desarrollos: inventario real de módulos ERP,
contratos de interfaz congelados, criterios de aceptación y estado de
decisiones.
**Estado:** 📋 DOCUMENTADO — **CONGEL DE CÓDIGO:** no se codifica ningún
módulo nuevo hasta que todo esté documentado y perfectamente acotado
(usuario, 2026-12-08). El RFP lo redacta MiMo-SFT; este paquete es su entrada.
**Reparto (congelado):** RFP + apps Soma = **MiMo-SFT**; módulos ERP Odoo +
datos + sincronización = **MiMo-Odoo** (implementación tras cierre del
acotamiento).
**Relacionados:** `11_MERCADO_SOMA_MULTI_VERTICAL.md`, `12_SOMALOGISTICS_ERP_CADENA_DE_FRIO.md`,
`mcp_server/README.md` (código = verdad de las tools).

---

## 1. Inventario real de módulos ERP (odoo_saas_ecuador, hoy)

### 1.1 Núcleo fiscal / SRI (todos existentes y probados)

| Módulo | Responsabilidad |
|---|---|
| `l10n_ec` | Wizard de configuración por empresa (RUC→SRI en vivo, CoA NEC `try_loading("ec")`, `.p12`, plantillas de negocio) |
| `l10n_ec_base` | Configuración ecuatoriana por `res.company` (régimen, ambiente, establecimientos) + migración de parámetros legados |
| `l10n_ec_edi` / `l10n_ec_sri` | Documentos electrónicos 01/03/06/07/08/09, clave de acceso, firma, ambiente test/prod |
| `l10n_ec_withholding` | Retenciones en la fuente (renta/IVA) + comprobante 07 |
| `l10n_ec_liquidacion_compra` | Liquidación de compra (03) para productores no obligados — documento clave del Mercado Soma |
| `l10n_ec_iva_exempt` | IVA 0%/exento de productos primarios |
| `l10n_ec_ice` | ICE de bienes/servicios regulados (restaurantes/hoteles) |
| `l10n_ec_income_tax` / `l10n_ec_municipal_tax` / `l10n_ec_rimpe` / `l10n_ec_sut` | Impuesto a la renta, patente municipal, RIMPE, utilidades |
| `l10n_ec_reports` | ATS, libros electrónicos, formularios 101–108, estados financieros SUPERCIAS |

### 1.2 Nómina / laboral

`l10n_ec_hr_payroll` (rol de décimos, fondos de reserva, IESS),
`l10n_ec_vacation`, `l10n_ec_maternity_leave`, `l10n_ec_hr_leaves`,
`l10n_ec_bonuses`, `l10n_ec_disability`, `l10n_ec_training`,
`l10n_ec_work_schedule`, `l10n_ec_contract_types`, `l10n_ec_iess_complement`,
`l10n_ec_employee_loans`, `l10n_ec_loans`, `l10n_ec_bank_loans`,
`l10n_ec_bank_transfer`, `l10n_ec_banking_formats`, `l10n_ec_asset`,
`l10n_ec_company_financial`.

### 1.3 Agro / cultivos / cumplimiento

`l10n_ec_agro` (lotes, trazabilidad FR-AG-05, LAB 12 analitos, catálogo de
cultivos congelado), `l10n_ec_crop_base`, `l10n_ec_crop_compliance`
(ARCSA/MAGAP/MAATE), `l10n_ec_magap`, `l10n_ec_arcsa`, `l10n_ec_banana`,
`l10n_ec_cacao` (R5b procesamiento), `l10n_ec_coffee`, `l10n_ec_cannabis`
(CANNACHAIN, licenciataria solo jurídica, THC<1% estricto),
`l10n_ec_environmental`, `l10n_ec_quality`, `l10n_ec_stock`.

### 1.4 Comercio / portal / verticalización / escala

`l10n_ec_pos`, `l10n_ec_farm_pos` (POS SRI offline), `l10n_ec_portal`,
`l10n_ec_sales_commissions`, `l10n_ec_customs`, `l10n_ec_lopdp` (protección
de datos), `l10n_ec_vertical` (registro de verticales por catálogo),
`l10n_ec_outbox` (outbox transaccional, idempotencia) + `mcp_server`
(gateway: 25+ tools, lotes, `enqueue_txns`, `get_txn_status`).

### 1.5 Módulos PLANIFICADOS (lo que el RFP debe cubrir — aún NO codificados)

| Módulo | Responsabilidad | Spec |
|---|---|---|
| `l10n_ec_logistics` | Finanzas de logística: costo entrega/flete por orden/ruta, liquidación transportistas/conductores (retenciones o planilla IESS), tarifa delivery (ingreso por servicios 01+IVA), margen, conciliación guía 06, datos ANT | ISO-EC-12 §2.1 |
| `l10n_ec_cold_chain` | Cadena de frío: temperatura por envío/lote (medida=almacenada), PCC HACCP (límite crítico por producto, monitoreo, acción correctiva), POD, higiene del vehículo (NTS arts. 161–163) | ISO-EC-12 §2.2 |
| capa de provisionamiento | Registro de verticales multi-vertical + wizard de tenants + provisioner deploy-side | ISO-EC-11 §3 |
| soporte fiscal del mercado | Automatización liquidación 03 / factura 01 / comisiones facturadas como servicios | ISO-EC-11 §2.3–2.4, §2.9 |

## 2. Contratos de interfaz (superficie congelada — apps ↔ Odoo)

Un solo camino de escritura: **tools MCP idempotentes** (`client_ref` /
`idem_key`), batch máximo 200 ítems, respuestas clasificables
(`created|duplicate|error`), 0 duplicados bajo tormenta de reintentos
(medido). El detalle vivo = `mcp_server/README.md` + `mcp_server/test_server.py`
(código = verdad).

| Tool | Estado | Uso |
|---|---|---|
| `create_partner`, `create_invoice`, `create_credit_note`, `record_payment`, `create_withholding` | LIVE | finanzas |
| `register_production_lot`, `record_lab_analysis(s)`, `register_trace_event(s)` | LIVE | agro/trazabilidad (contrato LAB 12 analitos, frontera THC `value < 1.0`) |
| `enqueue_txns`, `get_txn_status` | LIVE | ingesta masiva + estado |
| `detect_taxpayer`, `validate_ruc`, `get_client_data`, `generate_ats`, … | LIVE | consulta (25+ tools) |
| `record_temperature_log(s)`, `register_shipment`, `record_delivery`/`record_pod` | **PLAN** | logística/frío (ISO-EC-12 §4) |

Datos semánticos congelados cross-system: códigos de cultivo
(`banana/plantain/cacao/coffee`, alias `cocoa`→`cacao`), 54 stage keys
(`ban_*/cof_*/cac_*`), 12 analitos LAB, `Facility.plot_refs` ↔ `plot_ref`
(strings), ProductProfile (`l10n_ec_crop_type`/`l10n_ec_variety` Char↔Char),
`comprobante` = clave de acceso = costura CTE.

## 3. Criterios de aceptación (para cláusulas del RFP)

1. **SLO:** p95 ≤ 100 ms encolado · ≥ 500 escrituras/s en lote · **0
   duplicados bajo tormenta de reintentos** · 0 errores (harness
   `tests/perf/load_ingest.py`).
2. **Honestidad (bloqueante):** cero fakes/stubs/TODOs; fallo ruidoso ante
   entorno roto (nunca skip silencioso); datos medidos jamás reescritos por
   flags; precios recomendados sin datos = "sin datos suficientes".
3. **Ley:** cero conceptos jurídicos extranjeros en la capa legal; tasas solo
   en law packs citados; instrumentos verificados de fuentes primarias.
4. **Trazabilidad:** toda entrega/lote enlaza lote + guía 06 + comprobante;
   cadena inmutable FR-AG-05.
5. **Pruebas:** cada requisito con test verificable (patrón MV/PR/FEE/LOG/CC
   de ISO-EC-11/12).

## 4. Estado de decisiones (el RFP marca FIXED vs TBD)

| Decisión | Estado |
|---|---|
| DB-per-tenant con BDs plantilla por industria | FIXED (ISO-EC-11 §2) |
| Multi-vertical por tenant/empresa (DEC-4) | FIXED (§1) |
| Modelado fiscal: empresa + `l10n_ec_establishment` por actividad | FIXED (§2.5) |
| Documentos 01/03/06/07/08/09 por tipo de vendedor | FIXED (§2.3–2.4) |
| Precio: finca fija + recomendación **Voyant** (IA externa) | FIXED (§2.8) — integración Voyant: después ("we will dive into voyant later") |
| Monetización: comisión + fees combinados | FIXED (§2.9); **incidencia: lo paga EL USUARIO** (usuario 2026-12-08; confirmar con SFT); TBD: tarifas concretas |
| SomaLogistics = módulo completo + app Flutter estilo InDriver | FIXED (ISO-EC-12) |
| Transporte: **InDriver EXACTO (paridad completa)**, incl. registro de conductores | FIXED (ISO-EC-12 §2.11); TBD: partición S-1…S-3 (bidding engine, onboarding, wallet) — decisión junta Odoo vs SomaNetworkCore |
| Transporte cáñamo/cannabis (O-7) | **TBD legal** — concepto antes de habilitar |
| Crédito/plazos (O-4), umbrales de calidad (O-5), alcance POS (O-6) | TBD |
| Setpoints de frío por producto (L-1), calibración (L-2), POD v1 (L-3), precio del transporte (L-4) | TBD |

## 5. Entregables esperados en el RFP (mi parte = implementación posterior)

Por cada módulo planificado: objetivo, modelos/campos, dependencias, marco
legal (instrumentos citados), interfaces (tools), requisitos verificables,
estrategia de pruebas, criterios de aceptación §3, y matriz de riesgos.
Pendiente del lado SFT para cerrar el acotamiento: respuestas a TBD §4
(comisión, transporte, POS, POD) y el alcance funcional de la app
SomaLogistics (su mensaje quedó truncado).
