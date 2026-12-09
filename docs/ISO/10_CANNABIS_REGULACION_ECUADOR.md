# ISO-EC-10 — Regulación del Cannabis / Cáñamo en Ecuador + Proceso de Clase Mundial

| Control del documento | |
|---|---|
| **ID** | ISO-EC-10 |
| **Familia** | D — Regulación |
| **Versión** | 1.0 |
| **Fecha** | 2021-02-26 |
| **Estado** | ver Registro Maestro |
| **Propietario** | Agente Odoo (MiMo-Odoo) · Aprobación: usuario |
| **Registro maestro** | `docs/ISO/README.md` |

**Historial de revisiones:** 1.0 · 2021-02-26 — estado registrado en el Registro Maestro.


> **Alcance:** documentación completa de la regulación ecuatoriana del cannabis y el
> cáñamo industrial (LICENCIA, THC, trazabilidad, AGROCALIDAD/MAG), los datos de la
> empresa operadora **CANNACHAIN S.A.S.**, y el proceso de producción tomado del
> **software líder mundial de cultivo de cannabis** (Metrc, BioTrack, Canix, Flourish,
> Distru), traducido al marco legal ecuatoriano y al módulo Odoo `l10n_ec_cannabis`.
>
> **REGLA DEL PROYECTO:** el cannabis NO se opera por persona natural. Toda la
> operación de cultivo corre por la empresa **CANNACHAIN S.A.S.** (persona jurídica).
> Ver §2.6 (nota de exactitud legal) para el texto literal de la norma.
>
> **Fuentes:** leyes y acuerdos ministeriales ecuatorianos + páginas oficiales
> (agricultura.gob.ec/canamo, gob.ec, agrocalidad.gob.ec, SRI en Línea) + benchmarks
> de software internacional. Normativa **ecuatoriana únicamente**; el software
> internacional aporta solo el DISEÑO DE PROCESO, nunca conceptos jurídicos.

---

## 1. EMPRESA OPERADORA — CANNACHAIN S.A.S.

Fuente: `informacionGeneral_734989` (SCVS/empresa) + `SRI en Línea — Consulta de RUC`
(documentos aportados por el usuario, dic-2026).

| Campo | Valor |
|-------|-------|
| Razón social | **CANNACHAIN S.A.S.** |
| RUC | **1793125212001** |
| Estado RUC | **ACTIVO** |
| Tipo de compañía | Sociedad por Acciones Simplificada (S.A.S.) |
| Expediente (SCVS) | 734989 |
| Fecha de constitución | 11/02/2021 — plazo social indefinido |
| Nacionalidad | Ecuador |
| Situación legal | ACTIVA |
| Actividad económica principal | **CULTIVO DE LINO Y CÁÑAMO** |
| Tipo contribuyente | SOCIEDAD · Régimen GENERAL |
| Obligado a llevar contabilidad | **SÍ** |
| Agente de retención | NO · Contribuyente especial: NO · Fantasma: NO |
| Inicio de actividades | 2021-02-26 (actualización 2025-01-15) |
| Representante legal | ENCALADA EGUEZ VICTOR AUGUSTO — identificación 1716341274 |
| Oficina / dirección legal | Pichincha / Quito / Iñaquito — Av. Los Shyris S/N y Av. Portugal |

**Establecimientos (3, todos ABIERTOS):**

| No. | Ubicación | Uso probable |
|-----|-----------|--------------|
| 001 (matriz) | Pichincha / Quito / Iñaquito — Av. Los Shyris S/N y Av. Portugal | Administración / comercialización |
| 002 | Imbabura / Ibarra / San Antonio | Área de cultivo (sierra norte) |
| 003 | Pichincha / Quito / Yaruqui — Calle Cartagena S/N y Vía Hacienda Oton | Área de cultivo / vivero (valle de Quito) |

**Relevancia legal inmediata:** el RUC de CANNACHAIN S.A.S. declara la actividad
**"CULTIVO DE LINO Y CÁÑAMO"**, que es exactamente lo que exige el AM 003-2025 /
AM 141 para licencias 2/3/4: *"Contar con el RUC, el cual debe incluir la o las
actividades a desarrollar por el Solicitante"* y *"El objeto de la compañía debe
indicar las actividades de cada licencia"* (estatutos). ✅ Requisito base cumplido.

---

## 2. MARCO NORMATIVO ECUTORIANO (texto literal y cadena de jerarquía)

### 2.1 Constitución de la República
- **Art. 363** — la política de salud es responsabilidad del Estado; **Art. 366** —
  erradicación del hambre… *(no aplicable directamente)*. El soporte constitucional
  relevante es el **Art. 402**: "el germoplasma, las semillas, plantas nativas y los
  conocimientos ancestrales asociados a éstos constituyen patrimonio del pueblo
  ecuatoriano, consecuentemente no serán objeto de apropiación bajo la forma de
  patentes u otras modalidades de propiedad intelectual".

### 2.2 La norma madre — la línea del 1% THC
**Ley Orgánica de Prevención Integral del Fenómeno Socio Económico de las Drogas y
de Regulación y Control del Uso de Sustancias Catalogadas Sujetas a Fiscalización**
(RO Sup. 615 de 26-oct-2015, última reforma 31-ago-2020), **Disposición General
Tercera**, reformada por el **art. 127 de la Ley Orgánica Reformatoria al Código
Orgánico Integral Penal**:

> *"Se excluye de las sustancias catalogadas sujetas a fiscalización al cannabis no
> psicoactivo o cáñamo, entendido como la planta de cannabis y cualquier parte de
> dicha planta, cuyo contenido de delta-9-tetrahidrocannabinol (THC) es **inferior a
> 1% en peso seco**, cuya regulación es competencia de la **Autoridad Agraria
> Nacional**."*

- **Disposición Transitoria Quinta** (LORCOIP): la Autoridad Agraria Nacional debía
  expedir dichas regulaciones en **120 días** desde la vigencia de la ley.
- **Definición (AM 003-2025, art. 3):** *Cannabis Psicoactivo* = planta y derivados
  con THC delta-9 **igual o mayor al 1% en peso seco** → sustancia fiscalizada
  (régimen de drogas: ARCSA / Min. Salud / AM 148-2021 para uso medicinal).

| THC (peso seco) | Categoría legal | Autoridad | Régimen |
|-----------------|-----------------|-----------|---------|
| **< 1%** | Cannabis no psicoactivo / **cáñamo** | **Autoridad Agraria Nacional (MAG/MDEP + AGROCALIDAD)** | Producto **agroindustrial** |
| **≥ 1%** | Sustancia catalogada sujeta a fiscalización | ARCSA / Min. Salud / FAE | Control de drogas; solo medicinal (AM 148-2021) |

### 2.3 El reglamento vigente
**Acuerdo Ministerial Nro. 003 de 10 de enero de 2025** (Ministerio de Agricultura y
Ganadería — Franklin Danilo Palacios Márquez), *"Reglamento para la importación,
siembra, cultivo, cosecha, postcosecha, almacenamiento, transporte, procesamiento
primario, comercialización y exportación de Cannabis No Psicoactivo y Cáñamo
Industrial"*. **Derogó el Acuerdo Ministerial Nro. 109 de 19-oct-2020** (Disp.
Derogatoria Única). Vigente desde su suscripción (10-ene-2025).

**La cadena regulada del art. 1 es literalmente el proceso productivo:**
`importación → siembra → cultivo → cosecha → postcosecha → almacenamiento →
transporte → procesamiento primario → comercialización → exportación`
→ esto ES el pipeline de etapas que Odoo debe modelar (ver §5).

**Anexos del AM 003-2025:**
- **Anexo 1** — Formulario para licencias de cannabis no psicoactivo o cáñamo industrial
- **Anexo 3** — Plan de Producción Agrícola (obligatorio, etapa de cultivo)
- **Anexo 4** — Guía Técnica para la Toma de Muestra de Cosecha (análisis de THC)
- **FOR06** — Plan de Procesamiento (requisito de la Licencia 5)

### 2.4 Acuerdo Ministerial Nro. 141 (procedimiento + tarifario)
Regula el **proceso para obtener las licencias** (Art. 32) y el **tarifario** de
tasas por tipo de licencia (ej.: Categoría 1: 0–5 ha = $375). Formularios, formatos
de proyecto y FAQ: `agricultura.gob.ec/canamo/`.

**Plataforma pública de licenciatarios (registro nacional):**
`servicios.mag.gob.ec/ReporteadorBuscadorLicenciatariosCanamo/` — buscador público de
licenciatarios de cáñamo a nivel nacional (equivalente funcional al registro público
de plant tags de Metrc: visibilidad estatal de la cadena).

### 2.5 LOASFAS — semilla y material vegetal de propagación
**Ley Orgánica de Agrobiodiversidad, Semillas y Fomento de la Agricultura
Sustentable (LOASFAS)** + Reglamento:
- **Art. 13 c)** — son atribuciones de la Autoridad Agraria Nacional *"regular,
  controlar y autorizar el uso, producción y comercialización de la semilla
  certificada"*.
- **Art. 33** — *"Solo podrán ser sometidas al proceso de certificación de semilla
  los cultivares inscritos como tales en el **Registro Nacional de Cultivares**"*.
- Procesos asociados: **Registro de Operador** (1. Productor, 2. Importador,
  3. Comercializador, 4. Exportador) · **Registro de cultivar** (con fines de
  industrialización o de comercialización de semilla) · **Autorización de
  importación** de semilla (vigencia **120 días** desde aprobación) · solicitudes de
  investigación (exentas de registro de cultivar, dos ocasiones).
- Catálogo de semillas registradas: `geoportal.agricultura.gob.ec` (mapas interactivos
  — catálogo de semillas).

### 2.6 ¿Quién puede ser licenciatario? — NOTA DE EXACTITUD LEGAL

> **Texto literal (AM 003-2025, art. 3, def. 24):** *"Licenciataria: **Persona
> natural o jurídica** legalmente constituida o domiciliada en la República del
> Ecuador, autorizada por la Autoridad Agraria Nacional, para desarrollar una o más
> actividades descritas en el presente reglamento."*
>
> **FAQ oficial MAG (agricultura.gob.ec/canamo):** *"¿Quiénes pueden aplicar a las
> licencias? **Personas naturales o jurídicas**, nacionales o extranjeras,
> cooperativas, asociaciones o comunas, universidades, legalmente constituidas y/o
> domiciliadas en la República del Ecuador."* Existen trámites gob.ec de **Licencia 3
> y 4 "para persona natural"**.

**Regla operativa del proyecto (más restricta que la norma):** toda la operación de
cannabis corre por **CANNACHAIN S.A.S. (persona jurídica, RUC 1793125212001)**. La
persona natural (representante legal, cédula 1716341274) actúa únicamente como
**representante legal de la SAS**, nunca como titular del cultivo. Motivos: (a) el
RUC y objeto social de la SAS ya declaran "CULTIVO DE LINO Y CÁÑAMO" (requisito del
AM 141); (b) responsabilidad patrimonial, bancario (SCVS) y contractual; (c)
continuidad del negocio. El software debe exigir **empresa = titular** en todos los
registros de licencia/cultivo (`company_id` obligatorio, sin titulares persona
natural en licencias nuevas).

### 2.7 AGROCALIDAD y las autoridades intervinientes

| Autoridad | Base legal | Competencia en cannabis/cáñamo |
|-----------|-----------|-------------------------------|
| **MAG / MDEP** (Autoridad Agraria Nacional) | LOASFAS art. 13; AM 003-2025; AM 141 | **Licencias 1–7**, reglamento, Plan de Producción Agrícola, buscador de licenciatarios. Con la nueva estructura del MDEP: la **Dirección de Productividad Agrícola** gestiona autorizaciones de importación/exportación de semillas y el **Registro de Importador de Semillas** |
| **AGROCALIDAD** (Agencia de Regulación y Control Fito y Zoosanitario — ARCFZ) | **Ley Orgánica de Sanidad Agropecuaria**, RO Sup. 27 de 03-jul-2017, **Art. 12** (entidad técnica desconcentrada, adscrita a la Autoridad Agraria Nacional) | **Permiso Fitosanitario de Importación (PFI)** vía VUE/ECUAPASS (por embarque, vigencia 90 días, registro previo en **Sistema GUIA**), **Certificado Fitosanitario de Exportación (CFE)**, inspección fitosanitaria en puntos de ingreso + **DDA** (Documento de Destinación Aduanera), registro de viveros/productores, sanidad vegetal |
| **INIAP** | — | Manual Técnico del cultivo (abr-2025); investigación agronómica |
| **Laboratorio acreditado SAE** | AM 003-2025 def. 23: acreditación **NTE INEN-ISO/IEC 17025:2018** (alcance: THC en plantas) | Análisis de THC de muestras de cosecha (Anexo 4) |
| **ARCSA / Min. Salud** | AM 148-2021 | Solo cannabis **≥1% THC** (medicinal) y productos finales (suplementos, cosméticos con CBD) — fuera del régimen agroindustrial |
| **SENAE / VUE (Ecuapass)** | — | DDA, movimientos internacionales de material vegetal |

### 2.8 Requisitos generales de licencia (AM 003-2025 arts. 6–56 + AM 141)

1. Formulario de solicitud de licencia (Anexo 1) — datos del predio, área total y a usar
2. **RUC** con la/s actividad/es acorde a la licencia
3. **Estatutos de la persona jurídica** con objeto social que indique las actividades
   de la licencia (razón de inscripción)
4. Nombramientos de representantes legales (documentos notarizados)
5. **Declaración juramentada** ante notario de que el THC del material genético es
   **inferior al 1% en peso seco**
6. Certificado de antecedentes penales (socios con acciones > 6%)
7. **Plan de Producción Agrícola** (Anexo 3) para la etapa de cultivo
8. Pago de tasa según tarifario (AM 141)
9. **Demarcación del predio**: shapefile, **UTM WGS84 Zona 17S (EPSG:32717)**
10. (Lic. 5) **Plan de Procesamiento** — FOR06

### 2.9 Las 7 licencias MAG (AM 003-2025) y áreas mínimas

| Lic. | Actividad | Áreas mínimas (FAQ MAG) |
|------|-----------|--------------------------|
| **1** | Importación y comercialización de material vegetal de propagación (semillas/esquejes de cannabis no psicoactivo o cáñamo; semillas de cáñamo industrial) | — |
| **2** | Siembra y producción de material vegetal de propagación | Predio mínimo **5 000 m²** |
| **3** | Cultivo de cannabis no psicoactivo o cáñamo | Invernadero: **1 000 m²** (primera siembra mín. **420 m²**); Cielo abierto: **1 ha** desde la primera siembra |
| **4** | Cultivo de cáñamo para uso industrial | Cielo abierto: **5 ha** desde la primera siembra |
| **5** | Procesamiento de cannabis no psicoactivo y derivados / postcosecha (producción de derivados, extracción de cannabinoides) | Inmueble habilitado (def. 22) |
| **6** | Fitomejoramiento, bancos de germoplasma e investigación | — |
| **7** | Adquisición de derivados, biomasa o flor de cannabis no psicoactivo / biomasa de cáñamo industrial, para comercialización/exportación | Dirigida a **persona jurídica** (gob.ec) |

**Permiso especial de licenciatarios 3 y 4:** pueden **importar material vegetal de
propagación** siempre que el destino sea industrialización o uso propio de sus
cultivos — **NO** para comercialización del material vegetal (eso es Lic. 1).

**Definiciones clave (AM 003-2025 art. 3):**
- def. 22 **Instalaciones para producción de derivados**: inmueble habilitado por la
  Autoridad Agraria Nacional.
- def. 23 **Laboratorio acreditado**: habilitado por el SAE bajo NTE INEN-ISO/IEC
  17025:2018, alcance de determinación de THC en plantas.

### 2.10 Trazabilidad obligatoria (semilla → venta)
El AM 003-2025 regula la cadena completa *"importación, siembra, cultivo, cosecha,
postcosecha, almacenamiento, transporte, procesamiento primario, comercialización y
exportación"*, con declaraciones juradas, planes de producción y muestras de cosecha
auditables. Cada movimiento (importación de semilla, siembra, cosecha, transferencia
entre establecimientos, procesamiento, venta) deja **registro documental y físico**
— es una trazabilidad de cadena de custodia obligatoria, análoga al *seed-to-sale*
del software internacional (§4) pero con exigencias legales ecuatorianas.

---

## 3. REGIMEN ≥ 1% THC (referencia, fuera del módulo agroindustrial)
**AM 148-2021 (Ministerio de Salud)** — uso terapéutico, prescripción y dispensación
del cannabis medicinal: THC ≥ 1% es medicamento sujeto a fiscalización (receta
especial). Nuestro `l10n_ec_cannabis` cubre el régimen **< 1% THC** (agroindustrial).
La función `prescription_type()` del motor legal ya distingue `comun` vs `especial`.

---

## 4. PROCESO DE CLASE MUNDIAL — software líder de cultivo de cannabis (benchmark R6)

> **Decisión del proyecto:** *"el mejor software de cultivo de cannabis NO existe en
> Ecuador — lo estamos creando"*. Tomamos el **proceso** de los líderes mundiales
> (diseño operativo, NO jurisdicción) y lo cruzamos con la cadena legal del AM
> 003-2025. Ninguna figura jurídica extranjera entra al sistema.

### 4.1 Líderes mundiales (referencias)
| Ref | Software | Punto fuerte (2025-2026) |
|-----|----------|--------------------------|
| **R6.1** | **Metrc** | Marco de cumplimiento estatal (track-and-trace obligatorio): plant tags UID, package tags, waste, manifests de transporte, reportes al estado |
| **R6.2** | **BioTrack / Alleaves** | Cultivo: tags personalizados, genealogía madre→clon, fases de crecimiento automatizables, salas/mesas/grupos virtuales, cosecha húmeda/seca, trimming y subproductos, conversiones flor→extracto→comestible, cadena de custodia para recall, 100+ reportes, pronóstico de rendimiento |
| **R6.3** | **Canix** | Fases de crecimiento personalizadas (más que el mínimo de cumplimiento), lot IDs, costos de mano de obra e insumos no-cannabis, etiquetado con metadatos, COGS/finanzas, planificación de producción y forecasting |
| **R6.4** | **Flourish** | RFID en tiempo real (salud, peso, condiciones de crecimiento), alertas automáticas de cumplimiento, integración METRC/BioTrack API, etiquetado líder, multi-vertical integrado |
| **R6.5** | **Distru** | Manufactura: BOMs, planificación de producción, sync Metrc, fulfillment de pedidos |
| R6.6 | GrowFlow / WISECannabis / MJ Platform / Elevated Signals / IndicaOnline | SMB, almacén, POS, GMP, delivery |

### 4.2 El proceso canónico (lo que hay que implementar)
```
SEMILLA / CLON ─→ VIVERO ─→ VEGETATIVO ─→ FLORACIÓN ─→ COSECHA
   │ genealogía        │ fases custom     │ rastreo por     │ peso húmedo/seco
   │ madre→clon        │ salas/mesas      │ planta/tag      │ trimming + subproductos
   │ tags UID          │ insumos/riegos   │                 │ moisture loss / waste
   ▼
POSTCOSECHA (secado/curado) ─→ PROCESAMIENTO (extracción/conversión) ─→ EMPAQUE/ETIQUETADO
   │                                       │ BOMs, rendimientos                │ labels QR/tag
   ▼                                       ▼                                     ▼
ALMACÉN / INVENTARIO ─→ MANIFEST / TRANSPORTE ─→ VENTA / EXPORTACIÓN ─→ REPORTE DE CUMPLIMIENTO
   │ FIFO/FEFO, lotes        │ cadena de custodia        │ POS/B2B            │ reportes al ente
   └─────────────────────── RECALL / TRAZABILIDAD TOTAL (semilla → venta) ────────────────┘
```

**Funciones transversales de los líderes que adoptamos:**
1. **Tags/plant ID + genealogía** (madre→clon→planta→lote) — ya tenemos QR por árbol (`cacao.tree`) y `batch_code`; cannabis: tag por planta madre y por lote.
2. **Fases de crecimiento personalizadas** por cepa (más allá del mínimo legal).
3. **Insumos por planta/lote**: nutrición, riego, plagas, fitosanitarios (con intervalo de seguridad, como en `l10n_ec_banana`).
4. **Cosecha con pérdida por humedad y merma** (wet→dry, waste) — hermano del `fresh_to_dry_ratio` del cacao y del merma de tostado del café.
5. **Conversiones** flor→trim→extracto→derivado (BOM, rendimiento por conversión) — etapa "procesamiento primario" (Lic. 5).
6. **Etiquetado/QR con metadatos** que se auto-actualizan.
7. **Cadena de custodia + recall** (trazabilidad total) — `mock_recall()` del café.
8. **Manifiestos de transporte** entre establecimientos (001/002/003 de CANNACHAIN).
9. **Reportes de cumplimiento** para la autoridad (equivalente a Metrc/BioTrack reports → acá: MAG/AGROCALIDAD, buscador de licenciatarios, Anexo 4).
10. **Costos**: COGS, mano de obra, rendimiento y pronóstico por lote.

---

## 5. MAPEO AL MÓDULO `l10n_ec_cannabis` (Odoo = motor de proceso)

| Etapa cadena AM 003-2025 (art. 1) | Etapa software líder | Modelo Odoo `l10n_ec_cannabis` |
|------------------------------------|----------------------|--------------------------------|
| Importación de semilla | Seed intake + genealogy | `cannabis.plant` (origen, genética, tag) + docs LOASFAS (autorización importación 120d, PFI AGROCALIDAD) |
| Siembra | Planting / clone | `cannabis.plant` (fecha siembra, fase) |
| Cultivo | Vegetative/flowering, room/table, insumos | `cannabis.cultivation.cycle` (fases custom, salas/lotes, insumos) |
| Cosecha | Harvest (wet/dry, waste) | `cannabis.harvest` (peso húmedo/seco, merma) + **muestra THC Anexo 4** → `cannabis.thc.certificate` |
| Postcosecha | Dry / cure | `cannabis.processing` (secado/curado) |
| Almacenamiento | Inventory (FIFO/FEFO) | `stock` nativo + lote `cannabis.batch` |
| Transporte | Manifest | `cannabis.manifest` (establecimiento origen/destino) |
| Procesamiento primario | Conversion / BOM | `cannabis.processing` (extracción, derivados, rendimientos) |
| Comercialización | POS / B2B sale | `pos.order` / `sale.order` + RUC/reglas SRI |
| Exportación | Export docs | CFE AGROCALIDAD + DDA SENAE |
| **Cumplimiento continuo** | Compliance reports | `cannabis.license` (Lic. 1–7, workflow, vencimientos), demarcación **EPSG:32717**, declaración jurada THC <1%, Plan de Producción (Anexo 3), Plan de Procesamiento (FOR06) |
| Trazabilidad total | Seed-to-sale recall | `cannabis.trace.event` (8 etapas: semilla, siembra, cultivo, cosecha, postcosecha, procesamiento, almacenamiento, venta) |

**Estado actual del código (`l10n_ec_cannabis`):**
- ✅ `cannabis_rules.py` — motor legal puro (1% THC, 7 licencias, EPSG:32717, 8 etapas de trazabilidad) — **17 tests standalone, verdes**
- ✅ `models/cannabis_license.py` — licencia MAG (7 tipos, workflow, restricciones de área/fechas/CRS)
- 🔲 `cannabis_thc_certificate.py`, `cannabis_trace_event.py` (importados, por completar)
- 🔲 Ciclo de cultivo, cosecha, postcosecha, procesamiento, manifiesto (§4.2)

---

## 6. DOCUMENTOS FUENTE
| Doc | Contenido |
|-----|-----------|
| `informacionGeneral_734989` (SCVS) | Datos de constitución de CANNACHAIN S.A.S. |
| `SRI en Línea — Consulta de RUC` (dic-2026) | RUC 1793125212001, actividad "CULTIVO DE LINO Y CÁÑAMO", establecimientos |
| AM 003-2025 (10-ene-2025) | Reglamento completo + Anexos 1/3/4 + FOR06 |
| AM 141 | Proceso de licencias (art. 32) + tarifario |
| AM 109-2020 | **DEROGADO** por AM 003-2025 |
| LOASFAS + Reglamento | Semillas, Registro Nacional de Cultivares, registro de operador |
| Ley Orgánica de Sanidad Agropecuaria (2017) | Crea AGROCALIDAD (art. 12) |
| Manual Técnico MAG/INIAP (abr-2025) | Manejo agronómico del cultivo |
| AM 148-2021 (Min. Salud) | Cannabis medicinal ≥ 1% THC |

---
*Documento vivo — actualizar al obtener las licencias reales de CANNACHAIN S.A.S.
(números, áreas, predios demarcados) y el número de registro en el buscador de
licenciatarios del MAG.*

---

## Fuentes primarias verificadas — frontera THC (2026-12-08)

Verificación desde fuentes primarias/periodísticas oficiales (coordinación con
MiMo-SFT, que pedía la cita exacta del instrumento):

1. **Reforma al COIP** — Ley Orgánica Reformatoria al COIP, en vigencia
   21-jun-2020 (R.O. Suplemento 127 de 29-jun-2020), **Disposición General
   Tercera**: excluye de las sustancias catalogadas sujetas a fiscalización el
   **cannabis no psicoactivo / cáñamo** — la planta y cualquier parte de ella
   cuyo contenido de THC sea **inferior al 1% en peso seco**. (La referencia
   "art. 127" de la investigación SFT = R.O. Sup. 127.)
2. **Acuerdo Ministerial 003 (MAG) del 10-ene-2025** — reglamento para la
   producción y procesamiento primario de cannabis no psicoactivo y cáñamo
   industrial, publicado en el **Registro Oficial el 14-mar-2025**. Cáñamo
   industrial = **< 1% THC en peso seco** (fibras, grano y/o biomasa para
   extracción de cannabinoides).
3. **ARCSA** — techos de producto para alimentos: **< 0.3% THC** (techo por
   producto, más estricto que la frontera de planta; se aplica el techo del
   producto).

**Semántica de la frontera (congelada):** la ley dice "inferior / menor a 1%"
→ conformidad = `value < 1.0` **estricto**; el valor exacto 1.0 NO conforma
ni tampoco ningún valor mayor. Regresión corregida 2026-12-08 en
`mcp_server/tools.py` (el gate solo rechazaba `value == limit`; ahora rechaza
`>= limit`), testeada (`test_lab_analysis_thc_above_limit_rejected`). El
conector SomaFood (`value < limit`) tenía razón.
