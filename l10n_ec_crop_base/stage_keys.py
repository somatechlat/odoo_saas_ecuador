# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
#
# Copyright 2026 Somatech.dev
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
"""Frozen crop STAGE-KEY contract — shared with SomaFood (docs/29).

Canonical stage identity shared by both systems so a crop-protocol /
day-after-sowing task in Odoo and a process-pack stage in SomaFood are
the SAME stage.  Frozen 2026-12-08 alongside the crop-code freeze
(``banana``/``plantain``/``cacao``/``coffee``):

* ``ban_*`` (16 stages) — banana; ``plantain`` shares the ``ban_*``
  stage identity (SomaFood packs are keyed banana/coffee/cacao; there
  is no separate plantain pack).
* ``cof_*`` (21 stages) — coffee.
* ``cac_*`` (17 stages) — cacao (spelling frozen: ``cac_*``, NOT
  ``coc_*``; the crop is *cacao*, *cocoa* = processed products only).

NEW stage keys: propose first, add to both sides before use (same rule
as crop codes and LAB analyte codes).

CTE class mapping (MiMo-SFT freeze correction, 2026-12-08): pre-harvest
class ``P`` = ``agronomic_activity`` CTE (GLOBALG.A.P. activity record);
``T`` = ``processing``; ``C`` = ``cooling`` CTE (REQ-13 cold chain);
``H`` = harvest, ``IP`` = initial packing (TLC assignment point),
``S`` = shipping, ``Q`` = quality record, ``R`` = retail.
"""

#: Frozen stage keys in docs/29 order (sequence = process order).
STAGE_KEYS = {
    "banana": [
        "ban_nursery_propagation",
        "ban_planting_establishment",
        "ban_desuckering",
        "ban_deleafing",
        "ban_flowering_bunch_development",
        "ban_bunch_bagging_tagging",
        "ban_propping",
        "ban_harvest_bunch_cutting",
        "ban_dehandling",
        "ban_washing_delatexing",
        "ban_crown_treatment",
        "ban_grading_cluster_packing",
        "ban_palletizing_cooling",
        "ban_export_transport",
        "ban_ripening",
        "ban_dispatch_distribution",
    ],
    "plantain": [
        "ban_nursery_propagation",
        "ban_planting_establishment",
        "ban_desuckering",
        "ban_deleafing",
        "ban_flowering_bunch_development",
        "ban_bunch_bagging_tagging",
        "ban_propping",
        "ban_harvest_bunch_cutting",
        "ban_dehandling",
        "ban_washing_delatexing",
        "ban_crown_treatment",
        "ban_grading_cluster_packing",
        "ban_palletizing_cooling",
        "ban_export_transport",
        "ban_ripening",
        "ban_dispatch_distribution",
    ],
    "cacao": [
        "cac_nursery_seedling",
        "cac_grafting_clone_production",
        "cac_hardening_off",
        "cac_field_planting",
        "cac_shade_management",
        "cac_weeding_slashing",
        "cac_formative_pruning",
        "cac_sanitary_pruning",
        "cac_phytosanitary_management",
        "cac_flowering_pollination",
        "cac_harvest_pod_picking",
        "cac_pod_breaking",
        "cac_fermentation",
        "cac_drying",
        "cac_grading_cut_test",
        "cac_bagging_storage",
        "cac_export_shipping",
    ],
    "coffee": [
        "cof_nursery_propagation",
        "cof_shade_establishment",
        "cof_field_planting",
        "cof_field_establishment",
        "cof_fertilization",
        "cof_pruning_desuckering",
        "cof_shade_management",
        "cof_flowering_fruit_development",
        "cof_pest_disease_management",
        "cof_harvest_picking",
        "cof_cherry_reception_sorting",
        "cof_pulping",
        "cof_fermentation",
        "cof_washing_grading",
        "cof_drying",
        "cof_resting_conditioning",
        "cof_hulling",
        "cof_cleaning_grading_sorting",
        "cof_quality_classification",
        "cof_storage",
        "cof_export_shipping",
    ],
}

#: Frozen labels (stage_key -> operation name).
STAGE_LABELS = {
    "ban_nursery_propagation": "Nursery & planting material production",
    "ban_planting_establishment": "Planting & stand establishment",
    "ban_desuckering": "Desuckering & follower selection",
    "ban_deleafing": "Deleafing / leaf sanitation",
    "ban_flowering_bunch_development": "Flowering, bunch development & fruit care",
    "ban_bunch_bagging_tagging": "Bunch bagging & ribbon tagging",
    "ban_propping": "Propping (bunch support)",
    "ban_harvest_bunch_cutting": "Harvest (bunch cutting)",
    "ban_dehandling": "Dehandling (packhouse)",
    "ban_washing_delatexing": "Washing, brushing & delatexing",
    "ban_crown_treatment": "Crown treatment (crown-rot control)",
    "ban_grading_cluster_packing": "Grading, cluster formation & box packing",
    "ban_palletizing_cooling": "Palletizing & cooling",
    "ban_export_transport": "Refrigerated export transport",
    "ban_ripening": "Controlled ripening",
    "ban_dispatch_distribution": "Dispatch to retail / repacking",
    "cof_nursery_propagation": "Nursery & seedling production",
    "cof_shade_establishment": "Shade-tree establishment",
    "cof_field_planting": "Field planting",
    "cof_field_establishment": "Young-block establishment care",
    "cof_fertilization": "Fertilization & nutrition",
    "cof_pruning_desuckering": "Pruning & desuckering",
    "cof_shade_management": "Shade management",
    "cof_flowering_fruit_development": "Flowering & cherry development",
    "cof_pest_disease_management": "Pest & disease management (IPM)",
    "cof_harvest_picking": "Harvest (selective picking / stripping)",
    "cof_cherry_reception_sorting": "Reception, floatation & pre-cleaning",
    "cof_pulping": "Pulping (depulping)",
    "cof_fermentation": "Fermentation (mucilage breakdown)",
    "cof_washing_grading": "Washing & water grading",
    "cof_drying": "Drying (patio / raised bed / mechanical)",
    "cof_resting_conditioning": "Resting / curing",
    "cof_hulling": "Hulling / milling",
    "cof_cleaning_grading_sorting": "Cleaning, grading & sorting",
    "cof_quality_classification": "Quality evaluation & classification",
    "cof_storage": "Storage of green coffee",
    "cof_export_shipping": "Export shipping",
    "cac_nursery_seedling": "Nursery & seedling production",
    "cac_grafting_clone_production": "Grafting / clonal propagation",
    "cac_hardening_off": "Hardening off",
    "cac_field_planting": "Field planting",
    "cac_shade_management": "Shade management",
    "cac_weeding_slashing": "Weeding & slashing",
    "cac_formative_pruning": "Formative pruning / training",
    "cac_sanitary_pruning": "Sanitary & structural pruning (mature)",
    "cac_phytosanitary_management": "Phytosanitary management",
    "cac_flowering_pollination": "Flowering & pollination",
    "cac_harvest_pod_picking": "Harvest (pod picking)",
    "cac_pod_breaking": "Pod storage & pod breaking",
    "cac_fermentation": "Fermentation",
    "cac_drying": "Drying (sun / solar / artificial)",
    "cac_grading_cut_test": "Grading & cut test",
    "cac_bagging_storage": "Bagging & storage",
    "cac_export_shipping": "Export shipping",
}

#: Frozen CTE class per stage_key (see module docstring).
#:
#: Derivation rule (SomaFood docs/29_CROP_PROCESS_PACKS.md, §3 lifecycle
#: table "Stage → CTE mapping" vs. the per-stage CTE/KDE class-note column
#: of §4/§5): the §3 lifecycle table's CTE class where §3 names the
#: stage/range; otherwise the FIRST code of the stage's §4/§5 class-note
#: column.  §3 takes precedence over the per-stage note whenever both
#: name the stage (e.g. ``cac_drying`` note says ``Q`` but §3 puts it in
#: the ``cac_pod_breaking``→``cac_drying`` processing chain →
#: ``processing``).  Multi-code notes resolve to their first code
#: (e.g. ``ban_dispatch_distribution`` ``S``/``R`` → ``shipping``).
STAGE_CLASSES = {
    # Banana (16)
    "ban_nursery_propagation": "agronomic_activity",
    "ban_planting_establishment": "agronomic_activity",
    "ban_desuckering": "agronomic_activity",
    "ban_deleafing": "agronomic_activity",
    "ban_flowering_bunch_development": "agronomic_activity",
    "ban_bunch_bagging_tagging": "agronomic_activity",
    "ban_propping": "agronomic_activity",
    "ban_harvest_bunch_cutting": "harvest",
    "ban_dehandling": "initial_packing",
    "ban_washing_delatexing": "quality",
    "ban_crown_treatment": "quality",
    "ban_grading_cluster_packing": "initial_packing",
    "ban_palletizing_cooling": "cooling",
    "ban_export_transport": "shipping",
    "ban_ripening": "processing",
    "ban_dispatch_distribution": "shipping",
    # Coffee (21)
    "cof_nursery_propagation": "agronomic_activity",
    "cof_shade_establishment": "agronomic_activity",
    "cof_field_planting": "agronomic_activity",
    "cof_field_establishment": "agronomic_activity",
    "cof_fertilization": "agronomic_activity",
    "cof_pruning_desuckering": "agronomic_activity",
    "cof_shade_management": "agronomic_activity",
    "cof_flowering_fruit_development": "agronomic_activity",
    "cof_pest_disease_management": "agronomic_activity",
    "cof_harvest_picking": "harvest",
    "cof_cherry_reception_sorting": "quality",
    "cof_pulping": "processing",
    "cof_fermentation": "processing",
    "cof_washing_grading": "processing",
    "cof_drying": "processing",
    "cof_resting_conditioning": "processing",
    "cof_hulling": "processing",
    "cof_cleaning_grading_sorting": "initial_packing",
    "cof_quality_classification": "quality",
    "cof_storage": "quality",
    "cof_export_shipping": "shipping",
    # Cacao (17)
    "cac_nursery_seedling": "agronomic_activity",
    "cac_grafting_clone_production": "agronomic_activity",
    "cac_hardening_off": "agronomic_activity",
    "cac_field_planting": "agronomic_activity",
    "cac_shade_management": "agronomic_activity",
    "cac_weeding_slashing": "agronomic_activity",
    "cac_formative_pruning": "agronomic_activity",
    "cac_sanitary_pruning": "agronomic_activity",
    "cac_phytosanitary_management": "agronomic_activity",
    "cac_flowering_pollination": "agronomic_activity",
    "cac_harvest_pod_picking": "harvest",
    "cac_pod_breaking": "processing",
    "cac_fermentation": "processing",
    "cac_drying": "processing",
    "cac_grading_cut_test": "initial_packing",
    "cac_bagging_storage": "initial_packing",
    "cac_export_shipping": "shipping",
}

#: Crop code -> family prefix of its stage keys.
CROP_STAGE_PREFIX = {
    "banana": "ban_",
    "plantain": "ban_",
    "cacao": "cac_",
    "coffee": "cof_",
}

#: CTE class code -> label (MiMo-SFT freeze correction, 2026-12-08).
CLASS_LABELS = {
    "agronomic_activity": "Labor agronómica (CTE agronomic_activity)",
    "harvest": "Cosecha (CTE harvest)",
    "cooling": "Enfriado (CTE cooling, REQ-13 cadena de frío)",
    "initial_packing": "Empaque inicial / asignación TLC (CTE initial_packing)",
    "processing": "Procesamiento / transformación (CTE processing)",
    "shipping": "Embarque (CTE shipping)",
    "quality": "Registro de calidad",
    "retail": "Venta al detal / repacking",
    "other": "Otro",
}

#: Crop catalog category -> stage-key family prefix.
CATEGORY_STAGE_PREFIX = {
    "banana": "ban_",
    "cacao": "cac_",
    "coffee": "cof_",
}


def stage_key_valid(crop_code, stage_key):
    """True iff ``stage_key`` belongs to the frozen family of ``crop_code``.

    ``plantain`` shares the ``ban_*`` family.  Unknown crop codes and
    unknown keys return False — never guess a mapping.
    """
    keys = STAGE_KEYS.get((crop_code or "").strip().lower())
    return bool(keys and stage_key in keys)


def family_for_category(category):
    """Stage-key family prefix for a crop catalog category (or None)."""
    return CATEGORY_STAGE_PREFIX.get((category or "").strip().lower())
