# -*- coding: utf-8 -*-
"""Crop catalog — the shared crop-type code list (Odoo + SomaFood).

The codes here are the single source of truth for crop-type identifiers
shared across systems (SomaPDB ``ProductProfile.crop_type`` maps to
``code``).  Banana / cacao / coffee ship as defaults per the ISO-EC-08
benchmark; the catalog is extensible for any additional crop.

Legal base (Ecuadorian regulations governing crop records):
  * MAGAP — Registro de Productor Agropecuario, BPA (Buenas Prácticas
    Agrícolas), trazabilidad de lote.
  * ARCSA — registro sanitario de productos fitosanitarios.
  * MAATE — registro de residuos de envases de agroquímicos.
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class L10nEcCropCatalog(models.Model):
    """Crop-type catalog shared across Odoo and SomaFood."""
    _name = "l10n_ec.crop.catalog"
    _description = "Crop Type Catalog"
    _order = "sequence, name"

    name = fields.Char("Crop Name", required=True)
    code = fields.Char(
        "Crop Code",
        required=True,
        help="Shared crop-type identifier (maps to SomaPDB "
        "ProductProfile.crop_type).",
    )
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)

    scientific_name = fields.Char("Scientific Name")
    category = fields.Selection(
        [
            ("banana", "Banano / Plátano"),
            ("cacao", "Cacao"),
            ("coffee", "Café"),
            ("fruit", "Frutales"),
            ("grain", "Granos / Cereales"),
            ("vegetable", "Hortalizas"),
            ("medicinal", "Plantas Medicinales"),
            ("flower", "Flores y Ornamentales"),
            ("other", "Otro"),
        ],
        string="Category",
        required=True,
        default="other",
    )

    # --- Agronomic reference parameters (per-crop defaults) ---
    default_cycle_days = fields.Integer(
        string="Default Cycle (days)",
        help="Typical days from planting to first harvest.",
    )
    default_density_per_ha = fields.Float(
        string="Default Density (plants/ha)",
        help="Typical planting density per hectare.",
    )
    harvest_unit = fields.Selection(
        [
            ("kg", "Kilogramos"),
            ("box", "Cajas"),
            ("bunch", "Racimos"),
            ("pod", "Mazorcas"),
            ("unit", "Unidades"),
        ],
        string="Harvest Unit",
        default="kg",
    )

    notes = fields.Text("Notes")

    _sql_constraints = [
        ("code_uniq", "unique(code)",
         "El código de cultivo debe ser único (clave compartida Odoo/SomaFood)."),
    ]

    @api.constrains("default_cycle_days", "default_density_per_ha")
    def _check_positive_refs(self):
        for rec in self:
            if rec.default_cycle_days < 0:
                raise ValidationError(
                    _("El ciclo no puede ser negativo.")
                )
            if rec.default_density_per_ha < 0:
                raise ValidationError(
                    _("La densidad no puede ser negativa.")
                )
