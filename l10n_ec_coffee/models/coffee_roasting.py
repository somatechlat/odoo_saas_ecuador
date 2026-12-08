# -*- coding: utf-8 -*-
"""Coffee roasting batch — shrinkage (merma) calculation.

Records green weight in, roasted weight out, profile and temperature, and
computes the roasting shrinkage percentage (typical 12-20%).

Ecuadorian base:
  * ARCSA — requisitos sanitarios del café tostado y molido.
  * Cost/kg roasted for COGS.
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class L10nEcCoffeeRoasting(models.Model):
    _name = "l10n_ec.coffee.roasting"
    _description = "Coffee Roasting Batch"
    _order = "date desc, id desc"

    lot_id = fields.Many2one(
        "l10n_ec.coffee.lot", "Green Lot", required=True, ondelete="cascade",
    )
    date = fields.Date("Roast Date", required=True, default=fields.Date.today)
    green_kg = fields.Float("Green Weight (kg)", required=True, default=0.0)
    roasted_kg = fields.Float("Roasted Weight (kg)", required=True, default=0.0)
    profile = fields.Char("Roast Profile")
    temperature_c = fields.Float("Temperature (°C)")

    @api.depends("green_kg", "roasted_kg")
    def _compute_shrinkage(self):
        for rec in self:
            if rec.green_kg > 0:
                rec.shrinkage_pct = (
                    (rec.green_kg - rec.roasted_kg) / rec.green_kg * 100.0
                )
            else:
                rec.shrinkage_pct = 0.0

    shrinkage_pct = fields.Float(
        string="Shrinkage (%)", compute="_compute_shrinkage",
    )

    @api.constrains("green_kg", "roasted_kg")
    def _check_weights(self):
        for rec in self:
            if rec.green_kg < 0 or rec.roasted_kg < 0:
                raise ValidationError(_("Weights cannot be negative."))
            if rec.roasted_kg > rec.green_kg:
                raise ValidationError(
                    _("Roasted weight cannot exceed green weight.")
                )
