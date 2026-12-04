# -*- coding: utf-8 -*-
from odoo import models, fields


class ProductTemplate(models.Model):
    _inherit = "product.template"

    l10n_ec_ice_category_id = fields.Many2one(
        "l10n_ec.ice.category",
        string="ICE Category",
        help="SRI Category for ICE tax calculation",
    )

    # Fields required for specific ICE calculations
    l10n_ec_ice_unit_content = fields.Float(
        "ICE Content Unit",
        help="Used for Alcohol (Liters of Pure Alcohol per unit) or Sugar "
        "(grams per 100g) or Capacity (Liters)",
        default=1.0,
    )

    l10n_ec_ice_unit_volume = fields.Float(
        "ICE Beverage Volume per Unit (L)",
        help="Litros de bebida por unidad de venta. Usado por la tarifa "
        "mixta (LRTI art. 82 GRUPO IV) para liquidar el 75% ad valorem "
        "sobre el excedente del valor de referencia por litro de bebida "
        "(Res. NAC-DGERCGC25-00000042).",
        default=1.0,
    )

    l10n_ec_pvp = fields.Float(
        "PVP (ICE Base)",
        help="Precio de Venta al Publico suggested. Used as base for some Ad Valorem calculations.",
    )
