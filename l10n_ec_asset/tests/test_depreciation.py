# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
#
# Copyright 2026 Somatech.dev
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).

"""Standalone tests for the audited asset defects (P6).

Pure Python - no Odoo runtime required:

    python3 l10n_ec_asset/tests/test_depreciation.py

Covers:
* the depreciation schedule fully depreciates the depreciable value
  (the LORTI 33% x 3 years case must absorb the 1% remainder in the last
  line instead of leaking it),
* the manifest only claims features that exist (no "Asset revaluation" /
  "Asset disposal" promises),
* the unimplemented "Saldos Decrecientes" method is gone instead of
  silently ignored.
"""

import calendar
import datetime
import importlib.util
import os
import unittest

# Odoo's test base class when the odoo runtime is importable (container /
# odoo shell); plain unittest.TestCase for standalone `python3` runs.  See
# the "Odoo --test-enable integration" block at the bottom.
try:
    from odoo.tests.common import BaseCase as _TestCaseBase
except ImportError:  # no odoo on sys.path (host / standalone runs)
    _TestCaseBase = unittest.TestCase

_TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
_MODULE_DIR = os.path.dirname(_TESTS_DIR)


def _load_lib():
    """Load ``depreciation_lib`` from its file, never from ``sys.path``.

    The file lives IN this module (``l10n_ec_asset/depreciation_lib.py``).
    Loading it by path makes the suite import cleanly however it is
    collected (direct script, unittest, pytest, Odoo ``--test-enable``),
    without touching ``sys.path`` and without requiring the Odoo runtime.
    """
    path = os.path.join(_MODULE_DIR, "depreciation_lib.py")
    spec = importlib.util.spec_from_file_location(
        "l10n_ec_asset_depreciation_lib", path
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


lib = _load_lib()


MANIFEST = os.path.join(_MODULE_DIR, "__manifest__.py")
ASSET_PY = os.path.join(_MODULE_DIR, "models", "asset.py")
CATEGORY_PY = os.path.join(_MODULE_DIR, "models", "asset_category.py")


class TestLinearSchedule(_TestCaseBase):
    def test_lorti_33_percent_fully_depreciates(self):
        # 33% x 3 years: 36 x 2.75% = 99% - the last line must absorb the
        # remaining 1% instead of leaving it on the books.
        lines = lib.linear_depreciation_schedule(
            9000.0, 0.0, 33.0, 3, datetime.date(2026, 1, 1))
        self.assertEqual(len(lines), 36)
        self.assertAlmostEqual(
            round(sum(l["amount"] for l in lines), 2), 9000.0, places=2)
        self.assertAlmostEqual(lines[-1]["remaining_value"], 0.0, places=2)
        self.assertAlmostEqual(lines[-1]["depreciated_value"], 9000.0,
                               places=2)

    def test_residual_value_is_respected(self):
        lines = lib.linear_depreciation_schedule(
            10000.0, 500.0, 20.0, 5, datetime.date(2026, 1, 1))
        self.assertEqual(len(lines), 60)
        self.assertAlmostEqual(
            round(sum(l["amount"] for l in lines), 2), 9500.0, places=2)
        self.assertAlmostEqual(lines[-1]["remaining_value"], 500.0, places=2)

    def test_dates_are_monthly_and_cumulative_is_consistent(self):
        lines = lib.linear_depreciation_schedule(
            12000.0, 0.0, 10.0, 10, datetime.date(2026, 1, 1))
        self.assertEqual(lines[0]["date"], datetime.date(2026, 1, 1))
        self.assertEqual(lines[1]["date"], datetime.date(2026, 2, 1))
        accumulated = 0.0
        for line in lines:
            accumulated = round(accumulated + line["amount"], 2)
            self.assertAlmostEqual(line["depreciated_value"], accumulated,
                                   places=2)
            self.assertAlmostEqual(
                line["remaining_value"], 12000.0 - accumulated, places=2)

    def test_no_depreciable_value_gives_no_lines(self):
        self.assertEqual(
            lib.linear_depreciation_schedule(
                1000.0, 1000.0, 10.0, 10, datetime.date(2026, 1, 1)), [])

    def test_rate_above_one_hundred_percent_stops_fully_depreciated(self):
        # 20% x 10 years = 200%: the schedule must stop when the value is
        # fully depreciated, not keep depreciating.
        lines = lib.linear_depreciation_schedule(
            12000.0, 0.0, 20.0, 10, datetime.date(2026, 1, 1))
        self.assertEqual(len(lines), 60)
        self.assertAlmostEqual(
            round(sum(l["amount"] for l in lines), 2), 12000.0, places=2)

    def test_invalid_parameters_raise(self):
        with self.assertRaises(ValueError):
            lib.linear_depreciation_schedule(
                1000.0, 0.0, 0.0, 10, datetime.date(2026, 1, 1))
        with self.assertRaises(ValueError):
            lib.linear_depreciation_schedule(
                1000.0, 0.0, 10.0, 0, datetime.date(2026, 1, 1))


class TestNoHalfClaims(_TestCaseBase):
    def test_manifest_claims_only_real_features(self):
        text = open(MANIFEST, encoding="utf-8").read()
        self.assertNotIn("Asset revaluation", text)
        self.assertNotIn("Asset disposal", text)

    def test_unimplemented_degressive_method_is_gone(self):
        text = open(CATEGORY_PY, encoding="utf-8").read()
        self.assertNotIn("degressive", text)
        self.assertNotIn("Saldos Decrecientes", text)

    def test_asset_schedule_uses_the_tested_lib(self):
        text = open(ASSET_PY, encoding="utf-8").read()
        self.assertIn("depreciation_lib.linear_depreciation_schedule", text)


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
    "l10n_ec_asset",
    TestLinearSchedule,
    TestNoHalfClaims,
)


if __name__ == "__main__":
    unittest.main(verbosity=2)
