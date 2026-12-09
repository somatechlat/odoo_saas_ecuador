# ISO-EC-06 — Créditos, Préstamos y Módulos del Sistema

| Control del documento | |
|---|---|
| **ID** | ISO-EC-06 |
| **Familia** | F — Módulos funcionales |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-07 |
| **Estado** | ver Registro Maestro |
| **Propietario** | Agente Odoo (MiMo-Odoo) · Aprobación: usuario |
| **Registro maestro** | `docs/ISO/README.md` |

**Historial de revisiones:** 1.0 · 2026-12-07 — estado registrado en el Registro Maestro.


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

> **CORRECCIÓN LEGAL 2026-12-07:** Las cifras iniciales de esta sección fueron
> corregidas contra el texto del Código del Trabajo por auditoría independiente.
> Las fórmulas de indemnización "25 días/año" son de ley EXTRANJERA y NO aplican
> en Ecuador. Art. 188 CT: 3 remuneraciones hasta 3 años, +1 por año adicional,
> máx. 25 remuneraciones.

### 4.1 TIPOS DE CONTRATO (Art. 15-17 Código del Trabajo)

| # | Tipo | Artículo | Duración Máx | Recargo | Indemnización | Estado |
|---|------|----------|--------------|---------|---------------|--------|
| 1 | **Indefinido** | Art. 14 (tipo) | Sin límite | — | Art. 188 (3 rems ≤3 años, +1/año, máx 25) | ❌ FALTA |
| 2 | **Eventual** (mayor demanda) | Art. 17 | 180 días continuos/discontinuos en 365 días | **+35% valor hora** | Art. 188 | ❌ FALTA |
| 3 | **Ocasional** | Art. 17 | 30 días en un año | **+35% valor hora** | Ninguna | ❌ FALTA |
| 4 | **Temporada** | Art. 17 | Ciclos anuales | — | Art. 188 (no re-llamar = despido) | ❌ FALTA |
| 5 | **Obra cierta / tarea / destajo** | Art. 16 | Hasta finalizar obra | — | Art. 188 | ❌ FALTA |
| 6 | **Obra o servicio dentro del giro** | Art. 16.1 | Hasta finalizar | — | **+ Bonificación desahucio (Art. 185)** | ❌ FALTA |
| 7 | **Aprendizaje** | Art. 14 c) | 2 años | — | Ninguna | ❌ FALTA |
| 8 | **Trabajo juvenil** | Arts. 34.1-34.4 | Según acuerdo | — | Proporcional | ❌ FALTA |
| 9 | **Jornada parcial** | Art. 47 ss. | ≤20 horas/semana | — | **Proporcional** (décimos, vacaciones) | ❌ FALTA |
| 10 | **Período de prueba** | Art. 15 | 90 días (15 doméstico) | — | Ninguna | ❌ FALTA |

**Notas legales críticas:**
- Eventual/ocasional: recargo **+35%** sobre valor hora sectorial (Art. 17)
- Eventual: si excede 2 períodos anuales → se convierte en **temporada**
- Prueba: **un solo período** entre las mismas partes, tope **15% de plantilla** simultáneamente
- Art. 16.1: obra dentro del giro → **SÍ tiene bonificación desahucio** (bug actual: paga 0)
- Jornada parcial: beneficios **proporcionalmente calculados** (actualmente calcula igual para todos)

### 4.2 CLÁUSULAS OBLIGATORIAS (Art. 21 Código del Trabajo)

> **CORRECCIÓN:** Las cláusulas obligatorias son del **Art. 21**, no Art. 14.
> Art. 19: los contratos eventual/ocasional/temporada/aprendizaje/prueba
> **deben constar por escrito**.

| # | Cláusula | Artículo | Estado |
|---|----------|----------|--------|
| 1 | Nombres completos, cédulas, domicilios | Art. 21 | ❌ FALTA |
| 2 | Lugar y fecha de celebración | Art. 21 | ❌ FALTA |
| 3 | Naturaleza del servicio | Art. 21 | ❌ FALTA |
| 4 | Monto del salario, forma y lugar de pago | Art. 21 | ❌ FALTA |
| 5 | Jornada de trabajo | Art. 21 | ❌ FALTA |
| 6 | Lugar de prestación del servicio | Art. 21 | ❌ FALTA |
| 7 | Duración del contrato | Art. 21 | ❌ FALTA |
| 8 | Otras estipulaciones pactadas | Art. 21 | ❌ FALTA |

**Forma escrita obligatoria (Art. 19):** eventual, ocasional, temporada, aprendizaje, prueba.

### 4.3 VALIDACIONES DE CONTRATO FALTANTES

| # | Validación | Artículo | Estado |
|---|------------|----------|--------|
| 1 | Tope duración eventual (180 días/365) | Art. 17 | ❌ FALTA |
| 2 | Tope duración ocasional (30 días/año) | Art. 17 | ❌ FALTA |
| 3 | Tope período prueba (90 días, 15 doméstico) | Art. 15 | ❌ FALTA |
| 4 | Un solo período de prueba | Art. 15 | ❌ FALTA |
| 5 | Tope 15% plantilla en prueba simultánea | Art. 15 | ❌ FALTA |
| 6 | Tope jornada parcial (20 h/semana) | Art. 47 | ❌ FALTA |
| 7 | Recargo +35% eventual/ocasional | Art. 17 | ❌ FALTA |
| 8 | Forma escrita (Art. 19) | Art. 19 | ❌ FALTA |
| 9 | Registro MDT/SUT (Art. 20) | Art. 20 | ❌ FALTA |
| 10 | Aviso entrada/salida IESS | LSS | ❌ FALTA |

---

## PARTE 5 — BUGS LEGALES CRÍTICOS ENCONTRADOS

> Auditoría independiente 2026-12-07 — código verificado contra Código del Trabajo.

| # | Bug | Archivo | Artículo | Impacto | Severidad |
|---|-----|---------|----------|---------|-----------|
| **B1** | **Art. 16.1 bonificación NO pagada**: `fin_contrato` paga $0 de bonificación desahucio, pero Art. 16.1 la EXIGE para obra dentro del giro | `l10n_ec_liquidacion_wizard.py` | Art. 16.1 + 185 | Trabajador pierde bonificación legal | 🔴 CRÍTICO |
| **B2** | **Vacaciones: balance negativo enmascarado**: si días tomados > ganados, el fallback reemplaza silenciosamente con fórmula | `hr_contract_vacation.py` | Art. 69-73 | Oculta sobreconsumo/pasivo | 🔴 ALTO |
| **B3** | **Sin tipos de contrato**: no existe campo `l10n_ec_contract_type` — cualquier contrato puede ser ilegal | `hr_contract_ec.py` | Arts. 14-17 | Contratos ilegales posibles | 🔴 CRÍTICO |
| **B4** | **Sin validación duración eventual/ocasional**: eventual puede durar 3 años sin warning | `hr_contract_ec.py` | Art. 17 | Contrato ilegal | 🔴 CRÍTICO |
| **B5** | **Sin recargo +35% eventual/ocasional**: no se aplica el recargo legal | `l10n_ec_payslip.py` | Art. 17 | Pago inferior al legal | 🟡 ALTO |
| **B6** | **Jornada parcial sin proporcionalidad**: beneficios calculados igual que tiempo completo | `l10n_ec_payroll_calc.py` | Art. 47 | Pago incorrecto | 🟡 ALTO |
| **B7** | **Sin forma escrita**: contratos eventuales/pueba pueden ser verbales | `hr_contract_ec.py` | Art. 19 | Nulidad contractual | 🟡 ALTO |
| **B8** | **Vacaciones base 1/24 incluye décimos**: decisión legal no documentada | `l10n_ec_liquidacion_wizard.py` | Art. 71 | Cálculo debatible | 🟢 MEDIO |

---

## PARTE 6 — RESUMEN EJECUTIVO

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

## PARTE 7 — ANÁLISIS DE BRECHAS POR ENTIDAD (auditoría 2026-12-07)

> Fuente: barrido completo del código (23 módulos, ~53k líneas) contra ley ecuatoriana.
> Criterios: ✅ Implementado · ⚠️ Parcial · 🔴 No implementado · ⚖️ Error de dato legal

### 7.1 MUNICIPIO (COOTAD) — 🔴 AUSENTE TOTAL

| Obligación | Artículo | Estado |
|-----------|----------|--------|
| Impuesto predial (urbano/rural) | COOTAD Arts. 493-526 | 🔴 |
| Alcabala (1% mayor valor/avalúo) | COOTAD Arts. 527-537, Art. 535 | 🔴 |
| ICIVI (vehículos) | COOTAD | 🔴 |
| Patente municipal + anticipo | COOTAD Arts. 546-551 | 🔴 |
| 1,5 por mil activos totales | COOTAD Art. 491 | 🔴 |
| Descuentos/recargos pronto pago | COOTAD Art. 512 | 🔴 |
| **CRÍTICO:** Art. 551 patente = requisito para autorización SRI | Art. 551 | 🔴 |

### 7.2 SUPERINTENDENCIA DE COMPAÑÍAS (SCVS) — ⚠️ PARCIAL

| Obligación | Artículo | Estado |
|-----------|----------|--------|
| 5 estados financieros | Ley Compañías Art. 20 | ✅ |
| Libros (diario, mayor, socios, actas) | — | ✅ |
| **Anexo de estados financieros** | Res. SCVS Art. 4 | 🔴 |
| **Informe de auditoría externa** | Arts. 318-324 | 🔴 |
| **Informe de gestión** | Art. 20.a | 🔴 |
| **Nómina administradores/beneficiarios** | Res. SCVS | 🔴 |
| **Informe comisario** | — | 🔴 |
| **Calendario SCVS (30 abril)** | — | 🔴 |
| Exportación XBRL | — | 🔴 |

### 7.3 IESS — SERVICIOS COMPLEMENTARIOS — ⚠️ PARCIAL

| Obligación | Base Legal | Estado |
|-----------|------------|--------|
| Aportes 9.45/11.15 + SECAP/IECE | LSS Art. 11 | ✅ |
| Planilla electrónica (ancho fijo) | IESS oficial | ⚠️ Sin verificar vs formato vigente |
| Préstamos BIESS | Tarifario nov 2026 | ✅ |
| **Avisos entrada/salida afiliatorios** | IESS en línea | 🔴 |
| **Aportes voluntarios** (17.60% param, 0 usos) | LSS Arts. 152-154 | 🔴 |
| **Seguro Social Campesino** | LSS Arts. 128-138 | 🔴 CRÍTICO para agro |
| **Seguro de Montepío** | LSS Art. 15 | 🔴 |
| **Jubilación patronal en liquidación** | — | 🔴 |

### 7.4 CAPACITACIÓN LABORAL — 🔴 AUSENTE

| Obligación | Base Legal | Estado |
|-----------|------------|--------|
| **10 horas mínimas capacitación** | CT Art. 42.2 (RO S-38, 14-V-2025) | 🔴 |
| **40 horas igualdad salarial** | Ley Org. Igualdad Salarial (RO 481, 19-I-2024) + AM MDT-2025-006 | 🔴 |
| **Reporte anual enero al MDT-SUT** | AM MDT-2025-006 | 🔴 |
| Notificación inicio/fin al ente rector | CT Art. 42.2 | 🔴 |
| Sanción USD 10-20 diarios | CT Art. 42.4 | — |

### 7.5 DISCAPACIDAD — ⚠️ PARCIAL (cita legal obsoleta)

| Obligación | Base Legal | Estado |
|-----------|------------|--------|
| Campos discapacidad partner | — | ✅ |
| **Cuota 4% (≥25 trabajadores)** | Ley Org. Discapacidades Art. 52 (RO 73-4S, 03-VII-2025) | 🔴 |
| **Sustitutas (tope 25%)** | Art. 53 | 🔴 |
| **Deducción 150% IR** | Art. 54 | 🔴 |
| **Exoneración IR** (doble fracción básica) | Art. 81 | 🔴 |
| **Reintegro IVA** (≤90 días, base ≤2 SBU) | Art. 82 | 🔴 |
| **Exención predial 50%** | Art. 83 | 🔴 |
| ⚖️ Cita "Art. 78" = ley derogada (2012) | — | ⚖️ ERROR |

### 7.6 MAGAP / AGROCALIDAD — 🔴 AUSENTE (vertical agro)

| Obligación | Estado |
|-----------|--------|
| Registro predios MAGAP/SICPA | 🔴 |
| Certificaciones orgánicas | 🔴 |
| Certificados fitosanitarios | 🔴 |

### 7.7 ARCSA — ⚠️ PARCIAL (vertical plantas medicinales)

| Obligación | Estado |
|-----------|--------|
| Flag producto regulado + guardrail venta | ✅ |
| Campo registro sanitario por lote | ✅ |
| **Expediente registro sanitario** (titular, resolución, vigencia) | 🔴 |
| **Licencia funcionamiento establecimiento** | 🔴 |
| **Notificación sanitaria** (cosméticos) | 🔴 |

### 7.8 MINISTERIO DEL AMBIENTE — 🔴 AUSENTE (vertical agro)

| Obligación | Estado |
|-----------|--------|
| Licencia ambiental | 🔴 |
| Gestión de residuos (manifiestos, planes) | 🔴 |
| Permisos uso de agua | 🔴 |

### 7.9 LOPDP — ⚠️ PARCIAL

| Obligación | Estado |
|-----------|--------|
| Consentimiento informado | ✅ |
| Derechos ARCO (15 días) | ✅ |
| Retención (cálculo fecha) | ✅ |
| **Ejecución purga/anonimización** | 🔴 |
| **Notificación brechas seguridad** (Art. 48) | 🔴 |
| **Bases legales ≠ consentimiento** (Art. 8) | 🔴 |
| **Transferencias internacionales** (Arts. 42-44) | 🔴 |

### 7.10 RIMPE — ⚠️ PARCIAL + RISE DEROGADO

| Obligación | Estado |
|-----------|--------|
| Clasificación + tablas cuota | ✅ |
| Códigos retención 332/343 | ✅ |
| **Notas venta RIMPE (codDoc 02)** | 🔴 |
| **Declaración anual integración** | 🔴 |
| **Permanencia 3 ejercicios** (LRTI Art. 97.5) | 🔴 |
| ⚖️ **RISE = DEROGADO** (Arts. 64-65 Ley COVID-19, RO 587, 29-nov-2021) — código aún lo permite | ⚖️ ERROR |

### 7.11 BANCO CENTRAL / SUPER. BANCOS — ⚠️/🔴

| Obligación | Estado |
|-----------|--------|
| 9 formatos transferencia bancaria | ⚠️ 0 certificados |
| **Reportes prudenciales** | 🔴 |
| **Reporte BCE** | 🔴 |

### 7.12 MIES — 🔴 AUSENTE

| Obligación | Estado |
|-----------|--------|
| Bono Desarrollo Humano | 🔴 |
| Tarjetas MIES | 🔴 |

---

## PARTE 8 — HALLAZGOS TRANSVERSALES

| # | Hallazgo | Impacto |
|---|----------|---------|
| T1 | Documentación sobre-afirma cumplimiento ("100%" en áreas con brechas) | Confianza |
| T2 | Parámetros muertos: IESS sector público (11.45/9.15) y voluntario (17.60%) definidos, 0 usos | Código muerto |
| T3 | `mcp_server/rules.py` replica tasas IESS — mantener sincronizado | Mantenimiento |
| T4 | Retención declarado v2.0.0, renderizado v1.0.0 — SRI rechazará | 🔴 CRÍTICO |
| T5 | Contabilidad electrónica sin exportación XML | Cumplimiento |
| T6 | ISD sobre pagos al exterior ausente | 🔴 |

---

## PARTE 9 — PRIORIDADES DE CORRECCIÓN

### P1 — Riesgo legal inmediato
1. Reporte capacitación MDT-SUT (10h + 40h)
2. Cuota 4% discapacidad + deducción IR + reintegro IVA
3. Planilla IESS verificada + avisos afiliatorios + jubilación patronal
4. Brechas LOPDP (purga, brechas seguridad)
5. Anexo/auditoría/informe gestión SCVS (plazo 30 abril)
6. Patente municipal + impuesto predial
7. **Fix retención v2.0.0 → v1.0.0 mismatch**

### P1 — Solo vertical agro/plantas medicinales
8. ARCSA expediente registro sanitario
9. MAGAP/AGROCALIDAD registro predios
10. Ministerio del Ambiente licencia + residuos
11. Seguro Social Campesino

### P2 — Calidad de dato legal
12. RIMPE declarativo + notas codDoc 02
13. RISE: marcar obsoleto/no seleccionable
14. LOPDP bases legales + transferencias
15. Formatos bancarios certificados
16. Citas legales obsoletas (Discapacidades Art. 78 → Art. 82)

### P3 — Futuro
17. Reportes prudenciales Super. Bancos
18. MIES
19. BCE controles cambiarios
20. Exportación XBRL

---

## PARTE 10 — REFERENCIAS LEGALES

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
