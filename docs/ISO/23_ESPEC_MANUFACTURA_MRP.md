# ISO-EC-23 — Especificación profunda: Manufactura/MRP EC (`l10n_ec_mrp` + calidad + mantenimiento)

| Control del documento | |
|---|---|
| **ID** | ISO-EC-23 |
| **Familia** | F — Módulos funcionales |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-09 |
| **Estado** | 📋 DOCUMENTADO — especificación de construcción (FREEZE vigente) |
| **Propietario** | Agente Odoo (MiMo-Odoo) · Aprobación: usuario |
| **Registro maestro** | `docs/ISO/README.md` |

**Requisitos de mercado vinculados (ISO-EC-30):** R-MKT-01 (expediente
PDF por lote), R-MKT-02 (liberación de lotes), R-MKT-04 (checklist BPM ARCSA),
R-MKT-05 (costo MP+MO+CIF), R-MKT-06 (MO receta fija), R-MKT-08 (dossier
cosecha→exportación), R-MKT-13 (`recall_risk`), R-MKT-16 (liberación firmada).

**Historial:** 1.0 · 2026-12-09 — creado. **Relacionados:** ISO-EC-15 Parte B,
ISO-EC-17 §4, ISO-EC-18 (RFP-EC-001 WP1/WP3), BM-L10N M-01…M-11, F-01…F-15.

## 1. Objetivo
Cerrar el **mayor hueco del repo** (no existe `l10n_ec_mrp`): producción
trazable + costeo NIIF/PCGE conectado al libro fiscal + calidad auto-ejecuta,
con calidad de "costo de producción real" (el gancho de Trescloud) entregado
de verdad y sin consultores.

## 2. Modelo de datos
| Modelo | Campos clave | Restricción |
|---|---|---|
| BOM ext (`mrp.bom` +) | versión, vigencia_desde/hasta, % scrap, co-productos, alérgenos, fórmula % decreciente base 100 (NSO), estado ECO | Cambios solo por ECO aprobada |
| `l10n_ec.mrp.genealogy` | insumo_lote ↔ MO ↔ producto_lote; índices blast-radius | Consulta <1 s sobre 10⁵ nodos (demostrar) |
| `l10n_ec.mrp.cost.rollup` | material + MOH + MOD, estándar vs real, variaciones (precio/cantidad/eficiencia), cuentas PCGE Elemento 9 | Asientos de variación generados |
| `l10n_ec.mrp.cost.report` | **Estado de Costos de Producción** (formato PCGE/verificación SRI) | Reporte nativo, no export manual |
| `l10n_ec.quality.trigger` | evento (recepción / inicio MO / fin MO), plan de verificación, resultado, NC, retrabajo | **Auto-ejecución** (hoy solo declarativo) |
| `l10n_ec.mrp.recall` | blast radius, lotes afectados, canales, relato consumidor | Simulación en 1 clic |
| `l10n_ec.mrp.plant.term` | báscula/terminal, captura de peso, clock-in/out | Interfaz de hardware (no se provee HW) |
| `l10n_ec.maintenance.*` | plan preventivo (horas-máquina/calendario), OT, repuestos, downtime costeado en MO | [EC: SST] |

## 3. Reglas de negocio
| ID | Regla | Fuente [EC] | Verificación |
|---|---|---|---|
| MFG-01 | Costeo por absorción NIC 2 por orden/lote; desperdicio anormal no inventariable; conjuntos por valor de venta; subproductos → otros ingresos | NIC 2 / PCGE Elem. 9 | test de valoración + asientos |
| MFG-02 | Estado de Costos de Producción (exigido en verificaciones SRI de incentivos de nueva inversión) | Reglamento LRTI art. 37 | test de generación con cuadre |
| MFG-03 | Código de lote ARCSA **con interpretación**; trazabilidad bidireccional lote↔MO↔etiqueta; rastreo atrás/adelante para retiro | ARCSA-DE-2022-016 / DE-067 | test de genealogía + recall |
| MFG-04 | Rendimiento esperado vs real; mermas clasificadas (reaprovechable/desecho); manifiesto RGD (MAE) al desechar | MAATE `[VERIFY]` | test de rendimiento + manifiesto |
| MFG-05 | FEFO obligatorio al consumo de componentes; lote vencido rechazado | ARCSA vencimientos | test de rechazo |
| MFG-06 | Liberación de producto solo tras certificación de persona autorizada (BPM; código único BPM) | ARCSA BPM art. 75-76 | test de compuerta |
| MFG-07 | COA por lote (lab acreditado ISO 17025) adjunto; alerta de vencimiento de vida útil | ARCSA | test de adjunto + alerta |
| MFG-08 | Subcontratación/maquila: costos externos ruedan al costo; autorización de maquila ARCSA + matriz Insumo–Producto (SENAE Régimen 21) | COPCI 149-150 | test de costo + matriz |
| MFG-09 | ICE de bebidas (fabricantes): tarifas específicas 2026 como datos versionados | Res. 25-00000040/41/42 | test de tabla 2026 |
| MFG-10 | Estacionalidad agro en MRP (temporadas de camarón/cosecha); lead times de importación | benchmark B.2 | test de corrida estacional |
| MFG-11 | Etiquetado: sellos + nutrición + alérgenos + lote (RTE INEN 022 (2R)) | AM 5103 / NTE INEN | test de etiqueta |
| MFG-12 | Consumo eléctrico por planta/centro de costo (ARCONEL punta/valle) para costeo | ARCONEL-029/25 | test de asignación de costo |

## 4. Flujos
MO: disponibilidad → F-01 bloqueo si faltan → consumo FEFO → triggers de
calidad (auto) → producción con básculas → lote genealogía → rendimiento →
liberación certificada → cost rollup + variaciones → contabilidad.
Recall: producto → blast radius → canales → aviso → cierre.

## 5. Tools MCP
`create_mo`, `confirm_mo`, `forecast_demand`, `simulate_cost`, `trace_lots`,
`blast_radius`, `recall_risk`, `scan_anomalies`, `generate_report`
(idempotentes; A-01…A-08 de ISO-EC-18 §6).

## 6. Tests / aceptación
Sprints MRP-0/MRP-1 con DoD de ISO-EC-18 §10; TDD por regla; demo de costeo;
golden files del Estado de Costos; harness de rendimiento de genealogía.

## 7. Honestidad
"Registro Industrial" no existe (aplica RPN/RUE); ROP INEN eliminado 2018;
"drawback" no confirmado (usan Admisión Temporal + Reposición con Franquicia);
el "ICE" eléctrico costarricense no aplica (energía = ARCONEL). Todo `[EC]`
verificado de texto oficial antes de codificar.
