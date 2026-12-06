# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
#
# Copyright 2026 Somatech.dev
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
"""LOPDP en res.partner: estado del consentimiento y retención de datos.

Arts. 8-9 (consentimiento), arts. 45-46 (retención): los datos personales del
titular se conservan mientras dure la finalidad del tratamiento y, como
máximo, siete (7) años desde su última actividad.
"""
from odoo import api, fields, models

from .. import lopdp_logic


class ResPartner(models.Model):
    _inherit = "res.partner"

    lopdp_consent_ids = fields.One2many(
        "lopdp.consent",
        "partner_id",
        string="Consentimientos LOPDP",
    )
    lopdp_data_request_ids = fields.One2many(
        "lopdp.data.request",
        "partner_id",
        string="Solicitudes ARCO",
    )
    lopdp_consent_status = fields.Selection(
        [
            ("granted", "Otorgado"),
            ("revoked", "Revocado"),
            ("none", "Sin registros"),
        ],
        string="Estado del consentimiento",
        compute="_compute_lopdp_consent_status",
        help="Estado derivado de los registros de consentimiento del titular: "
        "'Otorgado' si existe al menos un consentimiento vigente; 'Revocado' "
        "si hay registros pero ninguno vigente; 'Sin registros' en otro caso.",
    )
    lopdp_data_retention_date = fields.Date(
        string="Retención de datos hasta",
        compute="_compute_lopdp_data_retention_date",
        help="LOPDP arts. 45-46: última actividad del titular + 7 años "
        "(parametrizable en lopdp.retention_years).",
    )

    @api.depends(
        "lopdp_consent_ids.granted",
        "lopdp_consent_ids.revoked_date",
    )
    def _compute_lopdp_consent_status(self):
        for partner in self:
            partner.lopdp_consent_status = lopdp_logic.consent_status(
                [(consent.granted, consent.revoked_date)
                 for consent in partner.lopdp_consent_ids]
            )

    @api.depends(
        "write_date",
        "lopdp_consent_ids.granted_date",
        "lopdp_consent_ids.revoked_date",
        "lopdp_data_request_ids.requested_date",
        "lopdp_data_request_ids.response_date",
    )
    def _compute_lopdp_data_retention_date(self):
        years = self._lopdp_retention_years()
        for partner in self:
            stamps = [partner.write_date or partner.create_date]
            stamps += [
                value
                for consent in partner.lopdp_consent_ids
                for value in (consent.granted_date, consent.revoked_date)
                if value
            ]
            stamps += [
                value
                for request in partner.lopdp_data_request_ids
                for value in (request.requested_date, request.response_date)
                if value
            ]
            last_activity = max(stamps) if any(stamps) else None
            retention = lopdp_logic.data_retention_date(last_activity, years)
            partner.lopdp_data_retention_date = (
                retention.date() if retention else False
            )

    def _lopdp_retention_years(self):
        """Años de retención configurados (política LOPDP arts. 45-46).

        El valor por defecto es el legal (7 años); un valor configurado
        inválido nunca puede acortar la fecha a una anterior a la última
        actividad, por lo que se recorta a un entero >= 0.
        """
        param = self.env["ir.config_parameter"].sudo().get_param(
            "lopdp.retention_years", lopdp_logic.LOPDP_RETENTION_YEARS
        )
        try:
            years = int(param)
        except (TypeError, ValueError):
            years = lopdp_logic.LOPDP_RETENTION_YEARS
        return max(years, 0)
