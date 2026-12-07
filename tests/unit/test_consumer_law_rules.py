# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
#
# Copyright 2026 Somatech.dev
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
"""
Tests for Ecuadorian consumer law + SRI comprobantes legal rules.

Validates rules.py (mcp_server) and l10n_ec_pos_rules.py (POS) enforce:
  1. NC only for 3 legal cases (RCV Art. 15)
  2. CF facturas: NO credit notes (NAC-DGERCGC25-00000017)
  3. No 12-month NC limit (ELIMINATED ago-2025)
  4. ND only for 3 legal cases (RCV Art. 16)
  5. NC/ND Art. 25: 9 required fields
  6. Comercial negociable: no NC/ND
  7. Tax refund docs: no NC
  8. Consumer 15-day return right (LODC Art. 45)
  9. Warranty claim validity (LODC Art. 11/22/31)
  10. Repair/replacement 90-day window (LODC Art. 22)
  11. Perishable goods: no return
  12. Product state requirement (same as received)

These tests run WITHOUT Odoo — pure Python rule validation.
"""
import datetime
import os
import sys
import unittest

BASE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", ".."
)
sys.path.insert(0, os.path.join(BASE, "mcp_server"))
sys.path.insert(0, os.path.join(BASE, "l10n_ec_pos", "models"))

import rules  # noqa: E402
import l10n_ec_pos_rules as pos_rules  # noqa: E402

TODAY = datetime.date(2026, 12, 7)
PAST = datetime.date(2026, 11, 15)


class TestCreditNoteLegalRules(unittest.TestCase):
    """RCV Art. 15 + Res. NAC-DGERCGC25-00000014/00000017."""

    def test_nc_annulment_allowed(self):
        r = rules.credit_note_ok("invoice", PAST, "annulment", today=TODAY)
        self.assertTrue(r["allowed"])
        self.assertEqual(r["nc_legal_reason"], "Anulación de operación")

    def test_nc_return_allowed(self):
        r = rules.credit_note_ok("invoice", PAST, "return", today=TODAY)
        self.assertTrue(r["allowed"])
        self.assertEqual(r["nc_legal_reason"], "Aceptación de devolución")

    def test_nc_discount_allowed(self):
        r = rules.credit_note_ok("invoice", PAST, "discount", today=TODAY)
        self.assertTrue(r["allowed"])
        self.assertEqual(r["nc_legal_reason"], "Descuento o bonificación")

    def test_nc_other_reason_rejected(self):
        r = rules.credit_note_ok("invoice", PAST, "other", today=TODAY)
        self.assertFalse(r["allowed"])
        self.assertIn("Art. 15", r["reason"])

    def test_nc_exchange_reason_rejected(self):
        # "exchange" is NOT one of the 3 legal NC cases
        r = rules.credit_note_ok("invoice", PAST, "exchange", today=TODAY)
        self.assertFalse(r["allowed"])

    def test_nc_cf_factura_rejected(self):
        r = rules.credit_note_ok(
            "consumidor_final", PAST, "return",
            partner_vat="9999999999999", today=TODAY)
        self.assertFalse(r["allowed"])
        self.assertIn("consumidor final", r["reason"])

    def test_nc_cf_by_vat_rejected(self):
        r = rules.credit_note_ok(
            "invoice", PAST, "return",
            partner_vat="9999999999999", today=TODAY)
        self.assertFalse(r["allowed"])

    def test_nc_negotiated_rejected(self):
        r = rules.credit_note_ok(
            "invoice", PAST, "return", is_negotiated=True, today=TODAY)
        self.assertFalse(r["allowed"])
        self.assertIn("negociable", r["reason"])

    def test_nc_tax_refund_rejected(self):
        r = rules.credit_note_ok(
            "invoice", PAST, "return",
            sustains_tax_refund=True, today=TODAY)
        self.assertFalse(r["allowed"])
        self.assertIn("devolución de impuestos", r["reason"])

    def test_nc_no_12_month_limit(self):
        # 12-month rule ELIMINATED (ago-2025): NC valid even 2 years later
        old_date = datetime.date(2024, 1, 15)
        r = rules.credit_note_ok("invoice", old_date, "return", today=TODAY)
        self.assertTrue(r["allowed"])

    def test_nc_pos_rules_parity(self):
        """POS rules must match mcp_server rules for same input."""
        for nc_type in ("annulment", "return", "discount", "other"):
            r1 = rules.credit_note_ok("invoice", PAST, nc_type, today=TODAY)
            r2 = pos_rules.credit_note_ok(
                "invoice", PAST, nc_type, today=TODAY)
            self.assertEqual(r1["allowed"], r2["allowed"],
                             msg="parity fail for %s" % nc_type)


class TestDebitNoteLegalRules(unittest.TestCase):
    """RCV Art. 16 — notas de débito."""

    def test_nd_late_interest_allowed(self):
        r = rules.debit_note_ok("invoice", "late_interest", today=TODAY)
        self.assertTrue(r["allowed"])

    def test_nd_cost_recovery_allowed(self):
        r = rules.debit_note_ok("invoice", "cost_recovery", today=TODAY)
        self.assertTrue(r["allowed"])

    def test_nd_tax_charge_allowed(self):
        r = rules.debit_note_ok("invoice", "tax_charge", today=TODAY)
        self.assertTrue(r["allowed"])

    def test_nd_invalid_reason_rejected(self):
        r = rules.debit_note_ok("invoice", "return", today=TODAY)
        self.assertFalse(r["allowed"])
        self.assertIn("Art. 16", r["reason"])

    def test_nd_cf_rejected(self):
        r = rules.debit_note_ok(
            "consumidor_final", "late_interest",
            partner_vat="9999999999999", today=TODAY)
        self.assertFalse(r["allowed"])

    def test_nd_negotiated_rejected(self):
        r = rules.debit_note_ok(
            "invoice", "late_interest", is_negotiated=True, today=TODAY)
        self.assertFalse(r["allowed"])


class TestNcNdRequiredFields(unittest.TestCase):
    """RCV Art. 25 — 9 required fields for NC/ND."""

    def test_all_fields_present(self):
        fields = {
            "buyer_name": "Juan Pérez",
            "buyer_identification": "1710888882",
            "modified_doc": "001-001-000000001",
            "reason": "Devolución",
            "modified_value": 100.0,
            "ice_amount": 0.0,
            "vat_amount": 15.0,
            "total_amount": 115.0,
            "emission_date": "2026-12-07",
        }
        r = rules.validate_nc_nd_fields(fields)
        self.assertTrue(r["valid"])
        self.assertEqual(r["missing"], [])

    def test_missing_fields(self):
        r = rules.validate_nc_nd_fields({"buyer_name": "X"})
        self.assertFalse(r["valid"])
        self.assertIn("buyer_identification", r["missing"])
        self.assertIn("modified_doc", r["missing"])
        self.assertIn("reason", r["missing"])

    def test_zero_values_ok(self):
        fields = {
            "buyer_name": "X", "buyer_identification": "1710888882",
            "modified_doc": "001", "reason": "Devolución",
            "modified_value": 0.0, "ice_amount": 0.0,
            "vat_amount": 0.0, "total_amount": 0.0,
            "emission_date": "2026-12-07",
        }
        r = rules.validate_nc_nd_fields(fields)
        self.assertTrue(r["valid"])

    def test_pos_rules_parity(self):
        fields = {"buyer_name": "X"}
        r1 = rules.validate_nc_nd_fields(fields)
        r2 = pos_rules.validate_nc_nd_fields(fields)
        self.assertEqual(r1["missing"], r2["missing"])


class TestConsumerReturnRight(unittest.TestCase):
    """LODC Ley 21 Art. 45 — 15-day return right."""

    def test_return_within_window(self):
        r = rules.consumer_return_ok(
            datetime.date(2026, 12, 1), today=TODAY)
        self.assertTrue(r["allowed"])

    def test_return_exactly_15_days(self):
        r = rules.consumer_return_ok(
            datetime.date(2026, 11, 22), return_date=TODAY)
        self.assertTrue(r["allowed"])

    def test_return_after_15_days_rejected(self):
        r = rules.consumer_return_ok(
            datetime.date(2026, 11, 15), return_date=TODAY)
        self.assertFalse(r["allowed"])
        self.assertIn("Art. 45", r["reason"])

    def test_return_wrong_state_rejected(self):
        r = rules.consumer_return_ok(
            datetime.date(2026, 12, 1), return_date=TODAY,
            product_state="damaged")
        self.assertFalse(r["allowed"])
        self.assertIn("mismo estado", r["reason"])

    def test_return_perishable_rejected(self):
        r = rules.consumer_return_ok(
            datetime.date(2026, 12, 1), return_date=TODAY,
            product_type="perishable")
        self.assertFalse(r["allowed"])
        self.assertIn("perecederos", r["reason"])

    def test_return_same_state_ok(self):
        r = rules.consumer_return_ok(
            datetime.date(2026, 12, 1), return_date=TODAY,
            product_state="same")
        self.assertTrue(r["allowed"])


class TestWarrantyClaims(unittest.TestCase):
    """LODC Ley 21 Art. 11/22/31 — warranty and prescription."""

    def test_claim_within_prescription(self):
        r = rules.warranty_claim_ok(
            datetime.date(2026, 6, 1), claim_date=TODAY)
        self.assertTrue(r["allowed"])

    def test_claim_after_12_months_rejected(self):
        r = rules.warranty_claim_ok(
            datetime.date(2025, 1, 1), claim_date=TODAY)
        self.assertFalse(r["allowed"])
        self.assertIn("prescrita", r["reason"])

    def test_warranty_extends_prescription(self):
        # 24-month warranty: claim at 14 months is valid
        r = rules.warranty_claim_ok(
            datetime.date(2025, 10, 1), claim_date=TODAY,
            warranty_months=24)
        self.assertTrue(r["allowed"])

    def test_no_warranty_12_month_default(self):
        # Purchase 2026-01-15: prescription = 2027-01-15 (12 months)
        # Claim 2026-12-07: within window
        r = rules.warranty_claim_ok(
            datetime.date(2026, 1, 15), claim_date=TODAY)
        self.assertTrue(r["allowed"])
        self.assertIsNotNone(r["prescription_deadline"])

    def test_repair_within_90_days(self):
        r = rules.repair_replacement_ok(
            datetime.date(2026, 10, 1), claim_date=TODAY)
        self.assertTrue(r["allowed"])

    def test_repair_after_90_days_rejected(self):
        r = rules.repair_replacement_ok(
            datetime.date(2026, 8, 1), claim_date=TODAY)
        self.assertFalse(r["allowed"])
        self.assertIn("Art. 22", r["reason"])

    def test_repair_replacement_max_30_days(self):
        r = rules.repair_replacement_ok(
            datetime.date(2026, 10, 1), claim_date=TODAY)
        self.assertEqual(r["replacement_max_days"], 30)


class TestLegalConstants(unittest.TestCase):
    """Verify all legal constants match Ecuadorian law."""

    def test_return_window_15_days(self):
        self.assertEqual(rules.CONSUMER_RETURN_WINDOW_DAYS, 15)

    def test_warranty_claim_90_days(self):
        self.assertEqual(rules.CONSUMER_WARRANTY_CLAIM_DAYS, 90)

    def test_repair_max_30_days(self):
        self.assertEqual(rules.CONSUMER_REPAIR_MAX_DAYS, 30)

    def test_prescription_12_months(self):
        self.assertEqual(rules.CONSUMER_PRESCRIPTION_MONTHS, 12)

    def test_nc_legal_reasons_count(self):
        self.assertEqual(len(rules.NC_LEGAL_REASONS), 3)

    def test_nd_legal_reasons_count(self):
        self.assertEqual(len(rules.ND_LEGAL_REASONS), 3)

    def test_nc_nd_required_fields_count(self):
        self.assertEqual(len(rules.NC_ND_REQUIRED_FIELDS), 9)

    def test_pos_constants_match(self):
        self.assertEqual(pos_rules.CONSUMER_RETURN_WINDOW_DAYS, 15)
        self.assertEqual(pos_rules.CONSUMER_WARRANTY_CLAIM_DAYS, 90)
        self.assertEqual(pos_rules.CONSUMER_REPAIR_MAX_DAYS, 30)
        self.assertEqual(pos_rules.CONSUMER_PRESCRIPTION_MONTHS, 12)
        self.assertEqual(len(pos_rules.NC_LEGAL_REASONS), 3)
        self.assertEqual(len(pos_rules.ND_LEGAL_REASONS), 3)
        self.assertEqual(len(pos_rules.NC_ND_REQUIRED_FIELDS), 9)


if __name__ == "__main__":
    unittest.main()
