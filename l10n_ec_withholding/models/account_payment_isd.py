# -*- coding: utf-8 -*-
"""
ISD (Impuesto a la Salida de Divisas) sobre pagos al exterior.

Legal basis — Ecuador ONLY (LRTI arts. 155-162, inserted by the Ley
Reformatoria para la Equidad Tributaria):
  - Art. 155: the tax hits every "transferencia, envío o traslado de
    divisas desde el Ecuador al exterior" — i.e. ALL payments to
    non-residents / foreign entities, not only DAU import settlements.
  - Art. 159: exemptions (imports at 0%, treaties, etc.).
  - Art. 162: general rate 5%.
  - Reglamento para la Aplicación del ISD (D.E. 1064, R.O. 771-S,
    08-VI-2016 y reformas).

Until now the ISD was only computed by ``l10n_ec_customs`` on the DAU
(``l10n_ec.import.dau``).  This model extends ``account.payment`` so
every outgoing payment abroad self-withholds the ISD:

  - ``l10n_ec_isd_applicable``: True for payments to a non-resident
    partner or made in a foreign currency (the "salida de divisas").
    Inbound receipts are NEVER a salida de divisas (art. 155 taxes the
    salida, not the entrada), so they are never applicable.
  - ``l10n_ec_isd_amount``: payment amount × rate / 100, zero for
    domestic payments and for exempt cases.
  - ``l10n_ec_isd_exemption_reason``: documented art. 159 exemptions.
  - The rate comes from the ``ir.config_parameter``
    ``l10n_ec.isd_rate`` (percentage, default 5.0 — art. 162) and can be
    overridden per payment.
  - On ``action_post`` an ``account.retention`` (comprobante de
    retención, SRI tax type 6 = ISD) is auto-created with the ISD line
    unless it was already withheld.
"""
from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

# LRTI art. 162: general ISD rate (percentage).
DEFAULT_ISD_RATE = 5.0
# ir.config_parameter key holding the ISD rate as a percentage.
ISD_RATE_PARAM = "l10n_ec.isd_rate"
# Shipped l10n_ec.withholding.tax codes per rate
# (data/retention_codes_2026.xml: isd_5 / isd_2_5 / isd_0).
_ISD_TAX_CODE_BY_RATE = {5.0: "isd_5", 2.5: "isd_2_5", 0.0: "isd_0"}


class AccountPaymentISD(models.Model):
    _inherit = "account.payment"

    l10n_ec_isd_applicable = fields.Boolean(
        string="ISD Aplicable",
        compute="_compute_l10n_ec_isd_applicable",
        store=True,
        readonly=False,
        help="True when this payment is a salida de divisas (LRTI arts. "
             "155-162): an outbound payment to a non-resident / foreign "
             "entity or made in a foreign currency. Inbound receipts are "
             "never subject to ISD (art. 155 taxes the salida).",
    )
    l10n_ec_isd_rate = fields.Float(
        string="ISD Rate (%)",
        digits=(5, 2),
        default=lambda self: self._l10n_ec_isd_default_rate(),
        help="ISD rate in percent applied to this payment. Defaults to "
             "the '%s' ir.config_parameter (5%% per LRTI art. 162); the "
             "2026 differentiated rate for productive-sector imports is "
             "2.5%% (Acuerdo MPCEI-MPCEI-2026-0003-A)." % ISD_RATE_PARAM,
    )
    l10n_ec_isd_amount = fields.Float(
        string="ISD Amount",
        compute="_compute_l10n_ec_isd_amount",
        store=True,
        readonly=False,
        digits=(12, 2),
        help="ISD to self-withhold = payment amount x rate / 100. Zero "
             "for domestic payments, inbound receipts and exempt cases.",
    )
    l10n_ec_isd_exemption_reason = fields.Selection(
        [
            ("none", "No exento (tarifa general del ISD, art. 162)"),
            (
                "exempt_import",
                "Importación exenta o tarifa 0% (art. 159 LRTI)",
            ),
            (
                "treaty",
                "Tratado internacional / convenio de doble imposición "
                "(art. 159 LRTI)",
            ),
            ("other", "Otra exención legal (documentar)"),
        ],
        string="ISD Exemption Reason",
        default="none",
        help="Exención del ISD (LRTI art. 159). If set, ISD = 0.",
    )
    l10n_ec_isd_exemption_note = fields.Text(
        string="ISD Exemption Note",
        help="Legal documentation of the exemption (required when the "
             "exemption reason is not 'none').",
    )
    l10n_ec_isd_withheld = fields.Boolean(
        string="ISD Withheld",
        default=False,
        help="True once the ISD retention has been created for this "
             "payment.",
    )
    l10n_ec_isd_retention_id = fields.Many2one(
        "account.retention",
        string="ISD Retention",
        readonly=True,
        copy=False,
        ondelete="set null",
        help="Comprobante de retención auto-created for the ISD "
             "withholding.",
    )

    # ------------------------------------------------------------------
    # Rate configuration (ir.config_parameter)
    # ------------------------------------------------------------------
    @api.model
    def _l10n_ec_isd_default_rate(self):
        """
        Configured ISD rate in percent (``l10n_ec.isd_rate``), default
        5.0 (LRTI art. 162).  A malformed or negative value is a
        configuration error, never a silent default.
        """
        raw = self.env["ir.config_parameter"].sudo().get_param(
            ISD_RATE_PARAM, str(DEFAULT_ISD_RATE)
        )
        try:
            rate = float(raw)
        except (TypeError, ValueError):
            raise UserError(
                _(
                    "Invalid '%s' ir.config_parameter value: %r. The ISD "
                    "rate must be a number (percentage, e.g. 5.0)."
                )
                % (ISD_RATE_PARAM, raw)
            )
        if rate < 0.0:
            raise UserError(
                _("Invalid ISD rate %s: the rate cannot be negative (LRTI "
                  "art. 162).") % rate
            )
        return rate

    # ------------------------------------------------------------------
    # Computation
    # ------------------------------------------------------------------
    def _l10n_ec_isd_partner_is_non_resident(self):
        """Partner tax-domiciled abroad (non-resident for the ISD)."""
        self.ensure_one()
        partner = self.partner_id
        if not partner:
            return False
        country = partner.country_id or partner.commercial_partner_id.country_id
        return bool(country) and country.code != "EC"

    def _l10n_ec_isd_is_foreign_currency(self):
        """Payment made in a currency other than the company currency."""
        self.ensure_one()
        currency = self.currency_id
        company_currency = self.company_id.currency_id
        return bool(currency and company_currency and currency != company_currency)

    @api.depends(
        "partner_id",
        "partner_id.country_id",
        "currency_id",
        "company_id",
        "company_id.currency_id",
        "payment_type",
    )
    def _compute_l10n_ec_isd_applicable(self):
        """
        ISD applies to the SALIDA de divisas (LRTI art. 155): outbound
        payments to non-residents / foreign entities or made in foreign
        currency.  Inbound receipts are a divisa ENTRADA — never taxed.
        """
        for payment in self:
            is_salida = payment.payment_type == "outbound"
            payment.l10n_ec_isd_applicable = is_salida and (
                payment._l10n_ec_isd_partner_is_non_resident()
                or payment._l10n_ec_isd_is_foreign_currency()
            )

    @api.depends(
        "amount",
        "l10n_ec_isd_applicable",
        "l10n_ec_isd_rate",
        "l10n_ec_isd_exemption_reason",
    )
    def _compute_l10n_ec_isd_amount(self):
        """
        ISD = payment amount x rate / 100 (LRTI art. 162 rate: 5%).
        Zero for domestic payments and for documented exemptions
        (LRTI art. 159).
        """
        for payment in self:
            exempt = payment.l10n_ec_isd_exemption_reason not in (False, "none")
            if not payment.l10n_ec_isd_applicable or exempt:
                payment.l10n_ec_isd_amount = 0.0
            else:
                rate = (
                    payment.l10n_ec_isd_rate
                    or payment._l10n_ec_isd_default_rate()
                )
                payment.l10n_ec_isd_amount = round(
                    payment.amount * rate / 100.0, 2
                )

    # ------------------------------------------------------------------
    # Constraints
    # ------------------------------------------------------------------
    @api.constrains("l10n_ec_isd_exemption_reason", "l10n_ec_isd_exemption_note")
    def _check_isd_exemption_note(self):
        """An exemption (LRTI art. 159) must be legally documented."""
        for payment in self:
            if (
                payment.l10n_ec_isd_exemption_reason not in (False, "none")
                and not payment.l10n_ec_isd_exemption_note
            ):
                raise ValidationError(
                    _(
                        "ISD exemption '%s' requires a legal justification "
                        "note (LRTI art. 159)."
                    )
                    % payment.l10n_ec_isd_exemption_reason
                )

    # ------------------------------------------------------------------
    # Auto-retention on post
    # ------------------------------------------------------------------
    def action_post(self):
        res = super().action_post()
        for payment in self:
            if (
                payment.l10n_ec_isd_applicable
                and payment.l10n_ec_isd_amount > 0.0
                and not payment.l10n_ec_isd_withheld
            ):
                payment._l10n_ec_create_isd_retention()
        return res

    def _l10n_ec_isd_tax(self):
        """
        ``l10n_ec.withholding.tax`` (type 'isd') matching this payment's
        ISD rate: the shipped code for the standard rates (isd_5 /
        isd_2_5 / isd_0), otherwise any ISD code with the same
        percentage.
        """
        self.ensure_one()
        rate = self.l10n_ec_isd_rate or self._l10n_ec_isd_default_rate()
        Tax = self.env["l10n_ec.withholding.tax"]
        code = _ISD_TAX_CODE_BY_RATE.get(rate)
        if code:
            tax = Tax.search(
                [("type", "=", "isd"), ("code", "=", code)], limit=1
            )
            if tax:
                return tax
        tax = Tax.search(
            [("type", "=", "isd"), ("percentage", "=", rate)], limit=1
        )
        if not tax:
            raise UserError(
                _(
                    "No ISD withholding code (l10n_ec.withholding.tax type "
                    "'isd') matches the ISD rate of %s%%. Create one or set "
                    "'%s' to a shipped rate (5 / 2.5 / 0)."
                )
                % (rate, ISD_RATE_PARAM)
            )
        return tax

    def _l10n_ec_create_isd_retention(self):
        """
        Create the comprobante de retención with the ISD line (SRI tax
        type 6).  The retained ISD is owed in full to the SRI
        (LRTI arts. 155-162).
        """
        self.ensure_one()
        tax = self._l10n_ec_isd_tax()
        retention = self.env["account.retention"].create(
            {
                "company_id": self.company_id.id,
                "partner_id": self.partner_id.id,
                "date": self.date or fields.Date.context_today(self),
                "origin_payment_id": self.id,
                "retention_line_ids": [
                    (
                        0,
                        0,
                        {
                            "tax_type": "6",  # ISD per SRI
                            "tax_id": tax.id,
                            "base": self.amount,
                        },
                    )
                ],
            }
        )
        self.write(
            {
                "l10n_ec_isd_withheld": True,
                "l10n_ec_isd_retention_id": retention.id,
            }
        )
        return retention
