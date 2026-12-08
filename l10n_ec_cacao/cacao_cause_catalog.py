# -*- coding: utf-8 -*-
"""Cacao phytosanitary cause catalog — pure logic (no Odoo imports).

Frozen catalog of phytosanitary causes for cacao in Ecuador: 8 enfermedades,
11 plagas y 8 deficiencias nutricionales, más el código abierto "Otro".
Single source of truth for the ``l10n_ec.cacao.health`` Selection fields and
for the ``cause_code`` vocabulary shared with the SFT AI agent — the Odoo
model builds its selections from ``CAUSE_CODE_GROUPS`` so the catalog and the
UI can never diverge.

AI boundary rule: el reconocimiento de imágenes es exclusivo del agente IA
existente en SomaFood; Odoo solo persiste y orquesta.  The helpers here only
decide how a diagnosis response maps to stored fields — no inference.

Ecuadorian base:
  * ARCSA — registro sanitario de productos de control fitosanitario.
  * MAGAP — BPA, manejo integrado de plagas (MIP), trazabilidad por lote.
  * MAATE — registro y disposición de envases de agroquímicos.
"""
import json

# --- Frozen cause catalog -------------------------------------------------

CAUSE_TYPE_LABELS = {
    "disease": "Enfermedad",
    "pest": "Plaga",
    "nutrient_deficiency": "Deficiencia Nutricional",
    "other": "Otro",
}

# Frozen (code, label) pairs per cause type.  Single source of truth for both
# the Odoo Selection fields and the cause_type/cause_code coherence rule.
CAUSE_CODE_GROUPS = {
    "disease": (
        ("witches_broom", "Escoba de Bruja (Moniliophthora perniciosa)"),
        ("moniliasis", "Moniliasis / Mazorca Helada (Moniliophthora roreri)"),
        ("black_pod", "Mazorca Negra (Phytophthora spp.)"),
        ("ceratocystis", "Mal-do-Facão (Ceratocystis spp.)"),
        ("root_rot", "Pudrición Radical (Rosellinia / Phytophthora)"),
        ("thread_blight", "Enfermedad del Hilo (Marasmius / Septobasidium)"),
        ("leaf_spot", "Ojo de Gallo (Phyllosticta / Cercospora)"),
        ("nursery_damping_off", "Muerte de Almácigo (Pythium / Rhizoctonia)"),
    ),
    "pest": (
        ("monalonion", "Monalonion spp. (Mosquito / Bicho)"),
        ("steirastoma", "Steirastoma marmoratum (Barrenador del Tallo)"),
        ("carmenta", "Carmenta spp. (Barrenador de la Mazorca)"),
        ("leaf_cutter_ant", "Hormiga Arriera (Atta / Acromyrmex)"),
        ("mealybug", "Cochinilla (Planococcus citri)"),
        ("aphid", "Pulgón (Toxoptera aurantii)"),
        ("pod_mite", "Ácaro de la Mazorca (Aceria guerreronis)"),
        ("nematode", "Nematodos (Radopholus / Pratylenchus / Meloidogyne)"),
        ("thrips", "Trips (Selenothrips rubrocinctus)"),
        ("scale_insect", "Escamas (Coccidae)"),
        ("coreid_bug", "Chinche de la Mazorca (Amblypelta spp.)"),
    ),
    "nutrient_deficiency": (
        ("def_n", "Nitrógeno (N)"),
        ("def_p", "Fósforo (P)"),
        ("def_k", "Potasio (K)"),
        ("def_ca", "Calcio (Ca)"),
        ("def_mg", "Magnesio (Mg)"),
        ("def_b", "Boro (B)"),
        ("def_fe", "Hierro (Fe)"),
        ("def_zn", "Zinc (Zn)"),
    ),
    "other": (
        ("other", "Otro"),
    ),
}

# Flat code → label map derived from the frozen groups.
CAUSE_CODE_LABELS = {
    code: label
    for group in CAUSE_CODE_GROUPS.values()
    for code, label in group
}


# --- Selection builders (Odoo fields are constructed from these) ----------

def cause_type_selection():
    """[(value, label), ...] for the ``cause_type`` Selection field."""
    return [(cause_type, CAUSE_TYPE_LABELS[cause_type])
            for cause_type in CAUSE_CODE_GROUPS]


def cause_code_selection():
    """[(value, label), ...] for the ``cause_code`` Selection field.

    Flattens ``CAUSE_CODE_GROUPS`` in group order so the Odoo Selection
    always covers exactly the frozen catalog.
    """
    return [(code, label)
            for group in CAUSE_CODE_GROUPS.values()
            for code, label in group]


def cause_codes(cause_type):
    """Frozen code tuple belonging to one cause type."""
    return tuple(code for code, _label in CAUSE_CODE_GROUPS.get(cause_type, ()))


def cause_type_for_code(cause_code):
    """Cause type owning ``cause_code``, or None when the code is unknown."""
    for cause_type, group in CAUSE_CODE_GROUPS.items():
        for code, _label in group:
            if code == cause_code:
                return cause_type
    return None


# --- AI diagnosis seam (persist-only, no inference) ------------------------

def plan_ai_result(response, current_cause_code=None):
    """Map an AI diagnosis response to ``l10n_ec.cacao.health`` field updates.

    ``response`` keys: ``cause_code`` (optional), ``cause_label``,
    ``confidence`` (0–1), ``recommendation``, ``agent_ref``, ``raw``.

    * ``diagnosis_source`` is ``ai`` when no cause code was set yet and
      ``mixed`` when the manual catalog entry stays (it may differ).
    * When ``response['cause_code']`` matches a frozen catalog code, the
      manual ``cause_code``/``cause_type`` are filled from the catalog
      lookup.  An unknown code is NEVER guessed: the manual fields are left
      untouched and only the raw response is kept.

    Returns a dict of field updates; raises ``ValueError`` for a non-dict
    response or a confidence outside [0, 1].
    """
    if not isinstance(response, dict):
        raise ValueError("plan_ai_result: response must be a dict")

    raw_confidence = response.get("confidence")
    confidence = (0.0 if raw_confidence in (None, "")
                  else float(raw_confidence))
    if not 0.0 <= confidence <= 1.0:
        raise ValueError(
            "plan_ai_result: confidence must be within [0, 1], got %r"
            % (raw_confidence,)
        )

    updates = {
        "diagnosis_source": "ai" if not current_cause_code else "mixed",
        "ai_diagnosis": response.get("cause_label") or False,
        "ai_confidence": confidence,
        "ai_recommendation": response.get("recommendation") or False,
        "ai_agent_ref": response.get("agent_ref") or False,
        "ai_raw": response.get("raw") or json.dumps(
            response, ensure_ascii=False, sort_keys=True, default=str,
        ),
    }

    matched = response.get("cause_code")
    if matched in CAUSE_CODE_LABELS:
        updates["cause_code"] = matched
        updates["cause_type"] = cause_type_for_code(matched)
    return updates
