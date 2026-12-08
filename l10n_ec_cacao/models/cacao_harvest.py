# -*- coding: utf-8 -*-
"""Cacao harvest — pods (mazorcas) and fresh/dry weight.

Records each harvest: pods count, fresh weight and dry weight.  The
fresh→dry conversion factor is configurable (default ≈ 6:1) via
``ir.config_parameter`` ``l10n_ec.cacao.fresh_to_dry_ratio``.

Ecuadorian base:
  * MAGAP — trazabilidad de lote (cosecha → destino), BPA.
  * Cost accumulation per plot → COGS.
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

DEFAULT_FRESH_TO_DRY = 6.0
PARAM_FRESH_TO_DRY = "l10n_ec.cacao.fresh_to_dry_ratio"


class L10nEcCacaoHarvest(models.Model):
    _name = "l10n_ec.cacao.harvest"
    _description = "Cacao Harvest"
    _order = "date desc, id desc"

    plot_id = fields.Many2one(
        "l10n_ec.crop.plot", "Plot", required=True, ondelete="cascade",
    )
    tree_id = fields.Many2one("l10n_ec.cacao.tree", "Tree")
    crop_id = fields.Many2one(related="plot_id.crop_id", store=True, string="Crop")
    date = fields.Date("Harvest Date", required=True, default=fields.Date.today)

    num_pods = fields.Integer("Pods (mazorcas)", default=0)
    fresh_weight_kg = fields.Float("Fresh Weight (kg)", default=0.0)
    dry_weight_kg = fields.Float("Dry Weight (kg)", default=0.0)

    quality = fields.Selection(
        [
            ("premium", "Premium"),
            ("grade1", "Grado 1"),
            ("grade2", "Grado 2"),
            ("reject", "Rechazo"),
        ],
        string="Quality",
        default="grade1",
    )
    batch_code = fields.Char("Batch/Lot Code")
    notes = fields.Text("Notes")
    company_id = fields.Many2one(related="plot_id.company_id", store=True)

    @api.constrains("num_pods", "fresh_weight_kg", "dry_weight_kg")
    def _check_positive(self):
        for rec in self:
            if rec.num_pods < 0:
                raise ValidationError(_("The pod count cannot be negative."))
            if rec.fresh_weight_kg < 0:
                raise ValidationError(_("The fresh weight cannot be negative."))
            if rec.dry_weight_kg < 0:
                raise ValidationError(_("The dry weight cannot be negative."))

    def fresh_to_dry_ratio(self):
        """Configurable fresh→dry conversion factor (default 6.0)."""
        param = self.env["ir.config_parameter"].sudo().get_param(PARAM_FRESH_TO_DRY)
        try:
            ratio = float(param) if param else DEFAULT_FRESH_TO_DRY
        except (TypeError, ValueError):
            ratio = DEFAULT_FRESH_TO_DRY
        return ratio if ratio > 0 else DEFAULT_FRESH_TO_DRY

    def estimate_dry_from_fresh(self):
        """Estimated dry weight = fresh ÷ ratio."""
        self.ensure_one()
        return round((self.fresh_weight_kg or 0.0) / self.fresh_to_dry_ratio(), 3)
