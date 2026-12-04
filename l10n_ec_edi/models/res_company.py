# -*- coding: utf-8 -*-
from odoo import models, fields


class ResCompany(models.Model):
    _inherit = "res.company"

    l10n_ec_sri_environment = fields.Selection(
        [("test", "Test"), ("production", "Production")],
        string="SRI Environment",
        default="test",
    )

    # Linked to the robust Certificate model instead of simple binary
    l10n_ec_certificate_id = fields.Many2one(
        "l10n_ec.certificate",
        string="SRI Electronic Signature",
        domain=[("state", "=", "active")],
        help="Select the active P12 certificate for signing.",
    )

    l10n_ec_withhold_agent = fields.Boolean("Withholding Agent")
    l10n_ec_withhold_resolution = fields.Char("Resolution Number")
    l10n_ec_special_resolution = fields.Char("Special Contributor Resolution")
    l10n_ec_forced_accounting = fields.Boolean("Forced to keep Accounting")
    l10n_ec_commercial_name = fields.Char("Commercial Name")

    # SRI establishment / emission point: DEFINICIÓN ÚNICA en l10n_ec_base
    # (res.company). Este módulo solo las consume — ver
    # l10n_ec_base/models/res_company.py. El acceso real va a la clave
    # (posiciones 24:30) y a los bloques <estab>/<ptoEmi>: no hay default
    # fabricado más allá del inicial "001", y cualquier valor que no sean
    # exactamente 3 dígitos bloquea el documento (constraint en base).

    def _l10n_ec_sri_next_sequential(self, estab, pto_emision, doc_type):
        """
        Próximo secuencial SRI (9 dígitos) para (empresa, estab, pto,
        tipo de comprobante).

        Real ``ir.sequence`` por combinación, consumida UNA sola vez por
        comprobante: la clave de acceso solo se genera si aún no está
        almacenada en el documento.
        """
        self.ensure_one()
        code = "l10n_ec.sri.seq.%d.%s-%s.%s" % (
            self.id,
            estab,
            pto_emision,
            doc_type,
        )
        seq = (
            self.env["ir.sequence"]
            .sudo()
            .search(
                [("code", "=", code), ("company_id", "=", self.id)], limit=1
            )
        )
        if not seq:
            seq = (
                self.env["ir.sequence"]
                .sudo()
                .create(
                    {
                        "name": "SRI %s %s-%s (%s)"
                        % (self.display_name, estab, pto_emision, doc_type),
                        "code": code,
                        "company_id": self.id,
                        "padding": 9,
                        "number_next_actual": 1,
                    }
                )
            )
        return seq.next_by_id()
