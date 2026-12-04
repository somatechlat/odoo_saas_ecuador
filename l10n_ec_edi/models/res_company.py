# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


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

    # SRI establishment / emission point.  Real data used in the access
    # key (positions 24:30) and the <estab>/<ptoEmi> blocks: there is no
    # fabricated default beyond the initial "001", and anything that is
    # not exactly 3 digits blocks the document.
    l10n_ec_establishment = fields.Char(
        string="SRI Establishment",
        default="001",
        size=3,
        help="Código de establecimiento SRI (3 dígitos, ej. 001).",
    )
    l10n_ec_emission_point = fields.Char(
        string="SRI Emission Point",
        default="001",
        size=3,
        help="Punto de emisión SRI (3 dígitos, ej. 001).",
    )

    @api.constrains("l10n_ec_establishment", "l10n_ec_emission_point")
    def _check_l10n_ec_estab_point(self):
        for company in self:
            for fname, label in (
                ("l10n_ec_establishment", "establecimiento"),
                ("l10n_ec_emission_point", "punto de emisión"),
            ):
                value = company[fname] or ""
                if not (value.isdigit() and len(value) == 3):
                    raise ValidationError(
                        _(
                            "El %(label)s SRI de %(company)s debe tener "
                            "exactamente 3 dígitos (valor: %(value)r)."
                        )
                        % {
                            "label": label,
                            "company": company.name,
                            "value": value,
                        }
                    )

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
