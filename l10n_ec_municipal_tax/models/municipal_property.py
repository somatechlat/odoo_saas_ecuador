# -*- coding: utf-8 -*-
"""
Impuestos Municipales — Ecuador (COOTAD Arts. 491-551).

Modelo de predios y liquidación de impuestos municipales.
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class L10nEcMunicipalProperty(models.Model):
    """Registro de predios para impuesto predial."""

    _name = "l10n_ec.municipal.property"
    _description = "Predio Municipal (Ecuador)"
    _order = "property_code"

    name = fields.Char("Nombre/Descripción", required=True)
    property_code = fields.Char(
        "Código Catastral",
        required=True,
        help="Número de clave catastral municipal.",
    )
    company_id = fields.Many2one(
        "res.company",
        "Empresa",
        required=True,
        default=lambda self: self.env.company,
    )
    municipality = fields.Char(
        "Municipio/GAD",
        required=True,
        help="Gobierno Autónomo Descentralizado municipal.",
    )
    province = fields.Char("Provincia")
    canton = fields.Char("Cantón")
    parish = fields.Char("Parroquia")

    # --- Valores ---
    cadastral_value = fields.Float(
        "Avalúo Catastral",
        required=True,
        help="COOTAD Art. 493: base imponible del impuesto predial.",
    )
    taxable_value = fields.Float(
        "Base Imponible",
        compute="_compute_taxable_value",
        store=True,
        help="Avalúo catastral actualizado según ordenanza municipal.",
    )

    # --- Tipo ---
    property_type = fields.Selection(
        [
            ("urban", "Urbano"),
            ("rural", "Rural"),
        ],
        string="Tipo de Predio",
        required=True,
        default="urban",
    )
    area_hectares = fields.Float("Área (Hectáreas)")

    # --- Exenciones ---
    exemption_reason = fields.Char(
        "Motivo Exención",
        help="Ej: Ley Org. Discapacidades Art. 83: 50% exención predial.",
    )
    exemption_percent = fields.Float(
        "Exención (%)",
        default=0.0,
        help="Porcentaje de exención (0-100).",
    )

    # --- Estado ---
    active = fields.Boolean("Activo", default=True)

    # ==================================================================
    # Computes
    # ==================================================================
    @api.depends("cadastral_value", "exemption_percent")
    def _compute_taxable_value(self):
        for rec in self:
            rec.taxable_value = rec.cadastral_value * (1 - rec.exemption_percent / 100.0)

    # ==================================================================
    # Validaciones
    # ==================================================================
    @api.constrains("exemption_percent")
    def _check_exemption(self):
        for rec in self:
            if rec.exemption_percent < 0 or rec.exemption_percent > 100:
                raise ValidationError(
                    _("La exención debe estar entre 0%% y 100%%.  "
                      "Valor: %s%%.") % rec.exemption_percent
                )

    @api.constrains("cadastral_value")
    def _check_cadastral_value(self):
        for rec in self:
            if rec.cadastral_value < 0:
                raise ValidationError(
                    _("El avalúo catastral no puede ser negativo.")
                )
