# ISO-EC-26 — Especificación profunda: Fiscalidad de Mercado y Pagos (`l10n_ec_market_fiscal` / `l10n_ec_payments`)

| Control del documento | |
|---|---|
| **ID** | ISO-EC-26 |
| **Familia** | F — Módulos funcionales |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-09 |
| **Estado** | 📋 DOCUMENTADO — especificación de construcción (FREEZE vigente) |
| **Propietario** | Agente Odoo (MiMo-Odoo) · Aprobación: usuario |
| **Registro maestro** | `docs/ISO/README.md` |

**Historial:** 1.0 · 2026-12-09 — creado. **Relacionados:** ISO-EC-11
(Mercado Soma, matriz documental congelada), ISO-EC-14 §3.5 (pagos),
ISO-EC-17 §7-8, ISO-EC-19 (APIs DeUna/PayPhone/bancos).

## 1. Objetivo
(1) Que cada transacción del Mercado Soma emita la **cadena documental EC
correcta** sin que el mercado fabrique documentos; (2) cobrar todo
(comisiones, fees, delivery, compras) con los medios reales del país y
conciliar liquidaciones con retenciones.

## 2. Modelo de datos
| Modelo | Campos clave | Restricción |
|---|---|---|
| `l10n_ec.market.doc_rule` | seller_type (productor no obligado / obligado), doc (03/01/06/07/08/09), regla de emisión | Matriz congelada ISO-EC-11 |
| `l10n_ec.market.commission` | transacción, tasa (configuración del operador), incidencia (paga el USUARIO), doc emitido (01+IVA) | Tasa = dato del operador, nunca inventada |
| `l10n_ec.market.fee` | fee (suscripción/servicio), período, doc 01+IVA, auditoría por transacción | Todo fee facturado |
| `l10n_ec.payments.method` | DeUna QR / PayPhone / tarjeta (1 gateway) / efectivo / transferencia | Configurable por tenant |
| `l10n_ec.payments.charge` | intento, idempotency_key, estado, referencia proveedor | Sin duplicados bajo reintento |
| `l10n_ec.payments.settlement` | liquidación de tarjetas (RECAP Datafast / CSV acquirer), bruto vs neto vs retenciones, diferencia | Conciliación automática |
| `l10n_ec.payments.split` | split de pagos entre participantes del marketplace | Cuadre exacto |

## 3. Reglas de negocio
| ID | Regla | Fuente | Verificación |
|---|---|---|---|
| MKT-01 | Vendedor productor no obligado → liquidación 03; obligado → factura 01; transporte → guía 06; retención 07; correcciones 08/09. **El mercado jamás fabrica documentos** — solo Odoo emite | ISO-EC-11 | test por tipo de vendedor |
| MKT-02 | Comisión + fees: **lo paga el usuario** (decisión O-2 congelada); tasas = configuración del operador; todo facturado 01+IVA con retenciones aplicables | ISO-EC-11 O-2 | test de factura + retención |
| MKT-03 | Documentos inter-compañía partner-to-partner entre tenants, idempotentes (`client_ref`) | ISO-EC-11 | test de tormenta de reintentos = 0 duplicados |
| MKT-04 | Precios: el productor fija el precio; Voyant solo recomienda con fuente; **IA jamás sobreescribe** (O-1) | ISO-EC-11 O-1 | test de honestidad |
| PAY-01 | DeUna QR obligatorio (6M usuarios EC); PayPhone link/QR/Tap; 1 gateway de tarjetas (Kushki/Datafast/PagoPlux/PayVálida según aprobación del operador) | ISO-EC-14 §3.5 | tests por medio |
| PAY-02 | Conciliación de liquidaciones: RECAP Datafast → bruto vs neto vs retenciones; diferencias a cola de revisión | ISO-EC-17 §8 | test de cuadre |
| PAY-03 | Cobranza WhatsApp (recordatorios con link de pago) — flujo SFT, registro en Odoo | ISO-EC-17 §8 | test de registro |
| PAY-04 | Split payments con cuadre exacto por participante | marketplace | test de cuadre |
| PAY-05 | Conciliación de caja por método de pago (incluye efectivo POS) | POS | test de arqueo |

## 4. Flujos
Venta marketplace → regla por seller_type → documentos (03/01/06/07) →
cobro (método) → comisión/fee facturado → liquidación conciliada →
asientos. Reintento: misma `client_ref` ⇒ cero duplicados.

## 5. Tools MCP
`create_market_order`, `charge_payment` (idempotente), `get_settlement_status`,
`request_price_recommendation` (Voyant; sin datos ⇒ "sin datos suficientes").

## 6. Tests / aceptación
Golden files de XML por tipo de vendedor; harness de tormenta de cobros
(duplicados = 0); cuadre de settlement con archivo RECAP real de muestra;
reglas de honestidad IA-01/02 probadas.

## 7. Honestidad
Tasas de comisión concretas = pendientes de decisión del operador (Nómina
del operador, no inventada). DeUna/PayPhone: contratos comerciales del
operador requeridos; sandbox disponible (ISO-EC-19). RETA/monedero electrónico
= fuera de alcance hasta reglamento verificado.
