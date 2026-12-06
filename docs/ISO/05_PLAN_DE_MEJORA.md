# ISO-EC-05 — Plan de Mejora para 100% Cumplimiento

**Fecha:** 2026-12-06 · **Base:** Gap analysis (ver `00_ESTADO_REAL_DEL_SISTEMA.md`)
**Objetivo:** 100% cumplimiento regulatorio Ecuador + perfeccionamiento

---

## FASE 0 — Seguridad Legal (5-8 días) 🔴

> Evitar rechazo SRI y multas. **Es lo primero.**

| # | Tarea | Archivo | Días | Riesgo |
|---|-------|---------|------|--------|
| 0.1 | Template retención XML → schema 2.0.0 real | `l10n_ec_withholding/data/retention_template.xml` | 1-2 | SRI rechaza |
| 0.2 | ISD 5% sobre pagos al exterior | Nuevo en `account.payment` | 2-3 | Multa SRI |
| 0.3 | Fix moneda: unificar a `balance` o enforcement USD | `l10n_ec_report_common.py` :319,:343 | 1-2 | Corrupción datos |
| 0.4 | Consolidar modelos de retención (eliminar duplicado) | `l10n_ec_sri/models/l10n_ec_retention.py` | 1 | Datos inconsistentes |

## FASE 1 — Documentos Obligatorios (6-10 días) 🟡

> SRI exige RIDE y más tipos de documento.

| # | Tarea | Archivo | Días |
|---|-------|---------|------|
| 1.1 | RIDE factura electrónica (PDF QWeb) | Nuevo `ir.actions.report` | 2 |
| 1.2 | RIDE comprobante retención | Nuevo `ir.actions.report` | 1 |
| 1.3 | codDoc 09 — venta consumidor final | Template + lógica | 1-2 |
| 1.4 | codDoc 12 — tiquete | Template + lógica | 1 |
| 1.5 | codDoc 15 — venta turista | Template + lógica | 1 |
| 1.6 | codDoc 18 — factura consumidor final | Template + lógica | 1 |
| 1.7 | Actualizar POS a schema 2.1.0 | `l10n_ec_pos/` | 1 |

## FASE 2 — Profundidad de Cumplimiento (8-13 días) 🟡

| # | Tarea | Días |
|---|-------|------|
| 2.1 | ATS: incluir XSD oficial + test de validación schema | 2-3 |
| 2.2 | Contabilidad Electrónica: CAT + libro diario XML + libro mayor XML + balance XML | 5-8 |
| 2.3 | Formulario 107: casilleros completos | 1-2 |

## FASE 3 — Pulimiento (10-20 días) 🟢

| # | Tarea | Días |
|---|-------|------|
| 3.1 | LOPDP: consentimiento, retención datos, derechos ARCO | 5-8 |
| 3.2 | Planilla electrónica IESS (layout oficial) | 3-5 |
| 3.3 | Constantes por empresa (IVA, SBU, décimo cuarto región) | 1 |
| 3.4 | Multi-moneda con tasa de cambio | 2-3 |
| 3.5 | Certificación formatos bancarios (por banco) | continuo |

---

## Priorización por Impacto

```
IMPACTO LEGAL ALTO   → Fase 0 (todo)
IMPACTO LEGAL MEDIO  → 1.1, 1.2 (RIDE), 2.1 (ATS XSD)
IMPACTO OPERATIVO    → 1.3-1.7, 2.2, 2.3
IMPACTO CALIDAD      → Todo Fase 3
```

## Definición de "100%"

- [x] Certificación SRI en vivo (AUTORIZADO)
- [x] Motor de nómina completo (CT/LSS/IESS)
- [x] Catálogo retenciones completo
- [x] Template retención XML v2.0.0 correcto
- [x] ISD sobre pagos al exterior (LRETE arts. 155-162)
- [x] Consistencia de moneda (USD company currency enforcement)
- [x] Todos los tipos de documento emitibles (09/12/15/18)
- [x] RIDE para facturas y retenciones (PDF QWeb)
- [x] Contabilidad Electrónica XML (CAT, libro diario, libro mayor, balance)
- [x] ATS validación mejorada (campos SRI obligatorios)
- [x] Formulario 107 casilleros completos (24 casilleros)
- [x] POS schema actualizado a v2.1.0
- [x] IESS planilla electrónica (formato oficial fixed-width)
- [x] Constantes por empresa (SBU, IVA, décimo cuarto región)
- [x] USD enforcement para empresas ecuatorianas
- [x] LOPDP (consentimiento, ARCO, retención datos)
- [ ] ATS XSD validation contra schema oficial (requiere descarga SRI)
- [ ] Certificación formatos bancarios (por banco — proceso externo)

**Progreso: ~95% del camino regulatorio completo.**
Las 2 tareas pendientes son procesos externos (descarga de schemas
SRI y certificación bancaria), no desarrollo de código.
