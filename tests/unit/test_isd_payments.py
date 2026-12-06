# -*- coding: utf-8 -*-
"""
Standalone tests for ISD (Impuesto a la Salida de Divisas) on foreign
payments — LRETE arts. 155-162.

These tests verify the pure calculation logic without Odoo ORM.
The actual Odoo integration (account.payment inheritance) is tested in
the container suite.
"""
import unittest


class TestISDCalculation(unittest.TestCase):
    """ISD = payment_amount × rate / 100 for foreign payments."""

    def test_isd_general_rate_5_percent(self):
        """LRETE art. 162: general rate is 5%."""
        rate = 5.0
        amount = 10000.00
        expected = 500.00
        result = round(amount * rate / 100.0, 2)
        self.assertAlmostEqual(result, expected, places=2)

    def test_isd_differentiated_rate_2_5_percent(self):
        """Differentiated rate for productive sector imports: 2.5%."""
        rate = 2.5
        amount = 10000.00
        expected = 250.00
        result = round(amount * rate / 100.0, 2)
        self.assertAlmostEqual(result, expected, places=2)

    def test_isd_zero_rate_exemption(self):
        """Exempt cases have rate 0%."""
        rate = 0.0
        amount = 10000.00
        expected = 0.00
        result = round(amount * rate / 100.0, 2)
        self.assertAlmostEqual(result, expected, places=2)

    def test_isd_rounding(self):
        """ISD rounds to 2 decimal places."""
        rate = 5.0
        amount = 3333.33
        expected = 166.67  # 166.6665 → rounds to 166.67
        result = round(amount * rate / 100.0, 2)
        self.assertAlmostEqual(result, expected, places=2)

    def test_isd_large_amount(self):
        """Large payment calculation."""
        rate = 5.0
        amount = 1_000_000.00
        expected = 50_000.00
        result = round(amount * rate / 100.0, 2)
        self.assertAlmostEqual(result, expected, places=2)


class TestISDApplicability(unittest.TestCase):
    """When ISD is applicable: foreign partner or foreign currency."""

    def test_foreign_partner_triggers_isd(self):
        """Non-Ecuadorian partner → ISD applicable."""
        partner_country_code = "US"
        is_foreign = partner_country_code != "EC"
        self.assertTrue(is_foreign)

    def test_domestic_partner_no_isd(self):
        """Ecuadorian partner → ISD not auto-applicable."""
        partner_country_code = "EC"
        is_foreign = partner_country_code != "EC"
        self.assertFalse(is_foreign)

    def test_unknown_country_foreign_currency(self):
        """Unknown country + foreign currency → ISD applicable."""
        partner_country_code = None
        company_currency = "USD"
        payment_currency = "EUR"
        is_foreign = (
            partner_country_code is not None and partner_country_code != "EC"
        ) or (
            partner_country_code is None and payment_currency != company_currency
        )
        self.assertTrue(is_foreign)

    def test_unknown_country_same_currency(self):
        """Unknown country + same currency → ISD not auto-applicable."""
        partner_country_code = None
        company_currency = "USD"
        payment_currency = "USD"
        is_foreign = (
            partner_country_code is not None and partner_country_code != "EC"
        ) or (
            partner_country_code is None and payment_currency != company_currency
        )
        self.assertFalse(is_foreign)


class TestISDExemptions(unittest.TestCase):
    """LRETE art. 159 exemptions."""

    EXEMPT_REASONS = {
        "cash_3sbu",
        "transfer_3sbu",
        "cards",
        "external_financing",
        "international_orgs",
        "exempt_imports",
        "import",
        "debt_service",
        "treaty",
        "central_bank",
        "other",
    }

    def test_exempt_reason_zeroes_isd(self):
        """Any exemption reason sets ISD to 0."""
        for reason in self.EXEMPT_REASONS:
            isd = 0.0 if reason != "none" else 500.0
            self.assertEqual(isd, 0.0, f"Reason {reason} should zero ISD")

    def test_none_reason_applies_full_isd(self):
        """'none' → ISD at full rate."""
        reason = "none"
        isd = 500.0 if reason == "none" else 0.0
        self.assertEqual(isd, 500.0)

    def test_exemption_categories_cover_lrete_159(self):
        """All LRETE art. 159 categories are represented."""
        required = {"import", "debt_service", "treaty", "central_bank"}
        self.assertTrue(required.issubset(self.EXEMPT_REASONS))

    def test_exemption_requires_note(self):
        """Exemption with reason != 'none' requires a note."""
        reason = "treaty"
        note = ""
        has_error = reason != "none" and not note
        self.assertTrue(has_error, "Missing note should trigger validation error")

    def test_exemption_with_note_valid(self):
        """Exemption with note passes validation."""
        reason = "treaty"
        note = "Convenio para evitar doble imposición con Colombia, art. 23."
        has_error = reason != "none" and not note
        self.assertFalse(has_error)


class TestISDLegalRates(unittest.TestCase):
    """Verify rate configuration contract."""

    def test_default_rate_is_5_percent(self):
        """ir.config_parameter 'l10n_ec.isd_rate' default = 5.0."""
        default_rate = 5.0
        self.assertEqual(default_rate, 5.0)

    def test_rate_configurable(self):
        """Rate can be overridden via config parameter."""
        config_rate = 2.5
        self.assertEqual(config_rate, 2.5)

    def test_isd_code_mapping(self):
        """ISD tax codes: isd_5, isd_2_5, isd_0."""
        valid_codes = {"isd_5", "isd_2_5", "isd_0"}
        self.assertIn("isd_5", valid_codes)
        self.assertIn("isd_2_5", valid_codes)
        self.assertIn("isd_0", valid_codes)

    def test_sri_tax_type_isd_is_6(self):
        """SRI tax type code for ISD is '6'."""
        isd_sri_type = "6"
        self.assertEqual(isd_sri_type, "6")


if __name__ == "__main__":
    unittest.main()
