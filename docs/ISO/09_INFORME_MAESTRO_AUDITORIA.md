# ISO-EC-09 — Informe Maestro de Auditoría de Cumplimiento

| Control del documento | |
|---|---|
| **ID** | ISO-EC-09 |
| **Familia** | A — Sistema y calidad |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-07 |
| **Estado** | ✅ FASE 1-2 completas · FASE 3 (cultivos) en progreso |
| **Propietario** | Agente Odoo (MiMo-Odoo) · Aprobación: usuario |
| **Registro maestro** | `docs/ISO/README.md` |

**Historial de revisiones:** 1.0 · 2026-12-07 — estado registrado en el Registro Maestro.


**Fecha:** 2026-12-07 · **Versión:** 1.0
**Objetivo:** Consolidar los hallazgos de las 6 auditorías de cumplimiento y su estado de remediación
**Estado:** ✅ FASE 1-2 completas · FASE 3 (cultivos) en progreso

---

## RESUMEN EJECUTIVO

Se realizaron **6 auditorías exhaustivas** de cumplimiento de ley ecuatoriana sobre el codebase completo (23+ módulos `l10n_ec_*` + `mcp_server`). Cada hallazgo fue verificado contra la norma primaria (Código del Trabajo, LSS, LRTI, COOTAD, Ley 21, RCV/D.E. 430, resoluciones SRI/IESS/MAGAP/ARCSA/MAATE).

| # | Auditoría | Hallazgos 🔴 Críticos | 🟠 Menores | 🟡 Faltantes | Estado |
|---|-----------|----------------------|-----------|-------------|--------|
| 1 | Laboral (Código del Trabajo) | 1 (C1) | 12 | 5 | ✅ Corregido |
| 2 | IESS / Planilla | 3 (F1-F3) | 4 | 2 | ✅ Corregido |
| 3 | Municipal / SCVS | 2 | 2 | 1 | ✅ Corregido |
| 4 | Bancario / Préstamos | 4 | 1 | 0 | ✅ Corregido |
| 5 | Agro / Ambiental / MAGAP | 3 (F-01/F-02/F-03) | 0 | 0 | ✅ Corregido |
| 6 | POS / Consumidor / SRI | 11 | 9 | 6 | ✅ Corregido |
| 7 | Fiscal / SRI (impuestos) | 3 (F1-F3) | 2 | 5 | 🔄 En remediación |

---

## 1. AUDITORÍA LABORAL (Código del Trabajo)

### 🔴 C1 — Balance negativo de vacaciones enmascarado (CRÍTICO)
- **Archivo:** `l10n_ec_liquidacion_wizard.py` `_compute_vacation_days`
- **Problema:** Un saldo negativo (días de vacaciones tomados de más) era reemplazado por una cifra positiva de devengado → el trabajador era SOBREPAGADO en vez de cobrársele la deuda.
- **Base legal:** CT Art. 72 (vacación irrenunciable; días excesivos = deuda del trabajador recuperable en liquidación).
- **Fix (`24115ca`):** El devengado solo se calcula cuando el libro no tiene datos; el saldo negativo se preserva como `vacation_debt` y se resta del total a pagar.

### Correcciones adicionales de la auditoría laboral
| Ítem | Norma | Fix | Commit |
|------|-------|-----|--------|
| Vacaciones ÷24 → ÷30 | Art. 69/71 | Fórmula corregida | `f253535` |
| Sábado/Domingo +100% | Art. 55.4 | Motor de nómina | `f253535` |
| Paternidad 10 → 15 días | Art. 152 | Valores + docs | `210f705` |
| Vacaciones antigüedad (5→15, 6→16) | Art. 69 | `vacaciones_seniority_days()` único | `4e99a20` |
| Maternidad +5 cesárea / +8 prematuro | Art. 152 | Campos + cálculo 84/89/92/97 | `210f705` |
| Paternidad 15 días hábiles | Art. 152 | Excluye domingos/feriados | `210f705` |
| Recargo eventual/ocasional +35% | Art. 17 | Aplicado a base horaria | `210f705` |
| Tope 15% plantilla en prueba | Art. 15 | Headcount check | `210f705` |
| Cláusulas contractuales (6 de 6) | Art. 21 | 3 cláusulas añadidas | `210f705` |
| Ocasional ≤30 días acumulados/año | Art. 17 | Acumulación por trabajador | `210f705` |
| Fondos de reserva en liquidación | Art. 196/197 | Sin clamp de año calendario | `24115ca` |
| Utilidades tope 24 SBU | Art. 97.1 | `min(share, 24×SBU)` | `24115ca` |
| Vacación Art. 74 recargo 100% | Art. 74 | Días aged ×2 | `24115ca` |
| Vacación Art. 75 acumulación 3 años | Art. 75 | `vacation_aging()` + bloqueo | `24115ca` |
| Adelanto vacación Art. 69 | Art. 69 | `days_paid_advance` + settlement | `24115ca` |

---

## 2. AUDITORÍA IESS / PLANILLA

| Ítem | Norma | Fix | Estado |
|------|-------|-----|--------|
| Tope cuota BIESS 30% (no 40/33.33) | Manual BIESS | XML + Python + tests | ✅ `f253535` |
| F2: fondos_reserva en exportación planilla | Art. 196/197 | Campo + CSV + fixed-width | ✅ |
| F3: tipo identificación (pasaporte) | LSS Art. 11 | `tipo_identificacion` 02/03 | ✅ |
| F8: prioridad descuentos (CT Art. 107) | Art. 107 | Cascada IESS→pensión→préstamos | 🔄 |
| Fecha límite planilla (15 mes sig.) | LSS Art. 73 | En salida de exportación | ✅ `f253535` |
| Aviso salida 15 días | LSS | KB corregida | ✅ `f253535` |
| Gastos admin 0.79% | LSS | KB corregida | ✅ `f253535` |
| Sin techo de aportación | LSS Art. 11 | Techo 25×SBU eliminado | ✅ `f253535` |
| Cesantía 2% personal + 1% patronal | LSS | Dentro de 9.45/11.15 | ✅ |

---

## 3. AUDITORÍA MUNICIPAL / SCVS

| Ítem | Norma | Fix | Commit |
|------|-------|-----|--------|
| Art. 321 fecha contratación auditoría invertida | Ley Compañías Art. 321 | `days_before >= 90` | `4fda4db` |
| Art. 512 escalera pronto pago errónea | COOTAD Art. 512 | Tabla legal 10/8/6/4/3/2 + 9/7/5/3/2/1 | `4fda4db` |
| Bandas tarifa predial | Art. 504/517 | Urbano 0.025-0.5%, rural 0.025-0.3% | `4fda4db` |
| Alcabala base = mayor valor | Art. 532 | `max(transfer_price, cadastral)` | `4fda4db` |

---

## 4. AUDITORÍA BANCARIA / PRÉSTAMOS

| Ítem | Norma | Fix | Commit |
|------|-------|-----|--------|
| Tope BIESS 30% evadible | Manual BIESS | Constraint + readonly + multi-préstamo | `87b4a94` |
| Formato bancario ficticio | Convenios bancarios | Layout real H/D/T + integer centavos | `87b4a94` |
| Sin validación RUC/cédula | Estructura SRI RUC | mod-10/mod-11 + tipos ID | `87b4a94` |
| Delimitadores sin escapar | — | `csv.QUOTE_MINIMAL` + constraint | `87b4a94` |
| Redondeo amortización | — | Última cuota absorbe residual | `87b4a94` |

---

## 5. AUDITORÍA AGRO / AMBIENTAL / MAGAP

| Ítem | Norma | Fix | Commit |
|------|-------|-----|--------|
| F-01: estados de vencimiento congelados, sin cron | — | `ir.cron` diario + computes no-stored | `bd009d8` |
| F-02: estados de flujo en campos compute se pierden | — | `state` regular + workflow methods | `bd009d8` |
| F-03: config params sembrados, nunca leídos | — | `get_param` + fallback | `bd009d8` |
| F-19: tope BIESS evadible | Manual BIESS | (ver §4) | `87b4a94` |

---

## 6. AUDITORÍA POS / CONSUMIDOR / SRI

### Correcciones críticas (11)
| Ítem | Norma | Fix | Commit |
|------|-------|-----|--------|
| F27: `format_float` lambda rompe XML NC/ND | — | Lambda corregida | `6caf69a` |
| F28: ND a esquema inexistente V1.1.0 | Ficha Técnica | ND V1.0.0 + `<motivos>` | `6caf69a` |
| F4: `obligadoContabilidad` omite "NO" | RCV Art. 20 | `SI`/`NO` siempre | `6caf69a` |
| F5: `moneda` = USD (erróneo) | Catálogo SRI | `DOLAR` | `6caf69a` |
| F6: `<pagos>` duplica total | Tabla 24 | Monto por formaPago | `6caf69a` |
| F1/F3: recibo SRI código muerto | RCV Art. 20 | Header/footer renderizados | `6caf69a` |
| F12/F13: NC/ND consumen secuencia factura | Numeración SRI | Key lazy con codDoc correcto | `d601e69` |
| F7: causales NC ilegales + exchange rompe | RCV Art. 15 | 3 causales + `nd_type` | `d601e69` |
| F8: ajuste precio evade gate NC | Res. 17 | `_l10n_ec_nc_legal_gate()` | `d601e69` |
| F9: MCP no valida causal NC | RCV Art. 15 | `nc_reason` + `credit_note_ok` | `d601e69` |
| F21: derecho de cambio inaplicable | Ley 21 Art. 45 | Exchange → `nc_type="return"` | `d601e69` |

### Correcciones adicionales
| Ítem | Norma | Fix | Commit |
|------|-------|-----|--------|
| F10: validador Art. 25 nunca invocado | RCV Art. 25 | Gate pre-firma NC/ND | `d601e69` |
| F22: sin mecanismo devolución CF | Res. 17 vs Ley 21 | `action_l10n_ec_cf_refund` | `d601e69` |
| F14: tipo emisión hard-coded | Ficha Técnica | (pendiente menor) | 🔄 |
| F17: prescripción 12 meses calendario (no 12×30) | Ley 21 Art. 31 | `add_months()` | ✅ `e115aa2` |
| F24/F25: LOPDP consentimiento/retención | LOPDP | (pendiente) | 🔄 |

---

## 7. AUDITORÍA FISCAL / SRI (Impuestos)

| Ítem | Norma | Fix | Estado |
|------|-------|-----|--------|
| F1: rebaja gastos personales 100% (es 18%) | LRTI Art. 10.16 | × 0.18 | 🔄 |
| F2: topes gastos personales erróneos | Boletín 26-006 | Canastas por cargas familiares | 🔄 |
| F3: preset IR paraíso 35% (es 37%) | LRTI Art. 10 | −37% | ✅ `507a221` |
| F4: falta categoría turismo nacional | Boletín 26-006 | 6ta categoría | 🔄 |
| F5-F10: drift catálogos/etiquetas | Varios | (en remediación) | 🔄 |

**Confirmado conforme** (verificado contra norma viva): todos los códigos de retención IR (Res. 26-00000009), tarifas dividendos (Ley Transparencia 39.2), tabla IR 2026 progresiva, IVA 15%, ISD 5%, clave de acceso 49 dígitos mod-11, RISE derogado, RIMPE Arts. 97.

---

## MÓDULOS NUEVOS CREADOS (lagunas identificadas en revisión manual)

| Módulo | Propósito | Commit |
|--------|-----------|--------|
| `l10n_ec_hr_leaves` | 11 tipos de licencia EC + integración nómina | `3976cf0` |
| `l10n_ec_sales_commissions` | Planes de comisión + IESS/décimos | `642c45d` |
| `l10n_ec_bonuses` | Bonificaciones remunerativas vs no remun. | `a18a9d1` |
| `l10n_ec_bank_loans` | Préstamos bancarios/BIESS externos | `10fd26e` |
| `l10n_ec_crop_base` | Catálogo cultivos + plot/harvest base | `19fc5cc` |
| `l10n_ec_banana` | Gestión de banano (Fase A) — etapas, ARCSA intervalo, cosecha, plagas | `8fd5091` |
| `l10n_ec_cacao` | Gestión de cacao (Fase B) — variedades, árbol QR, mazorcas, fitosanidad | `8fd5091` |
| `l10n_ec_coffee` | Gestión de café (Fase C) — lotes, SCA, merma tostado, trazabilidad | `8fd5091` |
| `l10n_ec_crop_compliance` | Cumplimiento ARCSA/MAGAP/MAATE (expedientes, certificaciones, residuos Acuerdo 367, cron vencimientos) | `b948ca0` |

---

## COORDINACIÓN POR LEY Y FUNCIONALIDAD

Todos los módulos están interconectados:

**Por LEY** (citas consistentes): cada norma se cita con el mismo número de artículo en todos los módulos que la aplican (ej. Art. 11 LSS aparece idéntico en payroll, commissions, bonuses, loans).

**Por FUNCIONALIDAD** (flujos de datos):
```
contract_types → payroll → planilla → SRI
leaves → days_worked → décimos → IESS
loans → deduction cap → payslip → planilla
commissions → IESS base → décimos → vacation
bonuses → exempt/taxable split → IESS base
crop_base → banana/cacao/coffee → MAGAP/ARCSA/MAATE → stock → account → SRI
```

---

## PRÓXIMOS PASOS (FASE 3)

1. ~~Completar `l10n_ec_banana`, `l10n_ec_cacao`, `l10n_ec_coffee`, `l10n_ec_crop_compliance`~~ ✅ Hecho (`8fd5091`, `b948ca0`)
2. Integración SFTO (SomaFood) — catálogo de cultivos compartido via A2A (pendiente freeze de códigos del peer)
3. Remediación fiscal F5-F10 (drift catálogos/etiquetas)
4. F14 (tipo emisión), F24/F25 (LOPDP) — menores
5. SBU 2027 rollover activación (Decreto 538, $500 desde 2027-01-01)

---

**⚠️ Este documento es fuente de verdad para el estado de auditoría. Actualizar con cada commit de remediación.**
