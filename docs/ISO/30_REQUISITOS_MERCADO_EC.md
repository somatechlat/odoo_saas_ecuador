# ISO-EC-30 — Requisitos de Mercado EC (benchmark local → código): C-01…C-12 verificados contra el repo

| Control del documento | |
|---|---|
| **ID** | ISO-EC-30 |
| **Familia** | C — Benchmarks e investigación (derivada de requisitos) |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-09 |
| **Estado** |  VIGENTE — requisitos incorporados al RFP (ISO-EC-18 v1.1) |
| **Propietario** | Agente Odoo (MiMo-Odoo) · Aprobación: usuario |
| **Registro maestro** | `docs/ISO/README.md` |

**Historial:** 1.0 · 2026-12-09 — creado a partir de
`annexes/BM-L10N-EC-MARKET-2026-002.md` (dossier de mercado, 16 consultas web
2026-12-09). **Relacionados:** ISO-EC-18 (RFP — aquí se insertan como
requisitos R-MKT), ISO-EC-23 (manufactura), ISO-EC-25 (logística/frío),
ISO-EC-27 (verticales), ISO-EC-28 (IA/MCP), ISO-EC-17 (funcionalidad vs
competencia).

**Objetivo:** traducir las 12 funciones de mercado local (C-01…C-12 del
dossier) en requisitos verificables con **evidencia de código** (qué existe ya
en el repo, con archivo/línea; qué falta y a qué módulo/sprint va), más los
requisitos derivados (R-MKT-13…18) que el análisis revela. Todo el estado
"existe" está verificado por inspección del repo + suites (885 host / 46
Docker, 2026-12-09). Nada se afirma sin evidencia.

## 1. Matriz de requisitos de mercado (evidencia de código)

| Req | Función (fuente) | Estado verificado | Evidencia en el repo | Gap → destino (sprint ISO-EC-29) | Criterio de aceptación |
|---|---|---|---|---|---|
| **R-MKT-01** | Expediente PDF por lote para reclamos/recall/auditorías (SIPRO) |  **gap** | Trazabilidad existe (`l10n_ec.agro.trace_event`, inmutable: `write/unlink` prohibidos, `l10n_ec_agro/models/l10n_ec_agro_trace_event.py`) | Generador de expediente PDF + tool MCP `recall_risk` → `l10n_ec_quality`/`l10n_ec_mrp` (S6/S10) | Dado un lote, el ERP produce PDF con genealogía completa proveedor→despacho en <10 s y `recall_risk` responde con alcance de lotes afectados |
| **R-MKT-02** | Liberación de lotes ligada a resultados de calidad (SIPRO) |  **gap parcial** | `l10n_ec.quality.check` y `l10n_ec.quality.point` existen (`l10n_ec_quality/models/`) con tipos BPM/ARCSA | Campo `release_state` en lote (cuarentena/liberado/rechazado) derivado de checks + aprobación humana → `l10n_ec_quality` (S6) | Lote en cuarentena **bloquea** salida; liberación solo con check aprobado o firma humana; todo auditado |
| **R-MKT-03** | Trazabilidad proveedor → primer punto de despacho (SIPRO) |  **parcial** | `l10n_ec.agro.trace_event` + `stock_move` agro + lotes en `l10n_ec_agro/models/stock_lot.py`; verticales (banana/cacao/coffee) con cosecha | Consulta en lenguaje natural vía MCP (`trace_lot`) → WP4 (S10) | "¿de qué proveedor viene el lote X?" responde con la cadena completa o "sin datos suficientes" honesto |
| **R-MKT-04** | Checklist BPM ARCSA con evidencia diaria (SIPRO; Res. ARCSA-DE-2022-016-AKRG + reforma 2025) |  **parcial** | `l10n_ec.quality.point` con tipo `bpm` "Verificación BPM" y campo `arcsa_requirement` (`l10n_ec_quality/models/quality_point.py:49,64`) | Checklists diarios firmados + alertas de vencimiento de registros → `l10n_ec_quality`/`l10n_ec_crop_compliance` (S6) | Registro diario con firma electrónica; alerta 30 días antes del vencimiento; exportable para auditoría certificadora |
| **R-MKT-05** | Receta con costo real: MP + mano de obra + CIF (Factumaster) |  **gap** (F-011/M-07 ya especificado en ISO-EC-23 MFG-04) | sin `l10n_ec_mrp` (WP1 por construir) | `l10n_ec_mrp` + Estado de Costos NIC 2/PCGE (S6) | Costo unitario = MP+MO+CIF con desviaciones; simulador A-07 `simulate_cost` |
| **R-MKT-06** | Órdenes de producción simples para receta fija (Factumaster) |  **gap** (MFG-01) | sin `l10n_ec_mrp` | `l10n_ec_mrp` (S6) | MO creada manual o conversacional (A-01 `create_mo`) con receta fija; consumo real vs estándar |
| **R-MKT-07** | WMS + Aduanas integrados para agroexportación (P4 Software) |  **parcial** | `l10n_ec_customs` completo: `l10n_ec.ecuapass.service` con WSDLs `SENAE_ExportDespachoService_EC` (`l10n_ec_customs/models/l10n_ec_ecuapass.py:48`), `import.dau`, `tariff.heading` | `l10n_ec_wms` (WP2) + guía 06 multi-destino + enlace factura↔DAE Régimen 40 (S3/S4) | Guía 06 emitida por picking multi-destino; factura enlazada a DAE; WMS con ubicaciones/FEFO |
| **R-MKT-08** | Trazabilidad cosecha → exportación (caso SONGA, camarón) |  **parcial** | Verticales: `l10n_ec_banana/models/banana_harvest.py`, cacao, coffee; `l10n_ec_agro` ciclo/parcela/análisis | Dossier exportable extremo a extremo (cosecha→lote→proceso→despacho→DAE) → `l10n_ec_agro` + S6 | Dossier único por lote exportado; verificación inversa en <10 s (idéntico a R-MKT-01) |
| **R-MKT-09** | Control de costos logísticos para exportadores (Ramo/SAP B1) |  **gap** (LOG-07 T-05/T-06) | sin `l10n_ec_wms` | costos por ruta, flete, tarifas (S7) | Costo logístico por envío/ruta con alertas; conciliación con factura de transporte |
| **R-MKT-10** | 18 módulos + capa de IA, verticalización (SIDESOFT) |  **cumplido** | 56 módulos `l10n_ec_*` + `mcp_server` con **24 tools** verificadas (grep `tools.py`: detect_taxpayer, create_invoice, post_invoice, create_credit_note, calculate_withholding, generate_ats, generate_iess_planilla, register_production_lot, record_trace_events, …) + verticales PV-01…PV-17 (ISO-EC-27) | ampliar WP4 con R-MKT-01/03 tools (S10) | Cada tool idempotente, con contrato y tests (ISO-EC-28 AI-01…06) |
| **R-MKT-11** | Ediciones por tamaño Básico/Pro/Enterprise (PAC ERP) |  **documentado** | planes SomaTech (ISO-EC-11/13) | packaging por edición en el RFP de Soma (MiMo-SFT) | Cada edición = lista cerrada de módulos activables; sin features "premium" que sean obligación legal |
| **R-MKT-12** | Facturación electrónica SRI + firma validada en la nube (Lumbrera) | ✅ **cumplido y verificado** | `l10n_ec_edi` (XAdES en `xades.py`, certificados Fernet, celcer/prod en `sri_endpoints.py`); **46 tests Docker 0 fail** + 885 host (2026-12-09) | campaña V-1 con firma digital real (ISO-EC-29) | Paridad mantenida; verificación end-to-end con certificado de CADENA PEÑA |

## 2. Requisitos derivados (del análisis; "add more if needed")

| Req | Requisito derivado | Justificación | Destino |
|---|---|---|---|
| **R-MKT-13** | `recall_risk`: simulador de recall que cruza genealogía + clientes facturados + guías 06 vigentes | El expediente SIPRO solo documenta; nosotros cerramos el ciclo con alcance comercial (a quién avisar) | WP4 + ISO-EC-23 MFG-11 |
| **R-MKT-14** | Consulta de trazabilidad en lenguaje natural (`trace_lot`) con respuesta honesta "sin datos suficientes" | Diferenciador IA (nadie en EC lo ofrece — insight §5.3 del dossier) | WP4 / ISO-EC-28 |
| **R-MKT-15** | Etiquetado INEN asociado a lote/producto (check de empaque en despacho) | Sectores alimentos/cosméticos lo exigen (dossier §3); frena despachos non-compliant | `l10n_ec_quality` / S7 |
| **R-MKT-16** | Liberación de lote con firma electrónica del responsable (misma firma .p12) | R-MKT-02 + "documentación electrónica de proceso con firma" (Pascusoft = requisito de mercado) | `l10n_ec_quality` / S6 |
| **R-MKT-17** | Benchmark vivo: matriz comparativa vs PAC/SIDESOFT/AS2/SIPRO/Factumaster/P4 actualizable por el operador | El mercado publica benchmarks (PAC); nosotros mantenemos el propio con datos medidos | `docs/ISO/17…` (mantenimiento) |
| **R-MKT-18** | Emisiones por edición (Free/Starter vs Pro vs Enterprise) sin romper cumplimiento legal | R-MKT-11; ninguna edición puede desactivar facturación SRI/ATS (son obligación) | ISO-EC-13 (RFP Soma) |

## 3. Verificación ejecutada (2026-12-09)
1. `python3 -m pytest mcp_server/ tests/ -q` → **885 passed, 14 skipped**.
2. Docker `l10n_ec_edi` + `l10n_ec_sri` → **46 tests, 0 failed, 0 error(s)**.
3. Inspección de código citada en §1 (archivos/líneas reales); ausencia de
   `l10n_ec_mrp` y `l10n_ec_wms` confirmada (`ls l10n_ec_*`).
4. Dossier fuente archivado en `annexes/BM-L10N-EC-MARKET-2026-002.md`
   (idéntico al entregado por el usuario; BM-L10N-EC-MARKET-2026-002).

## 4. Honestidad
- Los estados "gap/gap parcial/parcial/cumplido" reflejan inspección directa
  del repo hoy; no se afirma funcionalidad no verificada.
- Precios y claims de competidores provienen del dossier (fuentes §6 del anexo)
  y se citan como mercado, no como dato medido por nosotros.
- Los requisitos R-MKT se implementan **al levantar el FREEZE**, en los
  sprints S6/S7/S10 ya planificados (ISO-EC-29 §2); este documento solo
  documenta y enlaza.
