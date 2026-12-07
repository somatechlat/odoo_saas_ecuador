# ISO-EC — Documentación de Gestión de Calidad

**Proyecto:** Odoo 18 Ecuador Localization (`odoo_saas_ecuador`)
**Fecha:** 2026-12-06 · **Estado:** Desarrollo activo
**Principio rector:** *Code is source of truth.* Toda afirmación en estos documentos debe ser verificable contra el código del repo.

---

## Índice

| Doc | Contenido | Estado |
|-----|-----------|--------|
| [00_ESTADO_REAL_DEL_SISTEMA.md](00_ESTADO_REAL_DEL_SISTEMA.md) | Estado real del sistema: qué funciona, qué falta, qué es riesgo | ✅ Vigente |
| [01_MATRIZ_DE_CUMPLIMIENTO.md](01_MATRIZ_DE_CUMPLIMIENTO.md) | Matriz regulatoria Ecuador (SRI, IESS, MDT, LOPDP, SENAE) con estado honesto por obligación | ✅ Vigente |
| [02_POLITICA_DE_SEGURIDAD.md](02_POLITICA_DE_SEGURIDAD.md) | Política de seguridad: secretos, ACLs, cifrado, auditoría | ✅ Vigente |
| [03_DOCUMENTACION_DE_PRUEBAS.md](03_DOCUMENTACION_DE_PRUEBAS.md) | Estrategia de pruebas, suites, cobertura real | ✅ Vigente |
| [04_CONTROL_DE_CAMBIOS.md](04_CONTROL_DE_CAMBIOS.md) | Control de cambios, versionado, trazabilidad de commits | ✅ Vigente |
| [05_PLAN_DE_MEJORA.md](05_PLAN_DE_MEJORA.md) | Roadmap para alcanzar 100% de cumplimiento regulatorio | ✅ Vigente |
| [06_CREDITOS_PRESTAMOS_MODULOS.md](06_CREDITOS_PRESTAMOS_MODULOS.md) | Taxonomía completa de créditos/préstamos ecuatorianos + roadmap de 15 módulos faltantes | ✅ Vigente |

---

## Filosofía

Esta documentación reemplaza una suite anterior que contenía afirmaciones **no verificables** ("100% completado", "verificado" en áreas con brechas conocidas). Fue eliminada.

Las reglas son:
1. **Sin afirmaciones falsas.** Si algo no está implementado, se dice "NO IMPLEMENTADO" o "PARCIAL" con la brecha específica.
2. **Trazabilidad código↔documento.** Cada fila de cumplimiento referencia archivo:línea o módulo.
3. **Los tests son evidencia.** Si un test pasa, la funcionalidad se documenta como operativa. Si no hay test, se documenta como "sin verificar".
4. **Ecuadorian law only.** Cero conceptos legales de otros países.
