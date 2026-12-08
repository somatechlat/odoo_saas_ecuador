# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
#
# Copyright 2026 Somatech.dev
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
"""Frozen LAB analyte code list — shared contract (Odoo <-> SomaFood).

This module is the single source of truth for laboratory analyte codes,
their panels, canonical units and documented legal limits.  It is pure
Python (no Odoo imports) so both the Odoo model (``l10n_ec.agro.analysis``),
the MCP tool (``record_lab_analysis``) and the SomaFood bridge reference the
same frozen list — the same shared-code pattern used for crop codes
(``banana``/``plantain``/``cacao``/``coffee``).

Code rules (frozen 2026-12-08):
  * codes are lowercase ASCII slugs;
  * NEW codes: propose first, add to this catalog on both sides before use;
  * a code's panel, unit and legal limit are properties OF THE CODE (never
    invented per record).

Legal base of the documented limits:
  * ``thc`` — Disposición General Tercera de la Ley Orgánica de Prevención
    Integral del Fenómeno Socioeconómico de las Drogas y de Regulación y
    Control del Uso de Sustancias Catalogadas Sujetas a Fiscalización,
    reformada por el art. 127 de la Ley Orgánica Reformatoria al Código
    Orgánico Integral Penal (RO Sup. 107, 24-XII-2019): cannabis no
    psicoactivo / cáñamo = THC **inferior a 1% en peso seco**.  The boundary
    is STRICT: a result of exactly 1% is a controlled substance.
    Analysis by a laboratory accredited by SAE under NTE INEN-ISO/IEC
    17025:2018 with THC-in-plant-samples scope (AM 003-2025, def. 23,
    Anexo 4 = harvest sampling guide).
  * ``residuos`` — MAATE Acuerdo 367 (residuos de plaguicidas) / ARCSA
    LMR per destination market.
  * ``humedad`` for cacao: 6-8% target (FAO/ICCO post-harvest); for coffee
    green beans 10-12% (SCA).  Ranges are agronomic targets, NOT legal
    maxima — no ``legal_max`` is therefore declared for ``humedad``.
"""

#: Frozen analyte codes -> {label, unit, panel, legal_max, strict_max}.
#: ``legal_max`` = documented maximum enforced by the FR-AG-03 lab gate.
#: ``strict_max`` = the legal boundary is STRICTLY LESS-THAN (``<``) the
#: maximum (only THC: exactly 1% is a controlled substance).
ANALYTE_CODES = {
    "thc": {
        "label": "Delta-9-THC (peso seco)",
        "unit": "%",
        "panel": "cannabinoides",
        "legal_max": 1.0,
        "strict_max": True,
    },
    "cbd": {
        "label": "CBD (peso seco)",
        "unit": "%",
        "panel": "cannabinoides",
        "legal_max": None,
        "strict_max": False,
    },
    "humedad": {
        "label": "Humedad",
        "unit": "%",
        "panel": "fisicoquimico",
        "legal_max": None,
        "strict_max": False,
    },
    "ph": {
        "label": "pH",
        "unit": "pH",
        "panel": "fisicoquimico",
        "legal_max": None,
        "strict_max": False,
    },
    "indice_fermentacion": {
        "label": "Índice de fermentación (abs 460/530 nm)",
        "unit": "ratio",
        "panel": "calidad",
        "legal_max": None,
        "strict_max": False,
    },
    "cut_test_defectos": {
        "label": "Defectos cut test de 300 granos (ISO 2292/2451)",
        "unit": "%",
        "panel": "calidad",
        "legal_max": None,
        "strict_max": False,
    },
    "defectos": {
        "label": "Defectos de café (muestra de 300 g, SCA)",
        "unit": "n/300g",
        "panel": "calidad",
        "legal_max": None,
        "strict_max": False,
    },
    "puntaje_sca": {
        "label": "Puntaje de taza SCA",
        "unit": "pts",
        "panel": "calidad",
        "legal_max": None,
        "strict_max": False,
    },
    "residuos": {
        "label": "Residuos de plaguicidas vs LMR",
        "unit": "mg/kg",
        "panel": "residuos",
        "legal_max": None,  # LMR depends on destination market (XportPlan rule)
        "strict_max": False,
    },
    "aflatoxinas": {
        "label": "Aflatoxinas",
        "unit": "ug/kg",
        "panel": "micotoxinas",
        "legal_max": None,
        "strict_max": False,
    },
    "metales_pesados": {
        "label": "Metales pesados",
        "unit": "mg/kg",
        "panel": "contaminantes",
        "legal_max": None,
        "strict_max": False,
    },
    "microbiologia": {
        "label": "Microbiología",
        "unit": "UFC/g",
        "panel": "microbiologia",
        "legal_max": None,
        "strict_max": False,
    },
}

#: Frozen panels.
PANELS = {
    "cannabinoides": "Cannabinoides",
    "fisicoquimico": "Fisicoquímico",
    "calidad": "Calidad de producto",
    "residuos": "Residuos de plaguicidas",
    "micotoxinas": "Micotoxinas",
    "contaminantes": "Contaminantes",
    "microbiologia": "Microbiología",
}


def normalize_analyte(raw):
    """Return the canonical code for ``raw`` (lowercase, stripped).

    Does NOT translate or guess: anything that is not a frozen code after
    simple case normalization returns ``None`` (never a fake mapping).
    """
    if raw is None:
        return None
    code = str(raw).strip().lower()
    return code if code in ANALYTE_CODES else None


def is_known_analyte(raw):
    """True iff ``raw`` normalizes to a frozen analyte code."""
    return normalize_analyte(raw) is not None


def panel_for(code):
    """Frozen panel of a frozen analyte code (``None`` if unknown)."""
    entry = ANALYTE_CODES.get(normalize_analyte(code) or "")
    return entry["panel"] if entry else None


def unit_for(code):
    """Canonical unit of a frozen analyte code (``None`` if unknown)."""
    entry = ANALYTE_CODES.get(normalize_analyte(code) or "")
    return entry["unit"] if entry else None


def legal_limit_for(code):
    """Documented legal maximum of a code (``None`` = none documented)."""
    entry = ANALYTE_CODES.get(normalize_analyte(code) or "")
    return entry["legal_max"] if entry else None


def is_strict_max(code):
    """True iff the legal boundary of ``code`` is strict ``<`` (THC: 1%)."""
    entry = ANALYTE_CODES.get(normalize_analyte(code) or "")
    return bool(entry and entry["strict_max"])


def value_conforms(code, value, limit):
    """FR-AG-03 conformity of ``value`` against ``limit`` for ``code``.

    ``limit = 0`` or ``None`` means "no documented limit" -> conforms.
    Strict-boundary codes (THC) conform only when ``value < limit``;
    every other code conforms when ``value <= limit``.  This is the single
    arithmetic used by the Odoo model, the MCP tool and the tests.
    """
    if limit is None or limit <= 0:
        return True
    if is_strict_max(code):
        return value < limit
    return value <= limit
