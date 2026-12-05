# Auditoría de Código — Localización Ecuatoriana Odoo 18

**Fecha:** 2026-12-05
**Alcance:** `/Users/macbookpro201916i964gb1tb/Documents/GitHub/odoo_saas_ecuador` — 22 módulos `l10n_ec_*`, `mcp_server/`, `tests/` (282 archivos `.py`, ~45.540 líneas)
**Metodología:** auditoría estática de solo lectura, barridos globales (TODO/FIXME/stubs, deriva legal extranjera), lectura focal de motores de cálculo tributario y laboral, cruce contra documentación SRS y de estado
**Naturaleza:** informe de hallazgos con referencia `archivo:línea`. No se modificó código, tests ni configuración; no se ejecutaron docker ni suites.

---

## 1. Resumen ejecutivo

El núcleo tributario está **sustancialmente correcto**: la tabla progresiva de IR 2026 (`l10n_ec_income_tax/data/tax_table_2026_data.xml`) es internamente consistente y coincide con `DEFAULT_TAX_BRACKETS_2026` (`l10n_ec_reports/report_lib.py:1020-1031`); la rebaja de impuesto a la renta 7/9/11/14/17/20 @18% coincide con el plan 2026; el cálculo de ICE (específica, ad valorem, mixta con umbral USD 4,72/L) es correcto; los valores legales 2026 (SBU 482,00; canasta 821,80; IESS 9,45/11,15 % sin techo; ISD 3 SBU = 1.446,00) están bien fijados en código y son coherentes con la documentación.

Los defectos se concentran en **tres zonas**:

1. **Motor de reglas MCP (`mcp_server/rules.py`)** — la herramienta pública `calculate_liquidation` calcula fondos de reserva con divisor `1/12` (8,3333 %) en vez de la tasa legal/configurada 8,33 %, y los paga como efectivo sin la elegibilidad de 13 meses ni la distinción mensualizado/acumulado que exige el wizard de liquidación. El test `mcp_server/test_server.py:274` consagra el valor incorrecto (40,17 en vez de 40,15).
2. **Tabla de retenciones (`l10n_ec_withholding`)** — el selector de actividad y `ACTIVITY_TO_CATEGORY` no cubren arrendamiento, construcción, honorarios, consultoría, importación de servicios ni combustibles; `resolve()` cae al *default* `"bienes"`, con lo que los casos 70/30/100 % quedan mal resueltos aunque el espejo `iva_retention_bucket` sí los contempla.
3. **Tres implementaciones divergentes de `progressive_tax`** (rules, report_lib, income_tax) con manejo distinto de redondeo y de *gaps* entre tramos, pese al contrato de espejo que solo está fijado por tests para el *bucket* de IVA.

Además hay código muerto, casilleros F104 no oficiales, un etiquetado contable erróneo en el reporte de balances, un documento SRS desactualizado sobre casilleros y una duplicación declarada del generador XML de retenciones. **No se detectó deriva legal extranjera activa** (sección 5): el único material no ecuatoriano son notas de migración deliberadas y aceptables.

---

## 2. Hallazgos por severidad

### 2.1 Crítico

| # | Hallazgo | Archivo:línea | Recomendación accionable |
|---|----------|---------------|--------------------------|
| C1 | **Fondos de reserva con tasa incorrecta y pago como efectivo sin elegibilidad.** `fondos = total_income * (1.0/12.0)` = 8,3333 % en lugar de la tasa legal/configurada 8,33 % (`l10n_ec_base/models/l10n_ec_config.py:129-132`), y acto seguido `net_income += fondos` y `liquidation["fondos_reserva"]` se suma como *cash* mensualizado, sin exigir los 13 meses de servicio ni respetar `l10n_ec_accumulate_reserve` (mensualizado se paga vía IESS; solo el acumulado/retenido es exigible en la liquidación). Contrasta con `l10n_ec_hr_payroll/wizard/l10n_ec_liquidacion_wizard.py:327-357` y con `l10n_ec_hr_payroll/models/l10n_ec_payroll_calc.py:451-464`, que sí aplican 8,33 % y la condición de elegibilidad. Afecta a la herramienta pública `calculate_liquidation` (`mcp_server/tools.py:1102-1150`). | `mcp_server/rules.py:818`, `mcp_server/rules.py:821-822` | Reemplazar `1.0/12.0` por la tasa configurada (default 8,33 %, `l10n_ec_config`); añadir el parámetro `months_of_service` con umbral 13; distinguir `reserve_mode` (mensualizado → no se paga en liquidación; acumulado/retenido → sí) replicando la lógica de `l10n_ec_liquidacion_wizard.py:327-357`. Actualizar `mcp_server/test_server.py:274`, que hoy aserta `40.17` (= 482/12) y consagra el divisor incorrecto; el valor correcto es `40.15` (482 × 8,33 %). |
| C2 | **El contrato de espejo del cálculo de liquidación está roto y congelado por el test.** `mcp_server/test_server.py:271-274` aserta `fondos_reserva == 40.17`, valor que solo se obtiene con el divisor 1/12; cualquier corrección hacia la tasa legal rompe el test, es decir, la suite protege el defecto. | `mcp_server/test_server.py:274` | Cambiar la aserción a `40.15` junto con C1 y añadir un caso de espejo contra `l10n_ec_payroll_calc.fondos_reserva_amount` (mismo estilo que el `MIRROR CONTRACT` de `tests/regulatory/test_sri_2026_rules.py`). |

### 2.2 Alto

| # | Hallazgo | Archivo:línea | Recomendación accionable |
|---|----------|---------------|--------------------------|
| A1 | **La tabla de retenciones no expresa varias actividades ecuatorianas.** El selection `activity` solo admite `goods/services/professional/transport/liquidacion` y `ACTIVITY_TO_CATEGORY` solo mapea esos cinco valores, sin `arrendamiento`, `construccion`, `honorarios`, `consultoria`, `importacion_servicios` ni `combustibles`. `resolve()` invocado desde `account_move.py:95` usa el *default* `"bienes"`, por lo que los casos 70 %, 30 % y 100 % de IVA (que `iva_retention_bucket` sí distingue) se resuelven con la categoría equivocada. | `l10n_ec_withholding/models/l10n_ec_retention_tariff.py:49-55`, `:111-121`, `:142-183` | Ampliar el selection y `ACTIVITY_TO_CATEGORY` con las faltantes (arrendamiento→70 %, construcción→1 %, combustibles→10 %, importación de servicios→100 %, honorarios/consultoría→profesional) y añadir tests unitarios por actividad contra `iva_retention_bucket`. |
| A2 | **IR aproximado de la tool `calculate_liquidation` ignora ingresos extra y rebaja LORTI.** `taxable_annual = (wage - wage*pers/100)*12` desprecia `extra_income` pese a recibirlo como parámetro, y el IR mensual es simplemente `annual/12`, sin aplicar la rebaja progresiva del 7/9/11/14/17/20 % que sí implementa `income_tax.py:49-73`. Se declara "approximation" en el docstring, pero el resultado se presenta como `income_tax` sin advertencia en la salida. | `mcp_server/tools.py:1125-1131` | Incluir `extra_income` en la base anual, aplicar `calculate_rebate` (o delegar en `l10n_ec_income_tax`) y devolver un campo `is_estimate: true` explícito en el payload. |
| A3 | **Tres implementaciones divergentes de `progressive_tax`.** (a) `mcp_server/rules.py:763-780` redondea a 2 decimales y devuelve `0.0` silencioso para bases en *gaps* entre tramos y para negativos; (b) `l10n_ec_reports/report_lib.py:984-1015` no redondea y usa el tramo anterior en *gaps*; (c) `l10n_ec_income_tax/models/income_tax.py:17-43` tampoco redondea y usa *fallback* al tramo anterior. Para bases que caen en un hueco entre tramos (posible con tablas personalizadas) las tres dan resultados distintos, sin que exista un contrato de espejo tipo `tests/regulatory/test_sri_2026_rules.py`. | `mcp_server/rules.py:763-780`, `l10n_ec_reports/report_lib.py:984-1015`, `l10n_ec_income_tax/models/income_tax.py:17-43` | Unificar en una sola implementación de referencia (recomendada: `l10n_ec_income_tax`) y reexportarla desde las otras dos; añadir test de espejo con casos de *gaps*, negativos y redondeo. |

### 2.3 Medio

| # | Hallazgo | Archivo:línea | Recomendación accionable |
|---|----------|---------------|--------------------------|
| M1 | **Código muerto en validación de RUC:** bloque `if ruc y checksum inválido: pass` sin efecto observable; la rama no hace nada ni loguea. | `mcp_server/rules.py:266-268` | Eliminar el bloque o convertirlo en una advertencia explícita (`warnings.warn` / resultado `status="warn"`), en línea con la equivalencia `stdnum` ya testeada. |
| M2 | **Casilleros F104 no oficiales** en el reporte de resultados/balances: etiquetas `"411b"`, `"421b"`, `"ICE-D"`, `"ICE-C"`, `"RET-IR"` que no existen en el SRS del SRI. | `l10n_ec_reports/report_lib.py:914-949` | Restringir el mapeo a los casilleros oficiales del SRS o renombrar como columnas internas claramente marcadas como no-SRI. |
| M3 | **Etiquetado contable erróneo:** `"Retenciones en la fuente practicadas en ventas"` se calcula como `sum(v["ret_ir"] for v in ventas)`, es decir retenciones *recibidas/sufridas* en compras-side de ventas, no retenciones *practicadas*. | `l10n_ec_reports/report_lib.py:901`, `:948-949` | Corregir la etiqueta a "Retenciones en la fuente en ventas (recibidas)" o invertir el signo semántico según el SRS. |
| M4 | **Documentación SRS desactualizada sobre casilleros de retención IVA:** el SRS lista `721=30 %, 723=70 %, 725=100 %` mientras el código fija `721=10, 723=20, 725=30, 727=50, 729=70, 731=100`. | `l10n_ec_sri/docs/03_module_specifications/09_l10n_ec_reports/SRS_MODULE_09_L10N_EC_REPORTS.md:175-177` vs `l10n_ec_withholding/models/l10n_ec_retention_tariff.py:31-39` | Actualizar el SRS a los seis casilleros vigentes; añadir el cruce doc↔código al suite regulatoria para detectar futura deriva. |
| M5 | **Cita legal inconsistente en la rebaja de IR:** la nota de `report_lib` atribuye la rebaja a la `Res. NAC-DGERCGC25-00000043` (que es la resolución de la *tabla* de IR 2026) mientras `income_tax` cita correctamente `LORTI Art. 10` para la misma fórmula 18 %. | `l10n_ec_reports/report_lib.py:1500` vs `l10n_ec_income_tax/models/income_tax.py:49`, `:58`, `:69` | Homogeneizar la cita a LORTI Art. 10 (rebaja) y reservar la resolución para la tabla de tramos. |
| M6 | **Duplicación declarada del generador XML de retenciones** (334 líneas) frente a `l10n_ec_withholding/models/account_retention.py` (707 líneas): dos caminos que deben mantenerse en paralelo para el mismo documento SRI. | `l10n_ec_sri/models/l10n_ec_sri_retention_xml.py:30-334` | Consolidar en un único generador o fijar un contrato de espejo con tests de igualdad de XML entre ambos caminos. |

### 2.4 Bajo

| # | Hallazgo | Archivo:línea | Recomendación accionable |
|---|----------|---------------|--------------------------|
| B1 | `_l10n_ec_extra_holidays` declara un "cap de rangos" en su comentario que no implementa realmente; rangos arbitrarios se aplican sin validación de solape. | `l10n_ec_withholding/models/account_retention.py:209-218` | Añadir validación de solape/superioridad o corregir el comentario para no prometer un cap inexistente. |
| B2 | El bloqueo duro de 5 días hábiles para retener usa `invoice_date` como proxy conservador de la fecha de recepción del comprobante; puede impedir retenciones sobre facturas con fecha backdated. Comportamiento documentado y deliberado. | `l10n_ec_withholding/models/account_retention.py:242-274` | Mantener; opcionalmente exponer la fecha de recepción real (`fecha_recepcion`) como criterio primario cuando esté informada. |
| B3 | *Fallback* de clave de acceso usa `record.id` como secuencial. El `zfill(9)` está correctamente centralizado en `AccessKey.generate` (`l10n_ec_edi/models/access_key.py:71`), por lo que no hay corrupción de longitud; solo hay inconsistencia potencial entre el secuencial del *fallback* y el secuencial real del documento. | `l10n_ec_withholding/models/account_retention.py:554-558` | Derivar el secuencial del punto de venta/establecimiento en lugar de `record.id`, o marcar el *fallback* como solo-entornos-de-prueba. |
| B4 | `generate_iess_planilla` se publica admitiendo explícitamente "FORMATO OFICIAL IESS PENDIENTE DE VERIFICACIÓN (PHASE D)". | `mcp_server/tools.py` (descriptor de la tool) | Completar la verificación contra el formato oficial o devolver `status="unverified"` en la salida para que el consumidor no lo trate como planilla oficial. |

**Sin defecto de cálculo hallado (verificado):** ICE — `_compute_amount` implementa correctamente específica / `specific_content` / ad valorem / mixta (tarifa mixta: específica por litro + 75 % ad valorem sobre el excedente de USD 4,72/L, consistente con `ice_3031/3041/3043` en `l10n_ec_ice/data/l10n_ec.ice.category.csv`), y la restricción `price_include` es correcta (`l10n_ec_ice/models/account_tax.py:88-117`, `:156-183`). Décimos, utilidades (CT art. 97-98, 5 %/15 %, topes 24/46 SBU MDT-2025-195), vacaciones (`wage/24` conforme CT art. 71, `l10n_ec_hr_payroll/models/l10n_ec_payroll_calc.py` + tests `test_payroll_calc_pure.py:146`) e indemnización por despido (fracción 25/24) resultaron correctos en la revisión.

---

## 3. Inventario de TODOs, stubs y deuda técnica

| Elemento | Archivo:línea | Estado |
|----------|---------------|--------|
| 9 formatos bancarios con hipótesis documentadas ("DOCUMENTED HYPOTHESIS", TODO validar contra especificación del banco) | `l10n_ec_bank_transfer/file_formats/*.py` | Deuda deliberada; riesgo operativo si se usan en producción sin validar con cada banco |
| Métodos abstractos que lanzan `NotImplementedError` (contrato de formato) | `l10n_ec_bank_transfer/file_formats/base.py:153`, `:226-232` | Aceptable (clase base abstracta) |
| `NotImplementedError` ECUAPASS — integración aduanera no implementada y declarada (`is_available()` → `False`) | `l10n_ec_customs/models/l10n_ec_ecuapass.py:43` | Stub documentado; sin impacto mientras `is_available()` sea `False` |
| TODO: validar formas de pago contra SRI Tabla 01 | `l10n_ec_pos/models/pos_order.py:241` | Pendiente menor |
| `notas_financieras_stub` — notas al estado financiero sin implementar | `l10n_ec_reports/report_lib.py:1974-1979`, `l10n_ec_reports/wizard/estado_financiero_wizard.py:115` | Stub visible al usuario |
| Tool `generate_iess_planilla` con formato oficial "PENDIENTE DE VERIFICACIÓN (PHASE D)" | `mcp_server/tools.py` (descriptor) | Ver B4 |
| Bloque `pass` en validación de checksum RUC | `mcp_server/rules.py:266-268` | Código muerto (ver M1) |
| Nota de migración `SMMLV → SBU` | `l10n_ec_reports/models/l10n_ec_report_common.py:23`, `:109-116` | Nota histórica deliberada, sin efecto funcional |

No se hallaron otros `TODO`/`FIXME`/`NotImplementedError` activos fuera de este inventario (barrido global sobre los 282 archivos `.py`).

---

## 4. Consistencia documentación ↔ código

| Fuente | Afirmación | Veredicto |
|--------|------------|-----------|
| `docs/INFORME_ESTADO_100_PORCIENTO_2026-12-04.md` | ~88 % completitud, 353 tests, 0 fallos | **Consistente** con el estado del repo y el inventario de suites |
| `docs/plans/2026-12-04-plan-100-percent.md` | SBU 482,00 (MDT-2025-195); escalera de rebaja 7/9/11/14/17/20 @18 % | **Consistente** con `mcp_server/rules.py:74`, `report_lib.py:1020-1031` y `tax_table_2026_data.xml` |
| `docs/EVIDENCIA_CERTIFICACION_SRI_2026-12-04.md` | $100 + IVA 15 % = $115; SRI AUTORIZADO en vivo | **Consistente** con el motor de IVA |
| `l10n_ec_sri/docs/.../SRS_MODULE_09_L10N_EC_REPORTS.md:175-177` | Casilleros 721=30 %, 723=70 %, 725=100 % | **Inconsistente** — ver M4 |
| Notas internas de rebaja (`report_lib.py:1500`) | Rebaja = Res. NAC-DGERCGC25-00000043 | **Inconsistente** — ver M5 |

---

## 5. Hallazgos ECUADORIAN-LAW-ONLY

**Sin hallazgos activos de deriva legal extranjera.** Los únicos materiales no ecuatorianos detectados en el barrido global son:

- `l10n_ec_reports/models/l10n_ec_report_common.py:23`, `:109-116` — nota de migración deliberada `SMMLV → SBU` (terminología colombiana reemplazada por la ecuatoriana); la fórmula usa SBU.
- `l10n_ec_base/models/l10n_ec_config.py:124-127` — documenta la eliminación del criterio argentino "25 × SBU" para beneficios, sustituido por el régimen ecuatoriano.

Ambos son registros de migración, no lógica activa: ninguna tabla, tasa, tramo ni citación de otro país alimenta cálculos en ejecución. No hay conceptos de Colombia, Argentina ni terceros países en datos, constantes ni fórmulas. Los umbrales SBU/MDT-2025-195, la canasta familiar 821,80, las tasas IESS 9,45/11,15 % y el ISD 3 SBU son exclusivamente ecuatorianos.

---

## 6. Gaps de cobertura de tests

| Módulo | Estado | Gap |
|--------|--------|-----|
| `l10n_ec_income_tax` | **Sin suite propia** | `L10nEcTaxTable.get_tax_for_base` y `L10nEcFamilyBasket.calculate_rebate` no tienen test directo; solo se cubre `report_lib.gastos_personales_calculate` vía `tests/unit/test_reports_ats.py`. Es el módulo con mayor riesgo residual de cálculo de IR. |
| `l10n_ec_stock` | **Cero tests en todo el repo** | Módulo sin ninguna cobertura (ni propia, ni en `tests/unit`, ni regulatoria). |
| `l10n_ec_withholding` | Sin suite propia | Cobertura indirecta vía `tests/unit/` y `tests/regulatory/test_sri_2026_rules.py` (MIRROR CONTRACT de `iva_retention_bucket`), pero **sin** tests de `resolve()` por actividad — necesario para cerrar A1. |
| `l10n_ec_bank_transfer`, `l10n_ec_customs`, `l10n_ec_pos` | Sin suites propias | Cubiertos por `tests/unit/` (bank_transfer, customs, pos_annulment); aceptable salvo los formatos bancarios con hipótesis sin validar (sección 3). |
| `mcp_server` | `test_server.py` presente | El test de liquidación **congela el defecto C1** (`test_server.py:274` aserta 40,17); falta test de espejo de fondos de reserva y de IR con `extra_income`/rebaja. |
| Triple `progressive_tax` | Parcialmente cubierta (`test_reports_ats.py:383`, `:410`, `:987`) | Sin test de espejo entre las tres implementaciones ni de comportamiento en *gaps* y negativos (A3). |

Cobertura instalada presente: `l10n_ec_agro`, `l10n_ec_asset`, `l10n_ec_base`, `l10n_ec_edi`, `l10n_ec_hr_payroll`, `l10n_ec_ice`, `l10n_ec_loans`, `l10n_ec_portal`, `l10n_ec_quality`, `l10n_ec_reports`, `l10n_ec_rimpe`, `l10n_ec_sri`, `l10n_ec_sut`, `l10n_ec_vacation`, `l10n_ec_vertical` (todos con `tests/` propio), más `tests/unit` (18 archivos) y `tests/regulatory` (2 archivos).

---

## 7. Priorización sugerida

1. **C1 + C2** — corregir tasa y elegibilidad de fondos de reserva en `rules.py` y desbloquear el test que consagra el error (impacto monetario directo en liquidaciones emitidas por la tool MCP).
2. **A1** — ampliar actividades de la tabla de retenciones (impacto en retenciones reales de facturas de proveedor).
3. **A3** — unificar `progressive_tax` y añadir contrato de espejo.
4. **A2** — completar el IR de la tool de liquidación (extra_income + rebaja).
5. **M4/M5** — actualizar SRS y citas legales (bajo costo, elimina contradicciones documentadas).
6. **Gaps de tests** — suite para `l10n_ec_income_tax` y cobertura mínima para `l10n_ec_stock`.
