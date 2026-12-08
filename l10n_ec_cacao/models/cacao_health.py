# -*- coding: utf-8 -*-
"""Cacao phytosanitary evaluation.

Tracks the main cacao diseases in Ecuador (escoba de bruja / moniliasis /
phytophthora / barrenador) with severity and affected-tree count.

Ecuadorian base:
  * ARCSA — registro sanitario de productos de control.
  * MAGAP — BPA, manejo integrado de plagas.
  * MAATE — residuos de envases de agroquímicos.
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class L10nEcCacaoHealth(models.Model):
    _name = "l10n_ec.cacao.health"
    _description = "Cacao Phytosanitary Evaluation"
    _order = "date desc, id desc"

    plot_id = fields.Many2one(
        "l10n_ec.crop.plot", "Plot", required=True, ondelete="cascade",
    )
    crop_id = fields.Many2one(related="plot_id.crop_id", store=True, string="Crop")
    date = fields.Date("Evaluation Date", required=True, default=fields.Date.today)

    disease = fields.Selection(
        [
            ("witches_broom", "Escoba de Bruja (Moniliophthora)"),
            ("moniliasis", "Moniliasis (Moniliophthora roreri)"),
            ("phytophthora", "Phytophthora"),
            ("borer", "Barrenador (Carmenta)"),
            ("other", "Otro"),
        ],
        string="Disease",
        required=True,
        default="moniliasis",
    )
    severity = fields.Selection(
        [
            ("none", "Sin presencia"),
            ("low", "Baja"),
            ("medium", "Media"),
            ("high", "Alta"),
            ("critical", "Crítica"),
        ],
        string="Severity",
        required=True,
        default="low",
    )
    affected_trees = fields.Integer("Affected Trees", default=0)
    responsible_id = fields.Many2one("hr.employee", "Evaluator")
    action_taken = fields.Char("Action Taken")
    notes = fields.Text("Notes")
    company_id = fields.Many2one(related="plot_id.company_id", store=True)

    @api.constrains("affected_trees")
    def _check_trees(self):
        for rec in self:
            if rec.affected_trees < 0:
                raise ValidationError(_("The affected-tree count cannot be negative."))
