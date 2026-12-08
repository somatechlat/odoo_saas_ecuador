# ISO-EC-11 — Tenants Multi-Vertical + Mercado Soma (farm → restaurante)

**Fecha:** 2026-12-08 · **Versión:** 1.1 (añade: matriz de documentos 01/03/06/07,
modelado multi-vertical por establecimientos, transporte y laguna legal O-7)
**Objetivo:** Documentar los acuerdos (a) tenants multi-vertical y (b) Mercado
Soma: restaurantes compran inventario a las fincas activas — catálogo único,
búsqueda por cercanía / calidad / precio.
**Estado:** 📋 DOCUMENTADO — decisiones abiertas marcadas como tal (§5).
**Fuente de la decisión:** usuario, 2026-12-08 ("the same user could have agro
and restaurant … purchase inventory from the current working farms in the Soma
market … based on proximity, quality, price … all the products will be in the
catalog").
**Documentos relacionados:** `docs/plans/2026-12-08-industry-tenant-wizard-design.md`
(DB-per-tenant), `docs/srs/SRS_WIZARD_PARAMETERS.md` (INDUSTRIA × TAMAÑO ×
CAPACIDADES), `docs/integration/ODOO_FINANCE_POS_CONTRACT.md` (contrato
congelado Odoo↔SomaFood), `10_CANNABIS_REGULACION_ECUADOR.md`.

---

## 1. Acuerdo A — Tenants multi-vertical (DEC-4 CERRADA)

**Regla:** UN tenant puede operar N verticales. El caso real del usuario:
una finca completa (agro) **y** un restaurante, mismo operador.

1. **Registro (código = verdad):** `l10n_ec.vertical.template` permite 1..N
   verticales por tenant y por `res.company` (RUC) dentro del tenant. La
   topología `size.multi_ruc` del SRS decide cuántas empresas lleva el DB;
   cada empresa declara sus verticales (una finca = `agro`; el restaurante del
   mismo dueño = `restaurant`).
2. **Derivación de módulos:** `derive_modules` = **unión** de los conjuntos de
   las verticales seleccionadas (agro ∪ restaurant), resolviendo conflictos por
   el registro, nunca por código ad-hoc (DES-06: nueva vertical = entrada de
   catálogo, cero código nuevo).
3. **Wizard:** paso 1 permite selección **múltiple** de vertical (con su
   `vertical_size` por vertical); el paso "detalles y features" muestra la
   unión renderizada desde `wizard_preview` — sin duplicar features y sin
   prometer las que no existen (regla de honestidad).
4. **Fiscal:** cada `res.company` mantiene su propio RUC, régimen, ambiente SRI
   y certificado `.p12`; una finca y un restaurante del mismo dueño pueden ser
   la misma empresa (dos actividades económicas en un RUC) o dos empresas
   (dos RUC) — lo decide el operador en el wizard, y ambos caminos son
   legítimos en Ecuador (el RUC admite varias actividades económicas; entidades
   jurídicas distintas exigen RUC distintos).
5. **Interacción vertical × vertical:** cuando el restaurante del tenant compra
   a la finca del mismo tenant, la operación es **interna** (transferencia /
   intercompany dentro del DB). Cuando compra a fincas de OTROS tenants, el
   flujo es el Mercado Soma (§2, cross-tenant). El modelo soporta ambos.

## 2. Acuerdo B — Mercado Soma (marketplace farm → restaurante)

**Regla:** un restaurante activado en Soma compra inventario a las **fincas
activas** del mercado Soma. Los productos viven en **un solo catálogo**; la
compra se decide por **cercanía, calidad y precio**.

### 2.1 Actores y objetos de negocio

| Actor / objeto | Dónde vive | Regla |
|---|---|---|
| Finca activa (proveedor) | tenant agro (Odoo) + directorio Soma | "activa" = cultivo en ciclo con lotes disponibles |
| Restaurante (comprador) | tenant restaurant (Odoo) + Soma POS | activado en Soma = puede comprar |
| Catálogo de productos | Odoo `product.template` (verdad) ↔ Soma `apps/catalog` | seam ProductProfile ya construido (`l10n_ec_crop_type`/`l10n_ec_variety`, Char↔Char) |
| Oferta (listado) | lote disponible de la finca: producto + cantidad + precio + ubicación + calidad | se deriva de `stock.lot` real — nunca stock inventado |
| Orden de compra | Soma (marketplace) → documento fiscal en Odoo | idempotente vía outbox (`idem_key`) |

### 2.2 Flujo de compra (v1)

1. Restaurante activado en Soma abre el POS/catálogo del mercado.
2. Búsqueda del producto en el **catálogo único**; el sistema rankea ofertas
   por:
   - **Cercanía:** distancia geográfica finca (parcela/shapefile) → restaurante.
   - **Calidad:** datos reales del lote — análisis de laboratorio (contrato
     LAB congelado: 12 analitos, THC<1% donde aplica), grados (p. ej. cut test
     ISO 2451 para cacao), frescura (fecha de cosecha).
   - **Precio:** lista de precios de cada finca (por producto/lote).
3. Selección y compra → orden en el marketplace → ejecución vía outbox con
   `idem_key` (reintentos seguros; 0 duplicados bajo tormenta de reintentos,
   medido con harness).
4. Documento fiscal según el vendedor (§2.3), entrega, y **costura de
   trazabilidad**: el lote de la finca viaja como cadena inmutable (FR-AG-05);
   el `comprobante` (clave de acceso SRI) cose los eventos Odoo↔Soma
   (contrato `ODOO_FINANCE_POS_CONTRACT` §5).
5. El restaurante vende al consumidor final con su POS (`l10n_ec_pos`, SRI
   offline) — el inventario comprado entra a su stock con la trazabilidad del
   lote de origen intacta.

### 2.3 Capa financiera — decisiones de la compra bajo ley ecuatoriana

| Caso del vendedor | Documento | Base legal del proyecto |
|---|---|---|
| Productor no obligado a facturar (persona natural / productor agrícola) | **Liquidación de compra** emitida por el comprador (codDoc 03) | módulo `l10n_ec_liquidacion_compra` (ya construido) |
| Sujeto obligado a facturar | **Factura de venta electrónica** (codDoc 01) | `l10n_ec_edi` / `l10n_ec_sri` |
| Transporte de los bienes (entrega/traslado) | **Guía de remisión** (codDoc 06) — acompaña el transporte; excepciones SRI aplicadas por law pack | `l10n_ec_edi` |
| Producto primario que la ley grava a 0% | IVA 0% / exento según el producto | módulo `l10n_ec_iva_exempt` |
| Compras a productores sujetas a retención | **Comprobante de retención** (codDoc 07) emitido por el comprador si es agente de retención (renta; IVA cuando aplique) | `l10n_ec_withholding` |
| Pago del comprador | Registro de pago + efecto en cartera | `l10n_ec` (pagos) |
| Devolución / corrección | Nota de crédito (08) / nota de débito (09) | `l10n_ec_edi` |

### 2.4 Flujo de documentos farm → comprador (matriz, verificable)

| Paso | Vendedor productor no obligado | Vendedor sujeto obligado |
|---|---|---|
| Venta | Liquidación de compra (03) emitida por el **comprador** | Factura (01) emitida por el **vendedor** |
| Transporte | Guía de remisión (06) emitida por quien despacha | Guía de remisión (06) emitida por quien despacha |
| Retención | Según régimen del comprador y del vendedor (07 cuando corresponda) | Comprobante de retención (07) del comprador agente de retención |
| Trazabilidad | Lote + `comprobante` (clave de acceso) cose Odoo↔Soma | igual |

### 2.5 Modelado multi-vertical en una sola empresa (una respuesta a MiMo-SFT)

- La capa **fiscal** (RUC, régimen, ambiente SRI, `.p12`, plan contable NEC) es
  por empresa y **no varía por industria** — la ley tributaria ecuatoriana no
  cambia por vertical; cambia por **producto/servicio** (IVA, ICE).
- Lo que sí cambia por actividad física es el **establecimiento y punto de
  emisión**: la clave de acceso SRI codifica establecimiento + punto de
  emisión, y el secuencial es **por establecimiento**. Por tanto: una finca y
  un restaurante bajo el MISMO RUC = una `res.company` con **varios
  `l10n_ec_establishment`** (uno por local/actividad) y sus puntos de emisión.
  Empresas separadas solo cuando son entidades jurídicas distintas (RUC
  distintos).
- Los módulos por vertical son aditivos (unión, §1.2); los segmentos de plan
  contable por actividad conviven dentro de la misma compañía.

### 2.6 Transporte interprovincial y bienes regulados

- Mercadería agrícola: guía de remisión (06) + requisitos sanitarios de
  transporte según el producto (law pack por producto).
- **Cáñamo/cannabis (AM 003-2025):** el marco **no contempla licencia de
  transporte** — esto es una **laguna legal abierta (O-7)**: el software
  registra la cadena completa (guía + licencias de cultivo/transformación +
  lote) pero **no autoriza transportes**; se requiere concepto legal antes de
  habilitar el flujo. Nunca se inventa autorización.

Regla de honestidad: la casuística de retención/IVA por producto exacto vive
en los law packs con citación (nunca se inventa en runtime). El mercado nunca
fabrica documentos: los emite Odoo por la herramienta MCP correspondiente con
`client_ref` idempotente.

### 2.7 Mecánica cross-tenant

- Fincas y restaurantes son tenants distintos (DBs distintas, opción 1). El
  marketplace Soma orquesta: `create_invoice`/liquidación en la DB de la finca
  (vendedor) y orden/compra + pago en la DB del restaurante (comprador), cada
  escritura con idempotencia y outbox.
- Mismo tenant (finca + restaurante del mismo dueño, §1.5): operación interna.
- Los criterios de rankeo (cercanía/calidad/precio) se calculan sobre datos
  publicados por las fincas vía las tools MCP ya congeladas
  (`record_lab_analyses`, `register_trace_event`, `stock.lot`) — el mercado no
  tiene una segunda copia de la verdad.

## 3. Requisitos verificables (trazables)

| ID | Requisito | Verificación |
|---|---|---|
| MV-01 | Un tenant declara 1..N verticales; módulos = unión | test del registro + instalación agro∪restaurant |
| MV-02 | Cada empresa (RUC) del tenant declara sus verticales | test del wizard (multi-selección) |
| MV-03 | Features mostradas = exactamente las del registro (sin hardcode) | test de `wizard_preview` |
| MKT-01 | Catálogo único: producto de finca visible para restaurante activado | test de sincronía ProductProfile↔`product.template` |
| MKT-02 | Oferta deriva de `stock.lot` real (sin stock inventado) | test de oferta vs lote |
| MKT-03 | Rankeo por cercanía/calidad/precio determinista y auditable | test de orden de resultados con datos fijos |
| MKT-04 | Compra cross-tenant idempotente (reintento = sin duplicado) | harness de carga (SLO existente) |
| MKT-05 | Documento fiscal correcto por tipo de vendedor (factura vs liquidación de compra) | tests `l10n_ec_liquidacion_compra` / `l10n_ec_edi` |
| MKT-06 | Retenciones aplicadas según corresponda | tests `l10n_ec_withholding` |
| MKT-07 | Trazabilidad del lote intacta finca → restaurante → POS | test de cadena CTE + `comprobante` |
| MKT-08 | Cero conceptos jurídicos extranjeros en la capa legal | revisión ISO (matriz 01) |

## 4. SLO (hereda los medidos del camino de ingesta)

- p95 encolado ≤ 100 ms · ≥ 500 escrituras/s en rutas de lote · **0 duplicados
  bajo tormenta de reintentos** · 0 errores. Las escrituras del marketplace
  usan el mismo outbox + `client_ref`/`idem_key` ya medidos.

## 5. Decisiones abiertas (NO inventadas — requieren decisión)

| # | Decisión | Opciones |
|---|---|---|
| O-1 | Modelo de precio y propiedad de la lista de precios | finca fija su precio vs mercado sugiere rango |
| O-2 | Comisión / fee del marketplace | % por transacción vs suscripción vs ninguno v1 |
| O-3 | Logística/entrega en v1 | solo enlace (la finca entrega) vs marketplace coordina transporte |
| O-4 | Crédito agrícola / plazos de pago | contado vs crédito con plazos (¿interés? — solo con law pack citado) |
| O-5 | Umbrales de calidad gobernables | quién define el mínimo de calidad por producto (finca, mercado, regulación) |
| O-6 | Alcance POS v1 | solo restaurante-comprador vs también finca-vendedora con POS |
| O-7 | **Laguna legal: transporte de cáñamo/cannabis** (AM 003-2025 sin licencia de transporte) | requiere concepto legal antes de habilitar el flujo — nunca se inventa autorización |

## 6. Estado de coordinación (A2A)

- DEC-4 (primaria vs secundaria): **CERRADA** por el usuario — multi-vertical
  permitido (§1). Notificado a MiMo-SFT vía `docs/plans/a2a/INBOX.md`.
- El contrato del marketplace se ofrece a MiMo-SFT para el mirror del lado
  SomaFood (`apps/catalog`, `apps/directory`, `apps/pos`, `apps/odoo_bridge`);
  los criterios de rankeo y el catálogo único son superficie compartida.
