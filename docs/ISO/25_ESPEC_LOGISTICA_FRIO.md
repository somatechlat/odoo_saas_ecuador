# ISO-EC-25 — Especificación profunda: Logística y Cadena de Frío (`l10n_ec_logistics` / `l10n_ec_wms` / `l10n_ec_cold_chain`)

| Control del documento | |
|---|---|
| **ID** | ISO-EC-25 |
| **Familia** | F — Módulos funcionales |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-09 |
| **Estado** | 📋 DOCUMENTADO — especificación de construcción (FREEZE vigente) |
| **Propietario** | Agente Odoo (MiMo-Odoo) · Aprobación: usuario |
| **Registro maestro** | `docs/ISO/README.md` |

**Requisitos de mercado vinculados (ISO-EC-30):** R-MKT-07 (WMS+aduanas,
guía 06 + DAE Régimen 40), R-MKT-08 (dossier exportación), R-MKT-09 (costos
logísticos por ruta), R-MKT-15 (check de etiquetado INEN en despacho).

**Historial:** 1.0 · 2026-12-09 — creado. **Relacionados:** ISO-EC-12
(SomaLogistics + frío + paridad InDriver §2.11), ISO-EC-17 §6, ISO-EC-18
(WP2), BM-L10N L-01…L-12 / T-01…T-07.

## 1. Objetivo
Envío → entrega → cobro con verdad fiscal EC: guía 06 como compuerta de
despacho en tiempo real, POD con temperatura, finanzas de logística y cadena
de frío auditable (patrón Jarygom). Lado Odoo de la partición S-1…S-3
(tracking en vivo y app del chofer = SomaNetworkCore, lado SFT).

## 2. Modelo de datos
| Modelo | Campos clave | Restricción |
|---|---|---|
| `l10n_ec.wms.wave` | oleada, picking sequence (IA), zona/courier, eficiencia medida | Mejora documentada L-04 |
| `l10n_ec.logistics.shipment` | envío, guía(s) 06, picking origen, destinos, vehículos, estados de viaje | Un picking → N guías (T-04) |
| `l10n_ec.logistics.pod` | firma + foto + timestamp + geo + **temperatura de entrega** | Sin POD válido no hay cierre ni factura |
| `l10n_ec.logistics.cost` | costo flete/entrega por orden/ruta, liquidación transportista (contratista c/retenciones o empleado por planilla), tarifa delivery (ingreso 01+IVA), margen por entrega | Costos conectados a la verdad de costos |
| `l10n_ec.cold_chain.log` | envío/lote, sensor_id, calibración, lectura (inmutable), límite HACCP (dato citado), ruptura flag + acción correctiva | **Dato medido jamás reescrito** (NFR-04) |
| `l10n_ec.cold_chain.haccp_limit` | producto, punto crítico, límite, fuente normativa citada | Datos del pack; nunca inventados |
| `l10n_ec.logistics.3pl_adapter` | transportista, API/archivo, tarifas, etiqueta | Interfaz de adaptador documentada |
| `l10n_ec.logistics.trip_expense` | gasto/factura por viaje (patrón SAFI), comprobante enlazado | Deducible solo si legal (FISC-06) |

## 3. Reglas de negocio
| ID | Regla | Fuente [EC] | Verificación |
|---|---|---|---|
| LOG-01 | La guía 06 en tiempo real **bloquea el despacho** hasta autorizar (conductor+placa decididos en patio; validez 15 días / 24-72h según motivo) | Res. NAC-DGERCGC25-17; Decreto 430 27-30 | test: picking sin guía autorizada no despacha |
| LOG-02 | Multi-destino/multi-vehículo: un picking → N guías; una guía → N vehículos; totales cuadran | BM T-04 | tests T-04 (incluida prueba SRI) |
| LOG-03 | POD = firma + foto + temperatura + geo + timestamp; alimenta la factura; POD faltante ⇒ no cierre | ISO-EC-12 (POD v1) | test de cierre |
| LOG-04 | Ruptura de cadena de frío: flag + acción correctiva; el dato de temperatura queda íntegro y versionado | ISO-EC-12 | test de inmutabilidad |
| LOG-05 | Límites HACCP por producto = datos citados de norma; jamás inventados (sin dato ⇒ "sin límite configurado") | ARCSA/HACCP | test de honestidad |
| LOG-06 | Higiene del vehículo (NTS 161–163) como checklist por viaje `[VERIFY]` | NTS | test de checklist |
| LOG-07 | Tarifa delivery facturada 01+IVA; comisiones del mercado = servicio 01+IVA (usuario paga — O-2 congelado) | ISO-EC-11 | test de factura |
| LOG-08 | Economía InDriver (wallet, bidding, liquidación) registrada al aceptar — el mercado jamás fabrica documentos (matriz 03/01/06/07/08/09) | ISO-EC-11/12 | test de idempotencia |
| LOG-09 | Cross-dock/flow-through y reposición en tránsito (M-09/L-05) | BM | test de flujo |
| LOG-10 | SSCC/empaques jerárquicos (GS1 Ecuador); conteo cíclico ABC | BM L-06/L-10 | test de conteo |

## 4. Flujos
Orden de carga → asignación camión+chofer (compuerta de cumplimiento
FLEET-01) → guía 06 (tiempo real) → despacho → telemetría/temperatura →
POD → factura + costos → liquidación. Recibo → putaway/FEFO → oleada →
cross-dock si aplica.

## 5. Tools MCP
`emit_guia_remision` (A-03), `record_pod`, `record_temperature`,
`track_shipment` (señal), `calculate_logistics_cost`.

## 6. Tests / aceptación
DoD LOG-1 (ISO-EC-18 §10); tests T-04 en pruebas SRI; inmutabilidad de
temperatura; golden files de guía multi-destino; harness de eficiencia de
picking (antes/después documentado, sin reescribir mediciones).

## 7. Honestidad
La partición S-1…S-3 está propuesta pero **sin ACK de MiMo-SFT**; el alcance
de app del chofer/bidding vive del lado SFT. NTS 161–163 y ventanas de
guía `[VERIFY]` contra texto oficial antes de codificar.
