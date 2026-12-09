# ISO-EC-28 — Especificación profunda: Capa IA y Gateway MCP (`mcp_server/` + Voyant)

| Control del documento | |
|---|---|
| **ID** | ISO-EC-28 |
| **Familia** | F — Módulos funcionales |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-09 |
| **Estado** | 📋 DOCUMENTADO — especificación de construcción (FREEZE vigente) |
| **Propietario** | Agente Odoo (MiMo-Odoo) · Aprobación: usuario |
| **Registro maestro** | `docs/ISO/README.md` |

**Historial:** 1.0 · 2026-12-09 — creado. **Relacionados:** ISO-EC-16
(estrategia IA + reglas AI-01…AI-04), ISO-EC-18 §6 (A-01…A-08), ISO-EC-17 §10.

## 1. Objetivo
El ERP **operable por agentes IA** vía un gateway MCP con tools idempotentes,
más los servicios de inteligencia (Voyant para precios de mercado), bajo
reglas de honestidad duras: la IA señala, nunca decide ni fabrica.

## 2. Inventario de tools (contratos congelados)
| Tool | Dominio | Idempotencia | Regla |
|---|---|---|---|
| `create_mo` / `confirm_mo` / `create_po` | manufactura/compras | `client_ref` | A-01: pide solo datos legales faltantes |
| `forecast_demand` / `approve_forecast` | MRP | n/a (lectura) | A-02: humano aprueba |
| `emit_guia_remision` | logística | `client_ref` | A-03: firma/transmite el motor, no la IA |
| `trace_lots` / `blast_radius` / `recall_risk` | trazabilidad | n/a | A-04/A-05 |
| `scan_anomalies` | nómina/stock/mantenimiento | n/a | A-06: alerta, jamás recalcula en silencio |
| `simulate_cost` / `generate_report` | costos/reportes | n/a | A-07/A-08: simulación, no escritura |
| `validate_ruc` / `verify_guia` / `lookup_plate` | consultas públicas | caché con timestamp | señal, "sin datos" si no hay |
| `emit_invoice` (existente) | fiscal | `client_ref` | **IA-04: solo el motor fiscal emite** |
| `calculate_payslip` / `generate_filing` | RRHH | `client_ref` | ISO-EC-22 |
| `charge_payment` / `request_price_recommendation` | pagos/mercado | `client_ref` | ISO-EC-26; O-1/O-2 |

## 3. Reglas de honestidad (bloqueantes, AI-01…AI-04 + ampliación)
| ID | Regla | Verificación |
|---|---|---|
| AI-01 | La IA **nunca** sobreescribe precio del usuario ni dato medido; recomendación siempre con fuente (fechas + N) | test |
| AI-02 | Sin datos suficientes ⇒ "sin datos suficientes", jamás valor inventado | test |
| AI-03 | Todo write pasa por tool idempotente; **0 duplicados bajo tormenta de reintentos** (harness real `tests/perf/load_ingest.py`) | harness |
| AI-04 | Documentos fiscales solo por el motor del pack; la IA orquesta, no firma | test de emisión |
| AI-05 | Toda respuesta operativa con fuente (documento/registro/URL) | revisión |
| AI-06 | Los modelos/servicios externos (Voyant, LLM) son **reemplazables**: interfaz aislada, cero dependencias pip nuevas (NFR-01) | test de interfaz |

## 4. Voyant (servicio externo de inteligencia de datos)
- Endpoint observado `localhost:45000` (v3.0.0): `POST /v1/intent/intent/query`
  con payload `{intent:{...}, context:{...}}` — **ruta existe, binding de body
  roto** (pendiente de arreglo en Voyant); tools de datos (searxng,
  scrape.fetch, vector search) funcionan; planner LLM caído (provider
  `mimo` DNS-falla dentro del contenedor).
- Uso previsto: **recomendación de precios** (cacao/CBD/etc.) con rango de
  fechas y N transacciones; nunca sobreescribe (O-1).
- Integración **diferida** ("we will dive into voyant later") — este documento
  congela el contrato, no su implementación.

## 5. Modelo de datos
| Modelo | Campos clave | Restricción |
|---|---|---|
| `l10n_ec.ai.tool_call` | tool, args, client_ref, resultado, timestamp | Append-only; auditoría total |
| `l10n_ec.ai.recommendation` | subject, valor sugerido, fuente (fechas + N), explica | Auditable; adjunto a la transacción |
| `l10n_ec.ai.anomaly` | dominio, señal, evidencia, estado (nueva/aceptada/descartada) | Humano decide |

## 6. Tests / aceptación
Cada tool con test de idempotencia (doble llamada = 1 efecto); harness de
tormenta; tests de honestidad (AI-01/02 con datos insuficientes); contrato de
payload documentado en `mcp_server/`; suite `python3 -m pytest mcp_server/ tests/ -q`
verde (242 tests actualmente).

## 7. Honestidad
El LLM/planificador de Voyant está caído hoy; las capacidades IA se integran
**cuando existan de verdad** — no se simulan respuestas de modelo. Sin stubs
de "próximamente" en tools: cada tool existe completa o se omite del catálogo.
