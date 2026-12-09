# ISO-EC-18 — RFP-EC-001: MRP, Manufactura, Logística/WMS e IA (Ecuador, Odoo 18)

| Control del documento | |
|---|---|
| **ID** | ISO-EC-18 |
| **Familia** | E — Plataforma Soma Network / adquisiciones |
| **Versión** | 1.1 |
| **Fecha** | 2026-12-09 |
| **Estado** | 📋 DOCUMENTADO — RFP completo para selección/asignación de implementación |
| **Propietario** | Agente Odoo (MiMo-Odoo) · Aprobación: usuario |
| **Registro maestro** | `docs/ISO/README.md` |

**Historial de revisiones:** 1.1 · 2026-12-09 — **Anexo A: requisitos de
mercado local R-MKT-01…18** (dossier BM-L10N-EC-MARKET-2026-002) incorporados
con evidencia de código (ISO-EC-30). 1.0 · 2026-12-09 — creado (RFP-EC-001, entrada:
BM-L10N-EC-MRP-LOG-2026-001 + ISO-EC-15 B + ISO-EC-14/16/17).

**Alcance de este RFP:** adquisición/implementación de la capa **MRP,
Manufactura y Logística/WMS** del ERP, más sus diferenciadores IA/MCP, sobre
Odoo 18, para el mercado ecuatoriano, bajo la arquitectura multi-legislación
(ISO-EC-16). Documento **profundo y verificable**: cada requisito tiene ID,
criterio de aceptación y módulo destino. Sin precios ni plazos afirmados
(competencia del proponente/usuario).

---

# 1. Contexto y problemática

El baseline audited (`odoo_saas_ecuador`, 56 módulos `l10n_ec*`) es **fuerte en
fiscal y RRHH** (SRI 01/03/06/07/08/09, retenciones, ATS, IESS/décimos/
utilidades, nómina 8 modelos) pero su capa **logística/MRP/manufactura es
~30% del estándar del mercado**:

- **No existe `l10n_ec_mrp`** (SRS_ERP_REGULATION_MATRIX ya lo planifica).
- `l10n_ec_quality` es **declarativo**: define puntos/verificaciones pero no
  auto-ejecuta triggers en recepción/inicio/fin de producción.
- No hay wave picking, cross-dock, POD, adaptadores 3PL, ni SSCC.
- El costeo NIIF/PCGE **no está conectado** al libro fiscal (Estado de
  Costos de Producción exigido en verificaciones SRI de incentivos).
- La guía de remisión no soporta **multi-destino/multi-vehículo** ni el
  bloqueo operativo de despacho en tiempo real (ISO-EC-15 C.2).

El benchmark **BM-L10N-EC-MRP-LOG-2026-001**
(`docs/ISO/annexes/BM-L10N-EC-MRP-LOG-2026-001.md`, aprobado) fija el listón
funcional (SAP B1, Softland, Epicor Kinetic, NetSuite, D365) y define
veredictos COPY / COPY+IMPROVE / SKIP. Este RFP convierte ese benchmark en
**requisitos contractualmente verificables**.

## 1.1 Objetivos

1. Cerrar la brecha funcional MRP/manufactura/logística hasta **paridad
   verificada** con el benchmark (COPY) y **superación** donde marca
   COPY+IMPROVE.
2. Conectar el costeo de producción a la **verdad fiscal EC** (PCGE Elemento
   9, NIC 2, Estado de Costos para SRI).
3. Exponer todo como **operable por agentes IA** vía el gateway MCP, con las
   reglas de honestidad ISO-EC-16 (IA-01…AI-04).
4. Diseñar cada requisito como **capacidad + parametrización legal** (law
   pack) — sin leyes embebidas — para servir cualquier legislación.

## 1.2 Fuera de alcance (exclusiones explícitas)

- Cambios al núcleo fiscal ya certificado (SRI emisión/retenciones) salvo
  los ítems de guía de remisión T-01…T-07.
- Migración desde Contífico/Alegra (separado, ISO-EC-17 §10).
- Hardware (básculas, terminales): se define **interfaz de integración**,
  no se provee hardware.
- Precios, licencias y plazos: no afirmados en este documento.

---

# 2. Estado actual verificado (baseline contra el benchmark)

| Dominio | Estado en el repo | Brecha a cerrar | Módulo destino |
|---|---|---|---|
| Logística core | `l10n_ec_stock` (354 líneas `stock_picking.py`, plantilla guía, vehículos/choferes) | T-04 multi-destino/vehículo; L-04/L-05/L-11/L-12 (waves, cross-dock, 3PL, POD) | `l10n_ec_wms` (nuevo) |
| Calidad | `l10n_ec_quality` (puntos + verificaciones, **triggers solo declarativos**) | F-07 auto-ejecución de triggers; F-08 recall | extender `l10n_ec_quality` |
| MRP | **No existe `l10n_ec_mrp`** | M-01…M-11 dominio completo | `l10n_ec_mrp` (nuevo, P0) |
| Manufactura | Solo Odoo core `mrp`; sin overlay EC | F-01…F-15 overlays (trazabilidad, costos NIIF, recetas, OEE) | `l10n_ec_mrp` + `l10n_ec_maintenance` (nuevo) |
| Aduanas/landed | `l10n_ec_customs` existe | L-08 wiring de landed cost a recepciones | extender `l10n_ec_customs` |
| MCP/agentes | `mcp_server/` + `l10n_ec_base/mcp` (invoice, payroll, stock) | tools §5 A-01…A-08 | extender `mcp_server/` |

---

# 3. Requisitos funcionales — LOGÍSTICA/WMS

Cada requisito: **ID · veredicto (COPY / COPY+IMPROVE) · prioridad · módulo ·
criterio de aceptación verificable**. Los marcados **[EC]** llevan ancla legal
(§8) que DEBE verificarse de fuente primaria `[VERIFY]` antes de codificar.

## 3.1 Operaciones de almacén (WMS)

| ID | Requisito | Veredicto | Pri | Módulo | Criterio de aceptación |
|---|---|---|---|---|---|
| L-01 | Multi-almacén, multi-ubicación, direccionamiento bin/estante/nivel | COPY | P1 | `stock` + `l10n_ec_stock` | Jerarquía de ubicaciones por establecimiento **[EC: bodega ↔ establecimiento SRI]**; test crea 3 niveles y opera movimientos |
| L-02 | Reglas de putaway + estrategias de consumo (FIFO/FEFO/FIFO-lote) | COPY | P1 | config `stock` | **FEFO obligatorio para perecederos** **[EC: ARCSA-DE-067 vencimientos]**; test: consumo rechaza lote vencido y ofrece el próximo a vencer |
| L-03 | Escaneo código de barras/QR: recepción, despacho, transferencia interna, conteo | COPY | P1 | `stock_barcode` | Flujo completo por escaneo, tolerante a desconexión (store-and-forward), sin pérdida de movimientos |
| L-04 | Picking por oleadas (wave) / por lotes (batch) + cluster picking | COPY+IMPROVE | P2 | `l10n_ec_wms` | Ruta de picking **secuenciada por IA** por courier/zona; medición de eficiencia (líneas/hora) antes vs después documentada |
| L-05 | Cross-docking & flow-through | COPY | P3 | `l10n_ec_wms` | Recepción → despacho directo sin putaway, con trazabilidad |
| L-06 | Conteo cíclico (clasificación ABC, conteos programados) | COPY | P1 | `stock` + `l10n_ec_stock` | Auto-programación por ABC; reporte de cero discrepancias |
| L-07 | Valoración de inventario NIIF: estándar/AVCO/FIFO tiempo real | COPY | P0 | `l10n_ec_reports` | Valoración perpetua; **Libro de Inventarios y Balances** generado con cuadre contable **[EC: NEC/NIIF]** |
| L-08 | Landed costs (flete, seguro, AD VALOREM, FODINFA 0,5%) | COPY | P0 | `stock_landed_costs` + `l10n_ec_customs` | Split de costos en recepciones de importación **[EC: SENAE — AD VALOREM, FODINFA, ISD 5%]**; test cuadra costo final del lote |
| L-09 | Reposición: mín/máx, reglas de reorden, make-to-order | COPY | P1 | `stock` | Reglas por almacén y por ubicación |
| L-10 | Empaque, kits, jerarquía de empaque de entrega | COPY | P2 | `stock` | Niveles de paquete con **SSCC** **[EC: GS1 Ecuador]** |
| L-11 | Integración 3PL/transportista + rate shopping | COPY+IMPROVE | P2 | `l10n_ec_stock` | Adaptadores de transportistas urbanos EC + etiqueta automática; interfaz de adapter documentada |
| L-12 | Prueba de entrega POD (foto/firma + timestamp/geo) | COPY | P1 | `l10n_ec_stock` | POD adjunto al picking, **alimenta la factura**; test: sin POD válido, el picking no cierra |

## 3.2 Transporte y Guía de Remisión **[EC]**

| ID | Requisito | Veredicto | Pri | Módulo | Criterio de aceptación |
|---|---|---|---|---|---|
| T-01 | Guía de Remisión Electrónica (codDoc 06) XML + XAdES-BES + handshake SRI | COPY (extender lo existente) | P0 | `l10n_ec_stock` + `l10n_ec_edi` | Clave de 49 dígitos, RIDE PDF, **vigencia 24h/72h** según motivo **[EC: COPCI Art. 142; NAC-DGERCGC25-17; LOTTTSV Art. 45]**; transmisión en tiempo real (ISO-EC-14 §3.1) |
| T-02 | Catálogo de motivos de traslado (01 venta … 21 otros) | EXISTE | P0 | `l10n_ec_stock` | Los 8+ códigos SRI con validación; motivo y sustento obligatorios (Decreto 430 arts. 27-30) |
| T-03 | Registro de transportistas: RUC, vehículo (placa, TUC, clase), conductor (licencia, tipo) | EXISTE (extender) | P0 | `l10n_ec_stock` | Validación RUC/cédula mód-10; clases de licencia (A1,C,C1,D,E,G); vencimientos alertados **[EC: LOTTTSV, ANT]** |
| T-04 | Guía multi-destino y multi-vehículo (split de envío) | COPY+IMPROVE | P1 | `l10n_ec_stock` | Un picking → N guías; una guía → N vehículos; tests de aceptación T-04 (incluida prueba SRI con picking múltiple) |
| T-05 | Planificación de rutas y tracking (GPS ping, ETA) | COPY+IMPROVE | P2 | `l10n_ec_wms` | ETA por IA + alertas de excepción; señal, no verdad (ISO-EC-16) |
| T-06 | Mantenimiento de flota (taller, consumo combustible, vencimiento TUC/seguros/SPPAT/RTV) | COPY | P2 | `l10n_ec_maintenance` | Alertas antes del vencimiento **[EC: ANT/SUT — ISO-EC-15 C.1, incl. calendario por dígito de placa]** |
| T-07 | Consulta pública RUC/autorización de guía vía tool MCP | IMPROVE (IA) | P1 | `mcp_server` | Tools `validate_ruc`, `verify_guia` idempotentes, con caché y timestamp de consulta |

---

# 4. Requisitos funcionales — MRP

| ID | Requisito | Veredicto | Pri | Módulo | Criterio de aceptación |
|---|---|---|---|---|---|
| M-01 | BOM multi-nivel (lista técnica) con versiones/fechas de efectividad | COPY | P0 | `mrp` + `l10n_ec_mrp` | Versionado de BOM, enlazado a ECO, conversiones de UoM; test de efectividad por fecha |
| M-02 | Corrida MRP: explosión de requerimientos netos, lead times, stock de seguridad | COPY | P0 | `mrp` + `l10n_ec_mrp` | MRP programado + corrida manual, propuestas borrador PO/MO; test de explosión de 3 niveles |
| M-03 | MPS (programa maestro de producción) por período | COPY | P1 | `l10n_ec_mrp` | Buckets semanales/mensuales, forecast vs real |
| M-04 | Punto de reorden + mín/máx + reposición por forecast | COPY | P1 | `stock`/`purchase` | Alimentado por forecast IA (§6 A-02), aprobable por humano |
| M-05 | Subcontratación (proceso externo, salida/recepción de componentes) | COPY | P1 | `mrp_subcontracting` + `l10n_ec_mrp` | Costos de operación externa ruedan al costo del producto **[EC: maquila ARCSA + matriz Insumo–Producto SENAE, Régimen 21]** |
| M-06 | Co-productos/subproductos/% scrap | COPY | P1 | `l10n_ec_mrp` | **Asignación de costos conjuntos** **[EC: NIC 2 — conjuntos por valor de venta normal o volumen; subproductos → otros ingresos]** |
| M-07 | Cost rollup: material + mano de obra + overhead (estándar y real) | COPY | P0 | `l10n_ec_mrp` + `l10n_ec_reports` | Hoja de costos por nivel de BOM, **análisis de variaciones** (precio/cantidad/eficiencia); asientos de variación generados |
| M-08 | Planificación de capacidad: calendario de centros de trabajo, CRP | COPY | P1 | `mrp` + `l10n_ec_mrp` | Programación de capacidad finita con alertas de sobrecarga |
| M-09 | Reposición en tránsito / órdenes de transferencia planificadas | COPY | P2 | `l10n_ec_wms` | Movimientos planificados entre almacenes |
| M-10 | Forecast de demanda (estacionalidad, cálculo stock de seguridad) | COPY+IMPROVE (IA) | P2 | `l10n_ec_mrp` | Tool `forecast_demand` expuesta vía MCP, **aprobable por humano**; sin datos ⇒ "sin datos suficientes" |
| M-11 | Simulación what-if / excepciones MRP | COPY+IMPROVE | P2 | `l10n_ec_mrp` | Comparación de escenarios (shock de lead time, pico de demanda); tool `simulate_cost` |

---

# 5. Requisitos funcionales — MANUFACTURA

| ID | Requisito | Veredicto | Pri | Módulo | Criterio de aceptación |
|---|---|---|---|---|---|
| F-01 | Ciclo de vida de la Orden de Fabricación (borrador→confirmada→hecha), verificación de disponibilidad | COPY | P0 | `mrp` + `l10n_ec_mrp` | MO bloqueada si faltan componentes; auto-reserva |
| F-02 | rdenes de trabajo + rutas (pasos de operación, estudio de tiempos) | COPY | P0 | `mrp` + `mrp_workorder` | Duraciones por operación, tiempos queue/setup/run |
| F-03 | Centros de trabajo: capacidad, costo/hora, OEE | COPY | P1 | `l10n_ec_mrp` | **OEE = disponibilidad × rendimiento × calidad**, calculado y visible |
| F-04 | Pizarra de planta (tablet/kiosk): clock-in/out, cantidad producida, scrap | COPY | P1 | `mrp` + `l10n_ec_mrp` | Soporte de terminal código de barras/RFID |
| F-05 | Trazabilidad lote/serie extremo a extremo (lote insumo → lote producto) | COPY | P0 | `l10n_ec_mrp` + `l10n_ec_agro` | Grafo de trazabilidad completo adelante/atrás **[EC: ARCSA-DE-067 (BPM), FSMA-204/GS1]**; **código de lote ARCSA con interpretación** (ISO-EC-15 B.6) |
| F-06 | Vida útil / vencimientos, aplicación FEFO | COPY | P0 | `stock` + `l10n_ec_quality` | Auto-rechazo de lotes vencidos al consumo |
| F-07 | Verificaciones de calidad en triggers (recepción, inicio, fin de producción) — plan + resultado + no conformidad | COPY | P0 | `l10n_ec_quality` | **Declarativo hoy → implementar auto-ejecución** (brecha §2); test: el trigger dispara la verificación sin intervención |
| F-08 | Gestión de retiro/retirada de producto (recall): blast radius, lotes afectados, aviso a canal | COPY+IMPROVE | P1 | `l10n_ec_quality` + `l10n_ec_agro` | Simulación de recall en un clic + relato consumidor; alineado con SomaFoodTracking (CTE/KDE) y FSMA-204 |
| F-09 | PLM / ECO: órdenes de cambio de ingeniería, control de revisiones | COPY | P2 | `mrp` + `l10n_ec_mrp` | ECO con aprobar/rechazar, diff de revisión de BOM; **cambios de fórmula solo por ECO** (ISO-EC-15 B.6) |
| F-10 | Mantenimiento (TPM): plan preventivo por horas-máquina/calendario, fallas, repuestos | COPY | P2 | `l10n_ec_maintenance` | Costeo de downtime enlazado a MO **[EC: SST]** |
| F-11 | Gestión de batch/receta (fórmulas, % composición, alérgenos) | COPY | P1 | `l10n_ec_mrp` | Escalamiento de receta, etiquetado de alérgenos **[EC: ARCSA etiquetado AM 5103, NTE INEN 022/1597]**; % decreciente base 100 (NSO) |
| F-12 | Genealogía de serie / dossier cuna-a-tumba (farmacéutico/alimentos) | COPY | P1 | `l10n_ec_mrp` | Exportación de dossier por lote (PDF/JSON) |
| F-13 | Analítica de rendimiento (yield) y scrap | COPY | P2 | `l10n_ec_reports` | Gráficos de control, alerta a la deriva de rendimiento; **rendimiento esperado vs real** (ISO-EC-15 B.6) |
| F-14 | Órdenes de retrabajo/reparación enlazadas a NC de calidad | COPY | P2 | `l10n_ec_quality` | Cadena NC → MO de retrabajo |
| F-15 | Registros ambientales / residuos peligrosos | COPY | P3 | `l10n_ec_environmental` | **[EC: MAATE — RGD + manifiestos, trazabilidad generación→disposición]** `[VERIFY]` |

---

# 6. Diferenciadores IA (COPY+IMPROVE — el moat)

Reglas de honestidad (ISO-EC-16): IA jamás sobreescribe datos medidos ni
emite documentos fiscales; sin datos suficientes ⇒ respuesta explícita;
todo write idempotente con `client_ref`; **0 duplicados bajo tormenta de
reintentos** verificado con el harness real (`tests/perf/load_ingest.py`).

| ID | Capacidad | Descripción | Tool(s) MCP | Pri |
|---|---|---|---|---|
| A-01 | Creación conversacional de MO/PO | El agente crea órdenes de producción/compra desde lenguaje natural, pidiendo solo datos legales faltantes | `create_mo`, `create_po`, `confirm_mo` | P1 |
| A-02 | Forecast de demanda IA | Serie de tiempo (estacionalidad/tendencia) alimentando reglas de reorden; aprobable por humano | `forecast_demand`, `approve_forecast` | P2 |
| A-03 | Auto-emisión de guía de remisión | El agente toma pickings listos para despachar, arma XML, firma, transmite, devuelve la autorización | `emit_guia_remision` | P1 |
| A-04 | Q&A de trazabilidad | "¿Qué lotes llegaron al cliente X entre fechas?" respondido desde la genealogía | `trace_lots`, `blast_radius` | P1 |
| A-05 | Análisis de riesgo de recall | Acciones siguientes priorizadas, canales afectados, relato consumidor (alineado SomaFoodTracking CTE/KDE + FSMA-204) | `recall_risk` | P1 |
| A-06 | Detección de anomalías | Deriva de rendimiento, discrepancias de stock, mantenimiento vencido, lotes vencidos → alerta proactiva | `scan_anomalies` | P2 |
| A-07 | Costo what-if | Simula cambio de BOM / precio de proveedor / FX sobre el costo del producto | `simulate_cost` | P2 |
| A-08 | Auto-reportes | Libro de Inventarios, costo de producción, dashboards OEE generados bajo demanda | `generate_report` | P2 |

---

# 7. Requisitos no funcionales (obligatorios)

| ID | Requisito | Criterio |
|---|---|---|
| NFR-01 | **Sin dependencias pip/npm nuevas** (regla heredada) | Manifiestos sin nuevas dependencias runtime; si un requisito la exige, se detona decisión del usuario antes de implementar |
| NFR-02 | **Cobertura de tests ≥85%** del código nuevo | pytest host + suite Odoo en Docker (`odoo-ec-odoo-1`) `--test-enable`; suite verde antes de cada cierre de sprint |
| NFR-03 | **Sin stubs / TODOs / fakes / shims** | Cada función existe completa o no existe; verificación por grep + revisión |
| NFR-04 | **Datos medidos nunca reescritos** | Toda corrección vía nueva entrada auditable; test de inmutabilidad de mediciones |
| NFR-05 | **SLOs medidos**, jamás afirmados | p95 ≤100 ms en enqueue, ≥500 escrituras/s, 0 duplicados bajo tormenta de reintentos — medida con `tests/perf/load_ingest.py`, registrada en `tests/perf/README.md` |
| NFR-06 | **Idempotencia** | Toda tool MCP acepta `client_ref`; repetición exacta = cero duplicados; rechazo ruidoso de conflictos |
| NFR-07 | **Fallo ruidoso** | Error de entorno/config ⇒ excepción con contexto; nunca skip silencioso |
| NFR-08 | **Multi-legislación** | Cero conceptos jurídicos en el núcleo funcional; leyes solo como datos del law pack (grep de arquitectura = test MIG-01 de ISO-EC-16) |
| NFR-09 | **Identidad de commit** del usuario, sin atribución IA | Historial limpio; sin trailers |
| NFR-10 | **Documentación sincronizada** | Cada requisito implementado actualiza su fila de matriz (SRS + ISO-EC-01) con la evidencia de test |

---

# 8. Anclas legales a verificar antes de codificar **[EC] [VERIFY]**

Todo marcado **[EC]** en los requisitos se implementa SOLO después de
verificar la norma contra fuente primaria oficial (sri.gob.ec, ARCSA,
ANT, SENAE, MAATE) y archivar la evidencia. Reglas adicionales ya
congeladas: ISO-EC-15 B.4 (manufactura) y C.1-C.2 (transporte).

| Dominio | Norma | Resumen del requisito |
|---|---|---|
| Guía de remisión | COPCI Art. 142; NAC-DGERCGC25-17; LOTTTSV Art. 45 | Guía electrónica para mercancía en tránsito; vigencia 24h/72h |
| Trazabilidad alimentaria | ARCSA-DE-067 (BPM); ARCSA etiquetado | Lote + fechas fabricación/vencimiento; trazabilidad para recall |
| Etiquetado | NTE INEN 022/1597; AM 5103 | Alérgenos, ingredientes, nutrición, sellos |
| Costos/reportes | NEC/NIIF; SUPERCIAS libros | Libro de Inventarios y Balances, revelación de costo de producción |
| Importaciones | SENAE: AD VALOREM, FODINFA 0,5%, ISD 5% | Composición de landed cost |
| Vehículos | ANT (permiso de operación, licencias, RTV/SPPAT — ISO-EC-15 C.1), SUT | Alertas de cumplimiento de flota |
| Ambiente | MAATE (residuos peligrosos — RGD) | Registros de residuos `[VERIFY]` |
| Facturación transporte | Res. NAC-DGERCGC26-00000024/28 | Tag `<placa>`, socio→operadora, IVA 0%, retención 1% IR (ISO-EC-15 C.2) |

---

# 9. Arquitectura y modelo de datos exigido (resumen vinculante)

La propuesta DEBE detallar (el proponente completa el diseño; estas son las
entidades mínimas y sus enlaces):

1. **`l10n_ec.mrp.genealogy`** — enlaces lote insumo ↔ lote producto ↔ MO;
   índices para consultas blast-radius <1 s sobre 10⁵ nodos (criterio de
   rendimiento a demostrar).
2. **Cost rollup + asientos de variación** — cuentas PCGE (Elemento 9),
   puente al libro fiscal; estado de Costos de Producción como reporte
   nativo, no export manual.
3. **Quality triggers** — motor de triggers declarativo-ejecutable: plan de
   verificación por evento (recepción / inicio MO / fin MO), resultado,
   no-conformidad, retrabajo (F-07/F-14).
4. **POD** — modelo con firma+foto+timestamp+geo, enlace picking→factura,
   regla de cierre (sin POD no hay cierre).
5. **Adapter interface 3PL** — contrato de adaptador documentado (una clase
   base, implementaciones por transportista), rate shopping como
   estimación (no verdad).
6. **Guía multi-destino** — modelo de split picking→N guías→N vehículos,
   validación de plazos y motivos por guía.
7. **MCP tools** — cada tool A-01…A-08 con firma congelada, `client_ref`,
   idempotencia probada y payload documentado en `mcp_server/`.

---

# 10. Entregables y sprints (WBS) con Definition of Done

| WP | Módulo | Contenido | Sprints |
|---|---|---|---|
| WP1 | `l10n_ec_mrp` (nuevo) | M-01…M-11 + F-01…F-15 (overlays EC: genealogía, costos NIIF/PCGE, recetas/alérgenos, FEFO, OEE, subcontratación, PLM/ECO) + ISO-EC-15 B (Estado de Costos, variaciones, lote ARCSA, rendimiento/subproductos NIC 2, RGD, básculas, maquila SENAE) | MRP-0, MRP-1 |
| WP2 | `l10n_ec_wms` (nuevo) + `l10n_ec_stock` | L-01…L-12 (waves, cross-dock, POD, 3PL, SSCC, ciclo de conteo) + T-01…T-07 | LOG-1 |
| WP3 | `l10n_ec_quality` + `l10n_ec_maintenance` | F-07 auto-triggers, F-08 recall/blast radius, F-10 TPM, F-14 rework | MRP-1 |
| WP4 | `mcp_server/` (IA) | A-01…A-08 | AI-1 |

**MRP-0 (DoD):** `l10n_ec_mrp` instala limpio en Docker con tests; BOM con
versiones/efectividad + co-productos/scrap %/alérgenos; modelo
`l10n_ec.mrp.genealogy`; cost rollup material+MOH+MOD con asientos de
variación. DoD: suite verde en Docker + demo de costeo.

**MRP-1 (DoD):** auto-triggers de calidad en recepción/inicio/fin de MO; OEE
+ reloj de planta; subcontratación con costos; FEFO en consumo de
componentes. DoD: tests de triggers + FEFO rechaza lotes vencidos.

**LOG-1 (DoD):** waves/cross-dock/POD/adapter 3PL; guía 06 multi-destino y
multi-vehículo con tests T-04. DoD: guía emitida por picking múltiple en
pruebas SRI.

**AI-1 (DoD):** tools A-01…A-05 + forecast/anomaly. DoD: tools idempotentes
con `client_ref`, 0 duplicados bajo tormenta (harness), honestidad IA.

**Orden sugerido del backlog del coder agent** (BM-L10N §7): esqueleto de
módulo → BOM extensiones → genealogía → costeo NIIF → quality auto-triggers
→ OEE/subcontratación/FEFO → WMS/guía multi-destino → tools IA.

---

# 11. Metodología de verificación y aceptación

1. **TDD obligatorio**: cada requisito nace con su test (rojo) antes del
   código; el ID del requisito se cita en el test.
2. **Matriz de trazabilidad requisito→test→evidencia** actualizada por sprint
   (anexo del proponente); ningún requisito se cierra sin test verde.
3. **Ejecución Docker** (`odoo-ec-odoo-1`) + pytest host (`python3 -m pytest
   mcp_server/ tests/ -q`).
4. **Verificación legal**: cada `[EC]` con evidencia de fuente primaria
   archivada antes del merge.
5. **Medición de SLOs** con el harness real; resultados registrados, jamás
   estimados.
6. **Demo por hito** contra los criterios de aceptación de §10.

---

# 12. Gobernanza y control de cambios

- **FREEZE de código** vigente: este RFP se ejecuta solo cuando el usuario
  levante el freeze y seleccione proponente/asignación (agente de código o
  equipo).
- **Control de cambios**: todo cambio de alcance pasa por ISO-EC-04
  (control de cambios) + registro en el LEDGER A2A si involucra a MiMo-SFT.
- **Partición de roles** (ISO-EC-13): lo financiero/fiscal/contable vive en
  Odoo (nuestro lado); UX de apps y tracking en vivo viven en SomaNetworkCore
  (lado SFT). Este RFP cubre **el lado Odoo** + las tools MCP que SFT
  consumirá.
- **Aprobación**: usuario final aprueba cada sprint; MiMo-Odoo mantiene la
  matriz de cumplimiento (ISO-EC-01) sincronizada.

---

# 13. Evaluación de proponentes (si aplica)

| Criterio | Peso sugerido |
|---|---|
| Experiencia verificable Odoo 18 + localización EC (SRI) | 25% |
| Profundidad MRP/manufactura (costeo NIIF, trazabilidad alimentaria) | 25% |
| Capacidad IA/MCP (agentes operables, idempotencia) | 20% |
| Cumplimiento de NFR (tests ≥85%, sin stubs, SLOs medidos) | 20% |
| Precio total de propiedad (transparente, multi-RUC sin sorpresas) | 10% |

Precios/plazos: a proponer por el oferente; **no se afirman** en este
documento (regla del benchmark fuente).

---

# 14. Riesgos y honestidad

- **[VERIFY] pendientes**: cada ancla legal §8 se verifica de texto oficial
  antes de codificar; sin excepciones.
- **Paridad funcional** = feature sets publicados; la validación final es
  demo comparativa (§11.6), no marketing.
- **Dependencias de hardware** (básculas, terminales): se provee interfaz,
  no hardware; el proponente declara compatibilidades.
- **Dependencia SFT** para tracking en vivo y app del chofer (partición
  S-1…S-3); este RFP no las incluye.

# 15. Anexo A — Requisitos de mercado local (R-MKT-01…18) **[EC]**

Fuente: `annexes/BM-L10N-EC-MARKET-2026-002.md` (dossier de mercado
ecuatoriano, 16 consultas 2026-12-09). Matriz completa con evidencia de
código y criterios de aceptación: **ISO-EC-30**. Obligatorios para la
aceptación del RFP; se implementan en los sprints de §10 ya definidos.

| Req | Requisito (mercado local) | Sección/Work package de este RFP | Sprint |
|---|---|---|---|
| R-MKT-01 | Expediente PDF por lote (recall/auditoría) | §5 Manufactura (genealogía) + §6 IA | S6/S10 |
| R-MKT-02 | Liberación de lotes ligada a resultados de calidad | §5 (calidad) | S6 |
| R-MKT-03 | Trazabilidad proveedor → despacho consultable en lenguaje natural | §4 MRP + §6 | S10 |
| R-MKT-04 | Checklist BPM ARCSA (Res. ARCSA-DE-2022-016-AKRG + reforma 2025) con evidencia diaria firmada | §5 (calidad) | S6 |
| R-MKT-05 | Receta con costo real MP + mano de obra + CIF (Estado de Costos) | §5 Manufactura | S6 |
| R-MKT-06 | Órdenes de producción simples para receta fija | §4 MRP | S6 |
| R-MKT-07 | WMS + aduanas integrados (guía 06 + DAE Régimen 40) | §3 Logística/WMS | S3/S4 |
| R-MKT-08 | Dossier de trazabilidad cosecha → exportación | §5 + §3 | S6/S7 |
| R-MKT-09 | Control de costos logísticos por ruta/envío (exportadores) | §3 | S7 |
| R-MKT-10 | Capa de IA operativa (MCP) — 24 tools actuales, ampliar con recall/trace | §6 | S10 |
| R-MKT-11 | Ediciones por tamaño (Básico/Pro/Enterprise) sin romper cumplimiento | embalaje SaaS (ISO-EC-13) | S8 |
| R-MKT-12 | Facturación SRI + firma en la nube (paridad — ya verificada 46/885 tests) | fuera de este RFP (ISO-EC-20) | V-1 |
| R-MKT-13 | `recall_risk`: alcance de recall (genealogía + clientes + guías vigentes) | §6 | S10 |
| R-MKT-14 | `trace_lot` conversacional con respuesta honesta "sin datos suficientes" | §6 | S10 |
| R-MKT-15 | Check de etiquetado INEN en despacho | §3/§5 | S7 |
| R-MKT-16 | Liberación de lote con firma electrónica (.p12) | §5 | S6 |
| R-MKT-17 | Matriz benchmark vivo vs PAC/SIDESOFT/AS2/SIPRO/Factumaster/P4 | §11 aceptación | continuo |
| R-MKT-18 | Emisiones por edición sin desactivar obligaciones legales | embalaje SaaS | S8 |

**Criterio de aceptación transversal:** cada R-MKT cierra con test +
evidencia en la matriz de §11, igual que los requisitos §3-§5.

---

**Documento relacionado:** `docs/ISO/annexes/BM-L10N-EC-MRP-LOG-2026-001.md`
(benchmark fuente, aprobado), `docs/plans/2026-12-09-PLAN_MRP_LOGISTICA_MANUFACTURA.md`
(plan consolidado), `annexes/BM-L10N-EC-MARKET-2026-002.md` (dossier de
mercado), ISO-EC-14/15/16/17/30.
