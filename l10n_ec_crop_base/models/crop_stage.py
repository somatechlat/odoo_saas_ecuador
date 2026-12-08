# -*- coding: utf-8 -*-
"""Frozen crop stage registry — shared stage identity with SomaFood.

Every crop-protocol / day-after-sowing task carries a ``stage_key`` from the
frozen shared contract (``stage_keys.py`` — mirrors SomaFood
docs/29_CROP_PROCESS_PACKS.md §3–§5 one-to-one): ``ban_*`` (16), ``cof_*``
(21), ``cac_*`` (17).  This is what makes a stage in Odoo and a process-pack
stage in SomaFood the SAME stage.

``cte_class`` maps each stage to the trace event class agreed with MiMo-SFT:
pre-harvest ``P`` = agronomic_activity CTE (GLOBALG.A.P. activity record),
``T`` = processing, ``C`` = cooling (REQ-13 cold chain), ``H`` = harvest,
``IP`` = initial packing (TLC assignment point), ``S`` = shipping,
``Q`` = quality record, ``R`` = retail.

Ecuadorian base:
  * MAGAP — BPA: registro de labores agronómicas por lote y etapa.
  * GLOBALG.A.P. FV-GFS 32 — agronomic activity records (accepted by
    Ecuadorian exporters' buyers; implemented as process design only).
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

from ..stage_keys import (
    CLASS_LABELS,
    stage_key_valid,
)


class L10nEcCropStage(models.Model):
    """Frozen crop stage (process order) shared with SomaFood."""
    _name = "l10n_ec.crop.stage"
    _description = "Crop Stage (Frozen Shared Contract)"
    _order = "crop_code, sequence, id"

    name = fields.Char("Stage Name", required=True)
    stage_key = fields.Char(
        "Stage Key", required=True, index=True,
        help="Frozen shared key (ban_*/cof_*/cac_*) — same identity as the "
             "SomaFood process-pack stage.",
    )
    crop_code = fields.Selection(
        [
            ("banana", "Banano"),
            ("plantain", "Plátano"),
            ("cacao", "Cacao"),
            ("coffee", "Café"),
        ],
        string="Crop Code",
        required=True,
        help="Frozen shared crop-type code (banana/plantain/cacao/coffee).",
    )
    sequence = fields.Integer("Process Order", default=10)
    cte_class = fields.Selection(
        [(k, v) for k, v in sorted(CLASS_LABELS.items())],
        string="CTE Class",
        default="agronomic_activity",
        help="Trace-event class agreed with SomaFood (P=agronomic_activity, "
             "T=processing, C=cooling, H=harvest, IP=initial_packing, "
             "S=shipping, Q=quality, R=retail).",
    )
    timing_note = fields.Char(
        "Documented Timing",
        help="Timing as documented in the frozen process pack (docs/29).",
    )
    control_note = fields.Text(
        "Control Parameters",
        help="Documented control parameters of the stage (docs/29).",
    )
    active = fields.Boolean(default=True)

    _sql_constraints = [
        ("crop_key_uniq", "unique(crop_code, stage_key)",
         "The stage key must be unique per crop code."),
    ]

    @api.constrains("crop_code", "stage_key")
    def _check_stage_key_frozen(self):
        for rec in self:
            if not stage_key_valid(rec.crop_code, rec.stage_key):
                raise ValidationError(
                    _("Stage key '%s' is not in the frozen family of crop "
                      "'%s'. NEW stage keys must be proposed and frozen on "
                      "both sides (SomaFood docs/29) before use.")
                    % (rec.stage_key, rec.crop_code)
                )
