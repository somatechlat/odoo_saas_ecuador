# -*- coding: utf-8 -*-
"""Termination wizard smoke tests (CT arts. 185 / 188).

Exercise every computed field of ``l10n_ec.termination.wizard`` so runtime
TypeErrors in the date handling (e.g. calling the ``fields.Date`` Field
constructor instead of ``datetime.date``) can never go unnoticed again,
and pin the art. 185/188 figures at wizard level.
"""
from odoo.tests.common import TransactionCase


class TestTerminationWizard(TransactionCase):

    def setUp(self):
        super().setUp()
        self.employee = self.env["hr.employee"].create({"name": "Term Worker"})
        self.contract = self.env["hr.contract"].create(
            {
                "name": "Term Contract",
                "employee_id": self.employee.id,
                "wage": 800.0,
                "date_start": "2020-01-01",
                "state": "open",
            }
        )

    def _wizard(self, termination_type):
        return self.env["l10n_ec.termination.wizard"].create(
            {
                "employee_id": self.employee.id,
                "contract_id": self.contract.id,
                "date_start": "2020-01-01",
                "date_end": "2026-06-30",
                "termination_type": termination_type,
            }
        )

    def test_all_computes_run(self):
        """Every compute path must execute without error."""
        wiz = self._wizard("despido_intempestivo")
        # Touch every computed field (lazy compute executes here).
        for field_name in (
            "date_start",
            "region",
            "wage",
            "months_service",
            "years_service",
            "salary_days",
            "salary_proportional",
            "decimo_13",
            "decimo_14",
            "decimo_14_deadline",
            "vacation_days",
            "vacation_pay",
            "fondos_reserva",
            "utilidades",
            "bonificacion_desahucio",
            "indemnizacion",
            "total_a_pagar",
        ):
            getattr(wiz, field_name)
        self.assertEqual(wiz.years_service, 6)
        self.assertTrue(wiz.salary_days > 0)
        self.assertTrue(wiz.salary_proportional > 0.0)
        self.assertTrue(wiz.vacation_days > 0.0)
        self.assertTrue(wiz.vacation_pay > 0.0)
        self.assertTrue(wiz.fondos_reserva >= 0.0)
        self.assertTrue(wiz.decimo_14_deadline)

    def test_art_185_188_amounts(self):
        """CT art. 185: 25%/completed year; CT art. 188: fraction = full year."""
        wiz = self._wizard("despido_intempestivo")
        # 6 completed years → bonificación = 800 × 25% × 6.
        self.assertAlmostEqual(wiz.bonificacion_desahucio, 1200.0, places=2)
        # 6.5 years of service → fraction counts as a year → 7
        # remunerations (art. 188) = $5,600.
        self.assertAlmostEqual(wiz.indemnizacion, 5600.0, places=2)

    def test_resignation_gets_no_termination_figures(self):
        wiz = self._wizard("renuncia")
        self.assertAlmostEqual(wiz.bonificacion_desahucio, 0.0, places=2)
        self.assertAlmostEqual(wiz.indemnizacion, 0.0, places=2)

    def test_total_is_the_sum_of_components(self):
        wiz = self._wizard("despido_intempestivo")
        expected = (
            wiz.salary_proportional
            + wiz.decimo_13
            + wiz.decimo_14
            + wiz.vacation_pay
            + wiz.fondos_reserva
            + wiz.utilidades
            + wiz.bonificacion_desahucio
            + wiz.indemnizacion
            # CT art. 72 / art. 69: worker debt (excess days taken and
            # unsettled vacation-pay advances) is subtracted.
            - wiz.vacation_debt
        )
        self.assertAlmostEqual(wiz.total_a_pagar, expected, places=2)

    def test_fondos_reserva_multi_year_acumulado(self):
        """P7 / CT arts. 196/197: pending provisions cover EVERY year of
        service from month 13 — not only the termination year."""
        self.contract.l10n_ec_accumulate_reserve = True
        wiz = self._wizard("renuncia")  # 2020-01-01 → 2026-06-30
        # 77 months of service → 65 pending provisions × 8.33% × 800.
        self.assertAlmostEqual(wiz.fondos_reserva, 65 * 66.64, places=2)

    def test_fondos_reserva_monthly_option_not_paid(self):
        self.contract.l10n_ec_accumulate_reserve = False
        wiz = self._wizard("renuncia")
        self.assertAlmostEqual(wiz.fondos_reserva, 0.0, places=2)

    def test_fondos_reserva_not_before_month_13(self):
        self.contract.l10n_ec_accumulate_reserve = True
        self.contract.date_start = "2025-07-01"
        wiz = self.env["l10n_ec.termination.wizard"].create(
            {
                "employee_id": self.employee.id,
                "contract_id": self.contract.id,
                "date_start": "2025-07-01",
                "date_end": "2026-06-30",
                "termination_type": "renuncia",
            }
        )
        self.assertAlmostEqual(wiz.fondos_reserva, 0.0, places=2)
