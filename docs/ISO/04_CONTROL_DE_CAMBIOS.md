# ISO-EC-04 — Control de Cambios

| Control del documento | |
|---|---|
| **ID** | ISO-EC-04 |
| **Familia** | A — Sistema y calidad |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-06 |
| **Estado** | ver Registro Maestro |
| **Propietario** | Agente Odoo (MiMo-Odoo) · Aprobación: usuario |
| **Registro maestro** | `docs/ISO/README.md` |

**Historial de revisiones:** 1.0 · 2026-12-06 — estado registrado en el Registro Maestro.


**Fecha:** 2026-12-06 · **Sistema:** Git + GitHub

---

## 1. Versionado

- **Rama principal:** `main` (siempre desplegable)
- **Commits:** identidad del usuario (sin atribución a IA)
- **Mensajes:** formato convencional (`fix(scope):`, `feat(scope):`, `test(scope):`)
- **Historial:** 44+ commits, cada uno con tests que pasan

## 2. Proceso de Cambio

1. **Desarrollo** — código + tests (TDD cuando aplica)
2. **Verificación** — `pytest` host + contenedor suite
3. **Commit** — mensaje descriptivo, identidad usuario
4. **Push** — a `main`
5. **CI** — GitHub Actions ejecuta tests + lint + secret scan

## 3. Control de Secretos

- `secrets/` eliminado del árbol (P0-7)
- `.env` en `.gitignore`
- CI ejecuta secret scan en cada push
- `.p12` y contraseñas jamás en commits

## 4. Trazabilidad

| Elemento | Referencia |
|----------|-----------|
| Plan de acción | `docs/reviews/2026-12-05-plan-accion-consolidado.md` |
| Estado del sistema | `docs/ISO/00_ESTADO_REAL_DEL_SISTEMA.md` |
| Matriz cumplimiento | `docs/ISO/01_MATRIZ_DE_CUMPLIMIENTO.md` |
| Evidencia certificación | `docs/EVIDENCIA_CERTIFICACION_SRI_2026-12-04.md` |
| Auditorías | `docs/reviews/2026-12-05-{audit-codigo,arquitectura,seguridad}.md` |

## 5. Reglas

1. **Nunca commitear** `.p12`, contraseñas, tokens, PII real
2. **Todo commit** incluye o respeta tests que pasan
3. **No romper** certificación SRI sin re-certificar
4. **Ecuadorian law only** — cero conceptos legales de otros países
5. **Code is source of truth** — los docs deben coincidir con el código
