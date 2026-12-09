# ISO-EC-01 — Matriz de Cumplimiento Regulatorio (Ecuador)

| Control del documento | |
|---|---|
| **ID** | ISO-EC-01 |
| **Familia** | A — Sistema y calidad |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-06 |
| **Estado** | ver Registro Maestro |
| **Propietario** | Agente Odoo (MiMo-Odoo) · Aprobación: usuario |
| **Registro maestro** | `docs/ISO/README.md` |

**Historial de revisiones:** 1.0 · 2026-12-06 — estado registrado en el Registro Maestro.


**Fecha:** 2026-12-06 · **Fuente:** Auditoría de código + gap analysis
**Estado real por obligación** — sin afirmaciones no verificables

**Criterios:**
- ✅ **IMPLEMENTADO** — código existe, tests pasan, cubre la obligación
- ⚠️ **PARCIAL** — código parcial con brecha conocida (especificada)
- 🔴 **NO IMPLEMENTADO** — sin código o con riesgo legal directo

---

## 1. SRI — Facturación Electrónica

| Obligación | Estado | Detalle |
|-----------|--------|---------|
| Factura electrónica (codDoc 01, v2.1.0) | ✅ | Certificada en vivo, AUTORIZADO 2026-12-04 |
| Liquidación de compra (codDoc 03, v1.1.0) | ✅ | Template + lógica |
| Nota de crédito (codDoc 04, v1.1.0) | ✅ | Template + lógica |
| Nota de débito (codDoc 05, v1.0.0) | ✅ | Template + lógica |
| Guía de remisión (codDoc 06, v1.1.0) | ✅ | `l10n_ec_stock/data/guia_template.xml` |
| Comprobante de retención (codDoc 07, v2.0.0) | 🔴 | Template declara 2.0.0 pero renderiza 1.0.0 — SRI rechazará |
| Venta consumidor final (codDoc 09) | 🔴 | No implementado |
| Tiquete (codDoc 12) | 🔴 | No implementado |
| Venta a turista (codDoc 15) | 🔴 | No implementado |
| Factura venta consumidor final (codDoc 18) | 🔴 | No implementado |
| RIDE (PDF imprimible) | 🔴 | No implementado para ningún documento |
| Firma XAdES-BES | ✅ | Con certificado .p12 real |
| Clave de acceso 49 dígitos mod-11 | ✅ | Con test de contrato |
| Transmisión + polling autorización | ✅ | Con retry EN PROCESO |
| Ambiente por empresa (test/prod) | ✅ | Corregido P1-4 |

## 2. SRI — Declaraciones y Anexos

| Obligación | Estado | Detalle |
|-----------|--------|---------|
| ATS (Anexo Transaccional Simplificado) | ⚠️ | Estructura correcta, sin validación XSD oficial |
| Formulario 101 (IR sociedades) | ✅ | Casilleros calculados |
| Formulario 102 (IR personas naturales) | ✅ | Con tabla progresiva |
| Formulario 103 (Retenciones) | ✅ | IR 302-512, IVA 721-731, ISD |
| Formulario 104 (IVA + ICE) | ✅ | Casilleros 411-699 |
| Formulario 107 (Anexo RPN) | ⚠️ | Solo ~12 casilleros (simplificado) |
| Formulario 108 (NC emitidas) | ✅ | |
| Contabilidad Electrónica (XML) | 🔴 | Row builders sin exportación XML SRI |

## 3. SRI — Retenciones

| Obligación | Estado | Detalle |
|-----------|--------|---------|
| Retención IR (1%-25%, códigos 302-512) | ✅ | 161 códigos con citas legales |
| Retención IVA (10%-100%, códigos 721-731) | ✅ | Con motor de tarifas |
| ISD 5% sobre importaciones (DAU) | ✅ | `l10n_ec_customs/models/l10n_ec_import_dau.py` |
| ISD 5% sobre pagos al exterior | 🔴 | No implementado (solo DAU) |
| Comprobante de retención XML correcto | 🔴 | Template v1.0.0 (SRI rechazará) |
| Regla de 5 días hábiles (LRTI art. 50) | ✅ | Con conteo de días + feriados locales |

## 4. IESS

| Obligación | Estado | Detalle |
|-----------|--------|---------|
| Aporte personal 9,45% (LSS art. 11) | ✅ | Sobre totalidad de remuneración, sin techo |
| Aporte patronal 11,15% | ✅ | + SECAP 0,5% + IECE 0,5% |
| Planilla electrónica IESS (layout oficial) | 🔴 | Solo extracto interno |
| Fondo de reserva 8,33% (CT arts. 195-197) | ✅ | Desde mes 13, modalidad acumulado/mensualizado |

## 5. Ministerio del Trabajo

| Obligación | Estado | Detalle |
|-----------|--------|---------|
| Décimo tercero (CT art. 111) | ✅ | Proporcional |
| Décimo cuarto (CT art. 113) | ✅ | Regional (Sierra/Costa/Galápagos) |
| Horas extras (CT art. 55) | ✅ | +50% suplementaria, +100% extraordinaria |
| Recargo nocturno (CT art. 49) | ✅ | +25% |
| Trabajo feriado | ✅ | +100% |
| Vacaciones (CT art. 69) | ✅ | 15 días + antigüedad |
| Utilidades (15% líquidas) | ✅ | Tope 24 SBU, excedente→IESS |
| Liquidación de beneficios | ✅ | Desahucio 25%/año, indemnización CT art. 188 |
| Registro de asistencia | ⚠️ | `hr_attendance` estándar de Odoo |

## 6. Superintendencia de Compañías

| Obligación | Estado | Detalle |
|-----------|--------|---------|
| Balance general | ✅ | `report_lib.py` `balance_general` |
| Estado de resultados | ✅ | `estado_resultados` |
| Libro diario | ✅ | `libro_diario_rows` (XLSX/CSV, sin XML SRI) |
| Libro mayor | ✅ | `libro_mayor_rows` (XLSX/CSV, sin XML SRI) |
| Balance de comprobación | ✅ | `trial_balance` |
| Estados financieros NEC | ⚠️ | Generados como reportes, sin validación NEC |

## 7. Protección de Datos (LOPDP)

| Obligación | Estado | Detalle |
|-----------|--------|---------|
| Consentimiento del titular | 🔴 | No implementado |
| Derechos ARCO | 🔴 | No implementado |
| Políticas de retención de datos | 🔴 | No implementado |
| Anonimización de datos demo | ✅ | PII sintética validada (P0-6) |

## 8. SENAE / Aduanas

| Obligación | Estado | Detalle |
|-----------|--------|---------|
| DAU (Declaración Aduanera) | ✅ | `l10n_ec_customs/models/l10n_ec_import_dau.py` |
| Ecuapass | ✅ | `l10n_ec_ecuapass.py` |
| Arancel aduanero | ✅ | `l10n_ec_tariff.py` |
| ISD sobre importaciones | ✅ | 5%/2,5%/0% con exenciones |

## 9. RIMPE

| Obligación | Estado | Detalle |
|-----------|--------|---------|
| Clasificación Negocios Populares | ✅ | Cuota fija 0-20k |
| Clasificación Emprendedor | ✅ | Progresivo 20k-300k |
| Régimen RIMPE (salida >300k) | ✅ | Constraint |
| Códigos retención 332/343 | ✅ | |
| Notas de RIMPE (codDoc 02) | 🔴 | No implementado |
| Integración declaración anual | 🔴 | No implementado |

## 10. ICE

| Obligación | Estado | Detalle |
|-----------|--------|---------|
| Tarifas específicas y ad valorem | ✅ | 24 categorías |
| Tarifas mixtas (GRUPO IV) | ✅ | Ej: cerveza USD 13,62/L + 75% |
| Vehículos (GRUPO II.1) | ✅ | |
| Exenciones y cupos | ⚠️ | Citados en datos, sin enforcement |

## 11. Bancos / Prevención Lavado

| Obligación | Estado | Detalle |
|-----------|--------|---------|
| Formatos de transferencia bancaria | ⚠️ | 9 bancos, 0 certificados |
| Reporte BCE | 🔴 | No implementado |

## 12. Créditos y Préstamos (Ver 06_CREDITOS_PRESTAMOS_MODULOS.md)

| Obligación | Estado | Detalle |
|-----------|--------|---------|
| Créditos BIESS quirografarios | ✅ | 6 subtipos con tasas nov 2026 |
| Créditos BIESS hipotecarios | ✅ | 6 subtipos con tasas nov 2026 |
| Préstamos patronales (anticipos) | ✅ | CT Art. 119 |
| Tope descuentos (CT Art. 91) | ✅ | 40% general / 33.33% créditos |
| Pensión alimenticia (derecho preferente) | ✅ | COIP Art. 165 |
| Descuento por planilla (terceros) | ⚠️ | Parcial |
| Créditos bancarios (convenios) | ⚠️ | Parcial |
| Préstamos educativos empresa | 🔴 | No implementado |
| Préstamos vivienda empresa | 🔴 | No implementado |
| Préstamos salud/emergencia empresa | 🔴 | No implementado |
| Créditos vehiculares | 🔴 | No implementado |

## 13. Contratos de Trabajo (Ver 06_CREDITOS_PRESTAMOS_MODULOS.md §4)

| Obligación | Estado | Detalle |
|-----------|--------|---------|
| Contrato indefinido (Art. 11) | 🔴 | No implementado |
| Contrato eventual (Art. 14) | 🔴 | No implementado |
| Contrato ocasional (Art. 13) | 🔴 | No implementado |
| Contrato por obra (Art. 15) | 🔴 | No implementado |
| Contrato aprendizaje (Art. 16) | 🔴 | No implementado |
| Contrato tiempo parcial (Art. 47) | 🔴 | No implementado |
| Período de prueba (Art. 17) | 🔴 | No implementado |
| Cláusulas obligatorias (Art. 14) | 🔴 | No implementado |

## 14. Módulos Faltantes (Roadmap)

| Prioridad | Módulos | Días estimados |
|-----------|---------|----------------|
| 🔴 Crítica | contract_types, work_schedule, maternity_leave | 11-15 |
| 🟡 Alta | employee_loans, municipal_tax, training, disability | 14-18 |
| 🟢 Media | bank_loans, company_financial, arcsa, environmental, banking_formats | 20-26 |
| ⚪ Baja | mies, magap, super_banks | 9-12 |
| **TOTAL** | **15 módulos** | **54-71 días** |
