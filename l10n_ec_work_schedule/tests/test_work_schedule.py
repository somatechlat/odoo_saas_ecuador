# -*- coding: utf-8 -*-
"""
Tests para Jornada de Trabajo — Código del Trabajo ecuatoriano.

Cada test verifica una validación legal específica con su artículo.
"""
from odoo.tests.common import TransactionCase
from odoo.exceptions import ValidationError


class TestWorkSchedule(TransactionCase):
    """Tests para l10n_ec.work.schedule."""

    def setUp(self):
        super().setUp()
        self.Schedule = self.env["l10n_ec.work.schedule"]
        self.Employee = self.env["hr.employee"]
        self.employee = self.Employee.create({"name": "María García"})

    def _make_schedule(self, **kw):
        vals = {
            "employee_id": self.employee.id,
            "date_start": "2026-01-01",
            "regular_hours_day": 8.0,
            "regular_hours_week": 40.0,
        }
        vals.update(kw)
        return self.Schedule.create(vals)

    # ==================================================================
    # Tests: jornada regular (Art. 47 CT)
    # ==================================================================
    def test_01_daily_hours_limit(self):
        """Art. 47 CT: máx 8 horas diarias."""
        with self.assertRaises(ValidationError):
            self._make_schedule(regular_hours_day=9.0)

    def test_02_daily_hours_valid(self):
        """Art. 47 CT: 8 horas diarias es válido."""
        sched = self._make_schedule(regular_hours_day=8.0)
        self.assertTrue(sched.id)

    def test_03_weekly_hours_limit(self):
        """Art. 47 CT: máx 40 horas semanales."""
        with self.assertRaises(ValidationError):
            self._make_schedule(regular_hours_week=45.0)

    def test_04_weekly_hours_valid(self):
        """Art. 47 CT: 40 horas semanales es válido."""
        sched = self._make_schedule(regular_hours_week=40.0)
        self.assertTrue(sched.id)

    # ==================================================================
    # Tests: horas extras (Art. 55 CT)
    # ==================================================================
    def test_05_overtime_weekly_limit(self):
        """Art. 55 CT: máx 12 horas extras semanales."""
        with self.assertRaises(ValidationError):
            self._make_schedule(
                overtime_suplementary_hours=8.0,
                overtime_extraordinary_hours=6.0,
            )

    def test_06_overtime_valid(self):
        """Art. 55 CT: 12 horas extras es válido."""
        sched = self._make_schedule(
            overtime_suplementary_hours=8.0,
            overtime_extraordinary_hours=4.0,
        )
        self.assertTrue(sched.id)

    def test_07_overtime_rate_suplementary(self):
        """Art. 55 CT: suplementarias +50%."""
        sched = self._make_schedule()
        self.assertEqual(sched._l10n_ec_get_overtime_rate("suplementary"), 0.50)

    def test_08_overtime_rate_extraordinary(self):
        """Art. 55 CT: extraordinarias +100%."""
        sched = self._make_schedule()
        self.assertEqual(sched._l10n_ec_get_overtime_rate("extraordinary"), 1.00)

    def test_09_overtime_pay_calculation(self):
        """Art. 55 CT: cálculo de pago de horas extras."""
        sched = self._make_schedule(
            overtime_suplementary_hours=4.0,
            overtime_extraordinary_hours=2.0,
        )
        result = sched._l10n_ec_calc_overtime_pay(hourly_rate=5.0)
        # Suplementarias: 4h * $5 * 1.50 = $30
        self.assertAlmostEqual(result["suplementary_pay"], 30.0)
        # Extraordinarias: 2h * $5 * 2.00 = $20
        self.assertAlmostEqual(result["extraordinary_pay"], 20.0)
        self.assertAlmostEqual(result["total_overtime_pay"], 50.0)

    # ==================================================================
    # Tests: trabajo nocturno (Art. 49 CT)
    # ==================================================================
    def test_10_night_rate(self):
        """Art. 49 CT: nocturno +25%."""
        sched = self._make_schedule()
        self.assertEqual(sched._l10n_ec_get_overtime_rate("night"), 0.25)

    def test_11_night_hours_require_flag(self):
        """Art. 49 CT: horas nocturnas requieren flag."""
        with self.assertRaises(ValidationError):
            self._make_schedule(
                night_hours_week=5.0,
                is_night_work=False,
            )

    def test_12_night_pay_calculation(self):
        """Art. 49 CT: cálculo de recargo nocturno."""
        sched = self._make_schedule(
            is_night_work=True,
            night_hours_week=10.0,
        )
        pay = sched._l10n_ec_calc_night_pay(hourly_rate=5.0)
        # 10h * $5 * 0.25 = $12.50
        self.assertAlmostEqual(pay, 12.50)

    # ==================================================================
    # Tests: descanso (Art. 53 CT)
    # ==================================================================
    def test_13_weekly_rest_default(self):
        """Art. 53 CT: descanso semanal por defecto domingo."""
        sched = self._make_schedule()
        self.assertEqual(sched.weekly_rest_day, "sunday")

    # ==================================================================
    # Tests: totales
    # ==================================================================
    def test_14_total_weekly_hours(self):
        """Total de horas semanales calculado correctamente."""
        sched = self._make_schedule(
            regular_hours_week=40.0,
            overtime_suplementary_hours=4.0,
            overtime_extraordinary_hours=2.0,
        )
        self.assertAlmostEqual(sched.total_weekly_hours, 46.0)
