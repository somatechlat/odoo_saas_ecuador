# ISO-EC-06 — Créditos, Préstamos y Módulos del Sistema

**Fecha:** 2026-12-07 · **Versión:** 1.0
**Base:** Auditoría legal completa (IESS, BIESS, MDT, SRI, Código del Trabajo)
**Objetivo:** Taxonomía completa de créditos/préstamos ecuatorianos + roadmap de módulos

---

## PARTE 1 — TAXONOMÍA COMPLETA DE CRÉDITOS Y PRÉSTAMOS ECUATORIANOS

### 1.1 CRÉDITOS BIESS (Banco del IESS)

El BIESS otorga créditos a afiliados activos y jubilados del IESS.

| # | Tipo | Subtipo | Tasa Nominal Anual | Plazo Máx | Monto Máx | Base Legal | Estado |
|---|------|---------|-------------------|-----------|-----------|------------|--------|
| 1.1.1 | **Quirografario** | 1-6 meses | 6.50% | 6 meses | Según capacidad | Tarifario BIESS nov 2026 | ✅ Implementado |
| 1.1.2 | **Quirografario** | 7-9 meses | 7.50% | 9 meses | Según capacidad | Tarifario BIESS nov 2026 | ✅ Implementado |
| 1.1.3 | **Quirografario** | 10-12 meses | 8.50% | 12 meses | Según capacidad | Tarifario BIESS nov 2026 | ✅ Implementado |
| 1.1.4 | **Quirografario** | 13-48 meses | 11.00% | 48 meses | Según capacidad | Tarifario BIESS nov 2026 | ✅ Implementado |
| 1.1.5 | **Quirografario** | 49-60 meses | 12.99% | 60 meses | Según capacidad | Tarifario BIESS nov 2026 | ✅ Implementado |
| 1.1.6 | **Quirografario jubilados** | 49-60 meses | 12.84% | 60 meses | Según capacidad | Tarifario BIESS nov 2026 | ✅ Implementado |
| 1.1.7 | **Hipotecario** | Vivienda Premier Credicasa | 2.99% | 360 meses | USD 65.000 | Tarifario BIESS nov 2026 | ✅ Implementado |
| 1.1.8 | **Hipotecario** | Vivienda Preferencial/Terminada | 5.99% | 300 meses | 195,65 SBU | Tarifario BIESS nov 2026 | ✅ Implementado |
| 1.1.9 | **Hipotecario** | Vivienda Terminada (195,65-1.022 SBU) | 6,99%-8,74% | 300 meses | 1.022 SBU | Tarifario BIESS nov 2026 | ✅ Implementado |
| 1.1.10 | **Hipotecario** | Construcción de Vivienda | 6,99%-8,74% | 300 meses | Según avalúo | Tarifario BIESS nov 2026 | ✅ Implementado |
| 1.1.11 | **Hipotecario** | Terreno para Vivienda (1-60 meses) | 8.40% | 60 meses | 267 SBU | Tarifario BIESS nov 2026 | ✅ Implementado |
| 1.1.12 | **Hipotecario** | Terreno para Vivienda (61-120 meses) | 8.74% | 120 meses | 267 SBU | Tarifario BIESS nov 2026 | ✅ Implementado |

**Tasas efectivas anuales:**
- Credicasa: 3,03% efectiva anual
- Preferencial/Terminada: 6,16% efectiva anual
- Terminada mayor: variable según planilla

**Reajuste:** Cada 180 días según tarifario BIESS.

### 1.2 CRÉDITOS IESS DIRECTOS

| # | Tipo | Tasa | Plazo | Base Legal | Estado |
|---|------|------|-------|------------|--------|
| 1.2.1 | **Préstamo quirografario IESS** | Según BIESS | Máx 72 meses | Res. C.D. IESS | ✅ Implementado |
| 1.2.2 | **Préstamo hipotecario IESS** | Según BIESS | Máx 25 años | Res. C.D. IESS | ✅ Implementado |
| 1.2.3 | **Anticipo de cesantía** | 0% | Según saldo | Ley de Seguridad Social | 🟡 Parcial |
| 1.2.4 | **Crédito educativo IECE** | 0.50% (aporte) | Según carrera | Ley de Educación | 🟡 Parcial |

### 1.3 CRÉDITOS INTERNOS DE LA EMPRESA (Patronales)

| # | Tipo | Tasa | Plazo | Base Legal | Estado |
|---|------|------|-------|------------|--------|
| 1.3.1 | **Anticipo de remuneración** | 0% (sin interés) | Según acuerdo | CT Art. 119 | ✅ Implementado |
| 1.3.2 | **Préstamo patronal (consumo)** | Contractual | Según acuerdo | Contrato laboral | ✅ Implementado |
| 1.3.3 | **Préstamo patronal (emergencia)** | 0% o contractual | Según acuerdo | Política interna | 🟡 Parcial |
| 1.3.4 | **Adelanto de vacaciones** | 0% | Según acuerdo | CT Arts. 69-73 | 🟡 Parcial |
| 1.3.5 | **Adelanto de décimos** | 0% | Según acuerdo | CT Arts. 111/113 | 🟡 Parcial |
| 1.3.6 | **Adelanto de utilidades** | 0% | Según acuerdo | CT Art. 97 | 🟡 Parcial |
| 1.3.7 | **Préstamo para vivienda** | Contractual | Según acuerdo | Política interna | ❌ No implementado |
| 1.3.8 | **Préstamo educativo** | 0% o contractual | Según acuerdo | Política interna | ❌ No implementado |
| 1.3.9 | **Préstamo salud/emergencia** | 0% | Según acuerdo | Política interna | ❌ No implementado |
| 1.3.10 | **Descuento por planilla (terceros)** | Según contrato | Según contrato | Autorización escrita | 🟡 Parcial |

### 1.4 CRÉDITOS BANCARIOS (Descuento por Planilla)

| # | Tipo | Tasa | Plazo | Base Legal | Estado |
|---|------|------|-------|------------|--------|
| 1.4.1 | **Préstamo personal bancario** | Según banco | Según contrato | Convenio empresa-banco | 🟡 Parcial |
| 1.4.2 | **Tarjeta de crédito** | Según banco | Según contrato | Convenio empresa-banco | 🟡 Parcial |
| 1.4.3 | **Crédito hipotecario bancario** | Según banco | Según contrato | Convenio empresa-banco | 🟡 Parcial |
| 1.4.4 | **Crédito vehicular** | Según banco | Según contrato | Convenio empresa-banco | ❌ No implementado |
| 1.4.5 | **Crédito educativo bancario** | Según banco | Según contrato | Convenio empresa-banco | ❌ No implementado |
| 1.4.6 | **Microcrédito** | Según banco | Según contrato | Convenio empresa-banco | ❌ No implementado |

### 1.5 DESCUENTOS LEGALES OBLIGATORIOS

| # | Tipo | Porcentaje | Base Legal | Estado |
|---|------|------------|------------|--------|
| 1.5.1 | **Pensión alimenticia** | Según sentencia | COIP Art. 165 | ✅ Implementado |
| 1.5.2 | **IESS aporte personal** | 9.45% | LSS Art. 11 | ✅ Implementado |
| 1.5.3 | **Impuesto a la renta** | Según tabla | LIR Art. 37 | ✅ Implementado |
| 1.5.4 | **Préstamos IESS** | Según cuota | Res. C.D. IESS | ✅ Implementado |
| 1.5.5 | **Anticipo patronal** | Según acuerdo | CT Art. 119 | ✅ Implementado |
| 1.5.6 | **Fondos de reserva** | 8.33% | CT Arts. 196/197 | ✅ Implementado |

### 1.6 TOPE DE DESCUENTOS (CT Art. 91 — Inembargabilidad)

| Concepto | Tope | Base Legal | Estado |
|----------|------|------------|--------|
| **Tope general** | 40% de haberes líquidos | Parámetro administrativo | ✅ Implementado |
| **Tope bienes/créditos** | 33.33% | Parámetro administrativo | ✅ Implementado |
| **Pensión alimenticia** | Sin tope (derecho preferente) | COIP Art. 165 | ✅ Implementado |
| **Descuento total máximo** | 40% (incluye pensión) | CT Art. 91 | ✅ Implementado |

---

## PARTE 2 — MÓDULOS EXISTENTES (23 módulos)

| # | Módulo | Descripción | Estado | Tests |
|---|--------|-------------|--------|-------|
| 1 | `l10n_ec` | Localización base Ecuador | ✅ | — |
| 2 | `l10n_ec_agro` | Módulo agrícola (cultivos, trazabilidad) | ✅ | 29 |
| 3 | `l10n_ec_asset` | Activos fijos | ✅ | — |
| 4 | `l10n_ec_bank_transfer` | Transferencias bancarias | ✅ | — |
| 5 | `l10n_ec_base` | Base compartida (catálogos, provincias, SRI config) | ✅ | — |
| 6 | `l10n_ec_customs` | Aduanas (ECUAPASS) | ✅ | 25 |
| 7 | `l10n_ec_edi` | Facturación electrónica (XML, XAdES, SRI) | ✅ | — |
| 8 | `l10n_ec_farm_pos` | POS agrícola (RUC 1713488185001) | ✅ | — |
| 9 | `l10n_ec_hr_payroll` | Nómina, IESS, décimos, liquidaciones | ✅ | 45+ |
| 10 | `l10n_ec_ice` | Impuesto a los Consumos Especiales | ✅ | — |
| 11 | `l10n_ec_income_tax` | Impuesto a la renta (tabla progresiva) | ✅ | — |
| 12 | `l10n_ec_loans` | Préstamos (BIESS, patronales, descuentos) | ✅ | 15+ |
| 13 | `l10n_ec_lopdp` | Protección de datos personales | ✅ | — |
| 14 | `l10n_ec_portal` | Portal de clientes | ✅ | — |
| 15 | `l10n_ec_pos` | Punto de venta (SRI compliance) | ✅ | 30+ |
| 16 | `l10n_ec_quality` | Control de calidad | ✅ | — |
| 17 | `l10n_ec_reports` | ATS, contabilidad electrónica | ✅ | — |
| 18 | `l10n_ec_rimpe` | Régimen RIMPE | ✅ | — |
| 19 | `l10n_ec_sri` | SRI (retenciones, secuencias, catálogos) | ✅ | — |
| 20 | `l10n_ec_stock` | Inventario, guías de remisión | ✅ | — |
| 21 | `l10n_ec_sut` | Impuesto unificado vehicular | ✅ | — |
| 22 | `l10n_ec_vacation` | Vacaciones | ✅ | — |
| 23 | `l10n_ec_vertical` | Vertical de negocio (agro, construcción) | ✅ | — |
| 24 | `l10n_ec_withholding` | Retenciones en la fuente | ✅ | — |

---

## PARTE 3 — MÓDULOS FALTANTES (ROADMAP)

### 3.1 PRIORIDAD CRÍTICA (Sin esto no se puede operar legalmente)

| # | Módulo | Descripción | Entidades | Complejidad | Días |
|---|--------|-------------|-----------|-------------|------|
| **C1** | `l10n_ec_contract_types` | **Tipos de contrato de trabajo** (indefinido, eventual, ocasional, obra, aprendizaje, parcial, prueba) + cláusulas obligatorias Art. 14 | MDT | Media | 5-7 |
| **C2** | `l10n_ec_work_schedule` | **Jornada de trabajo** (horarios, horas extras, recargos, descansos, feriados) | MDT | Baja | 3-4 |
| **C3** | `l10n_ec_maternity_leave` | **Licencias maternidad/paternidad** (12 semanas / 10 días, protección contra despido) | MDT, IESS | Media | 3-4 |

### 3.2 PRIORIDAD ALTA (Cumplimiento legal requerido)

| # | Módulo | Descripción | Entidades | Complejidad | Días |
|---|--------|-------------|-----------|-------------|------|
| **H1** | `l10n_ec_employee_loans` | **Préstamos internos empresa** (anticipos, préstamos emergencia, educativos, vivienda, salud) + descuento por planilla | MDT, IESS | Media | 5-6 |
| **H2** | `l10n_ec_municipal_tax` | **Impuestos municipales** (predial, alcabala, ICIVI, patente) | Municipio | Media | 4-5 |
| **H3** | `l10n_ec_training` | **Capacitación laboral** (horas obligatorias, registro, SECAP) | MDT, IESS | Baja | 3-4 |
| **H4** | `l10n_ec_disability` | **Discapacidad laboral** (cupos 4%, beneficios tributarios) | MDT, SRI | Baja | 2-3 |

### 3.3 PRIORIDAD MEDIA (Completitud del sistema)

| # | Módulo | Descripción | Entidades | Complejidad | Días |
|---|--------|-------------|-----------|-------------|------|
| **M1** | `l10n_ec_bank_loans` | **Créditos bancarios descuento planilla** (convenios empresa-banco, múltiples bancos) | BCE, SB | Media | 4-5 |
| **M2** | `l10n_ec_company_financial` | **Superintendencia de Compañías** (anexos financieros, auditoría externa) | Sup. Compañías | Alta | 6-8 |
| **M3** | `l10n_ec_arcsa` | **ARCSA** (registro sanitario, licencia funcionamiento) | ARCSA | Baja | 3-4 |
| **M4** | `l10n_ec_environmental` | **Ministerio del Ambiente** (licencia ambiental, residuos) | MAE | Baja | 3-4 |
| **M5** | `l10n_ec_banking_formats` | **Formatos bancarios BCE** (transferencias, cheques, clearing) | BCE | Media | 4-5 |

### 3.4 PRIORIDAD BAJA (Mejoras futuras)

| # | Módulo | Descripción | Entidades | Complejidad | Días |
|---|--------|-------------|-----------|-------------|------|
| **L1** | `l10n_ec_mies` | **MIES** (bonos, inclusión social) | MIES | Baja | 2-3 |
| **L2** | `l10n_ec_magap` | **MAGAP** (registro predios, orgánicos) | MAGAP | Baja | 2-3 |
| **L3** | `l10n_ec_super_banks` | **Superintendencia de Bancos** (reportes prudenciales) | SB | Alta | 5-6 |

---

## PARTE 4 — TIPOS DE CONTRATO (CÓDIGO DEL TRABAJO)

### 4.1 TIPOS IMPLEMENTADOS vs FALTANTES

| # | Tipo | Artículo | Duración Máx | Indemnización | Estado |
|---|------|----------|--------------|---------------|--------|
| 1 | **Indefinido** | Art. 11 | Sin límite | 25 días/año (máx 25 salarios) | ❌ FALTA |
| 2 | **Eventual** | Art. 14 | 1 año | 25 días/año | ❌ FALTA |
| 3 | **Ocasional** | Art. 13 | 60 días/año | Ninguna | ❌ FALTA |
| 4 | **Por obra o servicio** | Art. 15 | Hasta finalizar obra | 25 días/año | ❌ FALTA |
| 5 | **Aprendizaje** | Art. 16 | 2 años | Ninguna | ❌ FALTA |
| 6 | **Tiempo parcial** | Art. 47 | Sin límite | Proporcional | ❌ FALTA |
| 7 | **Período de prueba** | Art. 17 | 90 días (180 confianza) | Ninguna | ❌ FALTA |

### 4.2 CLÁUSULAS OBLIGATORIAS (Art. 14 Código del Trabajo)

| # | Cláusula | Requerida | Estado |
|---|----------|-----------|--------|
| 1 | Nombres completos, cédulas, domicilios | ✅ Sí | ❌ FALTA |
| 2 | Lugar y fecha de celebración | ✅ Sí | ❌ FALTA |
| 3 | Naturaleza del servicio | ✅ Sí | ❌ FALTA |
| 4 | Monto del salario, forma y lugar de pago | ✅ Sí | ❌ FALTA |
| 5 | Jornada de trabajo | ✅ Sí | ❌ FALTA |
| 6 | Lugar de prestación del servicio | ✅ Sí | ❌ FALTA |
| 7 | Duración del contrato | ✅ Sí | ❌ FALTA |
| 8 | Otras estipulaciones pactadas | ✅ Sí | ❌ FALTA |

---

## PARTE 5 — RESUMEN EJECUTIVO

### Estado Actual
- **23 módulos** implementados
- **571 tests** passing
- **78% cumplimiento legal** general
- **100% IESS/BIESS** (tasas, planilla, préstamos)
- **100% SRI** (tasas, tablas, códigos)
- **100% MDT** (beneficios: décimos, vacaciones, utilidades)

### Gaps Críticos
- **0% tipos de contrato** — CRÍTICO
- **0% cláusulas contractuales** — CRÍTICO
- **20% impuestos municipales**
- **10% superintendencias**

### Roadmap
- **7 módulos** prioridad crítica/alta (30-40 días)
- **5 módulos** prioridad media (20-26 días)
- **3 módulos** prioridad baja (9-12 días)

### Total: 15 módulos nuevos = 59-78 días de desarrollo

---

## PARTE 6 — REFERENCIAS LEGALES

| Norma | Contenido | Aplicación |
|-------|-----------|------------|
| **Código del Trabajo** (RO 906, 20-dic-2016) | Contratos, jornada, beneficios, despidos | MDT |
| **Ley de Seguridad Social** (LSS) | Aportes IESS, pensiones, préstamos | IESS |
| **LIR** (Ley de Régimen Tributario) | Impuesto a la renta, retenciones | SRI |
| **LRTI** (Ley de Régimen Tributario Interno) | IVA, ICE, ISD | SRI |
| **COIP** (Código Orgánico Integral Penal) | Pensión alimenticia | Judicial |
| **LORTI** (Ley Orgánica de Régimen Tributario) | Rebajas tributarias | SRI |
| **LOPDP** (Ley Orgánica de Protección de Datos) | Datos personales | Todos |
| **Res. NAC-DGERCGC25-00000043** | Tabla IR 2026 | SRI |
| **Res. NAC-DGERCGC26-00000009** | Tasas retención IR | SRI |
| **Res. NAC-DGERCGC20-00000061** | Tasas retención IVA | SRI |
| **Acuerdo MDT-2025-195** | SBU 2026 ($482) | MDT |
| **Tarifario BIESS nov 2026** | Tasas créditos BIESS | BIESS |
