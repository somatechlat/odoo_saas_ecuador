# -*- coding: utf-8 -*-
"""Standalone tests for the Ecuadorian cannabis legal engine.

Runs WITHOUT Odoo (pure logic) — locks the 1% THC boundary and the
Acuerdo Ministerial 003-2025 / 148-2021 rules.

    python3 l10n_ec_cannabis/tests/test_cannabis_rules_standalone.py
"""
import os
import sys
import unittest

_HERE = os.path.dirname(os.path.abspath(__file__))
_PKG = os.path.dirname(_HERE)
if _PKG not in sys.path:
    sys.path.insert(0, _PKG)

import cannabis_rules as R  # noqa: E402


class TestThcThreshold(unittest.TestCase):
    """The 1% THC line — Disposición General Tercera (strict < 1%)."""

    def test_zero_is_hemp(self):
        self.assertTrue(R.is_non_psychoactive(0.0))

    def test_below_one_is_hemp(self):
        self.assertTrue(R.is_non_psychoactive(0.3))
        self.assertTrue(R.is_non_psychoactive(0.99))

    def test_exactly_one_is_controlled(self):
        # "inferior a 1%" — exactly 1.0 is NOT non-psychoactive.
        self.assertFalse(R.is_non_psychoactive(1.0))

    def test_above_one_is_controlled(self):
        self.assertFalse(R.is_non_psychoactive(1.01))
        self.assertFalse(R.is_non_psychoactive(15.0))

    def test_negative_rejected(self):
        with self.assertRaises(ValueError):
            R.is_non_psychoactive(-0.1)

    def test_none_rejected(self):
        with self.assertRaises(ValueError):
            R.is_non_psychoactive(None)

    def test_category_split(self):
        self.assertEqual(R.thc_category(0.5), "canamo_no_psicoactivo")
        self.assertEqual(R.thc_category(5.0), "sustancia_fiscalizada")


class TestPrescription(unittest.TestCase):
    """AM 148-2021 (Min. Salud) — receta común vs especial."""

    def test_common_prescription_below_1(self):
        self.assertEqual(R.prescription_type(0.8), "comun")

    def test_special_prescription_at_or_above_1(self):
        self.assertEqual(R.prescription_type(1.0), "especial")
        self.assertEqual(R.prescription_type(10.0), "especial")


class TestMagLicense(unittest.TestCase):
    """AM 003-2025 — 7 license types, cultivation authorization."""

    def test_all_seven_types_valid(self):
        for t in range(1, 8):
            self.assertTrue(R.is_license_type_valid(t), t)

    def test_invalid_type(self):
        self.assertFalse(R.is_license_type_valid(0))
        self.assertFalse(R.is_license_type_valid(8))
        self.assertFalse(R.is_license_type_valid("x"))
        self.assertFalse(R.is_license_type_valid(None))

    def test_cultivation_types_3_and_4(self):
        self.assertTrue(R.authorizes_cultivation(3))
        self.assertTrue(R.authorizes_cultivation(4))
        self.assertFalse(R.authorizes_cultivation(1))
        self.assertFalse(R.authorizes_cultivation(5))


class TestDemarcation(unittest.TestCase):
    """AM 003-2025 — shapefile UTM WGS84 Zone 17S (EPSG:32717)."""

    def test_zone_17_south_valid(self):
        self.assertTrue(R.validate_demarcation_crs(17, True))
        self.assertTrue(R.validate_demarcation_crs("17", 1))

    def test_wrong_zone_rejected(self):
        self.assertFalse(R.validate_demarcation_crs(18, True))
        self.assertFalse(R.validate_demarcation_crs(17, False))


class TestTraceability(unittest.TestCase):
    """AM 003-2025 — seed-to-sale chain completeness."""

    def test_full_chain_complete(self):
        self.assertTrue(R.traceability_complete(R.TRACE_STAGES))

    def test_missing_stage_breaks_chain(self):
        chain = [s for s in R.TRACE_STAGES if s != "cosecha"]
        self.assertFalse(R.traceability_complete(chain))
        self.assertEqual(R.missing_trace_stages(chain), ["cosecha"])

    def test_empty_chain_missing_all(self):
        self.assertEqual(R.missing_trace_stages([]), list(R.TRACE_STAGES))


if __name__ == "__main__":
    unittest.main(verbosity=2)
