# -*- coding: utf-8 -*-
"""Crop plot (lote / plantación) — base model for all crop types.

A plot is the legal and agronomic unit of cultivation (a field, block or
parcel).  It anchors traceability (MAGAP BPA, producer registry), cost
accumulation and yield calculation.  Crop-specific modules extend this
with their own phenological/production detail.

Legal base:
  * MAGAP — Registro de Productor Agropecuario, BPA por lote, trazabilidad.
  * ARCSA — registro sanitario de productos aplicados al lote.
  * MAATE — residuos de envases de agroquímicos por lote.
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class L10nEcCropPlot(models.Model):
    """Crop plot / plantation block."""
    _name = "l10n_ec.crop.plot"
    _description = "Crop Plot (Lote / Plantación)"
    _order = "name"

    name = fields.Char("Plot Name/Code", required=True)
    crop_id = fields.Many2one(
        "l10n_ec.crop.catalog", "Crop", required=True,
    )
    company_id = fields.Many2one(
        "res.company", default=lambda self: self.env.company
    )
    partner_id = fields.Many2one(
        "res.partner", "Productor / Finca",
        help="Producer or farm (MAGAP Registro de Productor).",
    )

    area_ha = fields.Float("Area (ha)", required=True)
    planting_date = fields.Date("Planting Date")
    density_per_ha = fields.Float(
        string="Density (plants/ha)",
        compute="_compute_density_default",
        store=True,
        readonly=False,
        help="Defaults from the crop catalog; override per plot.",
    )

    # --- GPS (EUDR / traceability) ---
    latitude = fields.Float("Latitude")
    longitude = fields.Float("Longitude")
    altitude_m = fields.Float("Altitude (m)")

    state = fields.Selection(
        [
            ("preparation", "Preparación"),
            ("planted", "Sembrado"),
            ("growing", "En Desarrollo"),
            ("productive", "Productivo"),
            ("fallow", "En Barbecho"),
            ("removed", "Retirado"),
        ],
        default="preparation",
        string="State",
    )

    # --- Aggregate computed stats ---
    plant_count = fields.Float(
        string="Plant Count",
        compute="_compute_plant_count",
        store=True,
        help="Estimated plants = area_ha × density_per_ha.",
    )
    total_harvest_kg = fields.Float(
        string="Total Harvest (kg)",
        compute="_compute_harvest_totals",
        store=True,
    )

    harvest_ids = fields.One2many(
        "l10n_ec.crop.harvest", "plot_id", string="Harvests"
    )

    notes = fields.Text("Notes")

    @api.depends("crop_id")
    def _compute_density_default(self):
        for rec in self:
            if not rec.density_per_ha and rec.crop_id.default_density_per_ha:
                rec.density_per_ha = rec.crop_id.default_density_per_ha

    @api.depends("area_ha", "density_per_ha")
    def _compute_plant_count(self):
        for rec in self:
            rec.plant_count = round(
                (rec.area_ha or 0.0) * (rec.density_per_ha or 0.0), 0
            )

    @api.depends("harvest_ids.weight_kg")
    def _compute_harvest_totals(self):
        for rec in self:
            rec.total_harvest_kg = sum(rec.harvest_ids.mapped("weight_kg"))

    @api.constrains("area_ha")
    def _check_area(self):
        for rec in self:
            if rec.area_ha <= 0:
                raise ValidationError(
                    _("El área del lote debe ser positiva.")
                )

    def yield_kg_per_ha(self):
        """Yield = total harvest (kg) ÷ area (ha)."""
        self.ensure_one()
        if self.area_ha <= 0:
            return 0.0
        return round(self.total_harvest_kg / self.area_ha, 2)
