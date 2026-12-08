# ISO-EC-08 — Crop-Type Benchmark & Scope of Work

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

---

## PARTE 1 — BENCHMARK: BANANO (R1: FertiGlobal CMP)

### 1.1 Qué hace FertiGlobal (referencia)

| Capacidad | Descripción | Nivel |
|-----------|-------------|-------|
| **Programa por etapas fenológicas** | Manejo diferenciado por etapa: siembra → desarrollo vegetativo → floración → llenado → cosecha → poscosecha | ⭐⭐⭐⭐⭐ |
| **8 tecnologías de nutrición** | EnNuVi (defensa), FOLIFLO (suspensión), FOLISTIM (bioestimulación), FOLIAREL (boro), ACES (escudo biológico), FOLIMAC (nitrógeno), FOLIKEL (quelación), FOLIEASE (eficiencia) | ⭐⭐⭐⭐⭐ |
| **Recomendación por geografía** | Programa personalizado según zona, suelo, clima | ⭐⭐⭐⭐ |
| **Sostenibilidad** | Certificaciones, ENVision (EU Life project) | ⭐⭐⭐⭐ |
| **Formulación de productos** | Cada tecnología = línea de productos específicos | ⭐⭐⭐⭐⭐ |

### 1.2 Gap analysis: lo que necesitamos en Odoo vs. FertiGlobal

| Feature FertiGlobal | Estado actual Odoo | Gap | Prioridad |
|--------------------|--------------------|-----|-----------|
| Manejo por etapa fenológica del banano | ❌ No existe | **CRÍTICO** | P0 |
| Plan de fertilización por etapa | ❌ No existe | **CRÍTICO** | P0 |
| Registro de aplicaciones (producto, dosis, fecha, intervalo seguridad) | 🟠 Parcial (MAGAP BPA tiene free-text) | **ALTO** | P1 |
| Calendario agronómico (siembra, deshije, floración, corte) | ❌ No existe | **ALTO** | P1 |
| Control de plagas/enfermedades (Sigatoka, Moko, Nemátodos) | ❌ No existe | **ALTO** | P1 |
| Rendimiento por hectárea (racimos/ha/año) | ❌ No existe | **ALTO** | P1 |
| Trazabilidad de corte → empaque → exportación | 🟠 MAGAP tiene lote básico | **ALTO** | P1 |
| Registro de suelo/análisis foliar | ❌ No existe | MEDIO | P2 |
| Costos de producción por ha | ❌ No existe | **ALTO** | P1 |
| Certificaciones (GlobalG.A.P., Rainforest, Organic) | 🟠 BPA existe pero no certificaciones internacionales | MEDIO | P2 |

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

## PARTE 2 — BENCHMARK: CACAO (R2: CacaoX App)

### 2.1 Qué hace CacaoX (referencia)

| Capacidad | Descripción | Nivel |
|-----------|-------------|-------|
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

### 2.2 Gap analysis: lo que necesitamos en Odoo vs. CacaoX

| Feature CacaoX | Estado actual Odoo | Gap | Prioridad |
|---------------|--------------------|-----|-----------|
| QR por árbol/individuo | ❌ No existe | **CRÍTICO** | P0 |
| Perfil del árbol (variedad, siembra, GPS, estado) | 🟠 MAGAP tiene "crop declaration" pero no por árbol | **CRÍTICO** | P0 |
| Tracking de mazorcas por árbol | ❌ No existe | **CRÍTICO** | P0 |
| Registro de actividades (poda, fertilización, scouting) | 🟠 MAGAP BPA tiene `protocol_items` free-text | **ALTO** | P1 |
| Analytics: seed vs grafted | ❌ No existe | **ALTO** | P1 |
| Underperformer alerts | ❌ No existe | **ALTO** | P1 |
| Variety performance ranking | ❌ No existe | MEDIO | P2 |
| Offline mode (field data collection) | ❌ No existe | **ALTO** | P1 |
| Moon phase windows | ❌ No existe | BAJO | P3 |
| Weather integration | ❌ No existe | MEDIO | P2 |
| Team collaboration (roles por trabajador) | ✅ Odoo tiene roles nativos | ✅ OK | — |
| Precocious tree detection | ❌ No existe | MEDIO | P2 |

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

---

## PARTE 3 — BENCHMARK: CAFÉ (R3: FoodReady + 8 soluciones)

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

### 3.2 Qué necesitamos en Odoo para café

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

### 3.3 Especificación funcional — Módulo Café (`l10n_ec_coffee`)

**Modelos requeridos:**

```
l10n_ec.coffee.lot            — Lote de café verde (finca/origen, cooperativa, variedad, proceso, humedad, kg)
l10n_ec.coffee.quality        — Control de calidad (puntaje SCA, defectos, humedad, taza, notas)
l10n_ec.coffee.roasting       — Lote de tostado (fecha, kg verde, kg tostado, % merma, perfil, temperatura)
l10n_ec.coffee.blend          — Mezclas (proporción por lote de origen)
l10n_ec.coffee.certification  — Certificaciones (Orgánico, Fair Trade, Rainforest, 4C, UTZ)
l10n_ec.coffee.traceability   — Trazabilidad completa (finca → beneficio → secado → tostado → empaque → cliente)
l10n_ec.coffee.landed_cost    — Costos de importación (flete, seguro, aduana, transporte local)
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

### Lo que los 3 benchmarks demuestran:

1. **Banano (FertiGlobal)**: El manejo por ETAPA FENOLÓGICA es el core. Sin esto, no hay programación agronómica real. Necesitamos: plot → growth stage → treatment plan → harvest → yield.

2. **Cacao (CacaoX)**: El QR POR ÁRBOL + analytics de productividad es lo que separa un "ERP genérico" de un "sistema de precisión agrícola". Necesitamos: tree QR → harvest per tree → variety analytics → underperformer alerts.

3. **Café (FoodReady benchmark)**: La TRAZABILIDAD + % MERMA + QUALITY CONTROL son los 3 pilares. Sin mock recall <30 min y sin % merma en BOM, no hay compliance serio. Necesitamos: coffee lot → quality → roasting batch (with shrinkage) → traceability chain → mock recall.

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
