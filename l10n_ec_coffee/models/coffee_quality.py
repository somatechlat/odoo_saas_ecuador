# -*- coding: utf-8 -*-
"""Coffee quality control (SCA cupping + defects).

Records the SCA score, defects, moisture and cup notes per lot.  A score
≥ 80 flags the lot as specialty (Ecuadorian specialty-coffee market).

Ecuadorian base:
  * ARCSA — requisitos sanitarios del café procesado.
  * MAGAP — estándares de calidad para exportación.
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

SPECIALTY_THRESHOLD = 80.0


class L10nEcCoffeeQuality(models.Model):
    _name = "l10n_ec.coffee.quality"
    _description = "Coffee Quality Control"
    _order = "date desc, id desc"

    lot_id = fields.Many2one(
        "l10n_ec.coffee.lot", "Lot", required=True, ondelete="cascade",
    )
    date = fields.Date("Cupping Date", required=True, default=fields.Date.today)
    sca_score = fields.Float("SCA Score", default=0.0)
    defects = fields.Integer("Defects", default=0)
    moisture_pct = fields.Float("Moisture (%)", default=11.0)
    cup_notes = fields.Text("Cup Notes")

    @api.depends("sca_score")
    def _compute_is_specialty(self):
        for rec in self:
            rec.is_specialty = (rec.sca_score or 0.0) >= SPECIALTY_THRESHOLD

    is_specialty = fields.Boolean(
        string="Specialty", compute="_compute_is_specialty",
    )

    @api.constrains("sca_score", "defects", "moisture_pct")
    def _check_values(self):
        for rec in self:
            if rec.sca_score < 0 or rec.sca_score > 100:
                raise ValidationError(_("SCA score must be between 0 and 100."))
            if rec.defects < 0:
                raise ValidationError(_("Defects cannot be negative."))
            if rec.moisture_pct < 0 or rec.moisture_pct > 100:
                raise ValidationError(_("Moisture must be between 0 and 100%."))
