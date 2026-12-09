# ISO-EC-12 — SomaLogistics: alcance ERP (Odoo), cadena de frío y contrato de sincronización

| Control del documento | |
|---|---|
| **ID** | ISO-EC-12 |
| **Familia** | E — Plataforma Soma Network |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-08 |
| **Estado** | 📋 DOCUMENTADO — alcance ERP definido; instrumentos legales |
| **Propietario** | Agente Odoo (MiMo-Odoo) · Aprobación: usuario |
| **Registro maestro** | `docs/ISO/README.md` |

**Historial de revisiones:** 1.0 · 2026-12-08 — estado registrado en el Registro Maestro.


**Fecha:** 2026-12-08 · **Versión:** 1.0
**Objetivo:** Congelar el reparto de responsabilidades del Soma Network, el
alcance de los módulos ERP (Odoo) que respaldan la logística bajo legislación
ecuatoriana — incluida la **cadena de frío** — y el contrato de sincronización
que consumen las apps Soma.
**Estado:** 📋 DOCUMENTADO — alcance ERP definido; instrumentos legales
citados con verificación al construir cada law pack.
**Fuente de la decisión:** usuario, 2026-12-08 ("Soma apps are built by the
other agent; your job is to provide Odoo perfect sync and data and modules if
needed — e.g. SomaLogistics will need all the logistics based on ERP modules
and Ecuadorian legislation, as well as cold chain").
**Relacionados:** `11_MERCADO_SOMA_MULTI_VERTICAL.md` (§2.10 SomaLogistics),
`docs/integration/ODOO_FINANCE_POS_CONTRACT.md`, `08_CROP_BENCHMARK_SCOPE_OF_WORK.md`.

---

## 1. Reparto de responsabilidades (CONGELADO por el usuario)

| Capa | Dueño | Contenido |
|---|---|---|
| **Apps Soma** (Flutter, POS, marketplace UI, agentes IA) | **MiMo-SFT** (agente SomaFood) | SomaLogistics app (conductores/transportistas), POS restaurante, UI del mercado, recomendador IA de precios (`apps/ai`) |
| **ERP Odoo + datos + sincronización** | **MiMo-Odoo** (este agente) | Módulos `l10n_ec_*` de logística/frío/legalidad EC, datos maestros, tools MCP, contratos de sincronización, documentos fiscales |

Reglas del seam:
- **Un solo camino de escritura:** las apps escriben a Odoo **solo** por las
  tools MCP congeladas (idempotentes, outbox). Cero escrituras paralelas.
- **Odoo = verdad fiscal y financiera.** La app jamás calcula impuestos ni
  fabrica documentos; los consume.
- **Los datos medidos se guardan como medidos** (temperaturas, POD); las
  banderas nunca reescriben valores.

## 2. Alcance ERP de la logística (módulos)

### 2.1 `l10n_ec_logistics` (nuevo)

- **Costos de entrega/flete** por orden y ruta (costo incorporado al lote
  cuando aplica — costo real por entrega auditable).
- **Liquidación a transportistas/conductores:** contratista → factura /
  liquidación + retenciones según régimen (law pack); empleado → planilla
  IESS con nuestros módulos de nómina (décimos, fondos de reserva).
- **Tarifa de delivery cobrada** = ingreso por servicios (factura 01 + IVA /
  retenciones law pack) — nunca fee sin factura.
- **Margen por entrega** (tarifa − costo) y conciliación contra **guía de
  remisión (06)**.
- **Cumplimiento de transporte (ANT):** matrícula del vehículo, licencia
  profesional tipo E/F del conductor, permiso de operación — registrados como
  datos del recurso, verificables.

### 2.2 `l10n_ec_cold_chain` (nuevo) — cadena de frío

- **Registro de temperatura por envío/lote:** timestamp, temperatura,
  humedad relativa, identificación del sensor/termógrafo, marca de
  calibración, enlace a guía de remisión + lote + comprobante (clave de
  acceso). Lecturas vía tools desde los sensores Soma (`apps/sensors`).
- **Puntos críticos HACCP:** la cadena de frío es un **PCC** — límite crítico
  por producto, monitoreo, registro y **acción correctiva** documentada.
  Límites por producto = datos de configuración citados (law pack / contrato
  del comprador) — **nunca inventados**; distintos productos tienen setpoints
  distintos (no hay una temperatura universal).
- **Banderas de ruptura de cadena:** desviación de temperatura = flag +
  acción correctiva; el valor medido **nunca se reescribe**.
- **POD (prueba de entrega):** temperatura al cargar, durante el trayecto y
  al entregar; instrumento calibrado; registro firmado por quien recibe.
- **Higiene del vehículo:** documento de verificación de limpieza previo al
  embarque + registros de monitoreo de limpieza (disponibles para despachante,
  transportista, destinatario y ARCSA).

### 2.3 Módulos existentes que la logística consume

`l10n_ec_edi`/`l10n_ec_sri` (guía 06, factura 01, notas 08/09),
`l10n_ec_withholding` (retenciones), `l10n_ec_liquidacion_compra` (03),
`l10n_ec_hr_payroll` (conductores empleados), `l10n_ec_pos`,
`l10n_ec_outbox` (idempotencia/colas), `l10n_ec_agro` (lotes, trazabilidad).

## 3. Marco legal de la cadena de frío (fuentes citadas — verificar texto al construir cada law pack)

| Instrumento | Alcance | Fuente |
|---|---|---|
| **ARCSA-DE-2022-016-AKRG** (NTS alimentos procesados), arts. 161–163 | Limpieza/desinfección del vehículo documentada + verificación previa al embarque; registros disponibles a despachante/transportista/destinatario/ARCSA; prohibido transportar personas/animales con alimentos | ARCSA |
| **NTE INEN 2687** | Requisitos de vehículos de transporte de productos alimenticios | INEN |
| **NTE INEN 1338:2012** | Transporte refrigerado (p. ej. 0–4 °C cárnico) | INEN |
| **ARCSA-DE-002-2020-LDCL** (BPADT) | Buenas prácticas de almacenamiento, distribución y transporte de productos farmacéuticos y dispositivos médicos — aplica a cannabis medicinal | ARCSA |
| **Agrocalidad** | Guías de movilización (origen animal/vegetal); BPA de hortalizas (temperatura, humedad relativa, circulación de aire en transporte; prohibido con tóxicos/combustibles); certificación fitosanitaria de exportación (registro operador GUIA + Ventanilla Única + CFE) | Agrocalidad |
| **Permiso de Funcionamiento transporte sanitario** + **NSO** (alimentos procesados) | Habilitación sanitaria del transportista y notificación del producto | ARCSA |
| **HACCP** | Cadena de frío = PCC con límite crítico, monitoreo, registro y acción correctiva; "el dato del viaje" (temperatura al cargar/trayecto/entrega, instrumento calibrado, firma del receptor) | práctica sectorial |
| **ANT** | Matrícula, licencia profesional E/F, permiso de operación de carga | ANT |

Nota de honestidad: instrumentos citados desde fuentes oficiales/sectoriales;
el **texto normativo exacto se verifica en la construcción de cada law pack**
(nunca se codifican artículos de memoria).

## 4. Contrato de sincronización (apps → Odoo, un solo camino)

Nuevas tools MCP (idempotentes por `client_ref`, escalan por lotes, SLO
heredado: p95 ≤ 100 ms, ≥ 500 escrituras/s en lote, 0 duplicados bajo
tormenta de reintentos):

| Tool | Escritura | Campos clave (resumen) |
|---|---|---|
| `record_temperature_log(s)` | `l10n_ec.cold_chain.log` | shipment/envío o `lot_id`, timestamp, temp, humedad, sensor_id, calibrado, `client_ref` |
| `record_delivery` / `record_pod` | entrega + POD | envío, hora entrega, temperatura de entrega, firma/receptor, evidencia, `client_ref` |
| `register_shipment` | envío | guía 06 (serie), ruta/origen/destino, transportista, vehículo, conductor, `client_ref` |

- El recomendador IA **no** escribe a Odoo; solo se muestra en la app.
- Los lotes usan `lot_id` numérico en el camino rápido (mismo patrón que
  `record_lab_analysis`).

### 2.11 Modelo InDriver — PARIDAD COMPLETA (decisión del usuario, 2026-12-08)

**Regla:** el modelo de transporte es **InDriver exactamente** — una copia
completa del modelo en el ERP (Odoo provee su parte total: registro de
conductores, economía del bidding, liquidaciones). No un "estilo inspirado":
paridad funcional.

**Catálogo de features del modelo (adaptación logística; la validación final
de paridad la cierra el RFP de MiMo-SFT):**

| Feature InDriver | Adaptación SomaLogistics | Vive en |
|---|---|---|
| El usuario fija su precio sugerido al pedir el viaje | El comprador/vendedor fija el precio sugerido del envío (combinado con recomendación Voyant, §2.8) | SomaNetworkCore (UX) + registrado en Odoo |
| Los conductores ofertan / contraofertan (bidding) | Transportistas/conductores ofertan por el envío | **SomaNetworkCore (motor en tiempo real)** + resultado registrado en Odoo |
| Comparación de ofertas (precio, rating, ETA, vehículo) | Igual, + capacidad térmica/carga | SomaNetworkCore |
| Aceptación de una oferta → viaje | Aceptación → envío ejecutado; evento financiero | SomaNetworkCore → **Odoo (verdad financiera)** |
| Registro/onboarding de conductores + verificación de documentos (licencia, vehículo, seguro) | Idem + licencia profesional E/F, matrícula, revisión técnica, permiso de operación (ANT) | **Odoo = maestro legal/financiero**; UX de captura en SomaNetworkCore |
| Pago (efectivo/tarjeta/wallet) + comisión por viaje | Idem + liquidación/factura EC (01/03/07) | **Odoo** |
| Wallet del conductor / ganancias / retiros | Liquidación al conductor (retenciones, planilla si empleado) | **Odoo** |
| Tracking en tiempo real, chat, SOS | Idem + temperatura en vivo (cadena de frío) | SomaNetworkCore (sensores → Odoo vía tools) |
| Ratings y reseñas bidireccionales | Idem (calidad del transportista como señal de rankeo) | SomaNetworkCore (financiero en Odoo solo si impacta contratos) |
| Online/offline del conductor, estadísticas de ganancias | Idem | SomaNetworkCore |
| Seguridad: compartir viaje, monitoreo de ruta | Idem para carga | SomaNetworkCore |

**Partición (propuesta de MiMo-Odoo — decisión JUNTA con MiMo-SFT):**
regla: *Odoo = verdad legal/financiera y maestros; SomaNetworkCore =
orquestación en tiempo real, matching/bidding y UX.* Cada oferta aceptada
genera escritura idempotente en Odoo (nunca al revés: el bidding nunca vive
en el ERP porque es estado transaccional en tiempo real). Preguntas de
cierre (S-1…S-3, §6): motor de bidding, onboarding UX vs maestro, mecánica
de retiros/wallet.

## 5. Requisitos verificables

| ID | Requisito | Verificación |
|---|---|---|
| LG-01 | Costo por entrega/ruta registrado y auditable (tarifa − costo = margen) | test de costos |
| LG-02 | Liquidación transportista/conductor con retención correcta (contratista) o planilla IESS (empleado) | tests `l10n_ec_withholding` / nómina |
| LG-03 | Tarifa de delivery facturada como servicio (01 + IVA law pack) | tests de emisión |
| LG-04 | Toda entrega conciliada contra guía de remisión (06) | test de conciliación |
| LG-05 | Datos ANT del vehículo/conductor registrados | test de recurso |
| CC-01 | Registro de temperatura por envío/lote: medido = almacenado, jamás reescrito | test de integridad |
| CC-02 | Límites críticos por producto = configuración citada (law pack/contrato), nunca inventados | test de configuración |
| CC-03 | Ruptura de cadena = flag + acción correctiva documentada; sin reescritura del dato | test de desviación |
| CC-04 | POD con temperatura de entrega + firma del receptor | test de POD |
| CC-05 | Documento de limpieza previo al embarque + monitoreo disponible a las 4 partes (NTS arts. 161–163) | test documental |
| CC-06 | Cadena de frío ligada a trazabilidad (lote + guía + comprobante) | test de cadena |
| SY-01 | Escritura solo por tools MCP idempotentes (0 duplicados bajo tormenta) | harness de carga |

## 6. Decisiones abiertas

| # | Decisión | Opciones |
|---|---|---|
| L-1 | Quién define los setpoints de temperatura por producto | contrato del comprador vs catálogo del mercado vs ambos (combinado, como el precio) |
| L-2 | Cadencia de calibración de sensores/termógrafos | requisito de datos + evidencia de certificado |
| L-3 | Alcance del POD v1 | firma vs firma + foto + temperatura (recomendado: los tres, por el "dato del viaje") |
| L-4 | Modelo de precio del transporte | **CERRADA (2026-12-08): InDriver EXACTO — paridad completa (§2.11).** |
| S-1 | Motor de bidding en tiempo real | propuesto: SomaNetworkCore (resultado → Odoo) — decisión junta con MiMo-SFT |
| S-2 | Onboarding de conductores: UX vs maestro legal | propuesto: UX en SomaNetworkCore, maestro + documentos + verificación de cumplimiento en Odoo |
| S-3 | Wallet/retiros del conductor | propuesto: finanzas en Odoo (liquidación/retenciones), operación de retiro en SomaNetworkCore |
