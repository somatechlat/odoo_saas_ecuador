# -*- coding: utf-8 -*-
"""
Standalone tests: loan planilla parser (audit finding 11)
=========================================================

PURE PYTHON (stdlib ``unittest`` only) — no Odoo runtime required.

Run directly:
    python3 l10n_ec_loans/tests/test_loan_import_parse_standalone.py

Audited defects covered:
* Finding 11: the import wizard used to fabricate one 1-installment loan
  per row with a hardcoded ``loan_type="iess_qui"``. The parser must
  instead group quota rows into ONE loan with N real installments and
  derive ``loan_type`` from the data.
* Finding 12: no silent interest-rate fallback — when the file has no
  ``tasa_interes`` column the loan comes out with NO rate (activation is
  blocked until the user supplies one explicitly).
* No silent drops: every invalid row is reported with its line number.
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

import loan_import_parse as parse  # noqa: E402

_FIXTURE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "fixtures",
    "planilla_multi_cuota.csv",
)

SUMMARY_LAYOUT = (
    "cedula;tipo;monto_total;fecha_inicio;numero_cuotas;valor_cuota;tasa_interes\n"
    "0926132655;anticipo;600,00;01/02/2027;3;200,00;0\n"
)

NO_RATE_LAYOUT = (
    "cedula;tipo;monto_total;fecha_inicio;numero_cuotas;valor_cuota\n"
    "0926132655;company;400,00;2027-02-01;2;200,00\n"
)


# Odoo's test base class when the odoo runtime is importable (container /
# odoo shell); plain unittest.TestCase for standalone `python3` runs.  See
# the "Odoo --test-enable integration" block at the bottom.
try:
    from odoo.tests.common import BaseCase as _TestCaseBase
except ImportError:  # no odoo on sys.path (host / standalone runs)
    _TestCaseBase = unittest.TestCase


class TestIdentification(_TestCaseBase):
    def test_cedula_mod10(self):
        self.assertTrue(parse.is_cedula("1710034065"))
        self.assertFalse(parse.is_cedula("1710034066"))

    def test_ruc_mod11(self):
        self.assertTrue(parse.is_ruc("1710034065001"))
        self.assertTrue(parse.is_ruc("1790016757001"))
        self.assertFalse(parse.is_ruc("1790016758001"))


class TestValueParsing(_TestCaseBase):
    def test_amounts_both_decimal_conventions(self):
        self.assertAlmostEqual(parse.parse_amount("1.234,56"), 1234.56)
        self.assertAlmostEqual(parse.parse_amount("1,234.56"), 1234.56)
        self.assertAlmostEqual(parse.parse_amount("210,00"), 210.0)
        self.assertAlmostEqual(parse.parse_amount("210.00"), 210.0)

    def test_dates_both_formats(self):
        self.assertEqual(parse.parse_date("01/02/2027"), date(2027, 2, 1))
        self.assertEqual(parse.parse_date("2027-02-01"), date(2027, 2, 1))

    def test_loan_type_mapping_is_derived_not_hardcoded(self):
        self.assertEqual(parse.map_loan_type("quirografario"), "iess_qui")
        self.assertEqual(parse.map_loan_type("HIP"), "iess_hip")
        self.assertEqual(parse.map_loan_type("anticipo"), "company")
        self.assertIsNone(parse.map_loan_type("cuota_fantasma"))

    def test_add_months_clamps_month_end(self):
        self.assertEqual(parse.add_months(date(2027, 1, 31), 1), date(2027, 2, 28))


class TestMultiQuotaScheduleLayout(_TestCaseBase):
    """Fixture: 6 + 3 quota rows must become 2 loans, 6 + 3 installments."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        with open(_FIXTURE, encoding="utf-8") as fh:
            cls.loans, cls.errors = parse.parse_planilla(fh.read(), delimiter=";")

    def test_no_errors(self):
        self.assertEqual(self.errors, [])

    def test_rows_group_into_two_loans(self):
        self.assertEqual(len(self.loans), 2)
        ana = self.loans[0]
        luis = self.loans[1]
        self.assertEqual(ana["identification"], "1710034065")
        self.assertEqual(luis["identification"], "1712163656")

    def test_all_quotas_become_real_installments(self):
        ana = self.loans[0]
        luis = self.loans[1]
        self.assertEqual(len(ana["installments"]), 6)
        self.assertEqual(len(luis["installments"]), 3)
        self.assertEqual(
            [i["date_due"] for i in ana["installments"]],
            [
                date(2027, 3, 1),
                date(2027, 4, 1),
                date(2027, 5, 1),
                date(2027, 6, 1),
                date(2027, 7, 1),
                date(2027, 8, 1),
            ],
        )
        self.assertTrue(all(i["amount"] == 210.0 for i in ana["installments"]))
        self.assertAlmostEqual(sum(i["amount"] for i in luis["installments"]), 2100.0)

    def test_loan_type_is_derived_from_data(self):
        self.assertEqual(self.loans[0]["loan_type"], "iess_qui")
        self.assertEqual(self.loans[1]["loan_type"], "iess_hip")

    def test_interest_rate_comes_from_data(self):
        self.assertAlmostEqual(self.loans[0]["annual_interest_rate"], 11.0)
        self.assertAlmostEqual(self.loans[1]["annual_interest_rate"], 5.99)
        self.assertFalse(self.loans[0]["interest_free"])


class TestSummaryLayout(_TestCaseBase):
    def test_summary_row_expands_to_n_monthly_installments(self):
        loans, errors = parse.parse_planilla(SUMMARY_LAYOUT, delimiter=";")
        self.assertEqual(errors, [])
        self.assertEqual(len(loans), 1)
        loan = loans[0]
        self.assertEqual(loan["loan_type"], "company")
        self.assertEqual(
            [i["date_due"] for i in loan["installments"]],
            [date(2027, 2, 1), date(2027, 3, 1), date(2027, 4, 1)],
        )
        self.assertEqual(len(loan["installments"]), 3)

    def test_explicit_zero_rate_is_interest_free(self):
        loans, _ = parse.parse_planilla(SUMMARY_LAYOUT, delimiter=";")
        self.assertTrue(loans[0]["interest_free"])
        self.assertIsNone(loans[0]["annual_interest_rate"])


class TestNoSilentRateFallback(_TestCaseBase):
    """Finding 12: a missing rate must stay missing (never invented)."""

    def test_missing_rate_column_yields_no_rate(self):
        loans, errors = parse.parse_planilla(NO_RATE_LAYOUT, delimiter=";")
        self.assertEqual(errors, [])
        self.assertIsNone(loans[0]["annual_interest_rate"])
        self.assertFalse(loans[0]["interest_free"])


class TestErrorReporting(_TestCaseBase):
    """No silent drops: every bad row is reported with its line number."""

    def test_invalid_identification_is_reported(self):
        text = (
            "cedula;tipo;monto_total;fecha_inicio;numero_cuotas;valor_cuota\n"
            "1710034066;company;400,00;01/02/2027;2;200,00\n"
        )
        loans, errors = parse.parse_planilla(text, delimiter=";")
        self.assertEqual(loans, [])
        self.assertEqual(len(errors), 1)
        self.assertIn("Fila 2", errors[0])
        self.assertIn("inválida", errors[0])

    def test_unknown_tipo_is_reported(self):
        text = (
            "cedula;tipo;monto_total;fecha_inicio;numero_cuotas;valor_cuota\n"
            "0926132655;cuota_fantasma;400,00;01/02/2027;2;200,00\n"
        )
        loans, errors = parse.parse_planilla(text, delimiter=";")
        self.assertEqual(loans, [])
        self.assertIn("Fila 2", errors[0])
        self.assertIn("desconocido", errors[0])

    def test_bad_amount_and_date_are_reported(self):
        text = (
            "cedula;tipo;monto_total;fecha_inicio;fecha_cuota;valor_cuota\n"
            "0926132655;company;xxx;01/02/2027;ayer;200,00\n"
        )
        loans, errors = parse.parse_planilla(text, delimiter=";")
        self.assertEqual(loans, [])
        self.assertEqual(len(errors), 2)  # monto_total + fecha_cuota

    def test_unrecognized_header_is_reported(self):
        loans, errors = parse.parse_planilla("foo;bar\n1;2\n", delimiter=";")
        self.assertEqual(loans, [])
        self.assertEqual(len(errors), 1)
        self.assertIn("Encabezado", errors[0])

    def test_empty_file_is_reported(self):
        text = (
            "cedula;tipo;monto_total;fecha_inicio;numero_cuotas;valor_cuota\n"
        )
        loans, errors = parse.parse_planilla(text, delimiter=";")
        self.assertEqual(loans, [])
        self.assertEqual(len(errors), 1)

    def test_column_aliases_are_accepted(self):
        text = (
            "Identificacion;Tipo;Monto;Inicio;Cuotas;Valor\n"
            "0926132655;hip;4.000,00;01/02/2027;2;2.000,00\n"
        )
        loans, errors = parse.parse_planilla(text, delimiter=";")
        self.assertEqual(errors, [])
        self.assertEqual(loans[0]["loan_type"], "iess_hip")
        self.assertAlmostEqual(loans[0]["amount_total"], 4000.0)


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
    TestIdentification,
    TestValueParsing,
    TestMultiQuotaScheduleLayout,
    TestSummaryLayout,
    TestNoSilentRateFallback,
    TestErrorReporting,
)


if __name__ == "__main__":
    unittest.main()
