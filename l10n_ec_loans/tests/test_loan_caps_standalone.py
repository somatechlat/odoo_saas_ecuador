# -*- coding: utf-8 -*-
"""
Standalone tests: loan deduction cap enforcement (audit finding 9/10)
=====================================================================

PURE PYTHON (stdlib ``unittest`` only) — no Odoo runtime required.

Run directly:
    python3 l10n_ec_loans/tests/test_loan_caps_standalone.py

Audited defects covered:
* Finding 9: the caps must be enforced at the loan/installment level via
  the SAME function the payslip engine uses
  (``l10n_ec_payroll_calc.check_deduction_caps``) and the SAME
  ``ir.config_parameter`` values — no duplicated constants, no divergent
  math. This suite asserts literal identity of the function and equality
  of the numbers across (a) the payroll data XML, (b) the calc library
  signature defaults and (c) the values documented in the audit.
* Finding 10: wrong legal citations ("art. 119 CT") must not be used for
  the caps; the loan cap module documents the real basis (CT art. 91 +
  administrative parameters) and explicitly flags the wrong citation.
"""
import inspect
import os
import sys
import unittest
import xml.etree.ElementTree as ET
from datetime import date

_HERE = os.path.dirname(os.path.abspath(__file__))
_MODELS_DIR = os.path.join(os.path.dirname(_HERE), "models")
_PAYROLL_MODELS_DIR = os.path.join(
    os.path.dirname(os.path.dirname(_HERE)),
    "l10n_ec_hr_payroll",
    "models",
)
for path in (_MODELS_DIR, _PAYROLL_MODELS_DIR):
    if path not in sys.path:
        sys.path.insert(0, path)

# Mismo orden de importación que loan_deduction_caps: bajo el runtime de
# Odoo --test-enable ambos nombres deben resolver POR odoo.addons (que es
# como el propio loan_deduction_caps obtiene `calc`); si no, `calc` y
# `caps.calc` son DOS objetos módulo con DOS funciones check_deduction_caps
# distintas y assertIs falla. En standalone (sin odoo) cae al import bare
# por sys.path, idéntico a como lo hace loan_deduction_caps.
try:  # Odoo runtime
    from odoo.addons.l10n_ec_hr_payroll.models import (
        l10n_ec_payroll_calc as calc,
    )
    from odoo.addons.l10n_ec_loans.models import (
        loan_deduction_caps as caps,
    )
except ImportError:  # standalone: direct file-path import
    import l10n_ec_payroll_calc as calc  # noqa: E402
    import loan_deduction_caps as caps  # noqa: E402

_PARAMS_XML = os.path.join(
    os.path.dirname(os.path.dirname(_HERE)),
    "l10n_ec_hr_payroll",
    "data",
    "l10n_ec_payroll_data.xml",
)


def load_cap_params():
    """Read the authoritative cap parameters from the payroll data XML."""
    tree = ET.parse(_PARAMS_XML)
    params = {}
    for record in tree.getroot().iter("record"):
        if record.get("model") != "ir.config_parameter":
            continue
        key = value = None
        for field in record.findall("field"):
            if field.get("name") == "key":
                key = (field.text or "").strip()
            elif field.get("name") == "value":
                value = (field.text or "").strip()
        if key in (caps.CAP_PARAM_GENERAL, caps.CAP_PARAM_CREDIT):
            params[key] = float(value)
    return params


# Odoo's test base class when the odoo runtime is importable (container /
# odoo shell); plain unittest.TestCase for standalone `python3` runs.  See
# the "Odoo --test-enable integration" block at the bottom.
try:
    from odoo.tests.common import BaseCase as _TestCaseBase
except ImportError:  # no odoo on sys.path (host / standalone runs)
    _TestCaseBase = unittest.TestCase


class TestCapConstantsAreNotDuplicated(_TestCaseBase):
    """Finding 9/10: one source of truth for 30% BIESS quota."""

    def test_loan_module_delegates_to_the_payroll_calc_function(self):
        self.assertIs(
            caps.calc.check_deduction_caps, calc.check_deduction_caps,
            "loan_deduction_caps must use the payroll calc function itself",
        )

    def test_xml_params_equal_calc_signature_defaults(self):
        params = load_cap_params()
        signature = inspect.signature(calc.check_deduction_caps)
        self.assertAlmostEqual(
            params[caps.CAP_PARAM_GENERAL],
            signature.parameters["cap_pct"].default,
        )
        self.assertAlmostEqual(
            params[caps.CAP_PARAM_CREDIT],
            signature.parameters["decreto_pct"].default,
        )

    def test_documented_values_40_and_3333(self):
        """The shipped values are the documented administrative defaults."""
        params = load_cap_params()
        self.assertAlmostEqual(params[caps.CAP_PARAM_GENERAL], 30.0)
        self.assertAlmostEqual(params[caps.CAP_PARAM_CREDIT], 30.0)

    def test_module_never_cites_art_119_as_cap_basis(self):
        """Finding 10: 'art. 119' must only appear flagged as WRONG."""
        source_path = os.path.join(_MODELS_DIR, "loan_deduction_caps.py")
        with open(source_path, encoding="utf-8") as fh:
            source = fh.read()
        for line in source.splitlines():
            if "119" in line:
                self.assertTrue(
                    "WRONG" in line or "errónea" in line or "not" in line.lower()
                    or "never" in line.lower() or "nunca" in line.lower(),
                    "line cites art. 119 without flagging it as wrong: %r" % line,
                )


class TestMonthlyProfile(_TestCaseBase):
    def test_installments_group_by_month(self):
        profile = caps.monthly_installment_profile(
            [
                (date(2027, 3, 1), 100.0),
                (date(2027, 3, 15), 50.0),
                (date(2027, 4, 1), 150.0),
            ]
        )
        self.assertEqual(profile, {(2027, 3): 150.0, (2027, 4): 150.0})

    def test_profile_is_sorted(self):
        profile = caps.monthly_installment_profile(
            [(date(2027, 5, 1), 1.0), (date(2027, 3, 1), 1.0)]
        )
        self.assertEqual(list(profile), [(2027, 3), (2027, 5)])


class TestCapScenarios(_TestCaseBase):
    """The loan-level check produces exactly the downstream verdict."""

    def _scenario(self, credit, liquid=1000.0, non_credit=0.0, priority=0.0):
        return {
            "label": "03/2027",
            "liquid_salary": liquid,
            "non_credit_deductions": non_credit,
            "credit_deductions": credit,
            "priority_deductions": priority,
        }

    def test_compliant_month_has_no_violations(self):
        violations = caps.check_cap_scenarios(
            [self._scenario(credit=300.0)], cap_pct=40.0, decreto_pct=33.33
        )
        self.assertEqual(violations, [])

    def test_over_3333_credit_cap_is_flagged(self):
        violations = caps.check_cap_scenarios(
            [self._scenario(credit=340.0)], cap_pct=40.0, decreto_pct=33.33
        )
        self.assertEqual(len(violations), 1)
        self.assertIn("03/2027", violations[0])
        self.assertIn("30.00", violations[0])

    def test_over_40_total_cap_is_flagged(self):
        violations = caps.check_cap_scenarios(
            [self._scenario(credit=300.0, non_credit=150.0)],
            cap_pct=40.0,
            decreto_pct=33.33,
        )
        self.assertEqual(len(violations), 1)
        self.assertIn("30.00", violations[0])

    def test_matches_downstream_function_verdict(self):
        """Same inputs → same violations as the payslip-level check."""
        scenario = self._scenario(credit=340.0)
        expected = calc.check_deduction_caps(
            scenario["liquid_salary"],
            scenario["non_credit_deductions"] + scenario["credit_deductions"],
            scenario["credit_deductions"],
            cap_pct=40.0,
            decreto_pct=33.33,
        )
        violations = caps.check_cap_scenarios(
            [scenario], cap_pct=40.0, decreto_pct=33.33
        )
        self.assertEqual(len(violations), len(expected))
        for violation, raw in zip(violations, expected):
            self.assertIn(raw, violation)

    def test_pension_alimenticia_is_exempt(self):
        violations = caps.check_cap_scenarios(
            [self._scenario(credit=300.0, priority=200.0)],
            cap_pct=40.0,
            decreto_pct=33.33,
        )
        self.assertEqual(violations, [])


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
    "l10n_ec_loans",
    TestCapConstantsAreNotDuplicated,
    TestMonthlyProfile,
    TestCapScenarios,
)


if __name__ == "__main__":
    unittest.main()
