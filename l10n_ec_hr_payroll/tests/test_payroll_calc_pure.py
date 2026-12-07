# -*- coding: utf-8 -*-
"""Pure-function tests for l10n_ec_payroll_calc (no Odoo required).

Run standalone::

    python3 l10n_ec_hr_payroll/tests/test_payroll_calc_pure.py

or as part of the module test suite in the container. Covers the legal
review 2026-12 additions: M8 cumulative YTD income-tax withholding, M7
Ecuadorian holiday calendar, CT arts. 185/188 termination figures and the
CT art. 71 vacation base.
"""
import os
import sys
import unittest
from datetime import date

try:
    from odoo.addons.l10n_ec_hr_payroll.models import l10n_ec_payroll_calc as calc
except ImportError:  # standalone execution
    sys.path.insert(
        0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "models")
    )
    import l10n_ec_payroll_calc as calc


class TestIncomeTaxYtd(unittest.TestCase):
    """M8 — cumulative YTD re-projection, not monthly×12."""

    @staticmethod
    def _flat_10(_base):
        return 2352.0  # flat annual tax for projection checks

    def test_projection_uses_ytd_not_monthly_times_12(self):
        # YTD: 3 months, $2,000/mo gross, $189/mo IESS; current = month 4.
        current = calc.income_tax_withholding_ytd(
            current_gross=2000.0,
            current_iess=189.0,
            ytd_gross_before=6000.0,
            ytd_iess_before=567.0,
            ytd_tax_withheld_before=0.0,
            months_elapsed=4,
            annual_tax_fn=lambda base: base * 0.10,
        )
        # Annual projection = (6000+2000+... wait: 8000/4*12 = 24,000;
        # taxable = 24,000 − 2,268 = 21,732 → annual 2,173.20
        # cumulative due = 2,173.20 × 4/12 = 724.40
        self.assertAlmostEqual(current, 724.40, places=2)

    def test_already_withheld_is_discounted(self):
        first = calc.income_tax_withholding_ytd(
            2000.0, 189.0, 0.0, 0.0, 0.0, 1, lambda base: base * 0.10
        )
        second = calc.income_tax_withholding_ytd(
            2000.0, 189.0, 2000.0, 189.0, first, 2, lambda base: base * 0.10
        )
        # With a constant income, each month withholds 1/12 of the annual tax.
        self.assertAlmostEqual(first, 181.10, places=2)
        self.assertAlmostEqual(second, first, places=2)

    def test_never_negative(self):
        value = calc.income_tax_withholding_ytd(
            100.0, 9.45, 1200.0, 113.4, 9999.0, 3, lambda base: base * 0.10
        )
        self.assertEqual(value, 0.0)

    def test_rebate_reduces_withholding(self):
        without = calc.income_tax_withholding_ytd(
            2000.0, 189.0, 0.0, 0.0, 0.0, 1, lambda base: base * 0.10
        )
        with_rebate = calc.income_tax_withholding_ytd(
            2000.0, 189.0, 0.0, 0.0, 0.0, 1, lambda base: base * 0.10,
            rebate=100.0,
        )
        self.assertAlmostEqual(with_rebate, without - 100.0 / 12.0, places=2)

    def test_invalid_months(self):
        with self.assertRaises(ValueError):
            calc.income_tax_withholding_ytd(1, 1, 0, 0, 0, 0, lambda b: 0.0)


class TestHolidayCalendar(unittest.TestCase):
    """M7 — Easter-based official Ecuadorian holidays."""

    def test_easter_2026(self):
        self.assertEqual(calc.easter_sunday(2026), date(2026, 4, 5))

    def test_holidays_2026(self):
        holidays = calc.ec_holidays(2026)
        for expected in (
            date(2026, 1, 1),    # Año Nuevo
            date(2026, 2, 16),   # Carnaval lunes
            date(2026, 2, 17),   # Carnaval martes
            date(2026, 4, 3),    # Viernes Santo
            date(2026, 4, 5),    # Resurrección
            date(2026, 5, 1),    # Día del Trabajo
            date(2026, 5, 24),   # Pichincha
            date(2026, 8, 10),   # Primer Grito
            date(2026, 10, 9),   # Guayaquil
            date(2026, 11, 2),   # Difuntos
            date(2026, 11, 3),   # Cuenca
            date(2026, 12, 25),  # Navidad
        ):
            self.assertIn(expected, holidays)
        self.assertEqual(len(holidays), 12)


class TestTerminationFigures(unittest.TestCase):
    """CT arts. 185/188 — replaces the fabricated cesantía schedule."""

    def test_bonificacion_desahucio(self):
        # 25% of last monthly wage per FULL year of service (art. 185).
        self.assertEqual(calc.bonificacion_desahucio(800.0, 7), 1400.0)
        self.assertEqual(calc.bonificacion_desahucio(800.0, 7.9), 1400.0)
        self.assertEqual(calc.bonificacion_desahucio(800.0, 0), 0.0)

    def test_indemnizacion_art188(self):
        # Up to 3 years → 3 remunerations.
        self.assertEqual(calc.indemnizacion_despido_intempestivo(800, 0.5), 2400.0)
        self.assertEqual(calc.indemnizacion_despido_intempestivo(800, 3), 2400.0)
        # Beyond 3 years → 1 remuneration per year (fraction = full year).
        self.assertEqual(calc.indemnizacion_despido_intempestivo(800, 4), 3200.0)
        self.assertEqual(calc.indemnizacion_despido_intempestivo(800, 4.5), 4000.0)
        # Cap: 25 remunerations.
        self.assertEqual(calc.indemnizacion_despido_intempestivo(800, 30), 20000.0)

    def test_bonificacion_fraction_year_ignored(self):
        # Art. 185: only COMPLETED years count ("por cada uno de los años
        # de servicio prestados").
        self.assertEqual(calc.bonificacion_desahucio(1000.0, 3.99), 750.0)

    def test_indemnizacion_fraction_year_rounds_up(self):
        # Art. 188: "La fracción de un año se considerará como año completo."
        self.assertEqual(
            calc.indemnizacion_despido_intempestivo(1000.0, 3.01), 4000.0
        )
        self.assertEqual(
            calc.indemnizacion_despido_intempestivo(1000.0, 25.5), 25000.0
        )


class TestVacationPayBase(unittest.TestCase):
    """CT art. 71 — 1/24 of ALL perceived (m3)."""

    def test_legacy_call_unchanged(self):
        # CT Art. 71: monthly/30 per day (15-day period = 1/24 annual)
        self.assertEqual(calc.vacaciones_pay(480.0, 10), 160.0)

    def test_perceived_year_includes_overtime(self):
        # Wage 480 + 1,200 perceived in accessories → base rises.
        # CT Art. 71: perceived_year / 360 per day (1/24 for 15 days).
        total = calc.vacaciones_pay(480.0, 10, perceived_year=480.0 * 12 + 1200.0)
        self.assertAlmostEqual(total, 193.33, places=2)

    def test_negative_inputs(self):
        with self.assertRaises(ValueError):
            calc.vacaciones_pay(480.0, -1)
        with self.assertRaises(ValueError):
            calc.vacaciones_pay(480.0, 10, perceived_year=-1.0)


class TestNoContributionCeiling(unittest.TestCase):
    """M6/m4 convergence — no fabricated caps may come back (LSS art. 11)."""

    def test_iess_ceiling_helper_removed(self):
        self.assertFalse(hasattr(calc, "iess_ceiling"))

    def test_fondos_reserva_has_no_ceiling_param(self):
        import inspect

        params = inspect.signature(calc.fondos_reserva_amount).parameters
        self.assertNotIn("ceiling", params)

    def test_contributions_have_no_ceiling_param(self):
        import inspect

        params = inspect.signature(calc.iess_contributions).parameters
        self.assertNotIn("ceiling", params)


if __name__ == "__main__":
    unittest.main(verbosity=2)
