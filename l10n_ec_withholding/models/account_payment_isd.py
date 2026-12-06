# -*- coding: utf-8 -*-
"""
ISD (Impuesto a la Salida de Divisas) sobre pagos al exterior.

Legal basis — Ecuador ONLY:
  - Ley Reformatoria para la Equidad Tributaria (LRETE) arts. 155-162.
    Art. 162: tarifa general 5%.
  - Reglamento para la Aplicación del ISD (D.E. 1064, R.O. 771-S,
    08-VI-2016 y reformas).
  - Exenciones: LRETE art. 159.

The law taxes ALL "transferencias, envíos y traslados de divisas al
exterior" — payments to non-residents, foreign entities, or offshore
accounts. Previously ISD was only computed on DAU (import customs);
this module extends it to every outgoing foreign payment.

Design:
  - `account.payment` is extended with ISD fields.
  - On `action_post`, if ISD is applicable and not yet withheld, an
    `account.retention` with an ISD line (tax_type='6') is created.
  - Rate is read from `ir.config_parameter` key `l10n_ec.isd_rate`
    (default 5.0, expressed as percentage).
  - Exemptions per LRETE art. 159 are selectable and documented.
"""
from odoo import models, fields, api, _
from odoo.exceptions import UserError


class AccountPaymentISD(models.Model):
    _inherit = "account.payment"

    l10n_ec_isd_applicable = fields.Boolean(
        string="ISD Aplicable",
        compute="_compute_l10n_ec_isd",
        store=True,
        readonly=False,
        help="True when this payment constitutes a transfer of foreign "
             "currency abroad (LRETE arts. 155-162). Auto-detected from "
             "partner residency and payment currency; can be overridden.",
    )
    l10n_ec_isd_rate = fields.Float(
        string="ISD Rate (%)",
        compute="_compute_l10n_ec_isd",
        store=True,
        readonly=False,
        digits=(5, 2),
        help="ISD rate. Default from ir.config_parameter "
             "'l10n_ec.isd_rate' (5% per LRETE art. 162).",
    )
    l10n_ec_isd_amount = fields.Monetary(
        string="ISD Amount",
        compute="_compute_l10n_ec_isd",
        store=True,
        readonly=False,
        currency_field="currency_id",
        help="ISD amount to withhold = payment amount × rate / 100.",
    )
    l10n_ec_isd_exemption_reason = fields.Selection(
        [
            ("none", "No exento (tarifa general del ISD)"),
            ("cash_3sbu", "Efectivo hasta 3 SBU por salida (USD 1.446,00 en 2026)"),
            ("transfer_3sbu", "Transferencias hasta 3 SBU por quincena"),
            ("cards", "Tarjetas de crédito/débito hasta USD 5.188,26 por año (2025-2027)"),
            ("external_financing", "Financiamiento externo a >= 180 días"),
            ("international_orgs", "Organismos internacionales y misiones diplomáticas"),
            ("exempt_imports", "Importaciones exentas (combustibles, farmacéutico, maquinaria/energía)"),
            ("import", "Exento — importación de bienes (LRETE art. 159.1)"),
            ("debt_service", "Exento — servicio de deuda externa (art. 159.2)"),
            ("treaty", "Exento — tratado internacional (art. 159.3)"),
            ("central_bank", "Exento — operaciones BCE (art. 159.4)"),
            ("other", "Otra exención (documentar)"),
        ],
        string="ISD Exemption",
        default="none",
        help="Exemption reason per LRETE art. 159. If set, ISD = 0.",
    )
    l10n_ec_isd_exemption_note = fields.Text(
        string="Exemption Note",
        help="Legal documentation for the exemption (required when "
             "exemption_reason ≠ 'none').",
    )
    l10n_ec_isd_withheld = fields.Boolean(
        string="ISD Withheld",
        default=False,
        help="True once the ISD retention has been created.",
    )
    l10n_ec_isd_retention_id = fields.Many2one(
        "account.retention",
        string="ISD Retention",
        readonly=True,
        help="Auto-created retention document for the ISD withholding.",
    )

    # ------------------------------------------------------------------
    # Computation
    # ------------------------------------------------------------------
    @api.depends(
        "partner_id",
        "currency_id",
        "amount",
        "l10n_ec_isd_exemption_reason",
        "l10n_ec_isd_applicable",
        "l10n_ec_isd_rate",
    )
    def _compute_l10n_ec_isd(self):
        ICP = self.env["ir.config_parameter"].sudo()
        default_rate = float(ICP.get_param("l10n_ec.isd_rate", "5.0"))
        for payment in self:
            # Determine applicability
            partner = payment.partner_id
            is_foreign = False
            if partner:
                # Non-resident: country != Ecuador OR explicitly marked
                ecuador = self.env.ref("base.ec", raise_if_not_found=False)
                partner_country = (
                    partner.country_id
                    or (partner.commercial_partner_id.country_id)
                )
                if ecuador and partner_country and partner_country != ecuador:
                    is_foreign = True
                elif not partner_country:
                    # Unknown country: if payment currency is not the
                    # company currency, treat as potential foreign transfer.
                    company_currency = payment.company_id.currency_id
                    if (
                        payment.currency_id
                        and company_currency
                        and payment.currency_id != company_currency
                    ):
                        is_foreign = True

            payment.l10n_ec_isd_applicable = is_foreign

            # Rate: use stored override or default from ICP
            if not payment.l10n_ec_isd_rate:
                payment.l10n_ec_isd_rate = default_rate

            # Amount: zero when exempt or not applicable
            if (
                not payment.l10n_ec_isd_applicable
                or payment.l10n_ec_isd_exemption_reason != "none"
            ):
                payment.l10n_ec_isd_amount = 0.0
            else:
                payment.l10n_ec_isd_amount = round(
                    payment.amount * payment.l10n_ec_isd_rate / 100.0, 2
                )

    # ------------------------------------------------------------------
    # Constraints
    # ------------------------------------------------------------------
    @api.constrains("l10n_ec_isd_exemption_reason", "l10n_ec_isd_exemption_note")
    def _check_isd_exemption_note(self):
        for payment in self:
            if (
                payment.l10n_ec_isd_exemption_reason not in (False, "none")
                and not payment.l10n_ec_isd_exemption_note
            ):
                raise UserError(_(
                    "ISD exemption '%s' requires a legal justification note "
                    "(LRETE art. 159)."
                ) % payment.l10n_ec_isd_exemption_reason)

    # ------------------------------------------------------------------
    # Auto-retention on post
    # ------------------------------------------------------------------
    def action_post(self):
        res = super().action_post()
        for payment in self:
            if (
                payment.l10n_ec_isd_applicable
                and payment.l10n_ec_isd_amount > 0
                and not payment.l10n_ec_isd_withheld
            ):
                payment._l10n_ec_create_isd_retention()
        return res

    def _l10n_ec_create_isd_retention(self):
        """Create an `account.retention` with an ISD line for this payment."""
        self.ensure_one()
        # Find the ISD 5% withholding tax code
        isd_tax = self.env["l10n_ec.withholding.tax"].search(
            [("type", "=", "isd"), ("code", "=", "isd_5")], limit=1
        )
        if not isd_tax:
            raise UserError(_(
                "ISD withholding tax code 'isd_5' not found. Install "
                "l10n_ec_withholding data (retention_codes_2026.xml)."
            ))

        retention = self.env["account.retention"].create({
            "company_id": self.company_id.id,
            "partner_id": self.partner_id.id,
            "date": fields.Date.today(),
            "currency_id": self.currency_id.id,
            "origin_payment_id": self.id,
            "retention_line_ids": [(0, 0, {
                "tax_type": "6",  # ISD per SRI
                "tax_id": isd_tax.id,
                "base": self.amount,
                "amount": self.l10n_ec_isd_amount,
            })],
        })
        self.write({
            "l10n_ec_isd_withheld": True,
            "l10n_ec_isd_retention_id": retention.id,
        })
        return retention
