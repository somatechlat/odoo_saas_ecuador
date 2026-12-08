# -*- coding: utf-8 -*-
"""Cacao tree — individual-tree tracking (CacaoX benchmark).

Each tree carries a unique QR/ID, its variety, planting date, GPS position
and productive state.  The productive-age threshold depends on propagation
(2 years for graft, 3 for seed).

Ecuadorian base:
  * MAGAP — BPA, trazabilidad por árbol/lote.
  * INIAP — material vegetal certificado.
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class L10nEcCacaoTree(models.Model):
    _name = "l10n_ec.cacao.tree"
    _description = "Cacao Tree"
    _order = "qr_code"

    qr_code = fields.Char("QR / Tree ID", required=True)
    plot_id = fields.Many2one(
        "l10n_ec.crop.plot", "Plot", required=True, ondelete="cascade",
    )
    crop_id = fields.Many2one(related="plot_id.crop_id", store=True, string="Crop")
    variety_id = fields.Many2one("l10n_ec.cacao.variety", "Variety")
    propagation = fields.Selection(
        related="variety_id.propagation", string="Propagation", readonly=True,
    )
    planting_date = fields.Date("Planting Date")
    latitude = fields.Float("Latitude")
    longitude = fields.Float("Longitude")

    state = fields.Selection(
        [
            ("young", "Joven"),
            ("productive", "Productivo"),
            ("declining", "En Declive"),
            ("removed", "Retirado"),
        ],
        string="State",
        default="young",
    )
    notes = fields.Text("Notes")
    company_id = fields.Many2one(related="plot_id.company_id", store=True)

    _sql_constraints = [
        ("qr_uniq", "unique(qr_code)", "The tree QR/ID must be unique."),
    ]

    @api.depends("planting_date", "variety_id", "state")
    def _compute_is_productive(self):
        today = fields.Date.today()
        for rec in self:
            if not rec.planting_date:
                rec.is_productive = rec.state == "productive"
                continue
            years = (rec.variety_id.productive_years if rec.variety_id else 3.0)
            threshold = fields.Date.add(
                rec.planting_date, days=int(round(years * 365))
            )
            rec.is_productive = (
                rec.state in ("productive", "declining") and today >= threshold
            )

    is_productive = fields.Boolean(
        string="Productive", compute="_compute_is_productive",
    )

    @api.constrains("planting_date")
    def _check_planting(self):
        for rec in self:
            if rec.planting_date and rec.planting_date > fields.Date.today():
                raise ValidationError(_("The planting date cannot be in the future."))
