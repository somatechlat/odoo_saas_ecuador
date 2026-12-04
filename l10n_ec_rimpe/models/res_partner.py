# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError


# =========================================================================
# RIMPE — Régimen Simplificado para Emprendedores y Negocios Populares
# (LRTI arts. 97.1 a 97.10; Res. NAC-DGERCGC21-00000060).
#
# RATES (SRI, sri.gob.ec/es/rimpe, tablas vigentes para 2026):
#
# Negocios Populares and Emprendedores with gross income UP TO USD 20.000
# pay a FIXED ANNUAL FEE (cuota fija):
#     USD        0,00 -   2.500,00  ->  USD  0,00
#     USD    2.500,01 -   5.000,00  ->  USD  5,00
#     USD    5.000,01 -  10.000,00  ->  USD 15,00
#     USD   10.000,01 -  15.000,00  ->  USD 35,00
#     USD   15.000,01 -  20.000,00  ->  USD 60,00
# (For Negocios Populares this cuota also covers the IVA: they do not file
#  IVA returns.)
#
# Emprendedores with gross income over USD 20.000 up to USD 300.000 pay the
# progressive table "impuesto a la fracción básica + tipo marginal":
#     USD   20.000,00 -  50.000,00  ->  USD   60,00 + 1%   del excedente
#     USD   50.000,01 -  75.000,00  ->  USD  360,00 + 1,25%
#     USD   75.000,01 - 100.000,00  ->  USD  672,50 + 1,50%
#     USD  100.000,01 - 200.000,00  ->  USD 1.047,50 + 1,75%
#     USD  200.000,01 - 300.000,00  ->  USD 2.797,52 + 2%
# The last base amount (2.797,52) is the figure published by the SRI (it is
# 2 cents above the arithmetic continuation of the previous bracket); the
# published table is implemented verbatim. The regime's rate is not subject
# to any rebate ("no estará sujeta a rebaja o disminución alguna").
#
# Gross income over USD 300.000 leaves the regime: general income-tax rules.
# =========================================================================

# (upper bound, fixed fee) for the cuota fija table (<= 20.000).
_RIMPE_CUOTA_FIJA = (
    (2500.0, 0.0),
    (5000.0, 5.0),
    (10000.0, 15.0),
    (15000.0, 35.0),
    (20000.0, 60.0),
)

# (lower bound, upper bound, fixed tax of the bracket, marginal rate %)
_RIMPE_EMPRENDEDOR = (
    (20000.0, 50000.0, 60.0, 1.0),
    (50000.0, 75000.0, 360.0, 1.25),
    (75000.0, 100000.0, 672.50, 1.5),
    (100000.0, 200000.0, 1047.50, 1.75),
    (200000.0, 300000.0, 2797.52, 2.0),
)


class ResPartner(models.Model):
    _inherit = "res.partner"

    l10n_ec_rimpe_type = fields.Selection(
        [
            ("none", "General Regime"),
            ("popular_business", "RIMPE - Negocio Popular"),
            ("entrepreneur", "RIMPE - Emprendedor"),
        ],
        string="RIMPE Type",
        default="none",
    )
    l10n_ec_rimpe_start_date = fields.Date("RIMPE Start Date")
    l10n_ec_rimpe_end_date = fields.Date("RIMPE End Date")

    l10n_ec_rimpe_excluded_activity = fields.Selection(
        [
            ("none", "Ninguna (actividad sujeta al RIMPE)"),
            (
                "construction",
                "Construcción, urbanización, lotización y similares "
                "(arts. 28 y 29 LRTI)",
            ),
            (
                "professional",
                "Actividades profesionales, mandatos, representaciones y "
                "comisionistas",
            ),
            ("transport", "Transporte (excepto taxis)"),
            ("agriculture", "Actividades agropecuarias"),
            ("fuel", "Comercialización de combustibles"),
            ("employment", "Actividades en relación de dependencia"),
            ("capital", "Rentas de capital"),
            ("special_regime", "Regímenes especiales"),
            (
                "fdi_app",
                "Inversión extranjera directa y asociación pública-privada",
            ),
            (
                "regulated_sector",
                "Hidrocarburos, minería, petroquímica, laboratorios médicos "
                "y farmacéuticas, industrias básicas, financiero, seguros y "
                "Economía Popular y Solidaria",
            ),
            (
                "ice",
                "Producción, importación o primera comercialización de "
                "bienes o servicios gravados con ICE",
            ),
            ("artisan", "Contribuyentes calificados como artesanos"),
        ],
        string="RIMPE-Excluded Activity",
        default="none",
        help="Activities not subject to the RIMPE regime (SRI, sri.gob.ec/"
             "es/rimpe, 'Actividades no sujetas al RIMPE').",
    )

    @api.constrains("l10n_ec_rimpe_type", "l10n_ec_rimpe_excluded_activity")
    def _check_l10n_ec_rimpe_eligibility(self):
        for partner in self:
            if (
                partner.l10n_ec_rimpe_excluded_activity != "none"
                and partner.l10n_ec_rimpe_type != "none"
            ):
                raise ValidationError(
                    _(
                        "%s: the activity '%s' is not subject to the RIMPE "
                        "regime (SRI, Actividades no sujetas al RIMPE). "
                        "Unset the RIMPE type or the excluded activity."
                    )
                    % (
                        partner.display_name,
                        partner.l10n_ec_rimpe_excluded_activity,
                    )
                )

    # ------------------------------------------------------------------
    # RIMPE tax computation (SRI tables, see the header of this file)
    # ------------------------------------------------------------------
    @api.model
    def _l10n_ec_rimpe_cuota_fija(self, income):
        """Fixed annual fee for gross income up to USD 20.000."""
        income = float(income)
        if income < 0:
            raise UserError(_("Income cannot be negative."))
        if income > 20000.0:
            raise UserError(
                _(
                    "The fixed-fee table only applies up to USD 20.000 of "
                    "gross income (got %s)."
                )
                % income
            )
        for upper, fee in _RIMPE_CUOTA_FIJA:
            if income <= upper:
                return fee
        return 0.0

    @api.model
    def _l10n_ec_rimpe_emprendedor_tax(self, income):
        """Progressive tax for gross income over USD 20.000 up to 300.000."""
        income = float(income)
        if income < 0:
            raise UserError(_("Income cannot be negative."))
        if income <= 20000.0:
            raise UserError(
                _(
                    "Income up to USD 20.000 uses the fixed-fee table "
                    "(got %s)."
                )
                % income
            )
        if income > 300000.0:
            raise UserError(
                _(
                    "Gross income over USD 300.000 leaves the RIMPE regime: "
                    "compute income tax under the general regime."
                )
            )
        for lower, upper, base, marginal in _RIMPE_EMPRENDEDOR:
            if income <= upper:
                return round(base + (income - lower) * marginal / 100.0, 2)
        raise UserError(_("Income %s is outside the RIMPE tables.") % income)

    @api.model
    def l10n_ec_rimpe_income_tax(self, rimpe_type, income):
        """RIMPE income tax for ``income`` gross income (USD).

        * popular_business: fixed-fee table (<= 20.000).
        * entrepreneur: fixed-fee table up to 20.000, progressive table
          over 20.000 up to 300.000.
        """
        income = float(income)
        if rimpe_type == "popular_business":
            return self._l10n_ec_rimpe_cuota_fija(income)
        if rimpe_type == "entrepreneur":
            if income <= 20000.0:
                return self._l10n_ec_rimpe_cuota_fija(income)
            return self._l10n_ec_rimpe_emprendedor_tax(income)
        raise UserError(
            _("%s is not a RIMPE taxpayer.") % rimpe_type
        )
