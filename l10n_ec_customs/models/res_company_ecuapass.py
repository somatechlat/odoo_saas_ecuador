# -*- coding: utf-8 -*-
"""ECUAPASS configuration on res.company.

Fields for SENAE ECUAPASS SOAP integration credentials.
"""
from odoo import models, fields


class ResCompanyEcuapass(models.Model):
    _inherit = "res.company"

    l10n_ec_ecuapass_environment = fields.Selection(
        [
            ("test", "Pruebas (test1-cdes.aduana.gob.ec)"),
            ("production", "Producción (cdes.aduana.gob.ec)"),
        ],
        string="ECUAPASS Environment",
        default="test",
        help="SENAE ECUAPASS endpoint. Test credentials are requested "
             "through SENAE's service desk (mesadeservicios.aduana.gob.ec). "
             "Reference: Boletin 97-2024.",
    )
    l10n_ec_ecuapass_user_id = fields.Char(
        string="ECUAPASS User ID",
        help="User ID registered on the ECUAPASS portal "
             "(https://www.ecuapass.aduana.gob.ec).",
    )
    l10n_ec_ecuapass_oce_code = fields.Char(
        string="OCE Code",
        size=8,
        help="Código de Operador de Comercio Exterior (8 digits). "
             "Requested through SENAE. Required for e-Doc transmission.",
    )
    l10n_ec_ecuapass_cert_id = fields.Many2one(
        "l10n_ec.certificate",
        string="ECUAPASS Digital Certificate",
        help="Digital certificate from BCE or Security Data for XML "
             "signing (RSA-SHA256 per Estandar_eDoc §2.3). The RUC must "
             "match the ECUAPASS user registration.",
    )
