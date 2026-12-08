# -*- coding: utf-8 -*-
"""Green-coffee lot (café verde).

Each lot records its source (finca/cooperative), variety, process
(natural/washed/honey), moisture and weight.  Links to a crop plot for
EUDR-style source-plot traceability.

Ecuadorian base:
  * MAGAP — BPA, registro de productor, trazabilidad.
  * MAATE — residuos; uso de agua en el beneficio.
  * EUDR-style — trazabilidad al lote de origen (GPS).
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class L10nEcCoffeeLot(models.Model):
    _name = "l10n_ec.coffee.lot"
    _description = "Green Coffee Lot"
    _order = "date desc, id desc"

    name = fields.Char("Lot Code", required=True)
    plot_id = fields.Many2one("l10n_ec.crop.plot", "Source Plot (EUDR)")
    date = fields.Date("Date", required=True, default=fields.Date.today)
    origin = fields.Char("Origin / Finca")
    cooperative = fields.Char("Cooperative")
    variety = fields.Char("Variety")

    process = fields.Selection(
        [
            ("natural", "Natural"),
            ("washed", "Lavado"),
            ("honey", "Honey"),
        ],
        string="Process",
        required=True,
        default="washed",
    )
    moisture_pct = fields.Float("Moisture (%)", default=11.0)
    weight_kg = fields.Float("Weight (kg)", required=True, default=0.0)
    notes = fields.Text("Notes")
    company_id = fields.Many2one(
        "res.company", default=lambda self: self.env.company
    )

    _sql_constraints = [
        ("name_uniq", "unique(name)", "The lot code must be unique."),
    ]

    @api.constrains("moisture_pct", "weight_kg")
    def _check_values(self):
        for rec in self:
            if rec.moisture_pct < 0 or rec.moisture_pct > 100:
                raise ValidationError(_("Moisture must be between 0 and 100%."))
            if rec.weight_kg < 0:
                raise ValidationError(_("Weight cannot be negative."))

    @api.depends("moisture_pct")
    def _compute_moisture_band(self):
        """Ideal green-coffee moisture is 10-12% (QC target band)."""
        for rec in self:
            rec.moisture_out_of_band = bool(
                rec.moisture_pct and not (10.0 <= rec.moisture_pct <= 12.0)
            )

    moisture_out_of_band = fields.Boolean(
        string="Moisture Out of Ideal Band", compute="_compute_moisture_band",
    )
