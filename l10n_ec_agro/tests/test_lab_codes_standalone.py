# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
#
# Copyright 2026 Somatech.dev
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
"""Standalone tests for the frozen LAB analyte contract (lab_codes).

Runs WITHOUT Odoo:

    python3 l10n_ec_agro/tests/test_lab_codes_standalone.py

The contract is shared with SomaFood (same shared-code pattern as crop
codes) — these tests freeze it.
"""
import os
import sys
import unittest

_HERE = os.path.dirname(os.path.abspath(__file__))
_AGRO = os.path.dirname(_HERE)
if _AGRO not in sys.path:
    sys.path.insert(0, _AGRO)

import lab_codes as L  # noqa: E402


class TestFrozenCatalog(unittest.TestCase):
    def test_code_count_frozen(self):
        self.assertEqual(len(L.ANALYTE_CODES), 12)

    def test_codes_snake_case_ascii(self):
        for code in L.ANALYTE_CODES:
            self.assertEqual(code, code.lower())
            self.assertRegex(code, r"^[a-z][a-z0-9_]*$")

    def test_every_code_has_label_unit_panel(self):
        for code, entry in L.ANALYTE_CODES.items():
            self.assertTrue(entry["label"], code)
            self.assertTrue(entry["unit"], code)
            self.assertIn(entry["panel"], L.PANELS, code)
            self.assertIn("legal_max", entry, code)
            self.assertIn("strict_max", entry, code)

    def test_required_codes_present(self):
        for code in ("thc", "cbd", "humedad", "residuos", "ph",
                     "indice_fermentacion", "cut_test_defectos"):
            self.assertIn(code, L.ANALYTE_CODES)

    def test_panels_frozen(self):
        self.assertEqual(
            set(L.PANELS),
            {"cannabinoides", "fisicoquimico", "calidad", "residuos",
             "micotoxinas", "contaminantes", "microbiologia"})


class TestNormalization(unittest.TestCase):
    def test_normalize_case_insensitive(self):
        self.assertEqual(L.normalize_analyte("Humedad"), "humedad")
        self.assertEqual(L.normalize_analyte("THC"), "thc")
        self.assertEqual(L.normalize_analyte("  Residuos  "), "residuos")

    def test_unknown_code_is_never_guessed(self):
        self.assertIsNone(L.normalize_analyte("plaguicidas"))
        self.assertIsNone(L.normalize_analyte("THC total"))
        self.assertIsNone(L.normalize_analyte(""))
        self.assertIsNone(L.normalize_analyte(None))
        self.assertFalse(L.is_known_analyte("moisture"))


class TestThcStrictBoundary(unittest.TestCase):
    """Disposición General Tercera: THC INFERIOR a 1% en peso seco."""

    def test_legal_max_documented(self):
        self.assertEqual(L.legal_limit_for("thc"), 1.0)

    def test_thc_is_strict(self):
        self.assertTrue(L.is_strict_max("thc"))
        self.assertFalse(L.is_strict_max("humedad"))

    def test_exactly_one_pct_is_controlled(self):
        self.assertFalse(L.value_conforms("thc", 1.0, 1.0))

    def test_below_one_pct_conforms(self):
        self.assertTrue(L.value_conforms("thc", 0.42, 1.0))
        self.assertTrue(L.value_conforms("thc", 0.999, 1.0))

    def test_above_one_pct_fails(self):
        self.assertFalse(L.value_conforms("thc", 1.2, 1.0))

    def test_no_limit_always_conforms(self):
        self.assertTrue(L.value_conforms("thc", 5.0, 0.0))
        self.assertTrue(L.value_conforms("thc", 5.0, None))


class TestGenericConformity(unittest.TestCase):
    def test_inclusive_boundary_for_normal_analytes(self):
        self.assertTrue(L.value_conforms("humedad", 12.0, 12.0))
        self.assertFalse(L.value_conforms("humedad", 12.1, 12.0))

    def test_zero_limit_means_undocumented(self):
        self.assertTrue(L.value_conforms("residuos", 99.0, 0.0))


class TestCodeLookups(unittest.TestCase):
    def test_panel_for(self):
        self.assertEqual(L.panel_for("thc"), "cannabinoides")
        self.assertEqual(L.panel_for("Humedad"), "fisicoquimico")
        self.assertIsNone(L.panel_for("nope"))

    def test_unit_for(self):
        self.assertEqual(L.unit_for("thc"), "%")
        self.assertEqual(L.unit_for("residuos"), "mg/kg")
        self.assertIsNone(L.unit_for("nope"))

    def test_only_thc_has_legal_max(self):
        with_max = [c for c, e in L.ANALYTE_CODES.items()
                    if e["legal_max"] is not None]
        self.assertEqual(with_max, ["thc"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
