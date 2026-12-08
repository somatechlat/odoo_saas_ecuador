# -*- coding: utf-8 -*-
"""Banana harvest (corte de racimos).

Records each cut: date, number of bunches, average bunch weight and
classification.  Enforces the ARCSA safety interval against prior
treatments on the same plot.

Ecuadorian base:
  * ARCSA — intervalo de seguridad: no se puede cosechar antes de que
    transcurra el intervalo desde la última aplicación.
  * MAGAP — trazabilidad de lote (cosecha → destino).
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class L10nEcBananaHarvest(models.Model):
    _name = "l10n_ec.banana.harvest"
    _description = "Banana Harvest (Corte)"
    _order = "date desc, id desc"

    plot_id = fields.Many2one(
        "l10n_ec.crop.plot", "Plot", required=True, ondelete="cascade",
    )
    crop_id = fields.Many2one(related="plot_id.crop_id", store=True, string="Crop")
    date = fields.Date("Cut Date", required=True, default=fields.Date.today)

    num_bunches = fields.Integer("Bunches (racimos)", required=True, default=0)
    avg_bunch_weight_kg = fields.Float("Avg Bunch Weight (kg)", default=0.0)

    classification = fields.Selection(
        [
            ("premium", "Premium"),
            ("grade1", "Grado 1"),
            ("grade2", "Grado 2"),
            ("reject", "Rechazo"),
        ],
        string="Classification",
        default="grade1",
    )
    destination = fields.Selection(
        [
            ("export", "Exportación"),
            ("local", "Mercado Local"),
            ("processing", "Procesamiento"),
            ("reject", "Descarte"),
        ],
        string="Destination",
        default="export",
    )
    batch_code = fields.Char("Batch/Lot Code")
    notes = fields.Text("Notes")
    company_id = fields.Many2one(related="plot_id.company_id", store=True)

    @api.depends("num_bunches", "avg_bunch_weight_kg")
    def _compute_total_weight(self):
        for rec in self:
            rec.total_weight_kg = (rec.num_bunches or 0) * (rec.avg_bunch_weight_kg or 0)

    total_weight_kg = fields.Float(
        string="Total Weight (kg)", compute="_compute_total_weight", store=True,
    )

    @api.constrains("num_bunches", "avg_bunch_weight_kg")
    def _check_positive(self):
        for rec in self:
            if rec.num_bunches < 0:
                raise ValidationError(_("The number of bunches cannot be negative."))
            if rec.avg_bunch_weight_kg < 0:
                raise ValidationError(_("The bunch weight cannot be negative."))

    @api.constrains("date", "plot_id")
    def _check_safety_interval(self):
        """ARCSA: harvest date must respect the safety interval of every
        prior treatment on the plot."""
        Treatment = self.env["l10n_ec.banana.treatment"]
        for rec in self:
            if not rec.date or not rec.plot_id:
                continue
            treatments = Treatment.search([
                ("plot_id", "=", rec.plot_id.id),
                ("date", "<=", rec.date),
            ])
            for tr in treatments:
                earliest = tr.earliest_harvest_date()
                if earliest and rec.date < earliest:
                    raise ValidationError(
                        _("Cannot harvest on %s: the safety interval of the "
                          "treatment on %s (%s) requires waiting until %s.")
                        % (rec.date, tr.date, tr.product_name, earliest)
                    )
