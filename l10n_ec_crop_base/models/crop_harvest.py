# -*- coding: utf-8 -*-
"""Crop harvest record — base model for all crop types.

Each harvest records the date, quantity, quality and destination of a
harvest from a plot.  Crop-specific modules (banana: racimos; cacao:
mazorcas; coffee: cereza/verde) extend this with their own quality detail.

Legal base:
  * MAGAP — trazabilidad de lote (cosecha → destino).
  * Cost accumulation per plot → COGS (account.move).
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class L10nEcCropHarvest(models.Model):
    """Harvest record linked to a plot."""
    _name = "l10n_ec.crop.harvest"
    _description = "Crop Harvest"
    _order = "date desc, id desc"

    plot_id = fields.Many2one(
        "l10n_ec.crop.plot", "Plot", required=True, ondelete="cascade",
    )
    crop_id = fields.Many2one(
        related="plot_id.crop_id", store=True, string="Crop",
    )
    date = fields.Date("Harvest Date", required=True, default=fields.Date.today)

    quantity = fields.Float("Quantity", required=True)
    unit = fields.Selection(
        related="crop_id.harvest_unit", string="Unit", readonly=True,
    )
    weight_kg = fields.Float(
        "Weight (kg)",
        help="Net weight in kilograms (canonical unit for yield).",
    )

    quality_grade = fields.Selection(
        [
            ("premium", "Premium"),
            ("grade1", "Grado 1"),
            ("grade2", "Grado 2"),
            ("reject", "Rechazo"),
        ],
        string="Quality Grade",
        default="grade1",
    )

    destination = fields.Selection(
        [
            ("internal", "Consumo Interno"),
            ("sale", "Venta"),
            ("processing", "Procesamiento"),
            ("export", "Exportación"),
            ("seed", "Semilla"),
        ],
        string="Destination",
        default="sale",
    )

    batch_code = fields.Char(
        "Batch/Lot Code",
        help="Traceability lot code (MAGAP chain of custody).",
    )

    employee_id = fields.Many2one("hr.employee", "Harvested By")
    notes = fields.Text("Notes")

    company_id = fields.Many2one(
        related="plot_id.company_id", store=True,
    )

    @api.constrains("quantity", "weight_kg")
    def _check_positive(self):
        for rec in self:
            if rec.quantity < 0:
                raise ValidationError(
                    _("La cantidad cosechada no puede ser negativa.")
                )
            if rec.weight_kg < 0:
                raise ValidationError(
                    _("El peso no puede ser negativo.")
                )
