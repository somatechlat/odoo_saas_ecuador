# -*- coding: utf-8 -*-
"""Banana treatment (phytosanitary / fertilizer application).

Each application records the ARCSA-registered product, dose, date and the
safety interval (intervalo de seguridad) — the minimum number of days that
must elapse between the application and the harvest.  Harvesting before the
safety interval elapses is a food-safety violation.

Ecuadorian base:
  * ARCSA — registro sanitario de productos fitosanitarios; el intervalo de
    seguridad figura en la etiqueta del producto registrado.
  * MAGAP — BPA: registro de aplicaciones por lote y trazabilidad.
  * MAATE — residuos de envases de agroquímicos.
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class L10nEcBananaTreatment(models.Model):
    _name = "l10n_ec.banana.treatment"
    _description = "Banana Treatment / Application"
    _order = "date desc, id desc"

    plot_id = fields.Many2one(
        "l10n_ec.crop.plot", "Plot", required=True, ondelete="cascade",
    )
    crop_id = fields.Many2one(related="plot_id.crop_id", store=True, string="Crop")
    date = fields.Date("Application Date", required=True, default=fields.Date.today)
    product_name = fields.Char("Product (ARCSA)", required=True)
    product_reg = fields.Char(
        "ARCSA Registration No.",
        help="Sanitary registration number of the phytosanitary product.",
    )
    treatment_type = fields.Selection(
        [
            ("fungicide", "Fungicida"),
            ("insecticide", "Insecticida"),
            ("nematicide", "Nematicida"),
            ("fertilizer", "Fertilizante"),
            ("other", "Otro"),
        ],
        string="Type",
        required=True,
        default="fungicide",
    )
    dose = fields.Char("Dose", help="e.g. 2 ml/L, 300 g/ha")
    safety_interval_days = fields.Integer(
        string="Safety Interval (days)",
        required=True,
        default=7,
        help="Minimum days between this application and any harvest "
        "(ARCSA label requirement).",
    )
    responsible_id = fields.Many2one("hr.employee", "Responsible")
    notes = fields.Text("Notes")
    company_id = fields.Many2one(related="plot_id.company_id", store=True)

    @api.constrains("safety_interval_days")
    def _check_safety_interval(self):
        for rec in self:
            if rec.safety_interval_days < 0:
                raise ValidationError(
                    _("The safety interval cannot be negative.")
                )

    def earliest_harvest_date(self):
        """Return the earliest lawful harvest date for this application."""
        self.ensure_one()
        if not self.date:
            return False
        return fields.Date.add(
            self.date, days=self.safety_interval_days or 0
        )
