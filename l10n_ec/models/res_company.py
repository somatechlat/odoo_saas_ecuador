# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
#
# Copyright 2026 Somatech.dev
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
"""
Persistencia de la plantilla de negocio elegida en el asistente de
configuración (auditoría: los campos ``business_template_id``/``business_size``
nunca se guardaban).

Los campos viven en l10n_ec (y no en l10n_ec_base) porque el modelo
``l10n_ec.business.template`` se define aquí: un Many2one desde l10n_ec_base
rompería la instalación de l10n_ec_base sin este módulo.
"""
from odoo import fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    l10n_ec_business_template_id = fields.Many2one(
        "l10n_ec.business.template",
        string="Plantilla de Negocio (EC)",
        help="Plantilla de negocio cargada por el asistente de configuración "
             "(productos, proveedores y categorías iniciales).",
    )
    l10n_ec_business_size = fields.Selection(
        [
            ("simple", "Pequeño (1-3 empleados, solo vender)"),
            ("medium", "Mediano (4-15 empleados, con inventario)"),
            ("enterprise", "Grande (16+ empleados, ERP completo)"),
        ],
        string="Tamaño del Negocio (EC)",
        help="Tamaño elegido en el asistente de configuración; define qué "
             "elementos de la plantilla de negocio se cargan.",
    )
