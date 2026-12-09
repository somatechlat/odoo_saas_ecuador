# ISO-EC-16 — Estrategia ERP IA + Arquitectura Multi-Legislación (Law Packs)

| Control del documento | |
|---|---|
| **ID** | ISO-EC-16 |
| **Familia** | C — Benchmarks e investigación |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-09 |
| **Estado** | 📋 DOCUMENTADO — arquitectura y estrategia congeladas; benchmarks completos |
| **Propietario** | Agente Odoo (MiMo-Odoo) · Aprobación: usuario |
| **Registro maestro** | `docs/ISO/README.md` |

**Historial de revisiones:** 1.0 · 2026-12-09 — documento creado (cierre de la
ola de benchmarks: banca/mercado, RRHH, manufactura, flotas).

**Objetivo:** consolidar (1) la arquitectura **multi-legislación** que permite
que este ERP funcione con **cualquier legislación** (Ecuador es el primer
pack, no el límite del producto), y (2) la estrategia para ser el **mejor ERP
orientado a IA del mercado ecuatoriano**, con los benchmarks ya cerrados como
evidencia del listón a superar.
**Relacionados:** `14_BRECHAS_ERP_BANCA_Y_MERCADO_ECUADOR.md`,
`15_BENCHMARK_RRHH_MANUFACTURA_FLOTAS.md`, `11_MERCADO_SOMA_MULTI_VERTICAL.md`,
`13_RFP_INPUT_SOMA_NETWORK.md`, `docs/srs/SRS_ERP_REGULATION_MATRIX.md`.

---

## 1. Arquitectura Multi-Legislación — "funciona con cualquier ley"

### 1.1 Principio (congelado)

El ERP se divide en **núcleo jurisdiccional-agnóstico** + **packs de
legislación** intercambiables:

| Capa | Contenido | Regla |
|---|---|---|
| **Núcleo** (ERP funcional) | Inventario, manufactura, ventas/compras, POS, flotas, logística, RRHH/talento, BI, IA | Cero referencias legales en el código funcional; consume la ley SOLO a través de los packs |
| **Pack de legislación** (`l10n_ec_*` = pack Ecuador) | Documentos fiscales, tasas, formularios, calendarios legales, laboral, sectorial | **Cero conceptos jurídicos extranjeros** dentro de un pack; tasas y formas solo como datos del pack; instrumentos verificados de fuentes primarias |
| **Datos versionados por año** | Tablas de retención, ICE, SBU, calendarios (feriados IVA 8%, décimos) | Como DATOS con vigencia, jamás hardcodeados; un año nuevo = un registro nuevo |
| **Seams de integración** | Tools MCP idempotentes, outbox, contratos congelados | Idénticos para cualquier legislación |

### 1.2 Qué significa en la práctica

1. **Ecuador = primer pack** (`l10n_ec_*`, 48 módulos): SRI 01/03/06/07/08/09,
   retenciones, ATS/formularios, IESS/décimos/utilidades, ARCSA/MAGAP, ANT,
   municipal, RIMPE, LOPDP — todo dentro del pack, citado y verificado.
2. **Otra legislación = un nuevo pack** (`l10n_co_*` Colombia, `l10n_pe_*`…):
   implementa la misma interfaz del pack (documentos, tasas, formularios,
   calendarios, laboral) sin tocar el núcleo ni los módulos funcionales.
   Los módulos funcionales (flotas, manufactura, RRHH) ya vienen con los
   **huecos paramétricos** descubiertos en los benchmarks (calendarios de
   cumplimiento, tablas de recargos, certificados por recurso) poblados por
   el pack.
3. **Validación de nuevo pack:** los criterios de aceptación ISO-EC-13
   (honestidad, fuentes primarias, test por requisito, SLOs) aplican
   idénticos; la matriz de requisitos legales por país se registra en
   `docs/srs/SRS_ERP_REGULATION_MATRIX.md`.
4. **Prueba de la premisa:** cada requisito de los benchmarks está redactado
   como *capacidad* + *parametrización legal*, no como ley embebida. Ej.:
   "calendario de cumplimiento por recurso con alertas" (flotas) es
   genérico; los plazos EC (matrícula anual, RTV 45/30/30, SPPAT) son datos
   del pack.

## 2. Estrategia — el mejor ERP orientado a IA del Ecuador

### 2.1 Por qué IA es decisiva en este mercado (evidencia de los benchmarks)

- Todos los líderes 2026 anuncian IA (Trescloud AI, IKERP, AZUR, Clouget bot,
  Runa, Factorial) — pero **mayormente marketing**; el mercado pide IA que
  *responda de verdad* (quejas: "asistentes que no ayudan").
- Dolores reales donde la IA gana: **costo de producción real** (manufactura),
  **retroactivos y anomalías de nómina** (RRHH), **ETA/riesgo y asignación de
  rutas** (logística — 35 min de respuesta humana hoy), **precios de mercado**
  (Mercado Soma), **ATS vs comprobantes** (34% de sanciones 2024).
- Nuestra posición única: **gateway MCP con 25+ tools idempotentes** — el ERP
  ya es *agentic-ready*: cualquier agente IA (Soma, Voyant, asistentes) opera
  sobre contratos congelados, con `client_ref` y cero duplicados.

### 2.2 Stack IA (decidido)

| Componente | Rol | Regla de honestidad |
|---|---|---|
| **Voyant** (servicio externo de inteligencia de datos) | Precios de mercado (cacao, CBD…), señales de datos | Sin datos = "sin datos suficientes"; recomendación auditable (rango fechas + N transacciones); **nunca sobreescribe el precio del usuario** (O-1) |
| **Recomendador de precios/mercado** | Señal adjunta en Mercado Soma | Ídem; payload congelado (ISO-EC-11 §2.8) |
| **Asistente ERP** (sobre MCP) | Consultas operativas, redacción de borradores, explicación de formularios | **Nunca emite documentos fiscales ni escribe datos medidos**; todo write pasa por tools idempotentes; toda respuesta con fuente |
| **IA logística** | ETA, riesgo, asignación (lado SomaNetworkCore) | Señal, no verdad; la verdad financiera queda en Odoo |
| **IA nómina/RRHH** | Detección de anomalías (retroactivos), matching de candidatos | Alerta al humano; jamás recalcula nómina en silencio |
| **Agentic ops** | Subagentes de coordinación (A2A), verificación por tests | Mismo régimen de honestidad: sin fakes/stubs, fallo ruidoso |

### 2.3 Lo que falta para ser #1 (consolidado de los benchmarks → backlog)

1. **Piso legal 2026** (ISO-EC-14 §3.1): tiempo real SRI, RUC proveedor en
   XML, anulaciones, XML 7 años, recibidos — *sin esto no se vende*.
2. **Nómina + talento unificados** con retroactivos, SST/PEDVAL, archivos
   legales nativos (superar a Nómina360/TEA/Sinergy — ISO-EC-15 A.5).
3. **Manufactura con costo real** (Estado de Costos PCGE/NIC 2, variaciones,
   balanzas, ARCSA/BASC — superar a AS2/SAP B1 — ISO-EC-15 B.6).
4. **Flotas:** motor de cumplimiento (calendario por recurso) + facturación
   transporte 26-00000024/28 + TMS-lite (superar a 4transports/Axentra —
   ISO-EC-15 C.5).
5. **Banca:** generador CM SHORT parametrizado (5 bancos) + cobranzas +
   conciliación (ISO-EC-14 §2.5) — con specs reales, jamás hipótesis.
6. **Pagos:** DeUna QR + PayPhone + gateway (ISO-EC-14 §3.5).
7. **IA:** conectores Voyant + asistente MCP + módulos de señal de §2.2.

## 3. Requisitos verificables

| ID | Requisito | Verificación |
|---|---|---|
| MIG-01 | El núcleo funcional no contiene referencias legales (grep de códigos/tasas fuera de packs) | test de arquitectura |
| MIG-02 | Un segundo pack ficticio de prueba puede poblarse solo con datos+leyes sin tocar el núcleo | test de contrato de pack |
| MIG-03 | Tablas de tasas versionadas por año como datos con vigencia | test de tabla 2026 vs 2025 |
| MIG-04 | Toda ley citada con instrumento primario verificado antes de codificar | revisión documental |
| AI-01 | La IA jamás sobreescribe precio/dato medido; recomendación siempre con fuente (fechas + N) | test de honestidad |
| AI-02 | Sin datos suficientes ⇒ "sin datos suficientes", nunca valor inventado | test |
| AI-03 | Todo write de agente pasa por tools MCP idempotentes (0 duplicados bajo tormenta) | harness de carga |
| AI-04 | Documentos fiscales emitidos solo por el motor fiscal del pack, nunca por IA | test de emisión |

## 4. Estado

Benchmarks **completos y documentados** (banca y mercado 2026 → ISO-EC-14;
RRHH, manufactura, flotas → ISO-EC-15; verticales y plataforma → ISO-EC-11/12).
FREEZE de código vigente: este documento + los benchmarks son la entrada del
RFP (MiMo-SFT, ISO-EC-13) y del plan de implementación posterior.
