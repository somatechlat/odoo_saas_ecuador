# ISO-EC-07 — Plan de Desarrollo para 100% Cumplimiento

**Fecha:** 2026-12-07 · **Versión:** 1.0
**Objetivo:** 100% cumplimiento legal Ecuador — cero gaps
**Metodología:** TDD, sin stubs, sin TODOs, producción-grade

---

## FASE 1 — MÓDULOS CRÍTICOS (P1)

### Sprint 1.1 — `l10n_ec_contract_types` (Tipos de Contrato)
| # | Tarea | Artículo | Estado |
|---|-------|----------|--------|
| 1.1.1 | Modelo `l10n_ec.hr.contract.type` (10 tipos) | Arts. 14-17 | ⏳ |
| 1.1.2 | Campo `l10n_ec_contract_type` en `hr.contract` | — | ⏳ |
| 1.1.3 | Validación duración eventual (180 días/365) | Art. 17 | ⏳ |
| 1.1.4 | Validación duración ocasional (30 días/año) | Art. 17 | ⏳ |
| 1.1.5 | Validación período prueba (90 días, 15 doméstico) | Art. 15 | ⏳ |
| 1.1.6 | Un solo período de prueba | Art. 15 | ⏳ |
| 1.1.7 | Tope 15% plantilla en prueba simultánea | Art. 15 | ⏳ |
| 1.1.8 | Recargo +35% eventual/ocasional | Art. 17 | ⏳ |
| 1.1.9 | Forma escrita obligatoria (Art. 19) | Art. 19 | ⏳ |
| 1.1.10 | Cláusulas obligatorias (Art. 21) | Art. 21 | ⏳ |
| 1.1.11 | Tests (20+) | — | ⏳ |

### Sprint 1.2 — `l10n_ec_work_schedule` (Jornada)
| # | Tarea | Artículo | Estado |
|---|-------|----------|--------|
| 1.2.1 | Modelo `l10n_ec.work.schedule` | Arts. 47-55 | ⏳ |
| 1.2.2 | Jornada máxima 8h/día, 40h/semana | Art. 47 | ⏳ |
| 1.2.3 | Horas extras: +50% suplementarias, +100% extraordinarias | Art. 55 | ⏳ |
| 1.2.4 | Tope horas extras: 4h/día, 12h/semana | Art. 55 | ⏳ |
| 1.2.5 | Descanso semanal obligatorio | Art. 53 | ⏳ |
| 1.2.6 | Trabajo nocturno +25% | Art. 49 | ⏳ |
| 1.2.7 | Tests (15+) | — | ⏳ |

### Sprint 1.3 — `l10n_ec_maternity_leave` (Licencias)
| # | Tarea | Artículo | Estado |
|---|-------|----------|--------|
| 1.3.1 | Modelo `l10n_ec.maternity.leave` | Arts. 152-155 | ⏳ |
| 1.3.2 | Licencia materna 12 semanas (84 días) | Art. 152 | ⏳ |
| 1.3.3 | Licencia paterna 10 días | Art. 153 | ⏳ |
| 1.3.4 | Protección contra despido embarazo | Art. 155 | ⏳ |
| 1.3.5 | Tests (10+) | — | ⏳ |

### Sprint 1.4 — `l10n_ec_training` (Capacitación)
| # | Tarea | Base Legal | Estado |
|---|-------|------------|--------|
| 1.4.1 | Modelo `l10n_ec.training` | CT Art. 42.2 | ⏳ |
| 1.4.2 | 10 horas mínimas/año | CT Art. 42.2 | ⏳ |
| 1.4.3 | 40 horas igualdad salarial | AM MDT-2025-006 | ⏳ |
| 1.4.4 | Reporte anual MDT-SUT | AM MDT-2025-006 | ⏳ |
| 1.4.5 | Tests (10+) | — | ⏳ |

### Sprint 1.5 — `l10n_ec_disability` (Discapacidad)
| # | Tarea | Base Legal | Estado |
|---|-------|------------|--------|
| 1.5.1 | Modelo `l10n_ec.disability.quota` | Ley Org. Discap. Art. 52 | ⏳ |
| 1.5.2 | Cuota 4% (≥25 trabajadores) | Art. 52 | ⏳ |
| 1.5.3 | Sustitutas (tope 25%) | Art. 53 | ⏳ |
| 1.5.4 | Deducción 150% IR | Art. 54 | ⏳ |
| 1.5.5 | Exoneración IR | Art. 81 | ⏳ |
| 1.5.6 | Reintegro IVA (≤90 días, ≤2 SBU) | Art. 82 | ⏳ |
| 1.5.7 | Tests (15+) | — | ⏳ |

### Sprint 1.6 — `l10n_ec_municipal_tax` (Municipio)
| # | Tarea | Base Legal | Estado |
|---|-------|------------|--------|
| 1.6.1 | Modelo `l10n_ec.municipal.tax` | COOTAD | ⏳ |
| 1.6.2 | Impuesto predial | Arts. 493-526 | ⏳ |
| 1.6.3 | Alcabala 1% | Arts. 527-537 | ⏳ |
| 1.6.4 | Patente municipal | Arts. 546-551 | ⏳ |
| 1.6.5 | ICIVI | COOTAD | ⏳ |
| 1.6.6 | Tests (15+) | — | ⏳ |

### Sprint 1.7 — Fixes Críticos
| # | Tarea | Prioridad | Estado |
|---|-------|-----------|--------|
| 1.7.1 | Fix retención v2.0.0 → v1.0.0 | 🔴 | ⏳ |
| 1.7.2 | Fix Art. 16.1 bonificación | 🔴 | ⏳ |
| 1.7.3 | Fix vacaciones balance negativo | 🔴 | ⏳ |
| 1.7.4 | Fix RISE derogado | 🟡 | ⏳ |
| 1.7.5 | Fix cita discapacidad Art. 78→82 | 🟡 | ⏳ |

---

## FASE 2 — MÓDULOS ALTOS (P1 vertical agro)

### Sprint 2.1 — `l10n_ec_arcsa` (ARCSA)
| # | Tarea | Estado |
|---|-------|--------|
| 2.1.1 | Expediente registro sanitario | ⏳ |
| 2.1.2 | Licencia funcionamiento | ⏳ |
| 2.1.3 | Tests (10+) | ⏳ |

### Sprint 2.2 — `l10n_ec_magap` (MAGAP)
| # | Tarea | Estado |
|---|-------|--------|
| 2.2.1 | Registro predios SICPA | ⏳ |
| 2.2.2 | Certificaciones orgánicas | ⏳ |
| 2.2.3 | Tests (10+) | ⏳ |

### Sprint 2.3 — `l10n_ec_environmental` (MAE)
| # | Tarea | Estado |
|---|-------|--------|
| 2.3.1 | Licencia ambiental | ⏳ |
| 2.3.2 | Gestión residuos | ⏳ |
| 2.3.3 | Tests (10+) | ⏳ |

---

## FASE 3 — MÓDULOS MEDIOS (P2)

| # | Módulo | Días | Estado |
|---|--------|------|--------|
| 3.1 | `l10n_ec_employee_loans` (préstamos internos) | 5-6 | ⏳ |
| 3.2 | `l10n_ec_bank_loans` (créditos bancarios) | 4-5 | ⏳ |
| 3.3 | `l10n_ec_company_financial` (SCVS) | 6-8 | ⏳ |
| 3.4 | `l10n_ec_banking_formats` (BCE) | 4-5 | ⏳ |
| 3.5 | `l10n_ec_iess_complement` (avisos, campesino, montepío) | 4-5 | ⏳ |

---

## CRITERIOS DE ACEPTACIÓN

1. **Zero stubs, zero TODOs, zero fakes**
2. **Todos los tests pasan** (mínimo 10 por módulo)
3. **Cada campo tiene base legal citada**
4. **Cada validación tiene test que la verifica**
5. **Container verification passing**
6. **Documentación ISO actualizada**

---

## ESTADO ACTUAL

| Fase | Módulos | Completado | Tests |
|------|---------|------------|-------|
| Fase 1 | 7 | 0% | 0 |
| Fase 2 | 3 | 0% | 0 |
| Fase 3 | 5 | 0% | 0 |
| **TOTAL** | **15** | **0%** | **0** |
