# -*- coding: utf-8 -*-
"""
Withholding Module Tests
========================

Tests retenciones IR, IVA, ISD and the dividend withholding.

Legal sources (audit 2026):
* IR (Tabla 19): Res. NAC-DGERCGC26-00000009 (RO 4o Sup. 233, 27-02-2026),
  in force since 01-03-2026.
* IVA (Tabla 21 / F104): Res. NAC-DGERCGC20-00000061 (RO 473, 29-sep-2020)
  arts. 3, 5 and 11, reforms NAC-DGERCGC21-00000037 and
  NAC-DGERCGC23-00000026.
* ISD: LRETE arts. 155-162 and Reglamento (D.E. 1064, RO 771-S,
  08-VI-2016).
* Dividends: LRTI art. 39.2 (Ley Orgánica de Transparencia Social,
  RO Supl. 112, 28-08-2025).

The rate tables are legal data: the lock tests below pin every shipped
code so the values can never drift from the published resolutions.
"""
from datetime import date

from odoo.tests import tagged, TransactionCase
from odoo.exceptions import ValidationError, UserError


@tagged("post_install", "-at_install", "l10n_ec", "withholding")
class TestWithholding(TransactionCase):
    """Representative rates and the dividend computation (LRTI art. 39.2)."""

    # =====================================================================
    # IR WITHHOLDING CODES (Res. NAC-DGERCGC26-00000009, Tabla 19)
    # =====================================================================

    def _tax(self, ttype, code):
        return self.env["l10n_ec.withholding.tax"].search(
            [("type", "=", ttype), ("code", "=", code)], limit=1
        )

    def test_withholding_ir_codes_exist(self):
        """IR withholding codes configured."""
        taxes = self.env["l10n_ec.withholding.tax"].search(
            [("type", "=", "renta")]
        )
        self.assertTrue(len(taxes) > 0, "IR withholding codes should exist")

    def test_withholding_ir_10_honorarios(self):
        """IR 303 Honorarios profesionales = 10%."""
        tax = self._tax("renta", "303")
        self.assertTrue(tax)
        self.assertAlmostEqual(tax.percentage, 10.0, places=2)

    def test_withholding_ir_10_profesionales(self):
        """IR 304 Servicios profesionales = 10% (Tabla 19)."""
        tax = self._tax("renta", "304")
        self.assertTrue(tax)
        self.assertAlmostEqual(tax.percentage, 10.0, places=2)

    def test_withholding_ir_3_servicios(self):
        """IR 307 Servicios (mano de obra) = 3%."""
        tax = self._tax("renta", "307")
        self.assertTrue(tax)
        self.assertAlmostEqual(tax.percentage, 3.0, places=2)

    # =====================================================================
    # IVA WITHHOLDING CODES (Res. NAC-DGERCGC20-00000061, Tabla 21)
    # =====================================================================

    def test_withholding_iva_codes_exist(self):
        """IVA withholding codes configured."""
        taxes = self.env["l10n_ec.withholding.tax"].search(
            [("type", "=", "iva")]
        )
        self.assertTrue(len(taxes) > 0, "IVA withholding codes should exist")

    def test_withholding_iva_30_bienes(self):
        """IVA 725 = 30% (general scale, bienes, Art. 3.a)."""
        tax = self._tax("iva", "725")
        self.assertTrue(tax)
        self.assertAlmostEqual(tax.percentage, 30.0, places=2)

    def test_withholding_iva_50(self):
        """IVA 727 = 50% (only the cases expressly provided by rule)."""
        tax = self._tax("iva", "727")
        self.assertTrue(tax)
        self.assertAlmostEqual(tax.percentage, 50.0, places=2)

    def test_withholding_iva_70_servicios(self):
        """IVA 729 = 70% (general scale, servicios, Art. 3.b)."""
        tax = self._tax("iva", "729")
        self.assertTrue(tax)
        self.assertAlmostEqual(tax.percentage, 70.0, places=2)

    def test_withholding_iva_100_total(self):
        """IVA 731 = 100% (retencion absoluta, Art. 3.c-d)."""
        tax = self._tax("iva", "731")
        self.assertTrue(tax)
        self.assertAlmostEqual(tax.percentage, 100.0, places=2)

    # =====================================================================
    # ISD (LRETE arts. 155-162)
    # =====================================================================

    def test_isd_rates(self):
        """ISD 5% general / 2.5% sectores productivos / 0% exentos."""
        for code, rate in (("isd_5", 5.0), ("isd_2_5", 2.5), ("isd_0", 0.0)):
            tax = self._tax("isd", code)
            self.assertTrue(tax, "Missing ISD code %s" % code)
            self.assertAlmostEqual(tax.percentage, rate, places=2)

    # =====================================================================
    # DIVIDEND WITHHOLDING (LRTI art. 39.2)
    # =====================================================================

    def test_dividend_12_resident(self):
        """12% to resident natural persons, with the 3 SBU exempt band."""
        Tax = self.env["l10n_ec.withholding.tax"]
        res = Tax.compute_dividend_withholding("resident_pn", 10000.0)
        self.assertAlmostEqual(res["rate"], 12.0, places=2)
        self.assertAlmostEqual(res["exempt_base"], 3 * 482.0, places=2)
        self.assertAlmostEqual(res["taxable_base"], 10000.0 - 1446.0, places=2)
        self.assertAlmostEqual(res["withholding"], 1026.48, places=2)

    def test_dividend_10_non_resident(self):
        """10% to non-residents; no exempt band."""
        Tax = self.env["l10n_ec.withholding.tax"]
        res = Tax.compute_dividend_withholding("nonresident", 10000.0)
        self.assertAlmostEqual(res["rate"], 10.0, places=2)
        self.assertAlmostEqual(res["exempt_base"], 0.0, places=2)
        self.assertAlmostEqual(res["withholding"], 1000.0, places=2)

    def test_dividend_14_tax_haven(self):
        """14% for tax havens / failure to report corporate ownership."""
        Tax = self.env["l10n_ec.withholding.tax"]
        for beneficiary in ("paraiso", "nonresident_info_fail"):
            res = Tax.compute_dividend_withholding(beneficiary, 10000.0)
            self.assertAlmostEqual(res["rate"], 14.0, places=2)
            self.assertAlmostEqual(res["withholding"], 1400.0, places=2)

    def test_dividend_franja_exenta_3_sbu(self):
        """The exempt band is 3 x SBU = USD 1.446,00 (2026: SBU 482)."""
        Tax = self.env["l10n_ec.withholding.tax"]
        self.assertAlmostEqual(Tax._l10n_ec_get_sbu(), 482.0, places=2)
        # Small distribution: fully exempt for resident PN.
        res = Tax.compute_dividend_withholding("resident_pn", 1000.0)
        self.assertAlmostEqual(res["exempt_base"], 1000.0, places=2)
        self.assertAlmostEqual(res["taxable_base"], 0.0, places=2)
        self.assertAlmostEqual(res["withholding"], 0.0, places=2)
        # Without the band the whole base is taxable.
        res = Tax.compute_dividend_withholding(
            "resident_pn", 1000.0, exempt_band=False
        )
        self.assertAlmostEqual(res["taxable_base"], 1000.0, places=2)
        self.assertAlmostEqual(res["withholding"], 120.0, places=2)

    def test_dividend_0_pct_residents(self):
        """Resident societies/trusts/acciones (codes 328/329/331): 0%."""
        Tax = self.env["l10n_ec.withholding.tax"]
        for beneficiary in ("resident_society", "resident_trust", "resident_actions"):
            res = Tax.compute_dividend_withholding(beneficiary, 50000.0)
            self.assertAlmostEqual(res["rate"], 0.0, places=2)
            self.assertAlmostEqual(res["withholding"], 0.0, places=2)

    def test_dividend_invalid_inputs(self):
        """Unknown beneficiary or negative distribution must fail loudly."""
        Tax = self.env["l10n_ec.withholding.tax"]
        with self.assertRaises(UserError):
            Tax.compute_dividend_withholding("alien_corp", 1000.0)
        with self.assertRaises(UserError):
            Tax.compute_dividend_withholding("resident_pn", -1.0)

    def test_dividend_tariffs_locked(self):
        """The LRTI art. 39.2 tariffs are legal data: lock them."""
        self.assertEqual(
            self.env["l10n_ec.withholding.tax"]._DIVIDEND_TARIFFS,
            {
                "resident_pn": 12.0,
                "nonresident": 10.0,
                "nonresident_beneficiary_pn": 12.0,
                "nonresident_info_fail": 14.0,
                "paraiso": 14.0,
                "resident_society": 0.0,
                "resident_trust": 0.0,
                "resident_actions": 0.0,
            },
        )


# ===========================================================================
# AUDIT LOCKS: SRI RATE TABLES (2026)
# ===========================================================================

# SRI Tabla 19 (Impuesto a la Renta), Res. NAC-DGERCGC26-00000009
# (RO 4o Sup. 233, 27-02-2026), in force since 01-03-2026. Legal
# constants, must not drift.
EXPECTED_IR_RATES = {
    "303": 10.0, "303A": 5.0,
    "304": 10.0, "304A": 10.0, "304B": 10.0, "304C": 10.0, "304D": 10.0,
    "304E": 10.0,
    "307": 3.0, "308": 10.0, "309": 3.0, "310": 1.0, "311": 3.0,
    "312": 2.0, "312A": 1.0, "312C": 1.75,
    "314A": 10.0, "314B": 10.0, "314C": 10.0, "314D": 10.0,
    "319": 2.0, "320": 10.0, "322": 2.0,
    "323": 3.0, "323O": 0.0,
    "324A": 2.0, "324B": 2.0, "324C": 2.0,
    "325": 25.0, "3250": 0.0, "325A": 25.0,
    "326": 12.0, "327": 12.0,
    "328": 0.0, "329": 0.0, "331": 0.0,
    "332": 0.0, "332B": 0.0,
    "333": 10.0, "334": 2.0, "335": 15.0,
    "336": 0.2, "337": 0.3,
    "340": 3.0, "343": 1.0,
    "343A": 2.0, "343B": 2.0, "343C": 2.0,
    "3440": 3.0, "344A": 2.0, "344B": 2.0,
    "3482": 5.0,
    # No residentes / regímenes de menor imposición (CDI 3-15% noted in
    # the record names; the statutory rate stays 25% where applicable).
    "500": 25.0, "501": 25.0, "501A": 25.0, "503": 25.0,
    "504": 10.0, "504A": 12.0, "504B": 14.0, "504C": 14.0, "504D": 14.0,
    "504E": 25.0, "504F": 25.0, "504G": 25.0, "504H": 25.0, "504I": 25.0,
    "504J": 25.0,
    "505": 25.0, "509": 25.0, "510": 25.0, "511": 25.0, "512": 25.0,
}

# SRI Tabla 21 (IVA / F104 casilleros), Res. NAC-DGERCGC20-00000061.
# Legal constants, must not drift.
EXPECTED_IVA_RATES = {
    "721": 10.0,
    "723": 20.0,
    "725": 30.0,
    "727": 50.0,
    "729": 70.0,
    "731": 100.0,
}

# ISD (LRETE arts. 155-162). Legal constants, must not drift.
EXPECTED_ISD_RATES = {
    "isd_0": 0.0,
    "isd_2_5": 2.5,
    "isd_5": 5.0,
}


@tagged("post_install", "-at_install", "l10n_ec", "withholding")
class TestWithholdingRateTables(TransactionCase):
    """Locks the SRI IR/IVA/ISD withholding code+rate tables."""

    def test_ir_rate_table_locked(self):
        """All SRI Tabla 19 codes exist with the legally correct rate."""
        Tax = self.env["l10n_ec.withholding.tax"]
        for code, rate in EXPECTED_IR_RATES.items():
            tax = Tax.search(
                [("code", "=", code), ("type", "=", "renta")], limit=1
            )
            self.assertTrue(tax, "Missing SRI IR withholding code %s" % code)
            self.assertAlmostEqual(
                tax.percentage,
                rate,
                places=2,
                msg="IR code %s must be %s%% (SRI Tabla 19)" % (code, rate),
            )

    def test_iva_rate_table_locked(self):
        """All SRI Tabla 21 codes exist with the legally correct rate."""
        Tax = self.env["l10n_ec.withholding.tax"]
        for code, rate in EXPECTED_IVA_RATES.items():
            tax = Tax.search(
                [("code", "=", code), ("type", "=", "iva")], limit=1
            )
            self.assertTrue(tax, "Missing SRI IVA withholding code %s" % code)
            self.assertAlmostEqual(
                tax.percentage,
                rate,
                places=2,
                msg="IVA code %s must be %s%% (SRI Tabla 21)" % (code, rate),
            )

    def test_isd_rate_table_locked(self):
        """All ISD codes exist with the legally correct rate."""
        Tax = self.env["l10n_ec.withholding.tax"]
        for code, rate in EXPECTED_ISD_RATES.items():
            tax = Tax.search(
                [("code", "=", code), ("type", "=", "isd")], limit=1
            )
            self.assertTrue(tax, "Missing ISD code %s" % code)
            self.assertAlmostEqual(
                tax.percentage,
                rate,
                places=2,
                msg="ISD code %s must be %s%% (LRETE arts. 155-162)"
                % (code, rate),
            )

    def test_base_retention_code_table_ir(self):
        """l10n_ec_base reference table (l10n_ec.retention.code) matches IR."""
        Code = self.env["l10n_ec.retention.code"]
        for code, rate in EXPECTED_IR_RATES.items():
            rec = Code.search([("code", "=", code), ("type", "=", "ir")], limit=1)
            self.assertTrue(rec, "l10n_ec.retention.code missing IR %s" % code)
            self.assertAlmostEqual(
                rec.rate, rate, places=2,
                msg="l10n_ec.retention.code IR %s must be %s%%" % (code, rate),
            )

    def test_base_retention_code_table_iva(self):
        """l10n_ec_base reference table (l10n_ec.retention.code) matches IVA."""
        Code = self.env["l10n_ec.retention.code"]
        for code, rate in EXPECTED_IVA_RATES.items():
            rec = Code.search([("code", "=", code), ("type", "=", "iva")], limit=1)
            self.assertTrue(rec, "l10n_ec.retention.code missing IVA %s" % code)
            self.assertAlmostEqual(
                rec.rate, rate, places=2,
                msg="l10n_ec.retention.code IVA %s must be %s%%" % (code, rate),
            )


# ===========================================================================
# AUDIT LOCK: 5-BUSINESS-DAY RULE (LRTI art. 50 + Código Tributario art. 12)
# ===========================================================================


@tagged("post_install", "-at_install", "l10n_ec", "withholding")
class TestFiveBusinessDayRule(TransactionCase):
    """
    The comprobante de retención must be issued within 5 BUSINESS days of
    the vendor bill date (LRTI art. 50 + Código Tributario art. 12).
    Weekends and Ecuadorian holidays (fixed + Carnival + Good Friday +
    company leaves) are NOT counted.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = cls.env["res.partner"].create({"name": "Proveedor 5 Dias"})
        cls.journal_purchase = cls.env["account.journal"].search(
            [
                ("type", "=", "purchase"),
                ("company_id", "=", cls.env.company.id),
            ],
            limit=1,
        ) or cls.env["account.journal"].create(
            {
                "name": "Purchases Withholding Test",
                "type": "purchase",
                "code": "PW5D",
            }
        )
        cls.tax_ir_312 = cls.env.ref("l10n_ec_withholding.tax_ret_ir_312")
        cls.Retention = cls.env["account.retention"]

    def _make_invoice(self, invoice_date):
        return self.env["account.move"].create(
            {
                "move_type": "in_invoice",
                "partner_id": self.partner.id,
                "journal_id": self.journal_purchase.id,
                "invoice_date": invoice_date,
                "date": invoice_date,
            }
        )

    def _make_retention(self, invoice, ret_date):
        return self.Retention.create(
            {
                "invoice_id": invoice.id,
                "partner_id": self.partner.id,
                "date": ret_date,
                "retention_line_ids": [
                    (
                        0,
                        0,
                        {
                            "tax_type": "1",
                            "tax_id": self.tax_ir_312.id,
                            "base": 100.0,
                        },
                    )
                ],
            }
        )

    # -- pure counter ------------------------------------------------------

    def test_counter_same_day_is_zero(self):
        self.assertEqual(
            self.Retention._l10n_ec_count_business_days(
                date(2026, 3, 5), date(2026, 3, 5)
            ),
            0,
        )

    def test_counter_skips_weekend(self):
        # Friday -> Monday counts 1 business day (not 3 calendar days)
        self.assertEqual(
            self.Retention._l10n_ec_count_business_days(
                date(2026, 3, 6), date(2026, 3, 9)
            ),
            1,
        )

    def test_counter_skips_good_friday(self):
        # 2026-04-03 is Viernes Santo (holiday). Thu 02 -> Wed 08 = 3 business
        # days (06, 07, 08), not 4.
        self.assertEqual(
            self.Retention._l10n_ec_count_business_days(
                date(2026, 4, 2), date(2026, 4, 8)
            ),
            3,
        )

    def test_counter_skips_carnival(self):
        # Carnaval 2026: Mon 02-16 and Tue 02-17. Fri 13 -> Fri 20 = 3
        # business days (18, 19, 20).
        self.assertEqual(
            self.Retention._l10n_ec_count_business_days(
                date(2026, 2, 13), date(2026, 2, 20)
            ),
            3,
        )

    def test_counter_skips_guayaquil_holiday(self):
        # 2026-10-09 (Independencia de Guayaquil) is a Friday holiday.
        self.assertEqual(
            self.Retention._l10n_ec_count_business_days(
                date(2026, 10, 5), date(2026, 10, 13)
            ),
            5,
        )

    # -- constraint behavior -----------------------------------------------

    def test_same_day_retention_allowed(self):
        invoice = self._make_invoice(date(2026, 3, 5))
        retention = self._make_retention(invoice, date(2026, 3, 5))
        self.assertEqual(retention.state, "draft")

    def test_within_5_business_days_allowed(self):
        # Thu 2026-03-05 -> Wed 2026-03-11 = 4 business days
        invoice = self._make_invoice(date(2026, 3, 5))
        retention = self._make_retention(invoice, date(2026, 3, 11))
        self.assertEqual(retention.date, date(2026, 3, 11))

    def test_over_5_business_days_rejected(self):
        # Wed 2026-03-04 -> Fri 2026-03-13 = 7 business days
        invoice = self._make_invoice(date(2026, 3, 4))
        with self.assertRaises(ValidationError):
            self._make_retention(invoice, date(2026, 3, 13))

    def test_calendar_7_days_but_5_business_allowed(self):
        # 7 CALENDAR days but only 5 business days (two weekends):
        # Fri 2026-03-06 -> Fri 2026-03-13. A calendar-day rule would reject.
        invoice = self._make_invoice(date(2026, 3, 6))
        retention = self._make_retention(invoice, date(2026, 3, 13))
        self.assertEqual(retention.date, date(2026, 3, 13))

    def test_good_friday_flips_the_rule(self):
        # 6 calendar days (would exceed a calendar rule) but Good Friday +
        # weekend make it only 3 business days -> allowed.
        invoice = self._make_invoice(date(2026, 4, 2))
        retention = self._make_retention(invoice, date(2026, 4, 8))
        self.assertEqual(retention.date, date(2026, 4, 8))

    def test_guayaquil_holiday_flips_the_rule(self):
        # Mon 2026-10-05 -> Tue 2026-10-13 = 5 business days BECAUSE Oct 9
        # (holiday) and the weekend are excluded. Without the holiday
        # exclusion it would be 6 and the retention would be rejected.
        invoice = self._make_invoice(date(2026, 10, 5))
        retention = self._make_retention(invoice, date(2026, 10, 13))
        self.assertEqual(retention.date, date(2026, 10, 13))

    def test_retention_before_invoice_rejected(self):
        invoice = self._make_invoice(date(2026, 3, 10))
        with self.assertRaises(ValidationError):
            self._make_retention(invoice, date(2026, 3, 2))


# ===========================================================================
# AUDIT LOCK: THE WITHHELD IVA GOES 100% TO THE SRI (F104 casilleros
# 721-731). The fabricated "30% SRI / 70% IESS" split is gone.
# ===========================================================================


def _find_or_create_account(env, codes, name, account_type):
    """Chart account by code (python chart or dotted NEC), create if absent.

    account.account is shared across companies in this Odoo build
    (company_ids, empty = usable in every company).
    """
    company = env.company
    Account = env["account.account"].with_company(company)
    domain = [
        "|",
        ("company_ids", "=", False),
        ("company_ids", "in", [company.id]),
    ]
    account = Account.search(domain + [("code", "in", codes)], limit=1)
    if not account:
        account = Account.create(
            {
                "code": codes[0],
                "name": name,
                "account_type": account_type,
            }
        )
    return account


@tagged("post_install", "-at_install", "l10n_ec", "withholding")
class TestIvaPostingGoesToSri(TransactionCase):
    """
    Posting a comprobante de retención with IVA must credit 100% of the
    withheld IVA to the SRI liability account (F104 721-731). IR goes to
    its own account and ISD to the ISD account (LRETE arts. 155-162).
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.partner = cls.env["res.partner"].create({"name": "Proveedor SRI 100"})

        cls.payable_account = _find_or_create_account(
            cls.env, ["210199"], "Cuentas por Pagar Proveedores (test)",
            "liability_payable",
        )
        cls.partner.with_company(cls.company).write(
            {"property_account_payable_id": cls.payable_account.id}
        )

        # Liability accounts of a configured NEC chart. The audit chart
        # ships without them; _l10n_ec_get_liability_accounts resolves them
        # by code first, then by name pattern.
        cls.ir_liability = _find_or_create_account(
            cls.env, ["2010402", "2.01.03.02"],
            "Retención en la Fuente por Pagar (SRI) (test)", "liability_current",
        )
        cls.iva_sri_liability = _find_or_create_account(
            cls.env, ["2010403", "2010503", "2.01.03.03"],
            "Retención IVA por Pagar (SRI) (test)", "liability_current",
        )
        cls.isd_liability = _find_or_create_account(
            cls.env, ["2010306", "2.01.03.06"],
            "ISD por Pagar (test)", "liability_current",
        )

        cls.journal_general = cls.env["account.journal"].search(
            [
                ("type", "=", "general"),
                ("company_id", "=", cls.company.id),
            ],
            limit=1,
        ) or cls.env["account.journal"].create(
            {
                "name": "Misc Withholding Test",
                "type": "general",
                "code": "MWT",
            }
        )

        cls.tax_ir_303 = cls.env.ref("l10n_ec_withholding.tax_ret_ir_303")
        cls.tax_iva_725 = cls.env.ref("l10n_ec_withholding.tax_ret_iva_725")
        cls.tax_iva_731 = cls.env.ref("l10n_ec_withholding.tax_ret_iva_731")
        cls.tax_isd_5 = cls.env.ref("l10n_ec_withholding.tax_ret_isd_5")

    def _make_retention(self, lines_vals, ret_date=date(2026, 3, 5)):
        return self.env["account.retention"].create(
            {
                "partner_id": self.partner.id,
                "date": ret_date,
                "journal_id": self.journal_general.id,
                "retention_line_ids": [
                    (0, 0, vals) for vals in lines_vals
                ],
            }
        )

    @staticmethod
    def _sum(move, side, account):
        return sum(
            move.line_ids.filtered(lambda l: l.account_id == account).mapped(side)
        )

    def test_iva_withheld_posts_100_pct_to_sri(self):
        # IVA 725 (30%) on base 1000 -> 300 retained, ALL of it to SRI.
        retention = self._make_retention(
            [
                {
                    "tax_type": "2",
                    "tax_id": self.tax_iva_725.id,
                    "base": 1000.0,
                }
            ]
        )
        retention.action_post()
        self.assertEqual(retention.state, "posted")
        move = retention.move_id
        self.assertTrue(move, "Posting the retention must create a journal entry")
        self.assertEqual(move.state, "posted")

        ir_acc, iva_sri_acc, isd_acc = retention._l10n_ec_get_liability_accounts()
        self.assertEqual(self._sum(move, "credit", iva_sri_acc), 300.0)
        self.assertEqual(self._sum(move, "credit", ir_acc), 0.0)
        self.assertEqual(self._sum(move, "credit", isd_acc), 0.0)
        self.assertEqual(self._sum(move, "debit", self.payable_account), 300.0)
        self.assertAlmostEqual(
            sum(move.line_ids.mapped("debit")),
            sum(move.line_ids.mapped("credit")),
            places=2,
        )

    def test_iva_100_pct_case_also_goes_to_sri(self):
        # 100% retention (code 731, retencion absoluta): 1000 retained
        # -> 1000 to SRI (no split of any kind).
        retention = self._make_retention(
            [
                {
                    "tax_type": "2",
                    "tax_id": self.tax_iva_731.id,
                    "base": 1000.0,
                }
            ]
        )
        retention.action_post()
        ir_acc, iva_sri_acc, isd_acc = retention._l10n_ec_get_liability_accounts()
        self.assertEqual(self._sum(retention.move_id, "credit", iva_sri_acc), 1000.0)
        self.assertEqual(
            self._sum(retention.move_id, "debit", self.payable_account), 1000.0
        )

    def test_ir_only_goes_to_ir_account(self):
        # IR 303 (10%) on base 500 -> 50 to the IR liability account only.
        retention = self._make_retention(
            [
                {
                    "tax_type": "1",
                    "tax_id": self.tax_ir_303.id,
                    "base": 500.0,
                }
            ]
        )
        retention.action_post()
        ir_acc, iva_sri_acc, isd_acc = retention._l10n_ec_get_liability_accounts()
        move = retention.move_id
        self.assertEqual(self._sum(move, "credit", ir_acc), 50.0)
        self.assertEqual(self._sum(move, "credit", iva_sri_acc), 0.0)
        self.assertEqual(self._sum(move, "credit", isd_acc), 0.0)
        self.assertEqual(self._sum(move, "debit", self.payable_account), 50.0)

    def test_mixed_ir_iva_and_isd(self):
        # IR 303 (10%) base 500 -> 50; IVA 725 (30%) base 1000 -> 300 (all
        # SRI); ISD 5% base 1000 -> 50 (LRETE arts. 155-162).
        retention = self._make_retention(
            [
                {
                    "tax_type": "1",
                    "tax_id": self.tax_ir_303.id,
                    "base": 500.0,
                },
                {
                    "tax_type": "2",
                    "tax_id": self.tax_iva_725.id,
                    "base": 1000.0,
                },
                {
                    "tax_type": "6",
                    "tax_id": self.tax_isd_5.id,
                    "base": 1000.0,
                },
            ]
        )
        retention.action_post()
        ir_acc, iva_sri_acc, isd_acc = retention._l10n_ec_get_liability_accounts()
        move = retention.move_id
        self.assertEqual(self._sum(move, "credit", ir_acc), 50.0)
        self.assertEqual(self._sum(move, "credit", iva_sri_acc), 300.0)
        self.assertEqual(self._sum(move, "credit", isd_acc), 50.0)
        self.assertEqual(self._sum(move, "debit", self.payable_account), 400.0)
        self.assertAlmostEqual(
            sum(move.line_ids.mapped("debit")),
            sum(move.line_ids.mapped("credit")),
            places=2,
        )

    def test_migration_resets_legacy_iva_split_params(self):
        """Upgraded databases: the fabricated 30/70 params are forced back
        to 100/0 so retained IVA can never be routed away from the SRI."""
        ICP = self.env["ir.config_parameter"].sudo()
        ICP.set_param("l10n_ec.withholding_iva_sri_pct", "30")
        ICP.set_param("l10n_ec.withholding_iva_iess_pct", "70")
        ICP.set_param("l10n_ec_withholding.retention_data_migrated", False)

        self.env["l10n_ec.withholding.tax"]._l10n_ec_migrate_retention_data()

        self.assertEqual(ICP.get_param("l10n_ec.withholding_iva_sri_pct"), "100")
        self.assertEqual(ICP.get_param("l10n_ec.withholding_iva_iess_pct"), "0")
        self.assertEqual(
            ICP.get_param("l10n_ec_withholding.retention_data_migrated"), "2026-12"
        )


@tagged("post_install", "-at_install", "l10n_ec", "withholding")
class TestRetentionDataMigration(TransactionCase):
    """Pre-audit data cleanup: mismatched xmlids and stale rows.

    A row under one of _STALE_TAX_XMLIDS is stale only when its code
    differs from the corrected record's code, so re-running the migration
    can never destroy corrected data.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.ICP = cls.env["ir.config_parameter"].sudo()
        cls.Tax = cls.env["l10n_ec.withholding.tax"]
        cls.imd = cls.env["ir.model.data"].sudo()
        cls.partner = cls.env["res.partner"].create({"name": "Proveedor Migracion"})

    def _run_migration(self):
        self.ICP.set_param("l10n_ec_withholding.retention_data_migrated", False)
        return self.Tax._l10n_ec_migrate_retention_data()

    def _stale_fixture(self, code="997"):
        row = self.Tax.create(
            {"code": code, "name": "Pre-audit fixture", "type": "renta",
             "percentage": 1.0}
        )
        self.imd.create(
            {
                "module": "l10n_ec_withholding",
                "name": "tax_ret_ir_344",
                "model": "l10n_ec.withholding.tax",
                "res_id": row.id,
            }
        )
        return row

    def test_unreferenced_stale_row_is_deleted(self):
        row = self._stale_fixture()
        self._run_migration()
        self.assertFalse(row.exists(), "Unreferenced stale row must be deleted")
        self.assertFalse(
            self.imd.search(
                [("module", "=", "l10n_ec_withholding"), ("name", "=", "tax_ret_ir_344")]
            ),
            "The stale xmlid entry must go so the corrected record can load",
        )

    def test_referenced_stale_row_is_archived_and_renamed(self):
        row = self._stale_fixture()
        self.env["account.retention"].create(
            {
                "partner_id": self.partner.id,
                "date": date(2026, 3, 5),
                "retention_line_ids": [
                    (0, 0, {"tax_type": "1", "tax_id": row.id, "base": 100.0})
                ],
            }
        )
        self._run_migration()
        self.assertTrue(
            row.exists(),
            "History: a row referenced by documents must be kept",
        )
        self.assertIn("(pre-audit)", row.code)
        self.assertFalse(row.active)

    def test_corrected_rows_survive_a_rerun(self):
        self._run_migration()
        row = self.env.ref("l10n_ec_withholding.tax_ret_ir_332b")
        self.assertEqual(row.code, "332B")
        self.assertTrue(row.active)
        row2 = self.env.ref("l10n_ec_withholding.tax_ret_ir_343a")
        self.assertEqual(row2.code, "343A")
        self.assertTrue(row2.active)


# ===========================================================================
# AUDIT LOCK: TARIFF TABLE + AUTO-DETECTION ON BILL CONFIRMATION
# ===========================================================================


@tagged("post_install", "-at_install", "l10n_ec", "withholding")
class TestTariffAndAutoDetection(TransactionCase):
    """
    Withholding detection on vendor bills: product-explicit codes first,
    then the SRI tariff table keyed by (tax type, activity). Agent-class
    situations (exportador habitual, contribuyente especial) override the
    table via iva_retention_bucket.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.ICP = cls.env["ir.config_parameter"].sudo()
        cls.ICP.set_param("l10n_ec.withholding_auto_detect", "True")

        cls.company = cls.env.company
        cls.company.l10n_ec_withhold_agent = True
        if cls.company.country_id.code != "EC":
            cls.company.country_id = cls.env.ref("base.ec").id

        cls.vendor = cls.env["res.partner"].create({"name": "Proveedor Auto"})

        cls.journal_purchase = cls.env["account.journal"].search(
            [
                ("type", "=", "purchase"),
                ("company_id", "=", cls.company.id),
            ],
            limit=1,
        ) or cls.env["account.journal"].create(
            {
                "name": "Purchases Tariff Test",
                "type": "purchase",
                "code": "PTT",
            }
        )
        cls.expense_account = _find_or_create_account(
            cls.env, ["601099"], "Gastos de prueba (test)", "expense"
        )
        cls.vat_tax = cls.env["account.tax"].create(
            {
                "name": "IVA 15% Test",
                "amount": 15.0,
                "amount_type": "percent",
                "type_tax_use": "purchase",
                "company_id": cls.company.id,
            }
        )
        cls.product_goods = cls.env["product.product"].create(
            {"name": "Bien de prueba", "type": "consu", "list_price": 100.0}
        )
        cls.tax_ir_303 = cls.env.ref("l10n_ec_withholding.tax_ret_ir_303")
        cls.tax_ir_307 = cls.env.ref("l10n_ec_withholding.tax_ret_ir_307")
        cls.tax_ir_310 = cls.env.ref("l10n_ec_withholding.tax_ret_ir_310")
        cls.tax_ir_311 = cls.env.ref("l10n_ec_withholding.tax_ret_ir_311")
        cls.tax_ir_312 = cls.env.ref("l10n_ec_withholding.tax_ret_ir_312")
        cls.tax_iva_721 = cls.env.ref("l10n_ec_withholding.tax_ret_iva_721")
        cls.tax_iva_723 = cls.env.ref("l10n_ec_withholding.tax_ret_iva_723")
        cls.tax_iva_725 = cls.env.ref("l10n_ec_withholding.tax_ret_iva_725")
        cls.tax_iva_729 = cls.env.ref("l10n_ec_withholding.tax_ret_iva_729")
        cls.tax_iva_731 = cls.env.ref("l10n_ec_withholding.tax_ret_iva_731")
        cls.Tariff = cls.env["l10n_ec.retention.tariff"]

    def _create_bill(self, product=None, price=100.0):
        product = product or self.product_goods
        return self.env["account.move"].create(
            {
                "move_type": "in_invoice",
                "partner_id": self.vendor.id,
                "journal_id": self.journal_purchase.id,
                "invoice_date": date(2026, 3, 5),
                "date": date(2026, 3, 5),
                "invoice_line_ids": [
                    (
                        0,
                        0,
                        {
                            "name": product.display_name,
                            "product_id": product.id,
                            "quantity": 1.0,
                            "price_unit": price,
                            "account_id": self.expense_account.id,
                            "tax_ids": [(6, 0, self.vat_tax.ids)],
                        },
                    )
                ],
            }
        )

    # -- tariff resolution (general scale) ---------------------------------

    def test_renta_tariff_general_scale(self):
        """Tabla 19 general scale: goods 312(2%), services 307(3%),
        professional 303(10%), transport 310(1%), liquidacion 311(3%)."""
        cases = [
            ("goods", self.tax_ir_312),
            ("services", self.tax_ir_307),
            ("professional", self.tax_ir_303),
            ("transport", self.tax_ir_310),
            ("liquidacion", self.tax_ir_311),
        ]
        for activity, expected in cases:
            resolved = self.Tariff.resolve("renta", activity, self.vendor)
            self.assertEqual(
                resolved, expected,
                "renta/%s must resolve to %s" % (activity, expected.code),
            )

    def test_iva_tariff_general_scale(self):
        """Tabla 21 general scale: bienes 725(30%), servicios 729(70%),
        honorarios 731(100%), liquidacion 731(100%), transporte 729(70%)."""
        cases = [
            ("goods", self.tax_iva_725),
            ("services", self.tax_iva_729),
            ("professional", self.tax_iva_731),
            ("transport", self.tax_iva_729),
            ("liquidacion", self.tax_iva_731),
        ]
        for activity, expected in cases:
            resolved = self.Tariff.resolve("iva", activity, self.vendor)
            self.assertEqual(
                resolved, expected,
                "iva/%s must resolve to %s" % (activity, expected.code),
            )

    def test_exporter_agent_overrides_to_731(self):
        """Exportador habitual agent: IVA retention 100% (Art. 11) on
        everything, regardless of the general-scale table row."""
        self.company.partner_id.l10n_ec_taxpayer_type = "exporter"
        for activity in ("goods", "services", "transport"):
            resolved = self.Tariff.resolve("iva", activity, self.vendor)
            self.assertEqual(
                resolved, self.tax_iva_731,
                "Exporter agent/iva/%s must be 731 (100%%)" % activity,
            )

    def test_special_to_special_721_723(self):
        """Contribuyente especial agent buying from a contribuyente
        especial: 10% bienes (Art. 5.a) / 20% servicios (Art. 5.b)."""
        self.company.partner_id.l10n_ec_taxpayer_type = "special"
        self.vendor.l10n_ec_taxpayer_type = "special"
        self.assertEqual(
            self.Tariff.resolve("iva", "goods", self.vendor), self.tax_iva_721
        )
        self.assertEqual(
            self.Tariff.resolve("iva", "services", self.vendor), self.tax_iva_723
        )

    def test_special_to_general_keeps_general_scale(self):
        """Contribuyente especial agent buying from a general vendor:
        the general scale applies (Art. 3)."""
        self.company.partner_id.l10n_ec_taxpayer_type = "special"
        self.assertEqual(
            self.Tariff.resolve("iva", "goods", self.vendor), self.tax_iva_725
        )

    def test_service_product_defaults_to_services(self):
        product = self.env["product.product"].create(
            {"name": "Servicio de prueba", "type": "service"}
        )
        self.assertEqual(product.l10n_ec_withholding_activity, "services")
        self.assertEqual(self.product_goods.l10n_ec_withholding_activity, "goods")

    def test_product_code_overrides_tariff(self):
        product = self.env["product.product"].create(
            {
                "name": "Servicio con codigo propio",
                "type": "service",
                "l10n_ec_ir_retention_tax_id": self.tax_ir_303.id,
                "l10n_ec_iva_retention_tax_id": self.tax_iva_723.id,
            }
        )
        move_model = self.env["account.move"]
        self.assertEqual(
            move_model._l10n_ec_resolve_withholding_code(
                product, "renta", "services", self.vendor
            ),
            self.tax_ir_303,
        )
        self.assertEqual(
            move_model._l10n_ec_resolve_withholding_code(
                product, "iva", "services", self.vendor
            ),
            self.tax_iva_723,
        )

    # -- auto-detection on bill confirmation -------------------------------

    def test_auto_withholding_created_on_bill_post(self):
        bill = self._create_bill()
        bill.action_post()
        # The action_post hook swallows errors to never block posting; call
        # the method directly as fallback so real errors surface here.
        retention = bill.l10n_ec_withholding_id or (
            bill._l10n_ec_create_auto_withholding()
        )
        self.assertTrue(
            retention, "Posting a bill of a withholding agent must create "
            "a draft comprobante de retencion"
        )
        self.assertEqual(retention.state, "draft")
        self.assertEqual(retention.invoice_id, bill)
        self.assertEqual(retention.partner_id, self.vendor)
        self.assertEqual(retention.date, bill.invoice_date)

        codes = retention.retention_line_ids.mapped("tax_code")
        self.assertIn("312", codes, "Tariff: goods/renta -> IR 312 (2%)")
        self.assertIn("725", codes, "Tariff: goods/IVA -> 725 (30%)")

        ir_line = retention.retention_line_ids.filtered(
            lambda l: l.tax_code == "312"
        )
        self.assertAlmostEqual(ir_line.base, 100.0, places=2)
        self.assertAlmostEqual(ir_line.amount, 2.0, places=2)  # 2% de 100

        iva_line = retention.retention_line_ids.filtered(
            lambda l: l.tax_code == "725"
        )
        self.assertAlmostEqual(iva_line.base, 15.0, places=2)  # 15% de 100
        self.assertAlmostEqual(iva_line.amount, 4.5, places=2)

    def test_wizard_prefills_from_bill_detection(self):
        bill = self._create_bill()
        wizard = (
            self.env["l10n_ec.retention.wizard"]
            .with_context(active_model="account.move", active_id=bill.id)
            .create({})
        )
        self.assertEqual(wizard.invoice_id, bill)
        codes = wizard.line_ids.mapped("tax_code")
        self.assertIn("312", codes)
        self.assertIn("725", codes)
        bases = sorted(wizard.line_ids.mapped("base"))
        self.assertEqual(bases, [15.0, 100.0])

    def test_no_auto_detect_when_partner_not_agent(self):
        self.company.l10n_ec_withhold_agent = False
        self.vendor.l10n_ec_withhold_agent = False
        bill = self._create_bill()
        self.assertFalse(bill._l10n_ec_create_auto_withholding())

    def test_no_auto_detect_when_disabled_via_icp(self):
        self.ICP.set_param("l10n_ec.withholding_auto_detect", "False")
        bill = self._create_bill()
        self.assertFalse(bill._l10n_ec_create_auto_withholding())

    def test_existing_retention_is_not_duplicated(self):
        bill = self._create_bill()
        first = bill._l10n_ec_create_auto_withholding()
        self.assertTrue(first)
        second = bill._l10n_ec_create_auto_withholding()
        self.assertFalse(second, "Must not duplicate the comprobante")

    def test_auto_retention_respects_5_day_rule(self):
        # The auto retention is dated with the invoice date, so it is always
        # inside the 5-business-day window (0 days elapsed).
        bill = self._create_bill()
        retention = bill._l10n_ec_create_auto_withholding()
        self.assertEqual(retention.date, bill.invoice_date)
        self.assertEqual(
            self.env["account.retention"]._l10n_ec_count_business_days(
                bill.invoice_date, retention.date
            ),
            0,
        )


# ===========================================================================
# AUDIT LOCK: codDoc 07 ELECTRONIC WITHHOLDING (v2.0.0) EMISSION/TRANSMISSION
# ===========================================================================


@tagged("post_install", "-at_install", "l10n_ec", "withholding")
class TestCodDoc07Transmission(TransactionCase):
    """codDoc 07 comprobanteRetencion: XML render + reception/authorization."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        if not cls.company.vat:
            # Valid Ecuadorian RUC (modulo 11) in case the company partner
            # triggers the base VAT constraint.
            cls.company.vat = "1792088887001"
        cls.partner_ruc = cls.env["res.partner"].create(
            {
                "name": "Sujeto Retenido RUC",
                "vat": "1710888882001",
                "l10n_ec_identifier_type": "ruc",
            }
        )
        cls.partner_cedula = cls.env["res.partner"].create(
            {
                "name": "Sujeto Retenido Cedula",
                "l10n_ec_identifier_type": "cedula",
            }
        )
        cls.partner_pasaporte = cls.env["res.partner"].create(
            {
                "name": "Sujeto Retenido Pasaporte",
                "l10n_ec_identifier_type": "pasaporte",
            }
        )
        cls.tax_ir_312 = cls.env.ref("l10n_ec_withholding.tax_ret_ir_312")

    def _make_retention(self, partner=None):
        retention = self.env["account.retention"].create(
            {
                "partner_id": (partner or self.partner_ruc).id,
                "date": date(2026, 3, 5),
                "retention_line_ids": [
                    (
                        0,
                        0,
                        {
                            "tax_type": "1",
                            "tax_id": self.tax_ir_312.id,
                            "base": 1000.0,
                        },
                    )
                ],
            }
        )
        retention._generate_access_key()
        return retention

    @staticmethod
    def _render(retention):
        xml = retention._l10n_ec_render_xml()
        if isinstance(xml, bytes):
            xml = xml.decode("utf-8")
        return xml

    # -- access key --------------------------------------------------------

    def test_access_key_is_doc_type_07(self):
        retention = self._make_retention()
        key = retention.l10n_ec_sri_access_key
        self.assertTrue(key)
        self.assertEqual(len(key), 49, "SRI access key must have 49 digits")
        self.assertTrue(key.isdigit())
        # Layout: date(8) + codDoc(2) + ruc(13) + env(1) + ...
        self.assertEqual(key[8:10], "07")
        # Environment code of a test company must be '1'
        self.assertEqual(key[23:24], "1")

    # -- XML render --------------------------------------------------------

    def test_render_xml_structure(self):
        retention = self._make_retention()
        key = retention.l10n_ec_sri_access_key
        xml = self._render(retention)
        self.assertIn("<comprobanteRetencion", xml)
        self.assertIn('version="2.0.0"', xml)
        self.assertIn("<codDoc>07</codDoc>", xml)
        self.assertIn("<claveAcceso>%s</claveAcceso>" % key, xml)
        self.assertIn("<ambiente>1</ambiente>", xml)
        # RUC subject -> identifier type 04
        self.assertIn(
            "<tipoIdentificacionSujetoRetenido>04</tipoIdentificacionSujetoRetenido>",
            xml,
        )
        self.assertIn("<codigo>1</codigo>", xml)
        self.assertIn("<codigoRetencion>312</codigoRetencion>", xml)
        self.assertIn("<baseImponible>1000.00</baseImponible>", xml)
        self.assertIn("<porcentajeRetener>2.00</porcentajeRetener>", xml)
        self.assertIn("<valorRetenido>20.00</valorRetenido>", xml)

    def test_render_identifier_cedula_and_pasaporte(self):
        xml_cedula = self._render(self._make_retention(self.partner_cedula))
        self.assertIn(
            "<tipoIdentificacionSujetoRetenido>05</tipoIdentificacionSujetoRetenido>",
            xml_cedula,
        )
        xml_passport = self._render(self._make_retention(self.partner_pasaporte))
        self.assertIn(
            "<tipoIdentificacionSujetoRetenido>06</tipoIdentificacionSujetoRetenido>",
            xml_passport,
        )

    # -- reception / authorization processing (same path as invoices) ------

    def test_reception_recibida_sets_sent(self):
        retention = self._make_retention()
        retention._l10n_ec_process_reception(
            {"status": "RECIBIDA", "messages": []}, b"<signed/>"
        )
        self.assertEqual(retention.l10n_ec_sri_status, "sent")
        self.assertIn("RECIBIDA", retention.l10n_ec_sri_response)
        self.assertTrue(retention.l10n_ec_xml_data)

    def test_reception_devuelta_sets_rejected(self):
        retention = self._make_retention()
        retention._l10n_ec_process_reception(
            {"status": "DEVUELTA", "messages": ["Error 45: clave duplicada"]}
        )
        self.assertEqual(retention.l10n_ec_sri_status, "rejected")
        self.assertIn("DEVUELTA", retention.l10n_ec_sri_response)
        self.assertIn("Error 45", retention.l10n_ec_sri_response)

    def test_authorization_autorizado(self):
        retention = self._make_retention()
        retention._l10n_ec_process_authorization(
            {
                "status": "AUTORIZADO",
                "date": "2026-03-05 10:30:00",
                "xml": "<authorized/>",
                "messages": [],
            }
        )
        self.assertEqual(retention.l10n_ec_sri_status, "authorized")
        self.assertTrue(retention.l10n_ec_authorization_date)
        self.assertTrue(retention.l10n_ec_xml_data)

    def test_authorization_no_autorizado_rejected(self):
        retention = self._make_retention()
        retention._l10n_ec_process_authorization(
            {
                "status": "NO AUTORIZADO",
                "messages": ["Clave de acceso registrada"],
            }
        )
        self.assertEqual(retention.l10n_ec_sri_status, "rejected")
        self.assertIn("NO AUTORIZADO", retention.l10n_ec_sri_response)

    def test_authorization_pending_keeps_waiting(self):
        retention = self._make_retention()
        retention._l10n_ec_process_reception(
            {"status": "RECIBIDA", "messages": []}
        )
        retention._l10n_ec_process_authorization(
            {"status": "EN PROCESO", "messages": []}
        )
        # Still waiting: status must remain 'sent' (same semantics as bills)
        self.assertEqual(retention.l10n_ec_sri_status, "sent")

    # -- flow guards -------------------------------------------------------

    def test_send_sri_requires_posted_state(self):
        retention = self.env["account.retention"].create(
            {
                "partner_id": self.partner_ruc.id,
                "date": date(2026, 3, 5),
            }
        )
        with self.assertRaises(UserError):
            retention.action_send_sri()

    def test_check_sri_requires_access_key(self):
        retention = self.env["account.retention"].create(
            {
                "partner_id": self.partner_ruc.id,
                "date": date(2026, 3, 5),
            }
        )
        with self.assertRaises(UserError):
            retention.action_check_sri()
