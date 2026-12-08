# -*- coding: utf-8 -*-
"""Ecuadorian cannabis / cáñamo legal rules — pure logic (no Odoo imports).

Single source of truth for the controlled-substance/agro-industrial boundary
and its compliance arithmetic.  Verified against Ecuadorian law only:

  * Ley Orgánica de Prevención Integral del Fenómeno Socio Económico de las
    Drogas y de Regulación y Control del Uso de Sustancias Catalogadas
    Sujetas a Fiscalización (RO Sup. 615, ref. 2020), **Disposición General
    Tercera**: excluye del régimen de fiscalización al *cannabis no
    psicoactivo o cáñamo*, entendido como la planta (y cualquier parte) con
    contenido de delta-9-tetrahidrocannabinol (THC) **inferior al 1% en peso
    seco**; su regulación es competencia de la Autoridad Agraria Nacional.
  * **Acuerdo Ministerial 003 (2025)** — Reglamento de Producción y
    Procesamiento Primario de Cannabis No Psicoactivo y Cáñamo Industrial
    (derogó el AM 109/2020). Define las 7 licencias MAG, la declaración
    jurada de THC, el plan de producción agrícola y la **trazabilidad
    completa desde la semilla hasta la venta**.
  * **Acuerdo Ministerial 148-2021 (Ministerio de Salud)** — uso terapéutico,
    prescripción y dispensación del cannabis medicinal: THC < 1% → receta
    común; THC >= 1% → medicamento sujeto a fiscalización (receta especial).

The 1% THC (dry-weight) threshold is the single dividing line of the entire
Ecuadorian cannabis architecture.  Everything here derives from it.
"""

# --- Legal constants (verbatim thresholds) ---------------------------------

# Disposición General Tercera: "inferior al 1% en peso seco".
THC_NON_PSYCHOACTIVE_MAX_PCT = 1.0

# Acuerdo Ministerial 003 (2025) — demarcación de área: shapefile UTM WGS84
# Zona 17 Sur (EPSG:32717).
DEMARCATION_CRS = "EPSG:32717"
DEMARCATION_UTM_ZONE = 17
DEMARCATION_UTM_SOUTH = True

# Acuerdo Ministerial 003 (2025) — 7 tipos de licencia MAG.
LICENSE_TYPES = {
    1: ("Importación y comercialización de material vegetal de propagación",
        "propagacion_importacion"),
    2: ("Siembra y producción de material vegetal de propagación",
        "propagacion_produccion"),
    3: ("Cultivo de cannabis no psicoactivo", "cultivo_no_psicoactivo"),
    4: ("Cultivo de cáñamo industrial", "cultivo_canamo"),
    5: ("Procesamiento de cannabis no psicoactivo y derivados / postcosecha",
        "procesamiento"),
    6: ("Fitomejoramiento, bancos de germoplasma e investigación",
        "investigacion"),
    7: ("Adquisición de derivados/biomasa/flor para comercialización",
        "comercializacion"),
}

# Licencias que autorizan CULTIVO (siembra → cosecha) de la planta.
CULTIVATION_LICENSE_TYPES = (3, 4)

# Etapas obligatorias de la trazabilidad semilla → venta (AM 003-2025).
TRACE_STAGES = (
    "semilla",
    "siembra",
    "cultivo",
    "cosecha",
    "postcosecha",
    "procesamiento",
    "almacenamiento",
    "venta",
)


# --- Pure functions --------------------------------------------------------

def is_non_psychoactive(thc_pct):
    """True iff THC < 1% (dry weight) → cannabis no psicoactivo / cáñamo.

    Disposición General Tercera: strict "inferior a 1%" — exactly 1.0% is
    already a psychoactive/controlled plant.
    """
    if thc_pct is None:
        raise ValueError("is_non_psychoactive: thc_pct es requerido")
    if thc_pct < 0:
        raise ValueError("is_non_psychoactive: thc_pct no puede ser negativo")
    return float(thc_pct) < THC_NON_PSYCHOACTIVE_MAX_PCT


def thc_category(thc_pct):
    """Return the legal category for a THC percentage.

    * ``canamo_no_psicoactivo`` — THC < 1% (Autoridad Agraria / MAG)
    * ``sustancia_fiscalizada``  — THC >= 1% (control de drogas)
    """
    return "canamo_no_psicoactivo" if is_non_psychoactive(thc_pct) else "sustancia_fiscalizada"


def prescription_type(thc_pct):
    """Receta exigida (AM 148-2021, Min. Salud).

    * ``comun``    — producto con THC < 1% (receta médica común)
    * ``especial`` — THC >= 1% (medicamento sujeto a fiscalización)
    """
    return "comun" if is_non_psychoactive(thc_pct) else "especial"


def is_license_type_valid(license_type):
    """True iff ``license_type`` is one of the 7 MAG license types (AM 003)."""
    try:
        return int(license_type) in LICENSE_TYPES
    except (TypeError, ValueError):
        return False


def authorizes_cultivation(license_type):
    """True iff the license type authorizes planting/cultivation (types 3/4)."""
    try:
        return int(license_type) in CULTIVATION_LICENSE_TYPES
    except (TypeError, ValueError):
        return False


def validate_demarcation_crs(zone, south):
    """Validate the shapefile demarcation CRS (UTM WGS84 Zone 17S).

    Returns True only for the exact CRS mandated by AM 003-2025.
    """
    try:
        return int(zone) == DEMARCATION_UTM_ZONE and bool(south) == DEMARCATION_UTM_SOUTH
    except (TypeError, ValueError):
        return False


def traceability_complete(stages_present):
    """True iff the seed-to-sale chain has every mandatory stage (AM 003).

    ``stages_present``: iterable of stage codes actually recorded.  A gap in
    the chain breaks the legal traceability requirement.
    """
    present = set(stages_present)
    return all(stage in present for stage in TRACE_STAGES)


def missing_trace_stages(stages_present):
    """Return the list of mandatory trace stages not yet recorded."""
    present = set(stages_present)
    return [s for s in TRACE_STAGES if s not in present]
