# -*- coding: utf-8 -*-
"""
Standalone tests: SUT utilidades calculation + row validation
=============================================================

PURE PYTHON (stdlib ``unittest`` only) — no Odoo runtime required.

Run directly:
    python3 l10n_ec_sut/tests/test_sut_utilidades_standalone.py

Audited defects covered (docs/legal_audit_2026.md, findings 5-8 and the
payroll-audit scope addition):
* Finding 5: the distribution base must be AFTER the income-tax
  provision (CT arts. 97 + 104), not pre-tax.
* Finding 6: when no worker has family loads, the 5% must be
  redistributed to ALL workers — it may not vanish.
* Finding 7: the extract must declare it has no official MDT layout and
  rows must be validated (cédula mod-10 / RUC mod-11).
* Finding 8: art. 98 exclusion warning + April 15 / March 31 deadline
  guards (CT art. 105).
* Scope addition (a): art. 97.1 CT — 24 SBU individual cap, excess to
  the IESS régimen de prestaciones solidarias.
* Scope addition (b): CT arts. 105/106 — liquidación ≤ 31-mar, payment
  ≤ +15 days, deposit of unclaimed amounts ≤ +30 days.
"""
import os
import sys
import unittest
from datetime import date

_WIZARD_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "wizard"
)
if _WIZARD_DIR not in sys.path:
    sys.path.insert(0, _WIZARD_DIR)

import sut_utilidades_calc as calc  # noqa: E402

SBU_2026 = 482.0


def make_cedula(body9):
    """Build a valid cédula from its first 9 digits (mod-10)."""
    coefficients = (2, 1, 2, 1, 2, 1, 2, 1, 2)
    total = 0
    for digit, coeff in zip(body9, coefficients):
        product = int(digit) * coeff
        if product > 9:
            product -= 9
        total += product
    check = (10 - total % 10) % 10
    return body9 + str(check)


# Odoo's test base class when the odoo runtime is importable (container /
# odoo shell); plain unittest.TestCase for standalone `python3` runs.  See
# the "Odoo --test-enable integration" block at the bottom.
try:
    from odoo.tests.common import BaseCase as _TestCaseBase
except ImportError:  # no odoo on sys.path (host / standalone runs)
    _TestCaseBase = unittest.TestCase


class TestIdentifications(_TestCaseBase):
    """Finding 7: cédula mod-10 / RUC mod-11 row validation."""

    def test_known_valid_cedula(self):
        self.assertTrue(calc.is_cedula("1710034065"))
        self.assertTrue(calc.is_cedula("171003406 5".replace(" ", "")))

    def test_invalid_cedulas(self):
        self.assertFalse(calc.is_cedula("1712345678"))  # wrong check digit
        self.assertFalse(calc.is_cedula("171003406"))  # 9 digits
        self.assertFalse(calc.is_cedula("0010034065"))  # province 00
        self.assertFalse(calc.is_cedula("17100340650"))  # 11 digits
        self.assertFalse(calc.is_cedula(""))

    def test_ruc_natural_person(self):
        self.assertTrue(calc.is_ruc("1710034065001"))
        self.assertFalse(calc.is_ruc("1712345678001"))

    def test_ruc_legal_entity_mod11(self):
        # body 179001675 -> weights 4,3,2,7,6,5,4,3,2 -> check digit 7
        self.assertTrue(calc.is_ruc("1790016757001"))
        self.assertFalse(calc.is_ruc("1790016758001"))

    def test_validate_identification_kind(self):
        self.assertEqual(calc.validate_identification("1710034065"), "cedula")
        self.assertEqual(calc.validate_identification("1710034065001"), "ruc")
        self.assertIsNone(calc.validate_identification("XYZ"))

    def test_validate_report_rows_catches_bad_identification_and_amounts(self):
        rows = [
            {"identification": "1710034065", "amounts": [10.0, 0.0]},
            {"identification": "1712345678", "amounts": [10.0]},
            {"identification": "1710034065", "amounts": [-1.0]},
        ]
        errors = calc.validate_report_rows(rows)
        self.assertEqual(len(errors), 2)
        self.assertIn("Fila 2", errors[0])
        self.assertIn("Fila 3", errors[1])

    def test_report_disclaimer_is_present(self):
        self.assertIn("SIN FORMATO OFICIAL MDT", calc.REPORT_DISCLAIMER)


class TestUtilidadesDistribution(_TestCaseBase):
    """Findings 5-6 + scope additions (a)-(b)."""

    def setUp(self):
        self.workers = [
            {"identification": make_cedula("171003406"), "name": "Ana", "days": 360, "cargas": 2},
            {"identification": make_cedula("171216364"), "name": "Luis", "days": 180, "cargas": 0},
            {"identification": make_cedula("092613265"), "name": "Marta", "days": 90, "cargas": 1},
        ]

    def test_base_is_after_income_tax(self):
        """Finding 5: 15% over (profit - income tax), CT arts. 97 + 104."""
        self.assertAlmostEqual(calc.distributable_profit(100000.0, 25000.0), 11250.0)
        result = calc.build_distribution(self.workers, 100000.0, 25000.0, SBU_2026)
        self.assertAlmostEqual(result["liquid_profit"], 75000.0)
        self.assertAlmostEqual(result["distributable"], 11250.0)
        # Pre-tax distribution would have been 15,000 — make sure the
        # implementation does NOT produce it.
        self.assertNotAlmostEqual(result["distributable"], 15000.0)

    def test_split_10_5_and_conservation(self):
        result = calc.build_distribution(self.workers, 100000.0, 25000.0, SBU_2026)
        total_rows = sum(r["capped_total"] for r in result["rows"])
        self.assertAlmostEqual(
            total_rows + result["excess_to_iess"], result["distributable"], places=6
        )
        self.assertAlmostEqual(result["equal_portion"], result["distributable"] * 10 / 15)
        self.assertAlmostEqual(result["cargas_portion"], result["distributable"] * 5 / 15)

    def test_cargas_distribution_proportional_to_days_x_cargas(self):
        result = calc.build_distribution(self.workers, 100000.0, 25000.0, SBU_2026)
        rows = {r["name"]: r for r in result["rows"]}
        # Factor A: Ana 720, Luis 0, Marta 90 → total 810.
        self.assertAlmostEqual(
            rows["Ana"]["utilidad_5"], result["cargas_portion"] * 720 / 810
        )
        self.assertAlmostEqual(rows["Luis"]["utilidad_5"], 0.0)
        self.assertAlmostEqual(
            rows["Marta"]["utilidad_5"], result["cargas_portion"] * 90 / 810
        )
        self.assertFalse(result["redistributed_5pct"])

    def test_no_cargas_redistributes_full_15pct(self):
        """Finding 6: all-single company — the 5% may not vanish."""
        workers = [
            {"identification": make_cedula("171003406"), "name": "Ana", "days": 360, "cargas": 0},
            {"identification": make_cedula("171216364"), "name": "Luis", "days": 180, "cargas": 0},
        ]
        result = calc.build_distribution(workers, 100000.0, 0.0, SBU_2026)
        self.assertTrue(result["redistributed_5pct"])
        rows = {r["name"]: r for r in result["rows"]}
        # 10% share by days + 5% share by days: Ana 2/3, Luis 1/3 of 15%.
        self.assertAlmostEqual(rows["Ana"]["total"], result["distributable"] * 2 / 3, places=6)
        self.assertAlmostEqual(rows["Luis"]["total"], result["distributable"] / 3, places=6)
        self.assertAlmostEqual(
            rows["Ana"]["total"] + rows["Luis"]["total"], result["distributable"], places=6
        )
        self.assertTrue(any("ART. 97 CT" in w for w in result["warnings"]))

    def test_individual_cap_24_sbu_and_excess_to_iess(self):
        """Scope addition (a): art. 97.1 — 24 SBU cap, excess to IESS."""
        workers = [
            {"identification": make_cedula("171003406"), "name": "Ana", "days": 360, "cargas": 3},
        ]
        # Huge profit so the single worker exceeds 24 SBU.
        result = calc.build_distribution(workers, 5000000.0, 0.0, SBU_2026)
        row = result["rows"][0]
        cap = 24 * SBU_2026  # 11,568
        self.assertAlmostEqual(row["capped_total"], cap, places=2)
        self.assertGreater(row["excess"], 0.0)
        self.assertAlmostEqual(result["excess_to_iess"], row["excess"], places=6)
        # Conservation: what the worker receives + what goes to the IESS
        # equals the distributable 15%.
        self.assertAlmostEqual(
            row["capped_total"] + result["excess_to_iess"],
            result["distributable"],
            places=2,
        )
        self.assertTrue(any("ART. 97.1 CT" in w for w in result["warnings"]))
        self.assertAlmostEqual(result["cap_per_worker"], cap, places=2)

    def test_under_cap_has_no_excess(self):
        result = calc.build_distribution(self.workers, 100000.0, 25000.0, SBU_2026)
        self.assertAlmostEqual(result["excess_to_iess"], 0.0)

    def test_negative_inputs_rejected(self):
        with self.assertRaises(ValueError):
            calc.distributable_profit(-1.0, 0.0)
        with self.assertRaises(ValueError):
            calc.distributable_profit(10.0, -1.0)


class TestUtilidadesDeadlines(_TestCaseBase):
    """Finding 8 + scope addition (b): CT arts. 105/106 dates."""

    def test_deadlines_for_fiscal_year(self):
        deadlines = calc.utilidades_deadlines(2026)
        self.assertEqual(deadlines["liquidation_limit"], date(2027, 3, 31))
        self.assertEqual(deadlines["payment_deadline"], date(2027, 4, 15))
        self.assertEqual(deadlines["deposit_deadline"], date(2027, 5, 15))
        self.assertEqual(deadlines["filing_limit"], date(2027, 4, 15))

    def test_ok_dates_produce_no_violations(self):
        self.assertEqual(
            calc.check_utilidades_dates(2026, date(2027, 3, 31), date(2027, 4, 15)),
            [],
        )

    def test_late_liquidation_is_reported(self):
        violations = calc.check_utilidades_dates(2026, date(2027, 4, 2), None)
        self.assertEqual(len(violations), 1)
        self.assertIn("art. 105 CT", violations[0])

    def test_late_filing_is_reported(self):
        violations = calc.check_utilidades_dates(2026, None, date(2027, 4, 16))
        self.assertEqual(len(violations), 1)
        self.assertIn("Salarios en Línea", violations[0])

    def test_exclusion_warning_small_company(self):
        warning = calc.exclusion_warning(3, 1.5)
        self.assertIsNotNone(warning)
        self.assertIn("ART. 98 CT", warning)

    def test_exclusion_warning_absent_for_regular_company(self):
        self.assertIsNone(calc.exclusion_warning(10, 5))
        self.assertIsNone(calc.exclusion_warning(3, 4))

    def test_exclusion_warning_validates_inputs(self):
        with self.assertRaises(ValueError):
            calc.exclusion_warning(0, 1)


# ---------------------------------------------------------------------------
# Odoo --test-enable integration
# ---------------------------------------------------------------------------
# Odoo's test loader (odoo/tests/loader.make_suite) collects this module
# through tests/__init__.py, but odoo/tests/tag_selector.py silently SKIPS
# any TestCase without test_tags ("no test_tag found"), make_suite() sorts
# by test_sequence and odoo/tests/suite.py reads __unittest_skip__ on EVERY
# test class.  The classes above run on odoo.tests.common.BaseCase when the
# odoo runtime is importable (MetaCase then supplies that contract); the
# explicit registration below fills it for plain `python3` runs and for
# imports under a non-`odoo.addons.*` module name (where MetaCase's
# odoo.addons guard does not fire), so the suite is COLLECTED AND EXECUTED
# by `--test-enable` instead of silently skipped.
def _register_with_odoo_runner(module_name, *classes):
    for cls in classes:
        cls.test_tags = {"standard", "at_install"}
        cls.test_module = module_name
        cls.test_class = cls.__name__
        cls.test_sequence = 0
        cls.__unittest_skip__ = False
        cls.__unittest_skip_why__ = ""


_register_with_odoo_runner(
    "l10n_ec_sut",
    TestIdentifications,
    TestUtilidadesDistribution,
    TestUtilidadesDeadlines,
)


if __name__ == "__main__":
    unittest.main()
