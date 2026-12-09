# ISO-EC-08 — Crop-Type Benchmark & Scope of Work

| Control del documento | |
|---|---|
| **ID** | ISO-EC-08 |
| **Familia** | C — Benchmarks e investigación |
| **Versión** | 1.0 |
| **Fecha** | 2026-12-07 |
| **Estado** | 📋 DOCUMENTACIÓN — NO CODIFICAR HASTA APROBACIÓN |
| **Propietario** | Agente Odoo (MiMo-Odoo) · Aprobación: usuario |
| **Registro maestro** | `docs/ISO/README.md` |

**Historial de revisiones:** 1.0 · 2026-12-07 — estado registrado en el Registro Maestro.


**Fecha:** 2026-12-07 · **Versión:** 1.0
**Objetivo:** Benchmark real por tipo de cultivo + Scope of Work aprobado antes de codificar
**Estado:** 📋 DOCUMENTACIÓN — NO CODIFICAR HASTA APROBACIÓN

---

## REFERENCIAS INVESTIGADAS

| # | Referencia | Tipo | URL | Aporta |
|---|-----------|------|-----|--------|
| R1 | FertiGlobal Banana Program | Crop Management Program (CMP) | fertiglobal.com/cmp/banana-program/ | Manejo por etapas fenológicas, 8 tecnologías de nutrición/bioactivación, programa agronómico por cultivo |
| R2 | CacaoX App | Smart Cacao Farm Management | cacaox.app | QR por árbol, tracking de cosechas (mazorcas), analytics por variedad, offline, moon phases, alertas |
| R3 | FoodReady Coffee Guide | Benchmark 8 software coffee inventory | foodready.ai/guides/best-coffee-inventory-management-software/ | Lot traceability, roasting shrinkage 12-20%, HACCP/SQF/BRC, FIFO/FEFO, landed costs, BOM, mock recall <30min |
| R4 | Symphony Plantation AI | Coffee Plantation ERP | symphonyplantation.ai/solutions/coffee-plantation-erp/ | Estate/block management, registros BKM de campo (labor + materiales), cosecha + compra a pequeños productores (cereza/grano verde), procesamiento natural/lavado/honey (humedad, pérdida de peso, rendimiento), trazabilidad EUDR (GPS de parcelas, balance de masa), pesaje/calidad (descuentos, grading), recolección selectiva de cereza roja por bloque, monitoreo de plagas/enfermedades (broca, roya), vivero/semilleros, manejo de sombra, contratos de venta + exportación multi-moneda |
| R5 | App do Cacau (Cocoa App) | Diagnóstico IA de fitosanidad del cacao (WhatsApp) | appdocacau.org | Catálogo estructurado de fitosanidad del cacao: **8 enfermedades** (monilíase/frosty pod rot *Moniliophthora roreri*, vassoura-de-bruxa/escoba de bruja, podridão-parda/negra *Phytophthora*, mal-do-facão *Ceratocystis*, ojo de hoja), **11 plagas** (Monalonion, barrenadores, cochinillas) y **deficiencias nutricionales** (K, etc.). Triaje por foto/síntomas → diagnóstico preliminar → recomendación de manejo. Referencia AGROnómica (no jurídica): UESC/CEPLAC/Wageningen; patologías del cacao aplicables a Ecuador |
| R6 | Software líder mundial de cultivo de cannabis (Metrc, BioTrack/Alleaves, Canix, Flourish, Distru) | Seed-to-sale / cannabis cultivation ERP | softwareconnect.com/roundups/best-seed-to-sale-software · flourishsoftware.com · canix.com · biotrack.com | Proceso de clase mundial para cannabis/cáñamo: tags + genealogía madre→clon, fases de crecimiento custom, salas/lotes, cosecha húmeda/seca + merma, conversiones (flor→extracto→derivado, BOMs), etiquetado QR con metadatos, manifiestos de transporte, cadena de custodia + recall, reportes de cumplimiento, COGS/forecasting. **Solo diseño de proceso (nunca conceptos jurídicos)** — cruzado con la cadena legal del AM 003-2025 en `10_CANNABIS_REGULACION_ECUADOR.md` |

---

## PARTE 1 — BENCHMARK: BANANO (R1: FertiGlobal CMP + las 10 plataformas líderes mundiales de administración bananera)

### 1.1 Panorama del software líder mundial de banano

> **Decisión del proyecto:** benchmarkear contra **lo mejor del mundo**, no una sola
> referencia. A continuación las plataformas que definen el estado del arte en
> producción/exportación de banano (2024-2026), con lo que aporta cada una.

| # | Software / plataforma | Origen | Qué es | Punto fuerte que adoptamos |
|---|----------------------|--------|--------|----------------------------|
| **R1.1** | **FARMS / FARMS Digital** (Compagnie Fruitière) | Francia — **opera en Ecuador** | Software bananero propio del mayor productor europeo de banano (Fairtrade), hoy comercializado como empresa independiente (FARMS Digital, Aix-en-Provence) | **El benchmark bananero #1 del mundo**: ciclo completo racimo flor→pallet, geolocalización de datos a 1 m, perfil de racimo en empacadora, 25 millones de racimos/año (2024), 2.750 terminales en 4 países (Camerún, Costa de Marfil, Ghana, **Ecuador**), 100M operaciones/año |
| **R1.2** | **BanaNext** | Vietnam | Framework de producción estandarizada para exportadores Cavendish | **9 etapas de crecimiento** como blueprint de producción; forecasting **9–15 semanas** (horizonte de contratos y reserva de contenedores); RBAC; trazabilidad por lote lista para auditoría de compradores internacionales |
| **R1.3** | **FarmERP** (Shivrai Technologies) | India / global | Agriculture ERP (finca, packhouse, exportación) — 680+ despliegues, 1,2M acres | Caso bananero real (Annual Report 2023): exportador 35.000 t/año África→Europa, 800 ha — **código/sticker único + timestamp por etapa** (empaque de caja, composición de pallet, carga de contenedor, despacho, entrega), tracking de contenedor en tiempo real puerto→destino, contratos de productores, planificación anual de ventas |
| **R1.4** | **XASS / Agrosoft LATAM** | LATAM (contexto Ecuador) | ERP bananero regional: producción, pesaje, contabilidad, nómina, exportación | Cadena **enfunde→contenedor**; **Pesadata** (pesaje automatizado de racimos/bandejas/cajas, inventario de racimos por lote, avance de empacadora, mermas visibles); costo real por caja/ha/lote; nómina agrícola; trazabilidad digital con geocercas, fotos en vivo y usuarios autorizados |
| **R1.5** | **Cropin** | India / global | Plataforma satélite + IA (Grow / Connect / Trace) | Geotag de parcelas, detección de cultivo, alertas de plagas/enfermedades, adhesión a *package-of-practices*, pronóstico de rendimiento, trazabilidad seed-to-shelf (RootTrace), monitoreo de créditos de carbono |
| **R1.6** | **AGRIVI** | Croacia / global | Farm task management (n.º 1 plantation mgmt, WorldMetrics 2026) | Scouting → *tasking* atado a la línea de tiempo por parcela; registros de campo consistentes por lote |
| **R1.7** | **SAP Rural Sourcing Management** | Alemania | Sourcing rural empresarial | Trazabilidad de origen *audit-grade* para procurement de materias primas |
| **R1.8** | **Farmsoft Banana Packing** | — | Packhouse puro | Lavado, tratamiento, selección y empaque con **tally por cada cambio de estado** (ninguna merma invisible), inventario de bodega, contenedores, análisis post-venta |
| **R1.9** | **XportPlan** | LATAM | Cumplimiento de exportación de fruta | **Partner GlobalG.A.P.** (validez automática de certificados), plagas cuarentenarias **por mercado destino**, tratamientos pre-embarque, descalificación automática de campos, **comparación de LMR/MRL por mercado**, registro de aplicaciones con firma del productor, vista de destinos habilitados/bloqueados por productor-especie |
| **R1.10** | **Itern Systems — Agri Export Management** | África | Exportación: granja→comprador (offline) | **SSCC por pallet**, mass balance por lote/temporada/certificado, diario de aplicaciones por bloque (ingrediente activo, dosis), registro de certificados con alertas de vencimiento, **registro de remediación de trabajo infantil + age check**, cadena de frío (temperatura/tiempo por pallet y contenedor), demoras/estadías, doc pack de exportación (packing list, factura, solicitud fitosanitaria, certificado de origen), **bloqueo de despacho hasta adjuntar docs**, recall en 1 clic |
| **R1.11** | **Plataformas de certificación** (los "entes" con los que el software se conecta): **GLOBALG.A.P.** (lista pública de FMS aprobados + add-on IDA), **Rainforest Alliance MultiTrace** (registro transaccional de banano/plátano certificado), **HortiNet/APEDA** (India — sistema **estatal** de certificación y trazabilidad de banano y fruta de exportación: registro de fincas, monitoreo de residuos, laboratorios, forward/backward trace) | — | Infraestructura de cumplimiento | Nuestro módulo debe poder **reportar a estos formatos** (MultiTrace, GlobalG.A.P. IDA, certificados con vencimiento). El analogo estatal ecuatoriano (MAG/AGROCALIDAD + buscador de licenciatarios) ya está cubierto en `l10n_ec_crop_compliance` |

**FertiGlobal CMP (R1 — referencia agronómica complementaria):** programa por etapas
fenológicas con 8 tecnologías de nutrición/bioactivación (EnNuVi, FOLIFLO, FOLISTIM,
FOLIAREL, ACES, FOLIMAC, FOLIKEL, FOLIEASE), recomendación por geografía/suelo/clima.
Su valor: el **plan de fertilización por etapa fenológica** que complementa el
proceso operativo de las plataformas anteriores.

#### 1.1.1 Deep-dive: FARMS (Compagnie Fruitière) — el estándar de facto bananero
- **Por qué importa:** diseñado *por bananeros, para bananeros* (no por vendors
  generalistas). Desplegado en **14.000+ ha**; en 2024 procesó **25 millones de
  racimos** con 2.750 terminales móviles (Famoco) — incluye **Ecuador**.
- **Ciclo del racimo:** identifica cada racimo **de la flor al pallet**; cada dato
  geolocalizado con precisión de 1 metro; parcelas y sub-parcelas (intra-parcela)
  historizadas en mapas compartidos con cartografía por dron.
- **Campo:** marcar/mapear/tratar cada planta débil o enferma; dietas de nutrición
  y zonas de infestación geolocalizadas y monitoreadas; seguimiento de plantas no
  productivas hasta su recuperación; horas y desempeño de trabajadores.
- **Empacadora:** al llegar, se registra un **"perfil" por racimo** — tamaño, número
  de manos, motivos de rechazo, presencia de cochinilla — luego pesaje y encajado;
  datos de pallet al salir de bodega; monitoreo de centros de maduración.
- **Integración plug & play:** estaciones meteorológicas, riego, básculas,
  trazabilidad, BI, **nómina**.
- **Pronóstico:** soluciones de pronóstico de producción para empresas exportadoras
  (reserva de contenedores); apoya cumplimiento Fair Trade y otras certificaciones.

#### 1.1.2 Deep-dive: BanaNext — el framework de producción exportadora
- **9 etapas de crecimiento del banano** como blueprint de producción maestro.
- **Catálogo maestro de tareas e insumos** referenciado en toda la plantación.
- **Plot & lifecycle tracking:** etapa de crecimiento **automática por lote** (sin
  depender de memoria humana).
- **Production logs** móviles (Team Lead → aprobación Supervisor) que **descuentan
  inventario automáticamente** al aprobarse y actualizan el output de cada jornalero.
- **Forecasting 9–15 semanas** — el horizonte real de negociación de contratos,
  reserva de contenedores y programa de exportación.
- **Export audit-ready:** prácticas registradas por parcela individual, conforme a
  estándares exigentes de compradores internacionales.

#### 1.1.3 Deep-dive: XportPlan + Itern — el cumprimiento de exportación (lo que auditoría exige)
- **Certificaciones:** GlobalG.A.P. (estado automático del certificado), BRC, HACCP,
  Rainforest, SMETA, FSMA, USDA Organic — con alertas de vencimiento y renovación.
- **Fitosanitario:** plagas cuarentenarias **por país de destino**, tratamientos
  pre-embarque, descalificación automática de campos.
- **LMR/MRL:** resultados de laboratorio comparados **automáticamente contra las
  restricciones de cada mercado**; vista de destinos abiertos/bloqueados por
  productor-especie con el motivo.
- **Cadena de custodia (Itern):** lote con merge/split e historial completo hacia
  fincas y entregas; mass balance (certified in/out); trazabilidad 1 clic
  embarque→pallet→caja→finca→aplicaciones→recibos; recall e interceptación.

### 1.2 Proceso canónico mundial del banano (sintetizado de los 10 líderes)

```
SIEMBRA / RENOVACIÓN ─→ DESARROLLO (hasta 9 etapas fenológicas) ─→ ENFUNDE ─→ FLORACIÓN / LLENADO ─→ COSECHA
 │ variedad, densidad       │ labores por etapa, fertilización         │ fecha, lote,     │              │ edad, peso, calidad del
 │ GPS parcela              │ monitoreo plagas (Sigatoka, Moko,        │ responsable      │              │ racimo
 │                          │ nemátodos), marcar plantas débiles       │                  │              │
 ▼                          ▼                                          ▼                  ▼              ▼
EMPACADORA (recepción del racimo → "perfil": manos, tamaño, cochina, motivos de rechazo)
→ DESMANE / LAVADO / SELECCIÓN / EMBOLSE / PESAJE (cajas, mermas por cambio de estado)
→ PALLET (ID único SSCC) → CONTENEDOR (frío, GPS, tiempo en cámara) → TRANSPORTE → DESTINO / MADURACIÓN → VENTA
```

**Capas transversales (todas exigidas por los líderes):**
1. **Pronóstico de cosecha 9–15 semanas** (contratos, reserva de contenedores).
2. **Mano de obra:** jornales, output por trabajador por operación aprobada, nómina.
3. **Costos reales:** por caja, por hectárea, por lote, por período (contabilidad unida a producción).
4. **Certificaciones + cumplimiento:** GlobalG.A.P./GRASP, Rainforest Alliance (MultiTrace), SMETA, BRC, HACCP — con vencimientos, no-conformidades y acciones correctivas.
5. **Mercados destino:** LMR/MRL por mercado, plagas cuarentenarias, tratamientos pre-embarque, descalificación de campos.
6. **Trazabilidad total + recall:** caja→pallet→contenedor→racimo→lote→finca.
7. **Nota EUDR:** el banano/plátano **NO está en el Anexo I del EUDR** (cacao, café, soya, palma, caucho, madera, ganado), pero los compradores internacionales (Dole, Chiquita, Del Monte) exigen políticas *deforestation-free* y RA; el módulo debe poder emitir el evidenciado de origen.

**Ancla ecuatoriana (Dole Ecuador):** GlobalG.A.P. en plantaciones propias
(Banaloli, María José, Elba, Lola), Rainforest Alliance, Primus Labs GMP, AWS
(Alliance for Water Stewardship), Chain of Custody (CoC) — la documentación que
auditoría e importadores piden hoy.

### 1.3 Gap analysis: lo que necesitamos en Odoo vs. los líderes mundiales

| Feature (líder mundial) | Estado actual Odoo | Gap | Prioridad |
|------------------------|--------------------|-----|-----------|
| Manejo por etapa fenológica del banano (hasta 9 etapas — BanaNext/FARMS) | 🟠 `growth.stage` creado (siembra→cosecha) | Ampliar a catálogo completo de 9 etapas + auto-tracking por lote | P0 |
| Plan de fertilización por etapa (FertiGlobal) | ❌ No existe | **CRÍTICO** | P0 |
| Registro de aplicaciones (producto ARCSA, dosis, fecha, intervalo seguridad, firma responsable — XportPlan/Itern) | 🟠 `banana.treatment` creado | Añadir firma/digital signature + lista de insumos aprobados por mercado | P1 |
| **Enfunde** (fecha, lote, responsable — XASS) | ❌ No existe | **ALTO** | P1 |
| **Perfil de racimo en empacadora** (manos, tamaño, cochinilla, rechazos — FARMS) | ❌ No existe | **ALTO** | P1 |
| Pesaje automatizado racimos/bandejas/cajas + mermas por cambio de estado (Pesadata/Farmsoft) | ❌ No existe | **ALTO** | P1 |
| Pallet SSCC + carga de contenedor + tracking marítimo (Itern/FarmERP) | ❌ No existe | **ALTO** | P1 |
| **Pronóstico de cosecha 9–15 semanas** (BanaNext) | ❌ No existe | **ALTO** | P1 |
| Costos reales por caja/ha/lote conectados a contabilidad (XASS) | 🟠 `banana.cost`/`yield` especificados | Implementar cálculo real por lote | P1 |
| Certificaciones GlobalG.A.P./RA/SMETA/BRC con vencimiento + NC/AC (XportPlan/Itern) | 🟠 `l10n_ec_crop_compliance` cubre ARCSA/MAGAP/MAATE | Extender a certificaciones internacionales + MultiTrace | P1 |
| LMR/MRL por mercado destino + descalificación de campos (XportPlan) | ❌ No existe | **ALTO** | P1 |
| Trazabilidad caja→pallet→contenedor→racimo→finca + recall (todos) | 🟠 `batch_code` en harvest | Cadena completa de custodia | P1 |
| Monitoreo de plagas/enfermedades + marcar plantas (Sigatoka, Moko, Nemátodos — FARMS/Cropin) | 🟠 `banana.pest` creado | Alertas + mapa de plantas marcadas | P1 |
| Registro de suelo/análisis foliar | ❌ No existe | MEDIO | P2 |
| Remediación trabajo infantil + age check (Itern/Fairtrade) | ❌ (laboral: `l10n_ec_hr_*` tiene base) | Módulo de evidencia social de campo | P2 |
| Monitoreo de carbono/agua (Cropin/AWS) | ❌ No existe | MEDIO | P2 |

### 1.3 Especificación funcional — Módulo Banano (`l10n_ec_banana`)

**Modelos requeridos:**

```
l10n_ec.banana.plot          — Lote/plantación (ha, variedad, fecha siembra, densidad)
l10n_ec.banana.plant         — Matriz individual (o fila), estado fenológico
l10n_ec.banana.growth.stage  — Catálogo etapas: siembra, desarrollo, floración, llenado, cosecha
l10n_ec.banana.treatment     — Aplicaciones (producto ARCSA, dosis, fecha, intervalo seguridad, responsable)
l10n_ec.banana.harvest       — Corte (fecha, racimos, peso racimo, clasificación, destino)
l10n_ec.banana.pest          — Monitoreo plagas/enfermedades (tipo, severidad, área afectada, tratamiento)
l10n_ec.banana.cost          — Costos por operación (fertilización, deshije, control, corte, empaque)
l10n_ec.banana.yield         — Rendimiento por lote/periodo (racimos/ha, kg/ha, USD/ha)
```

**Conexiones obligatorias (por ley y funcionalidad):**
- `l10n_ec_magap` → registro de productor, BPA, trazabilidad de lote
- `l10n_ec_arcsa` → registro sanitario de productos fitosanitarios
- `l10n_ec_environmental` → registro de residuos de envases de agroquímicos
- `l10n_ec_stock` → inventario de productos (racimos, cajas, kg)
- `l10n_ec_hr_payroll` → mano de obra por operación (costo laboral/ha)
- `account.move` → costos contables por lote

**Fórmulas legales/agronómicas:**
- Rendimiento = racimos_totales / hectáreas
- Costo/ha = Σ(operaciones) / hectáreas
- Margen/ha = ingreso_cosecha - costo/ha
- Días ciclo = fecha_cosecha - fecha_siembra (típico 300-365 días)
- Densidad = plantas / hectárea (típico 1,600-2,500 plantas/ha)
- Intervalo seguridad = días mínimos entre aplicación y corte (según producto ARCSA)

---

## PARTE 2 — BENCHMARK: CACAO (R2: CacaoX App + las 20+ plataformas líderes mundiales de cacao)

### 2.1 Panorama del software líder mundial de cacao

> Benchmarkear contra **lo mejor del mundo**: los sistemas de los grandes
> procesadores/traders (que definen el estándar de trazabilidad real), las
> plataformas independientes de trazabilidad/EUDR, y el proceso de calidad
> post-cosecha (fermentación/secado/cut test) que Odoo debe modelar.

#### 2.1.1 Sistemas de los grandes traders/procesadores (los que mueven el mercado)

| Empresa | Plataforma | Punto fuerte |
|---------|-----------|--------------|
| **Olam / ofi** | **AtSource** + **OFIS** (Olam Farmer Information System) | 100% trazabilidad de su cadena directa (2020, ~12% del cacao mundial); 79% de fincas con polígono mapeado; Cocoa Compass; monitoreo y remediación de deforestación; CLMRS (trabajo infantil); Farmer Income Tool |
| **Barry Callebaut** | **Katchilè** (con SAP) + **código de barra por bolsa** (Ghana, todo el sourcing directo) | 1,5M fincas mapeadas (2024/25); *transparency level 4b* (coordenadas/polígonos de parcela, polígono obligatorio >4 ha); **modelo de control de rendimiento**: banderas automáticas cuando el volumen entregado supera el esperado por parcela (tamaño de finca, edad de árboles, condiciones agroecológicas) → **anti-infiltración de cacao no trazable**; 100% deforestation-free GH/CI |
| **Cargill** | **CocoaWise** (eFinance, ProFarm, ProCoop) + Harvest + **Farmforce** + **Meridia** + **Satelligence** | 100% polígonos en cadena directa CI/GH; **barcode por entrega → parcela**; verificación continua de geodata y legalidad de tierra (Meridia); monitoreo satelital casi-tiempo-real de deforestación (Satelligence + Global Forest Watch + mapas oficiales) |
| **ECOM** | SMS (Sustainability Management Services) | Desarrollo interno |
| **SUCDEN** | Responsible Cocoa Platform + **Sourcemap** | — |
| **Touton / ETG-Beyond Beans** | **Mergdata (Farmerline)** | — |
| **Cémoi** | **MINKA (Ecotierra)** | — |
| **Tony's Chocolonely** | Bean Tracker | — |
| **Puratos** | Cacao-Trace | — |
| **ICE** | ICE Commodity Traceability (ICE CoT) | — |

#### 2.1.2 Plataformas independientes de trazabilidad / EUDR (benchmark Nitidæ: 34 evaluadas → 21; WUR: 42 herramientas en 7 categorías)

| Plataforma | Qué hace | Dato duro |
|-----------|----------|-----------|
| **Koltiva (KoltiTrace / CocoaTrace)** | First-mile: registro y mapeo GPS/**polígono** offline de productores y parcelas, transacciones con acopiadores, **segregación por nivel de distribuidor** (tagging + capacitación), KoltiVerify (chequeo de datos), DDS semiautomáticas a TRACES, **KoltiSkills**: agentes de campo que capacitan a productores en riesgo (evita excluir smallholders), piloto de IA para detectar anomalías (AI Singapore/SUGATA, feb-2026) | ~2M productores registrados, 94 países, 68 cultivos |
| **TraceX** | Onboarding de proveedores/cooperativas, validación de **GeoJSON/KML**, screening de deforestación vs **cut-off 31-dic-2020**, procurement→agregación→lotes→procesamiento con reconciliación de cantidades, DDS, evidencia de debida diligencia | Caso Nigeria: 5.000–8.000 productores conectados a exportación; ISO 27001, SOC 1/2; metodología EUDR validada por Maruszkin Law Firm |
| **Sourcemap** | Mapa de cadena multi-tier, filing de EUDR a **EU TRACES** en vivo + integración ERP | 250 marcas, 6M+ proveedores; recomendado por el **protocolo EUDR de la European Cocoa Association** (sept-2025) |
| **Meridia (Verify)** | Verificación de calidad de geodata de fincas + legalidad de tierra | Partner de Cargill |
| **SourceTrace (DATAGREEN)** | Datos de finca, certificaciones, procurement, almacenes, logística, farm-to-retail | 37 países, ISO 27001 |
| **Farmforce** | First-mile + **CLMRS** (monitoreo y remediación de trabajo infantil) + EUDR smallholders | Usado por Cargill (Camerún) |
| **Farmerline / Mergdata** | Captura de datos first-mile (móvil) | Partner de Touton, ETG |
| **BanQu · Bext360 · Farmer Connect · INATrace (open source, QR al consumidor) · seedtrace · Trusty · Beyco · Plant-for-the-Planet Tracer** | Trazabilidad blockchain/SaaS finca→consumidor | Categoría "supply chain" del benchmark WUR |
| **RedEarthOne** | **Workspace cacao de 13 pantallas** (el desglose de proceso más completo del mercado) | Ver §2.1.3 |
| Impact Buying · IntegrityNext · Kodiak Hub | ESG/sourcing y riesgo de proveedores | — |

#### 2.1.3 Deep-dive: el proceso cacao de clase mundial (RedEarthOne + estándares ICCO/ISO/FAO)

**Campo y producción (RedEarthOne, 8 pantallas):**
- **Parcelas:** genotipo (Nacional/Arriba, CCN-51, Trinitario), año de siembra, área.
- **Cosechas:** registro de *pod-break* y **grano fresco por parcela**.
- **Plagas/enfermedades:** black pod (*Phytophthora*), swollen shoot, frosty pod
  (*Moniliophthora roreri*), escoba de bruja, capsid (Monalonion) — *watch* continuo.
- **Rendimiento + satélite:** observaciones de dosel y cuajado de mazorcas → pronóstico.
- **Mecanización:** telemetría de cosechadoras, podadoras, pulverizadoras, drones.
- **Renovación:** edad y genotipo del bloque vs planes de replante/rehabilitación/injerto.
- **Valoración de activos biológicos** de plantaciones en maduración + retorno de replante.

**Post-cosecha — el proceso que Odoo DEBE modelar (estándares ICCO/ISO/FAO):**

| Etapa | Parámetros del estándar mundial | Norma |
|-------|--------------------------------|-------|
| **Fermentación** | Caja de madera / montón / canasta; **volteos cada 2–3 días** desde el día 2–3; **pico de temperatura 45–50 °C**; pH de pulpa 3,5 → ~4,5 (equilibrio con cotiledón ~6,5 → 4,5); duración típica **5–8 días** (variedad/clima); color púrpura→marrón uniforme; registro de temperatura y pH **por volteo** | FAO/ICCO |
| **Secado** | Humedad objetivo **6–8 %** (>8% → moho interno; <5% → grano frágil); 5–7 días de secado lento; si artificial **≤60 °C** (evita *off-flavors*); medidor de humedad calibrado | FAO |
| **Cut test** | **300 granos** cortados longitudinalmente (ISO 2292:2017 muestreo; ISO 2451:2017 clasificación): *well-fermented, slightly fermented, violet/purple, slaty, mouldy, insect-damaged, germinated, flat* → **% defectos = nᵢ/300×100**; exposición a luz ≤30 min; si un grano tiene varios defectos cuenta el primero en orden de importancia | ISO / CROSQ |
| **Fermentation Index** | Ratio de absorbancia 460/530 nm (método Gourieva) + bean count/100 g + humedad por estufa | CoEx Guide |
| **Almacenamiento** | <8 % humedad anti-moho; estabilización de acidez ≥6 semanas antes de evaluación sensorial | FAO / estudios Ecuador |

**Ancla ecuatoriana:** Ecuador = 3.er productor mundial y mayor exportador de **cacao
fino de aroma ("Arriba"/Nacional)** (ANECACAO, ICCO). Estudio de post-cosecha en 5
intermediarios ecuatorianos (Manabí, Los Ríos ×2, Cotopaxi, Guayas): fermentación en
**cajas de madera, sacos plásticos (sin volteo = peor resultado) y tinas**; cut test
≥80 % de granos fermentados como mínimo de mercado. CCN-51 = bulk.

**Cumplimiento (los que compran exigen):**
- **EUDR (HS 1801 — el cacao SÍ está en el Anexo I):** polígonos de parcela
  (GeoJSON/KML), cut-off **31-dic-2020**, screening de deforestación (Global Forest
  Watch/mapas oficiales), **DDS (Due Diligence Statement) vía TRACES**,
  declaración de legislación relevante (fair wage, trabajo infantil, EPP).
- **Fairtrade Standard for Cocoa req. 2.1.4:** solución **digital obligatoria** de
  trazabilidad grano→finca del miembro (3 niveles: Excel, captura móvil→DB, software
  con **código de barra por bolsa**).
- **Mass balance vs preservación de identidad vs segregación física** (Nitidæ):
  Fairtrade = mass balance; UTZ/RA = MB o IP; Orgánico = IP + segregación total;
  mapeo de parcelas obligatorio para Orgánico.
- **CLMRS** (trabajo infantil) + salarios justos + EPP → evidencia de debida
  diligencia que alimenta la declaración EUDR y Fairtrade/RA (RedEarthOne).

#### 2.1.4 CacaoX (R2) + App do Cacau (R5) — referencias funcionales/IA

| Capacidad CacaoX | Descripción | Nivel |
|------------------|-------------|-------|
| **QR por árbol** | Cada árbol tiene QR único → perfil completo | ⭐⭐⭐⭐⭐ |
| **Perfil del árbol** | Variedad genética, fecha siembra, ubicación GPS, estado productivo | ⭐⭐⭐⭐⭐ |
| **Tracking de cosecha** | Mazorcas por árbol, evaluación salud, notas, productividad histórica | ⭐⭐⭐⭐⭐ |
| **Registro de actividades** | Poda, fertilización, scouting/monitoreo | ⭐⭐⭐⭐ |
| **Moon phase windows** | Ventanas óptimas de poda/fertilización según fase lunar | ⭐⭐⭐ |
| **Weather integration** | Datos climáticos en tiempo real, pronóstico lluvia | ⭐⭐⭐⭐ |
| **Team collaboration** | Roles, acceso por trabajador, registro distribuido | ⭐⭐⭐⭐ |
| **Offline mode** | Sin internet → sincroniza al reconectar | ⭐⭐⭐⭐⭐ |
| **Analytics** | Seed vs Grafted, precocious detection, underperformer alerts, variety ranking | ⭐⭐⭐⭐⭐ |
| **Métricas** | Pod health rate, trees tracked, total pods YTD, avg pods/tree | ⭐⭐⭐⭐ |

*(App do Cacau / R5: diagnóstico IA de fitosanidad — frontera de integración en §2.4.)*

### 2.2 Gap analysis: lo que necesitamos en Odoo vs. los líderes mundiales de cacao

| Feature (líder mundial) | Estado actual Odoo | Gap | Prioridad |
|------------------------|--------------------|-----|-----------|
| QR por árbol/individuo | 🟠 `cacao.tree.qr_code` creado | ✅ base lista | P0 |
| Perfil del árbol (variedad, siembra, GPS, estado) | 🟠 `cacao.tree` + `cacao.variety` creados | ✅ base lista | P0 |
| Tracking de mazorcas por árbol | 🟠 `cacao.harvest` creado | Ampliar a pod-break + grano fresco por parcela | P0 |
| **Post-cosecha: fermentación** (caja/montón/canasta, volteos 2–3 días, temperatura 45–50 °C, pH 3,5→4,5, 5–8 días) | ❌ falta (gap R5b) | **Modelo `cacao.processing` etapa fermentación** | **P0** |
| **Post-cosecha: secado** (humedad objetivo 6–8 %, 5–7 días, ≤60 °C artificial) | ❌ falta (gap R5b) | **Modelo `cacao.processing` etapa secado** | **P0** |
| **Cut test 300 granos** (ISO 2292/2451: well/slightly/violet/slaty/mouldy/insect/germinated/flat → % defectos, fermentation index) | ❌ falta | **`cacao.quality`** (calidad física del grano, grado) | **P0** |
| Cadena de proceso cacao (cosecha→fermentación→secado→almacenamiento→venta) | ⚠️ parcial (solo `harvest`) | Encadenar etapas en proceso con trazabilidad por lote | P0 |
| **Código de barra por bolsa** (Barry Callebaut/Fairtrade) → parcela | ❌ | Etiquetado por bolsa con enlace a lote/parcela | P1 |
| **EUDR:** polígonos GeoJSON/KML, cut-off 31-dic-2020, screening deforestación, DDS vía TRACES (HS 1801) | 🟠 `crop.plot` tiene GPS | Polígonos + evidencia EUDR + generación de DDS | P1 |
| **Mass balance / identidad / segregación** (Fairtrade/RA/Orgánico) | ❌ | Motor de reconciliación por certificación | P1 |
| **CLMRS + salarios justos + EPP** (evidencia debida diligencia — Farmforce/RedEarthOne) | 🟠 base laboral en `l10n_ec_hr_*` | Evidencia social de campo enlazada a lotes | P1 |
| **Control de rendimiento anti-infiltración** (Barry Callebaut: volumen esperado vs real por parcela) | ❌ | Regla de consistencia cosecha/área/edad | P1 |
| Registro de actividades (poda, fertilización, scouting) | 🟠 MAGAP BPA `protocol_items` free-text | Estructurar por lote/árbol | P1 |
| Analytics: seed vs grafted, underperformer alerts, variety ranking (CacaoX) | 🟠 datos en tree/harvest | Reportes + alertas | P1 |
| Offline mode (field data collection — todos) | ❌ | Captura offline (bridge SFT o app) | P1 |
| Plagas: black pod, swollen shoot, frosty pod, escoba de bruja, capsid (RedEarthOne) | 🟠 `cacao.health` (moniliasis, escoba, phytophthora, borer) | Ampliar catálogo (P1, ver gap R5 §2.4) | P1 |
| Valoración de activos biológicos + renovación (RedEarthOne) | ❌ | MEDIO | P2 |
| Moon phase windows (CacaoX) | ❌ | BAJO | P3 |

### 2.3 Especificación funcional — Módulo Cacao (`l10n_ec_cacao`)

**Modelos requeridos:**

```
l10n_ec.cacao.plot           — Finca/lote (ha, altitud, GPS, sistema de sombra)
l10n_ec.cacao.tree           — Árbol individual (QR/ID único, variedad, tipo siembra, fecha, GPS, estado)
l10n_ec.cacao.harvest        — Cosecha por árbol/lote (fecha, mazorcas, peso fresco, peso seco, calidad)
l10n_ec.cacao.activity       — Actividades (poda, fertilización, control plagas, scouting, cosecha)
l10n_ec.cacao.health         — Evaluación fitosanitaria (escoba de bruja, moniliasis, phytophthora, barrenador)
l10n_ec.cacao.variety        — Catálogo variedades (CCN-51, Nacional, Trinitario, híbridos)
l10n_ec.cacao.yield          — Rendimiento (mazorcas/árbol, kg/ha, % germinación)
l10n_ec.cacao.certification  — Certificaciones (Orgánico, Rainforest, Fair Trade, UTZ)
```

**Conexiones obligatorias:**
- `l10n_ec_magap` → BPA, registro productor, fitosanitarios
- `l10n_ec_arcsa` → registro sanitario productos de control
- `l10n_ec_environmental` → residuos, uso de agua
- `l10n_ec_stock` → inventario de cacao en baba/seco/fermentado
- `l10n_ec_hr_payroll` → costo laboral por actividad
- `account.move` → costos por lote

**Fórmulas agronómicas:**
- Rendimiento = mazorcas_totales / num_árboles (o kg_seco / ha)
- Factor de conversión: ~5-7 kg mazorca fresca → 1 kg cacao seco
- % germinación = plantas_establecidas / semillas_plantadas × 100
- Edad productiva: árboles >3 años (semilla) o >2 años (injerto)
- Mazorcas/árbol/año: promedio 20-50 (varía por variedad y manejo)

### 2.4 R5 (App do Cacau) — diagnóstico fitosanitario por IA · FRONTERA DE INTEGRACIÓN

**⚠️ REGLA DE ALCANCE (decisión del proyecto):** todo el reconocimiento de
imágenes y diagnóstico derivado de IA se provee por un **agente de IA YA
EXISTENTE y FUNCIONANDO** (configurado en el lado SomaFood/SFT). **NO se
construye ningún motor de reconocimiento de imágenes ni de inferencia IA en
Odoo.** El módulo `l10n_ec_cacao` solo persiste datos y orquesta la llamada.

| Responsabilidad | Dónde corre | Odoo (`l10n_ec_cacao`) |
|-----------------|-------------|------------------------|
| Reconocimiento de imágenes / síntomas → diagnóstico | **Agente IA existente (SFT)** — ya funcionando | ❌ NO construir |
| **Proceso productivo / etapas de producción (manufactura)** | **Odoo** — motor de etapas por cultivo | ✅ cacao y TODOS los cultivos |
| Catálogo estructurado (8 enfermedades, 11 plagas, deficiencias) | Compartido | ✅ datos + catálogo |
| Alimentar la IA (foto/síntomas/plot_id/árbol QR) | Bridge → agente IA | ✅ envía payload |
| Registrar diagnóstico + acción recomendada | Odoo | ✅ `cacao.health` guarda resultado |
| Recomendación de manejo / trazabilidad | Odoo | ✅ `cacao.activity` |

**Gap analysis R5 (solo catálogo + integración, SIN motor IA):**

| Feature R5 (App do Cacau) | Estado actual Odoo (`cacao.health`) | Gap | Prioridad |
|---------------------------|--------------------------------------|-----|-----------|
| Enfermedad: mal-do-facão (*Ceratocystis*) | ❌ falta | Añadir al catálogo `disease` | P1 |
| Más plagas (Monalonion, cochinillas, …) | ⚠️ solo `borer` | Ampliar catálogo `pest` | P1 |
| Deficiencias nutricionales (K, N, …) | ❌ falta | Nuevo tipo `nutrient_deficiency` en evaluación | P1 |
| Campo de diagnóstico IA (id/resultado/acción) | ❌ falta | `ai_diagnosis`, `ai_agent_ref`, `recommendation` en `cacao.health` (texto/refs, NO inferencia) | P0 |
| Reconocimiento de imágenes | ❌ | **NO en Odoo** — agente IA existente (SFT) | — (externo) |

**Principio de arquitectura (decisión del proyecto):** **Odoo ES el motor del
proceso productivo / etapas de producción (manufactura) para el cacao y TODOS
los cultivos.** Cada cultivo modela su cadena de etapas como proceso Odoo:
- **Cacao:** cosecha → selección → **fermentación** → **secado** → almacenamiento/exportación
- **Café:** cereza → beneficio → secado → tostado → empaque → cliente (✅ `coffee.traceability` + `roasting`)
- **Banano:** siembra → desarrollo → floración → llenado → cosecha → empaque (✅ `growth.stage` + `harvest`)

**Gap R5b — etapas de producción del cacao (post-cosecha):**

| Etapa de producción | Estado Odoo | Gap | Prioridad |
|---------------------|-------------|-----|-----------|
| Fermentación (días, volteos, °Brix/temp) | ❌ falta | Modelo `cacao.processing` (etapa fermentación) | P0 |
| Secado (humedad objetivo, días, tipo) | ❌ falta | Modelo `cacao.processing` (etapa secado) | P0 |
| Cadena de proceso cacao (cosecha→…→exportación) | ⚠️ parcial (solo `harvest`) | Encadenar etapas en un proceso con trazabilidad por lote | P0 |
| Empaque/exportación cacao | ❌ falta | Etapa final del proceso | P2 |

> Nota: el reconocimiento de imágenes sigue siendo EXCLUSIVO del agente IA
> existente (fila anterior). Estas etapas de producción son **proceso Odoo**
> (manufactura), no inferencia IA.

**Acción de coordinación:** confirmar con MiMo-SFT el seam exacto del agente
IA existente (nombre/herramienta, payload foto+síntomas → diagnóstico, y cómo
`cacao.health` invoca y persiste la respuesta), y el flujo de datos de las
etapas de producción de Odoo hacia el trace del lado SomaFood.

---

## PARTE 3 — BENCHMARK: CAFÉ (R3: FoodReady + 8 soluciones · R4: Symphony Plantation)

### 3.1 Qué hace el mercado (benchmark 8 soluciones)

| Feature | FoodReady | Katana | Fishbowl | Cin7 | MRPeasy | NetSuite | SAP B1 | Qualio |
|---------|-----------|--------|----------|------|---------|----------|--------|--------|
| **Lot traceability** | ⭐⭐⭐⭐⭐ | ⭐⭐⭐ | ⭐⭐⭐ | ⭐⭐⭐ | ⭐⭐ | ⭐⭐⭐⭐ | ⭐⭐⭐⭐ | ⭐ |
| **Roasting shrinkage (12-20%)** | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ |
| **Green bean lot tracking** | ✅ | ⭐⭐⭐ | ⭐⭐⭐ | ⭐⭐⭐ | ⭐⭐ | ⭐⭐⭐⭐ | ⭐⭐⭐⭐ | ❌ |
| **HACCP/SQF/BRC compliance** | ✅ nativo | ❌ | ❌ | ❌ | ❌ | ❌ add-on | ❌ add-on | ✅ |
| **Mock recall <30 min** | ✅ | ❌ | ❌ | ❌ | ❌ | ⭐⭐⭐ | ⭐⭐⭐ | ❌ |
| **FIFO/FEFO rotation** | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ |
| **Landed costs** | ✅ | ❌ | ❌ | ✅ | ❌ | ✅ | ✅ | ❌ |
| **BOM management** | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ |
| **Multi-location warehouse** | ✅ | ⭐⭐ | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ |
| **Barcode/QR scanning** | ✅ | ❌ | ✅ | ✅ | ⭐⭐ | ✅ | ✅ | ❌ |
| **Production scheduling** | ✅ | ⭐⭐⭐⭐⭐ | ⭐⭐⭐ | ⭐⭐ | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐ | ⭐⭐⭐⭐ | ❌ |
| **Offline mobile** | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ |
| **SCORE (FoodReady)** | **9.8** | 8.9 | 8.5 | 8.4 | 8.2 | 8.0 | 7.8 | 7.5 |

### 3.2 Symphony Plantation AI (R4) — Coffee Plantation ERP

| Capacidad | Descripción | Nivel |
|-----------|-------------|-------|
| **Estate/block management** | Finca dividida en lotes/bloques (área, variedad, edad, productividad por bloque) | ⭐⭐⭐⭐⭐ |
| **BKM field records** | Registros de campo de labores + insumos/materiales por bloque (Better-Known Methods) | ⭐⭐⭐⭐⭐ |
| **Harvest + compra a productores** | Cosecha propia (estate) Y compra de cereza/grano verde a pequeños productores (smallholders) | ⭐⭐⭐⭐⭐ |
| **Procesamiento** | Natural / lavado / honey con control de humedad, pérdida de peso y rendimiento por lote | ⭐⭐⭐⭐⭐ |
| **EUDR traceability** | GPS de parcelas, balance de masa (mass balance), due diligence para exportación a la UE | ⭐⭐⭐⭐⭐ |
| **Weighing & quality** | Pesaje con descuentos (humedad, defectos), grading/clasificación del grano | ⭐⭐⭐⭐⭐ |
| **Recolección selectiva** | Picking selectivo de cereza roja por bloque (pasadas múltiples) | ⭐⭐⭐⭐⭐ |
| **Pest/disease monitoring** | Monitoreo de broca del café (berry borer) y roya (leaf rust) por lote | ⭐⭐⭐⭐ |
| **Nursery / seedlings** | Vivero: semillero, germinación, siembra, traspaso a campo | ⭐⭐⭐⭐ |
| **Shade tree management** | Manejo de árboles de sombra (densidad, poda, especie) | ⭐⭐⭐⭐ |
| **Sales contracts + export** | Contratos de venta, precios por calidad, exportación multi-moneda | ⭐⭐⭐⭐⭐ |

### 3.3 Gap analysis: lo que necesitamos en Odoo para café

| Feature | Estado actual Odoo | Gap | Prioridad |
|---------|--------------------|-----|-----------|
| **Lot traceability** (finca → beneficio → tostado → empaque → cliente) | 🟠 `l10n_ec_stock` tiene lotes básicos | **CRÍTICO** | P0 |
| **Roasting shrinkage** (12-20% weight loss en BOM) | ❌ No existe | **CRÍTICO** | P0 |
| **Green bean inventory** (por origen, cooperativa, calidad, humedad) | 🟠 `product.template` sin atributos café | **ALTO** | P1 |
| **HACCP/BPA compliance** (plan de inocuidad) | 🟠 `l10n_ec_magap` BPA existe pero no HACCP café | **ALTO** | P1 |
| **Mock recall** (trazabilidad completa <30 min) | ❌ No existe | **CRÍTICO** | P0 |
| **FIFO/FEFO rotation** | ✅ Odoo nativo tiene FEFO | ✅ OK | — |
| **Landed costs** (flete, seguro, aduana sobre importación verde) | 🟠 `l10n_ec_customs` tiene ISD pero no landed cost allocation | **ALTO** | P1 |
| **BOM** (verde → tostado → empaque con % merma) | ✅ Odoo `mrp.bom` existe | 🟠 Adaptar | P1 |
| **Multi-location warehouse** | ✅ Odoo nativo | ✅ OK | — |
| **Barcode/QR scanning** | ✅ Odoo barcode nativo | 🟠 Configurar | P2 |
| **Production scheduling** (tostado por lote/batch) | 🟠 Odoo `mrp.production` existe | 🟠 Adaptar | P1 |
| **Quality control** (puntaje SCA, humedad, defectos) | ❌ No existe | **ALTO** | P1 |
| **Sensory logs** (taza, aroma, acidez, cuerpo) | ❌ No existe | MEDIO | P2 |
| **Certifications** (Orgánico, Fair Trade, Rainforest, 4C) | ❌ No existe | MEDIO | P2 |
| **EUDR support** (GPS plots, mass balance, due diligence) — NUEVO requisito (R4) | ❌ No existe | **CRÍTICO** | P0 |
| **Selective picking per block** (recolección selectiva de cereza roja, pasadas múltiples) | ❌ No existe | **ALTO** | P1 |
| **Nursery module** (vivero, semillero, germinación, siembra) | ❌ No existe | MEDIO | P2 |
| **Farmer purchase module** (compra de cereza/grano verde a pequeños productores con pesaje y precio) | ❌ No existe | **ALTO** | P1 |
| **Processing stages** (natural/lavado/honey con humedad, % pérdida y rendimiento cereza→grano verde) | 🟠 `mrp.bom` cubre merma de tostado; falta cereza→verde | **ALTO** | P1 |

### 3.4 Especificación funcional — Módulo Café (`l10n_ec_coffee`)

**Modelos requeridos:**

```
l10n_ec.coffee.lot            — Lote de café verde (finca/origen, cooperativa, variedad, proceso, humedad, kg)
l10n_ec.coffee.quality        — Control de calidad (puntaje SCA, defectos, humedad, taza, notas)
l10n_ec.coffee.roasting       — Lote de tostado (fecha, kg verde, kg tostado, % merma, perfil, temperatura)
l10n_ec.coffee.blend          — Mezclas (proporción por lote de origen)
l10n_ec.coffee.certification  — Certificaciones (Orgánico, Fair Trade, Rainforest, 4C, UTZ)
l10n_ec.coffee.traceability   — Trazabilidad completa (finca → beneficio → secado → tostado → empaque → cliente)
l10n_ec.coffee.landed_cost    — Costos de importación (flete, seguro, aduana, transporte local)

Adiciones por R4 (Symphony Plantation) — NUEVOS requisitos:
l10n_ec.coffee.plot           — Parcela/bloque con GPS (trazabilidad EUDR, balance de masa)
l10n_ec.coffee.farm.purchase  — Compra a pequeños productores (cereza/grano verde: pesaje, calidad, precio)
l10n_ec.coffee.processing     — Proceso natural/lavado/honey (humedad, % pérdida, rendimiento cereza→verde)
l10n_ec.coffee.picking        — Recolección selectiva de cereza roja por bloque (pasadas múltiples)
l10n_ec.coffee.nursery        — Vivero (semillero, germinación, siembra, traspaso a campo)
l10n_ec.coffee.shade          — Manejo de árboles de sombra (especie, densidad, poda)
```

**Conexiones obligatorias:**
- `l10n_ec_magap` → BPA, registro productor
- `l10n_ec_arcsa` → registro sanitario (si aplica a café procesado)
- `l10n_ec_customs` → importación de café verde, ISD, aranceles
- `l10n_ec_stock` → inventario multi-lote, FEFO
- `mrp.bom` → receta tostado con % merma (12-20%)
- `mrp.production` → orden de tostado/producción
- `account.move` → costos de producción, landed costs
- `l10n_ec_hr_payroll` → mano de obra de tostado/empaque

**Fórmulas críticas:**
- **% merma tostado** = (kg_verde - kg_tostado) / kg_verde × 100 (típico 12-20%)
- **Costo/kg tostado** = (costo_verde + costo_tostado + mano_obra + overhead) / kg_tostado
- **Landed cost/kg** = (FOB + flete + seguro + arancel + ISD + transporte_local) / kg
- **Puntaje SCA** = suma(puntaje_taza × factor) / num_catas (80+ = specialty)
- **% humedad** = (peso_húmedo - peso_seco) / peso_húmedo × 100 (ideal 10-12%)
- **Rendimiento beneficio** = kg_café_seco / kg_cereza_fresca (típico 5-6:1)
- **Rendimiento cereza→verde** (R4) = kg_grano_verde / kg_cereza_comprada por lote de proceso (natural/lavado/honey), con % pérdida de peso registrada por fase
- **EUDR balance de masa** (R4) = kg_declarados_UE ≤ kg_trazables_GPS (por parcela, en el período)

---

## PARTE 4 — SCOPE OF WORK COMPLETO

### 4.1 Módulos a crear (5 nuevos)

| # | Módulo | Cultivo | Prioridad | Días estimado | Tests mínimos |
|---|--------|---------|-----------|---------------|---------------|
| M1 | `l10n_ec_banana` | Banano | P0 | 10-12 | 30+ |
| M2 | `l10n_ec_cacao` | Cacao | P0 | 10-12 | 30+ |
| M3 | `l10n_ec_coffee` | Café | P0 | 10-12 | 30+ |
| M4 | `l10n_ec_crop_base` | Base común | P0 | 5-6 | 20+ |
| M5 | `l10n_ec_crop_compliance` | Cumplimiento (ARCSA+MAGAP+MAATE por cultivo) | P1 | 6-8 | 20+ |

### 4.2 Módulos a extender (3 existentes)

| # | Módulo | Cambio | Prioridad |
|---|--------|--------|-----------|
| E1 | `l10n_ec_magap` | Agregar trazabilidad de lote real (production lot, chain of custody) | P0 |
| E2 | `l10n_ec_stock` | Configurar atributos de producto para café/cacao/banano (variedad, proceso, calidad) | P1 |
| E3 | `l10n_ec_environmental` | Agregar manifest de residuos de agroquímicos por cultivo | P1 |

### 4.3 Fases de desarrollo

#### FASE A — Base + Banano (Semana 1-2)
```
A1. l10n_ec_crop_base:
    - Catálogo de cultivos (banano, cacao, café + extensible)
    - Modelo base de lote/plantación
    - Modelo base de tratamiento/aplicación
    - Modelo base de cosecha
    - Modelo base de costos por operación
    - Conexión con l10n_ec_magap (productor, BPA)

A2. l10n_ec_banana:
    - Banana plot (ha, variedad, densidad, fecha siembra)
    - Growth stages (7 etapas fenológicas)
    - Treatment plan (fertilización, control plagas, deshije)
    - Harvest log (racimos, peso, clasificación)
    - Pest monitoring (Sigatoka, Moko, Nemátodos)
    - Cost tracking (por operación/ha)
    - Yield calculation (racimos/ha/año)
    - QR/etiqueta por lote
    - Tests: 30+
```

#### FASE B — Cacao (Semana 3-4)
```
B1. l10n_ec_cacao:
    - Cacao plot (finca, altitud, sombra, GPS)
    - Tree management (QR por árbol, variedad, estado)
    - Harvest tracking (mazorcas, peso fresco/seco)
    - Activity logging (poda, fertilización, scouting)
    - Health assessment (escoba bruja, moniliasis, phytophthora)
    - Variety performance (seed vs grafted, ranking)
    - Underperformer alerts
    - Offline data collection
    - Yield analytics (mazorcas/árbol, kg/ha)
    - Tests: 30+
```

#### FASE C — Café (Semana 5-6)
```
C1. l10n_ec_coffee:
    - Coffee lot (origen, cooperativa, variedad, proceso, humedad)
    - Quality control (SCA score, defectos, taza)
    - Roasting batch (kg verde → kg tostado, % merma, perfil)
    - Blend management (proporciones por origen)
    - Traceability chain (finca → beneficio → tostado → empaque → cliente)
    - Mock recall generator (<30 min)
    - Landed cost allocation (flete, seguro, aduana)
    - Certification tracking
    - BOM integration (mrp.bom con % merma)
    - R4 (Symphony): EUDR traceability (parcelas GPS + balance de masa)
    - R4 (Symphony): farmer purchase (compra cereza/grano verde a productores)
    - R4 (Symphony): processing stages (natural/lavado/honey, rendimiento cereza→verde)
    - Tests: 30+
```

#### FASE D — Compliance + Integration (Semana 7-8)
```
D1. l10n_ec_crop_compliance:
    - ARCSA registro sanitario por producto agrícola
    - MAGAP BPA por lote/cultivo
    - MAATE residuos por cultivo
    - Certificaciones internacionales (GlobalG.A.P., Rainforest, Organic)
    - Alertas de vencimiento (registros, certificados, licencias)
    - Reportes regulatorios (ANIVAR, SICA)

D2. Integration tests:
    - Cross-module data flow (crop → stock → account → SRI)
    - Traceability end-to-end
    - Cost accumulation → COGS
    - Planilla → costo laboral por operación
    - Tests: 20+
```

### 4.4 Matriz de conexión por ley y funcionalidad

```
                    ┌──────────────┐
                    │ l10n_ec_base │ (RUC, catálogos SRI)
                    └──────┬───────┘
                           │
              ┌────────────┼────────────┐
              │            │            │
    ┌─────────▼──┐  ┌──────▼─────┐  ┌──▼───────────┐
    │ l10n_ec_   │  │ l10n_ec_   │  │ l10n_ec_     │
    │ magap      │  │ arcsa      │  │ environmental│
    │ (BPA,      │  │ (registro  │  │ (residuos,   │
    │ productor) │  │ sanitario) │  │ agua, GEI)   │
    └─────┬──────┘  └──────┬─────┘  └──┬───────────┘
          │                │            │
          └────────────────┼────────────┘
                           │
                    ┌──────▼───────┐
                    │ l10n_ec_     │
                    │ crop_base    │ ← NUEVO (base común)
                    └──────┬───────┘
                           │
          ┌────────────────┼────────────────┐
          │                │                │
  ┌───────▼──────┐ ┌──────▼───────┐ ┌──────▼───────┐
  │ l10n_ec_     │ │ l10n_ec_     │ │ l10n_ec_     │
  │ banana       │ │ cacao        │ │ coffee       │
  │ (plot, tree, │ │ (tree QR,    │ │ (lot, roast, │
  │ harvest,     │ │ harvest,     │ │ traceability,│
  │ treatment)   │ │ analytics)   │ │ quality)     │
  └───────┬──────┘ └──────┬───────┘ └──────┬───────┘
          │                │                │
          └────────────────┼────────────────┘
                           │
          ┌────────────────┼────────────────┐
          │                │                │
  ┌───────▼──────┐ ┌──────▼───────┐ ┌──────▼───────┐
  │ l10n_ec_     │ │ mrp (Odoo)   │ │ account      │
  │ stock        │ │ BOM, prod.   │ │ (costos,     │
  │ (inventario, │ │ (tostado,    │ │ COGS, SRI)   │
  │ lotes, FEFO) │ │ empaque)     │ │              │
  └──────────────┘ └──────────────┘ └──────────────┘
                           │
                    ┌──────▼───────┐
                    │ l10n_ec_     │
                    │ hr_payroll   │ (mano de obra por operación)
                    └──────────────┘
```

### 4.5 Requisitos no funcionales

| Requisito | Estándar |
|-----------|----------|
| **Rendimiento** | 1M+ transacciones, queries optimizadas |
| **Offline** | Campo sin internet → sincronizar al reconectar (cacao, banano) |
| **Multi-empresa** | Multi-finca, multi-cultivo |
| **Multi-moneda** | USD (Ecuador), exportación en USD |
| **QR/Barcode** | Cada árbol (cacao), cada lote (café, banano) |
| **Trazabilidad** | End-to-end: semilla/planta → cosecha → procesamiento → cliente final |
| **Auditoría** | Cada cambio registrado (quién, cuándo, qué) |
| **Reportes** | PDF, Excel, XML (SRI si aplica) |
| **API** | REST para apps móviles offline |
| **Tests** | 100% coverage en lógica legal/agronómica |

### 4.6 Criterios de aceptación

| # | Criterio | Verificación |
|---|----------|-------------|
| A1 | Cada cultivo tiene sus modelos completos | Test de creación/edición |
| A2 | Trazabilidad end-to-end funciona | Test de mock recall <30 min |
| A3 | Costos por ha/lote se calculan correctamente | Test de fórmulas |
| A4 | Conexiones con MAGAP/ARCSA/MAATE funcionan | Test de integración |
| A5 | Rendimiento = fórmula correcta por cultivo | Test de cálculo |
| A6 | Offline sync funciona (cacao) | Test de sincronización |
| A7 | QR/barcode generation funciona | Test de generación |
| A8 | % merma café (12-20%) se calcula en BOM | Test de BOM |
| A9 | Quality control café (SCA, humedad) funciona | Test de calidad |
| A10 | Alertas de vencimiento (certificaciones, registros) | Test de cron |

### 4.7 Fuera de alcance (NO incluir)

| Item | Razón |
|------|-------|
| IoT/sensor integration (clima, suelo) | Fase futura |
| Machine learning (predicción de rendimiento) | Fase futura |
| Marketplace/venta directa | Ya existe en `l10n_ec_pos` |
| Contabilidad completa | Ya existe en Odoo `account` |
| Nómina completa | Ya existe en `l10n_ec_hr_payroll` |
| Facturación electrónica SRI | Ya existe en `l10n_ec_edi` |

---

## PARTE 5 — RESUMEN EJECUTIVO

### Lo que los 4 benchmarks demuestran:

1. **Banano (11 referencias: FARMS, BanaNext, FarmERP, XASS, Cropin, AGRIVI, SAP RSM, Farmsoft, XportPlan, Itern + FertiGlobal)**: el core es el manejo por ETAPA FENOLÓGICA (hasta 9 etapas) + la cadena EMPACADORA (perfil de racimo → pesaje → pallet SSCC → contenedor) + pronóstico 9–15 semanas + cumplimiento de exportación (GlobalG.A.P./RA/MRL por mercado). Necesitamos: plot → growth stage (9) → enfunde → treatment plan → harvest → packhouse → pallet/container → certification/MRL.

2. **Cacao (20+ referencias: AtSource/OFIS, Katchilè+CocoaWise+CocoaTrace, Koltiva, TraceX, Sourcemap, Meridia, SourceTrace, Farmforce, RedEarthOne + CacaoX)**: el core es (a) QR POR ÁRBOL + analytics de productividad (CacaoX) y (b) el PROCESO POST-COSECHA de clase mundial — fermentación (volteos, temperatura, pH), secado (humedad 6–8%, ≤60°C), cut test de 300 granos (ISO) — más EUDR (polígonos, DDS vía TRACES, HS 1801), código de barra por bolsa, mass balance y control de rendimiento anti-infiltración. Necesitamos: tree QR → harvest per tree → **processing (fermentación/secado)** → **quality (cut test)** → lot barcode → EUDR/DDS → variety analytics.

3. **Café (FoodReady benchmark)**: La TRAZABILIDAD + % MERMA + QUALITY CONTROL son los 3 pilares. Sin mock recall <30 min y sin % merma en BOM, no hay compliance serio. Necesitamos: coffee lot → quality → roasting batch (with shrinkage) → traceability chain → mock recall.

4. **Café finca (Symphony Plantation, R4)**: The ERP must handle BOTH estate-grown AND smallholder-purchased coffee with source-plot traceability for EUDR. El ERP debe manejar café DE PLANTACIÓN PROPIA y COMPRADO A PEQUEÑOS PRODUCTORES, ambos con trazabilidad por parcela de origen (GPS + balance de masa) para EUDR. Sin módulo de compra a productores + trazabilidad de parcela + procesamiento con rendimiento cereza→verde, no hay exportación de café a la UE.

### Inversión total estimada:
- **8 semanas** de desarrollo
- **5 módulos nuevos** + 3 extensiones
- **~110 tests** mínimo
- **3+ conexiones** con módulos existentes por cada cultivo

### Riesgo principal:
- Los datos agronómicos (etapas fenológicas, dosis, intervalos seguridad) deben venir de **fuentes oficiales ecuatorianas** (INIAP, MAGAP, ARCSA) — NO inventar.

---

**⚠️ ESTE DOCUMENTO REQUIERE APROBACIÓN ANTES DE CODIFICAR.**
**⚠️ CUALQUIER CAMBIO EN EL SCOPE DEBE DOCUMENTARSE AQUÍ PRIMERO.**
