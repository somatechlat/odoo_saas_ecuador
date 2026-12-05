# -*- coding: utf-8 -*-
import base64

from odoo import models, fields, api, _
from odoo.exceptions import UserError

from odoo.addons.l10n_ec_edi.models import sri_catalog


class L10nEcRetention(models.Model):
    _name = "l10n_ec.retention"
    _description = "Ecuadorian Withholding (Retención)"
    _inherit = ["portal.mixin", "mail.thread", "mail.activity.mixin"]

    name = fields.Char(
        string="Number",
        required=True,
        copy=False,
        readonly=True,
        index=True,
        default=lambda self: _("New"),
    )
    invoice_id = fields.Many2one(
        "account.move",
        string="Invoice",
        domain="[('move_type', '=', 'in_invoice')]",
        required=True,
    )
    partner_id = fields.Many2one(
        "res.partner", related="invoice_id.partner_id", string="Supplier", store=True
    )
    date_issue = fields.Date(
        string="Date Issue", default=fields.Date.context_today, required=True
    )

    # Tax Lines
    tax_ids = fields.One2many(
        "l10n_ec.retention.line", "retention_id", string="Withholding Lines"
    )

    # SRI Fields
    l10n_ec_sri_status = fields.Selection(
        [
            ("draft", "Draft"),
            ("sent", "Sent to SRI"),
            ("authorized", "Authorized"),
            ("rejected", "Rejected"),
        ],
        string="SRI Status",
        default="draft",
        copy=False,
    )
    l10n_ec_sri_access_key = fields.Char(string="Access Key", size=49, copy=False)
    l10n_ec_authorization_date = fields.Datetime(
        string="Authorization Date", copy=False
    )
    l10n_ec_sri_error = fields.Text(string="SRI Errors", copy=False, readonly=True)
    l10n_ec_sri_response = fields.Text(
        string="SRI Response", copy=False, readonly=True
    )
    l10n_ec_signed_xml = fields.Binary(
        string="Signed XML", copy=False, readonly=True
    )
    l10n_ec_authorized_xml = fields.Binary(
        string="Authorized XML", copy=False, readonly=True
    )

    # ComprobanteRetencion 2.0.0 fields with no Odoo counterpart (real
    # user data, never fabricated in code):
    l10n_ec_parte_rel = fields.Selection(
        [("SI", "SI"), ("NO", "NO")],
        string="Partes Relacionadas",
        default="NO",
        help="parteRel del ComprobanteRetencion 2.0.0: declara si el sujeto "
        "retenido es una parte relacionada.",
    )
    l10n_ec_cod_sustento = fields.Char(
        string="Código de Sustento Tributario",
        size=2,
        default="01",
        help="codSustento del documento sustento (Tabla 5 del ATS): "
        "01 = compras de bienes y servicios con derecho a crédito "
        "tributario, 02 = activos fijos con derecho a crédito tributario, "
        "... (dos dígitos).",
    )

    company_id = fields.Many2one(
        "res.company",
        string="Company",
        required=True,
        default=lambda self: self.env.company,
    )

    @api.constrains("l10n_ec_cod_sustento")
    def _check_l10n_ec_cod_sustento(self):
        for ret in self:
            value = ret.l10n_ec_cod_sustento or ""
            if not (value.isdigit() and len(value) == 2):
                raise UserError(
                    _(
                        "El código de sustento tributario %r debe tener "
                        "exactamente 2 dígitos (Tabla 5 del ATS)."
                    )
                    % value
                )

    @api.model
    def create(self, vals):
        if vals.get("name", _("New")) == _("New"):
            # Use Native Odoo Sequence Engine
            vals["name"] = self.env["ir.sequence"].next_by_code(
                "l10n_ec.retention"
            ) or _("New")
        return super(L10nEcRetention, self).create(vals)

    def action_post(self):
        self.l10n_ec_sri_status = "draft"  # Ready to send

    def action_send_sri(self):
        """
        Orchestrator for Retention: XML Gen -> Sign -> Send
        """
        for ret in self:
            if ret.l10n_ec_sri_status in ["authorized", "sent"]:
                continue

            # 1. Generate Access Key & XML (key generated ONCE, stored).
            xml_content = self.env["l10n_ec.sri.retention.xml"].render_xml(ret)
            if not isinstance(xml_content, bytes):
                xml_content = xml_content.encode("utf-8")

            # 2. Sign XML (Reuse Signer)
            certificate = ret.company_id.l10n_ec_certificate_id
            if not certificate:
                raise UserError(_("No active Electronic Signature found."))

            signed_xml = self.env["l10n_ec.sri.signer"].sign_xml(
                xml_content, certificate.content, certificate.get_decrypted_password()
            )
            ret.l10n_ec_signed_xml = base64.b64encode(signed_xml)

            # 3. Send to SRI
            response = self.env["l10n_ec.sri.service"].send_document(
                signed_xml, environment=ret.company_id.l10n_ec_sri_environment
            )

            classified = sri_catalog.classify_reception(
                response.get("status"), response.get("messages")
            )
            msgs = "\n".join(response.get("messages", []))
            if classified["state"] in ("recibida", "registered"):
                ret.l10n_ec_sri_status = "sent"
                ret.l10n_ec_sri_error = False
                if classified["state"] == "registered":
                    # Error 43: la clave ya está registrada en el SRI; el
                    # comprobante existe y solo falta la autorización.
                    ret.l10n_ec_sri_response = (
                        "Clave de acceso ya registrada en el SRI (error 43). "
                        "Waiting for Authorization..."
                    )
                else:
                    ret.l10n_ec_sri_response = "RECIBIDA. Waiting for Authorization..."
            else:
                ret.l10n_ec_sri_status = "rejected"
                ret.l10n_ec_sri_error = msgs
                ret.l10n_ec_sri_response = "%s: %s" % (
                    response.get("status"),
                    msgs,
                )
                raise UserError(_("SRI Rechazado: %s") % (msgs or response.get("status")))

    def action_check_sri(self):
        """
        Check Status for Retention.

        'EN PROCESO' / 'PENDING' are retryable: the retention stays "sent"
        and the cron polls again.  Messages from the SRI are surfaced.
        """
        for ret in self:
            if not ret.l10n_ec_sri_access_key:
                raise UserError(_("No Access Key."))

            response = self.env["l10n_ec.sri.service"].check_authorization(
                ret.l10n_ec_sri_access_key,
                environment=ret.company_id.l10n_ec_sri_environment,
            )
            status = response.get("status")
            msgs = "\n".join(response.get("messages", []))

            if status == "AUTORIZADO":
                ret.l10n_ec_sri_status = "authorized"
                ret.l10n_ec_sri_error = False
                if response.get("date"):
                    ret.l10n_ec_authorization_date = response["date"]
                authorized = response.get("xml")
                if authorized:
                    if isinstance(authorized, str):
                        authorized = authorized.encode("utf-8")
                    ret.l10n_ec_authorized_xml = base64.b64encode(authorized)
                ret.l10n_ec_sri_response = "AUTORIZADO"
            elif status == "NO AUTORIZADO":
                ret.l10n_ec_sri_status = "rejected"
                ret.l10n_ec_sri_error = msgs
                ret.l10n_ec_sri_response = "NO AUTORIZADO: %s" % msgs
            elif status in ("EN PROCESO", "PENDING"):
                # Retryable states: still in flight at the SRI.
                ret.l10n_ec_sri_response = "%s. Waiting for Authorization..." % status
            else:
                ret.l10n_ec_sri_error = msgs
                ret.l10n_ec_sri_response = "%s: %s" % (status, msgs)


class AccountTax(models.Model):
    _inherit = "account.tax"

    l10n_ec_retention_code_id = fields.Many2one(
        "l10n_ec.retention.code",
        string="Código de Retención SRI",
        help="Código del catálogo SRI (l10n_ec.retention.code) que este "
        "impuesto retiene. Si se deja vacío se resuelve por tasa; la "
        "ambigüedad bloquea la emisión del comprobante de retención.",
    )


class L10nEcRetentionLine(models.Model):
    _name = "l10n_ec.retention.line"
    _description = "Withholding Tax Line"

    retention_id = fields.Many2one(
        "l10n_ec.retention", string="Retention", ondelete="cascade"
    )
    tax_id = fields.Many2one("account.tax", string="Tax", required=True)
    base_amount = fields.Monetary(string="Base Amount", required=True)
    amount = fields.Monetary(string="Withheld Amount", required=True)
    currency_id = fields.Many2one(
        "res.currency", related="retention_id.company_id.currency_id"
    )

    @api.onchange("tax_id", "base_amount")
    def _compute_amount(self):
        for line in self:
            if line.tax_id and line.base_amount:
                # Use Native Odoo Tax Engine (compute_all)
                # This respects python formulas, rounding, and currency settings configured in Odoo
                taxes = line.tax_id.compute_all(
                    line.base_amount,
                    line.currency_id,
                    1.0,  # Quantity
                    False,  # Product
                )
                # compute_all returns {'total_included': x, 'total_excluded': y, 'taxes': [...]}
                # The 'amount' of the tax is total_included - total_excluded (since it's a withholding, it behaves like a tax)
                # But for withholding, usually we look at the specific tax amount calculated.
                if taxes["taxes"]:
                    line.amount = abs(taxes["taxes"][0]["amount"])
                else:
                    line.amount = 0.0
