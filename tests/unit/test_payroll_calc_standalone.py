# -*- coding: utf-8 -*-
"""
Unit Tests: Ecuador payroll pure calculation library
====================================================

PURE PYTHON (stdlib `unittest` only) — no Odoo runtime required, because
``l10n_ec_hr_payroll/models/l10n_ec_payroll_calc.py`` is deliberately
importable standalone.

Run directly:
    python3 tests/unit/test_payroll_calc_standalone.py
or via pytest from the repo root:
    python3 -m pytest tests/unit/test_payroll_calc_standalone.py

Covers every legal schedule encoded in the calc library:
* IESS contributions (9.45% / 11.15% + 0.5% SECAP + 0.5% IECE) on the FULL
  remuneration (LSS art. 11 — NO contribution ceiling; the 25xSBU cap was
  fabricated and removed in the 2026-12 legal convergence review)
* Overtime hour rate and recargos (50/100/25) + art. 55 caps (4h/day, 12h/week)
* Deduction caps (30% BIESS quota, pensiones alimenticias exempt)
* Termination figures CT arts. 185/188 (bonificación desahucio 25%/year;
  indemnización 3≤3yr, 1/year >3yr, cap 25, fraction = full year). The
  fabricated "auxilio de cesantía" schedule was deleted (2026-12 sweep);
  CT art. 192 ("cambio de ocupación") is NOT a severance formula.
* Décimo 13 / 14 formulas, regional period + deadline (KB §2-4)
* Fondos de reserva 8.33% gated at 13 months
* Vacation pay / accrued days (art. 69, cap 30 days)
* Account code maps for journal-entry posting
"""
import os
import sys
import unittest
from datetime import date

# Make the pure calc library importable without Odoo.
_REPO_ROOT = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)
_CALC_DIR = os.path.join(_REPO_ROOT, "l10n_ec_hr_payroll", "models")
if _CALC_DIR not in sys.path:
    sys.path.insert(0, _CALC_DIR)

import l10n_ec_payroll_calc as calc  # noqa: E402

SBU_2026 = 482.0


class TestIESS(unittest.TestCase):
    """IESS rates on the FULL remuneration (LSS art. 11 — no ceiling).

    Legal convergence 2026-12: Ecuadorian law has NO contribution ceiling;
    the former "25xSBU" cap was fabricated (Argentine "remuneración máxima
    aportable" concept). Contributions apply to all of the remuneration.
    """

    def test_no_contribution_ceiling_exists(self):
        # The fabricated iess_ceiling() helper must not come back.
        self.assertFalse(hasattr(calc, "iess_ceiling"))

    def test_contributions_rejects_bad_input(self):
        with self.assertRaises(ValueError):
            calc.iess_contributions(-1.0, 9.45, 11.15)
        with self.assertRaises(ValueError):
            calc.iess_contributions(1000.0, -9.45, 11.15)

    def test_contributions_full_remuneration(self):
        res = calc.iess_contributions(
            gross_income=1000.0,
            personal_pct=9.45,
            patronal_pct=11.15,
            secap_pct=0.5,
            iece_pct=0.5,
        )
        self.assertEqual(res["base"], 1000.0)
        self.assertEqual(res["personal"], 94.50)
        self.assertEqual(res["patronal"], 111.50)
        self.assertEqual(res["secap"], 5.00)
        self.assertEqual(res["iece"], 5.00)
        # employer total = 11.15 + 0.5 + 0.5 = 12.15%
        self.assertEqual(res["employer_total"], 121.50)
        self.assertEqual(res["total_to_iess"], 216.00)

    def test_high_income_not_capped(self):
        # 20,000 gross: the FULL amount is aportable (LSS art. 11).
        res = calc.iess_contributions(
            gross_income=20000.0,
            personal_pct=9.45,
            patronal_pct=11.15,
            secap_pct=0.5,
            iece_pct=0.5,
        )
        self.assertEqual(res["base"], 20000.0)
        self.assertEqual(res["personal"], 1890.00)  # 20000 × 9.45%
        self.assertEqual(res["employer_total"], 2430.00)  # 20000 × 12.15%

    def test_contributions_rejects_negative_rates(self):
        with self.assertRaises(ValueError):
            calc.iess_contributions(1000.0, 9.45, -11.15)


class TestOvertime(unittest.TestCase):
    """Hour rate = wage/240; recargos 50/100/25 (KB_MINISTERIO_TRABAJO §6)."""

    def test_hour_rate(self):
        self.assertAlmostEqual(calc.hour_rate(482.0), 2.0083, places=4)
        self.assertAlmostEqual(calc.hour_rate(1000.0), 1000.0 / 240.0)

    def test_overtime_amount_recargos(self):
        # 2h suplementaria (+50%) on SBU: 2 × 2.0083 × 1.5 = 6.025 → 6.03
        self.assertEqual(calc.overtime_amount(2.0, 482.0, 50), 6.03)
        # 2h extraordinaria (+100%)
        self.assertEqual(calc.overtime_amount(2.0, 482.0, 100), 8.03)
        # 2h nocturna (+25%)
        self.assertEqual(calc.overtime_amount(2.0, 482.0, 25), 5.02)

    def test_negative_hours_rejected(self):
        with self.assertRaises(ValueError):
            calc.overtime_amount(-1.0, 482.0, 50)

    def test_daily_cap(self):
        self.assertIsNone(calc.check_daily_overtime(4.0))
        msg = calc.check_daily_overtime(5.0)
        self.assertIn("art. 55", msg)

    def test_weekly_cap(self):
        self.assertIsNone(calc.check_weekly_overtime(12.0))
        msg = calc.check_weekly_overtime(13.0)
        self.assertIn("12 horas", msg)

    def test_period_caps_prorated(self):
        # 30 days, 60 hours → 2h/day avg, 14h/week equiv → weekly violation
        msg = calc.check_overtime_caps(60.0, 30)
        self.assertIsNotNone(msg)
        self.assertIn("Promedio semanal", msg)
        # compliant case: 40h over 30 days = 1.33h/day, 9.33h/week
        self.assertIsNone(calc.check_overtime_caps(40.0, 30))
        # zero/negative hours → no violation
        self.assertIsNone(calc.check_overtime_caps(0.0, 30))


class TestDeductionCaps(unittest.TestCase):
    """30% / 30% of the liquid salary (BIESS Manual de Crédito)."""

    def test_within_caps(self):
        self.assertEqual(
            calc.check_deduction_caps(
                liquid_salary=1000.0,
                total_deductions=300.0,
                credit_deductions=300.00,  # exactly at the 30% cap
            ),
            [],
        )

    def test_over_30_percent(self):
        violations = calc.check_deduction_caps(
            liquid_salary=1000.0,
            total_deductions=350.0,
            credit_deductions=0.0,
        )
        self.assertEqual(len(violations), 1)
        self.assertIn("30.00%", violations[0])

    def test_over_30_credit(self):
        violations = calc.check_deduction_caps(
            liquid_salary=1000.0,
            total_deductions=350.0,
            credit_deductions=350.0,
        )
        self.assertGreaterEqual(len(violations), 1)
        self.assertIn("30.00%", violations[0])

    def test_pension_exempt_from_cap(self):
        # 500 total deductions but 200 is pension alimenticia → countable 300
        self.assertEqual(
            calc.check_deduction_caps(
                liquid_salary=1000.0,
                total_deductions=500.0,
                credit_deductions=0.0,
                priority_deductions=200.0,
            ),
            [],
        )

    def test_both_caps_violated(self):
        violations = calc.check_deduction_caps(
            liquid_salary=1000.0,
            total_deductions=500.0,
            credit_deductions=500.0,
        )
        self.assertEqual(len(violations), 2)

    def test_zero_liquid_salary_no_violation(self):
        self.assertEqual(
            calc.check_deduction_caps(0.0, 100.0, 100.0), []
        )


class TestTerminationFigures(unittest.TestCase):
    """CT arts. 185 / 188 — real termination figures.

    The fabricated "auxilio de cesantía" schedule (CESANTIA_SCHEDULE,
    110%/120% by service bands) was DELETED in the 2026-12 foreign-law
    sweep: it never existed in Ecuadorian law. CT art. 192 is "cambio de
    ocupación", not a severance formula.
    """

    def test_bonificacion_desahucio_art_185(self):
        # 25% of the last monthly wage per COMPLETED year of service;
        # fractions of a year do not count.
        self.assertEqual(calc.bonificacion_desahucio(800.0, 0), 0.0)
        self.assertEqual(calc.bonificacion_desahucio(800.0, 7), 1400.0)
        self.assertEqual(calc.bonificacion_desahucio(800.0, 7.9), 1400.0)
        with self.assertRaises(ValueError):
            calc.bonificacion_desahucio(-1.0, 3)

    def test_indemnizacion_art_188(self):
        # Up to 3 years → 3 remunerations; beyond 3 → 1 per year
        # (fraction of year = full year).
        self.assertEqual(calc.indemnizacion_despido_intempestivo(800, 0.5), 2400.0)
        self.assertEqual(calc.indemnizacion_despido_intempestivo(800, 3), 2400.0)
        self.assertEqual(calc.indemnizacion_despido_intempestivo(800, 4), 3200.0)
        self.assertEqual(calc.indemnizacion_despido_intempestivo(800, 4.5), 4000.0)
        self.assertEqual(calc.indemnizacion_despido_intempestivo(800, 0), 0.0)

    def test_indemnizacion_cap_25_remuneraciones(self):
        self.assertEqual(calc.indemnizacion_despido_intempestivo(800, 30), 20000.0)
        with self.assertRaises(ValueError):
            calc.indemnizacion_despido_intempestivo(-1.0, 3)


class TestDecimos(unittest.TestCase):
    """KB_LABOR_SBU_DECIMOS §2-4."""

    def test_decimo_13(self):
        self.assertEqual(calc.decimo_tercero_proporcional(1000.0), 83.33)
        with self.assertRaises(ValueError):
            calc.decimo_tercero_proporcional(1000.0, divisor=0)

    def test_decimo_14_kb_example(self):
        # KB §3.4: $482/360 × 150 días = $200.83
        self.assertEqual(calc.decimo_cuarto_proporcional(SBU_2026, 150), 200.83)

    def test_decimo_14_full_year(self):
        # Full year (360 days divisor): one SBU
        self.assertEqual(calc.decimo_cuarto_proporcional(SBU_2026, 360), 482.00)

    def test_region_normalization(self):
        self.assertEqual(calc.normalize_decimo_cuarto_region("Guayas"), "costa")
        self.assertEqual(calc.normalize_decimo_cuarto_region("Manabí"), "costa")
        self.assertEqual(
            calc.normalize_decimo_cuarto_region("Galápagos"), "costa"
        )
        self.assertEqual(calc.normalize_decimo_cuarto_region("Pichincha"), "sierra")
        self.assertEqual(calc.normalize_decimo_cuarto_region("Loja"), "sierra")
        self.assertEqual(calc.normalize_decimo_cuarto_region("Zona 5"), "sierra")
        self.assertEqual(calc.normalize_decimo_cuarto_region(""), "sierra")
        self.assertEqual(calc.normalize_decimo_cuarto_region(None), "sierra")

    def test_deadlines_kb_31(self):
        # Costa/Galápagos → 15 marzo; Sierra/Amazonía → 15 agosto.
        # (The old SUT wizard comment said "Sept 15" — wrong.)
        self.assertEqual(
            calc.decimo_cuarto_deadline(2026, "costa"), date(2026, 3, 15)
        )
        self.assertEqual(
            calc.decimo_cuarto_deadline(2026, "sierra"), date(2026, 8, 15)
        )

    def test_periods_kb_32(self):
        start, end = calc.decimo_cuarto_period(2026, "costa")
        self.assertEqual((start, end), (date(2025, 3, 1), date(2026, 2, 28)))
        start, end = calc.decimo_cuarto_period(2028, "costa")  # leap year
        self.assertEqual((start, end), (date(2027, 3, 1), date(2028, 2, 29)))
        start, end = calc.decimo_cuarto_period(2026, "sierra")
        self.assertEqual((start, end), (date(2025, 8, 1), date(2026, 7, 31)))

    def test_days_inclusive(self):
        self.assertEqual(calc.days_inclusive(date(2026, 1, 1), date(2026, 1, 1)), 1)
        self.assertEqual(calc.days_inclusive(date(2026, 1, 1), date(2026, 1, 31)), 31)
        self.assertEqual(calc.days_inclusive(date(2026, 2, 1), date(2026, 1, 1)), 0)


class TestFondosReserva(unittest.TestCase):
    """8.33% after 13 months, via IESS planilla (KB_FONDOS_RESERVA §2-3)."""

    def test_not_eligible_before_13_months(self):
        self.assertEqual(
            calc.fondos_reserva_amount(1000.0, 8.33, months_of_service=12), 0.0
        )

    def test_eligible_from_13_months(self):
        self.assertEqual(
            calc.fondos_reserva_amount(1000.0, 8.33, months_of_service=13), 83.30
        )

    def test_no_ceiling_full_remuneration(self):
        # 20,000 gross → 8.33% of the FULL remuneration = 1666.00
        # (LSS art. 11: no contribution ceiling exists).
        self.assertEqual(
            calc.fondos_reserva_amount(20000.0, 8.33, months_of_service=24),
            1666.00,
        )


class TestVacaciones(unittest.TestCase):
    """CT art. 69: 15 days base, +1/year after year 5, cap 30."""

    def test_pay_formula(self):
        # CT Art. 71: 1/24 of annual for 15 days → monthly/30 per day
        self.assertEqual(calc.vacaciones_pay(480.0, 10), 160.00)

    def test_pay_rejects_negative(self):
        with self.assertRaises(ValueError):
            calc.vacaciones_pay(480.0, -1)

    def test_accrued_days_base(self):
        # 12 months, <5 years → 15 days
        self.assertEqual(calc.vacaciones_accrued_days(12, 3), 15.0)
        # 6 months → 7.5 days
        self.assertEqual(calc.vacaciones_accrued_days(6, 0), 7.5)

    def test_accrued_days_seniority_boundary_art_69(self):
        # CT art. 69 (verbatim): "+1 day for each EXCEEDING year" granted
        # to workers with MORE than five years ("por más de cinco años ...
        # por cada uno de los años excedentes").  5 completed years = 15
        # days; the FIRST extra day is earned with the 6th completed year.
        self.assertEqual(calc.vacaciones_seniority_days(5), 0.0)
        self.assertEqual(calc.vacaciones_seniority_days(6), 1.0)
        self.assertEqual(calc.vacaciones_accrued_days(12, 5), 15.0)
        self.assertEqual(calc.vacaciones_accrued_days(12, 6), 16.0)
        # The extra is capped at +15 (total 30) — art. 69 last paragraph.
        self.assertEqual(calc.vacaciones_seniority_days(20), 15.0)

    def test_accrued_days_seniority_cap(self):
        # 10 years → +5 days (capped at +15)
        self.assertEqual(calc.vacaciones_accrued_days(12, 10), 20.0)
        # 30 years → +15 (cap) → total 30
        self.assertEqual(calc.vacaciones_accrued_days(12, 30), 30.0)
        # 60 years → still capped at 30
        self.assertEqual(calc.vacaciones_accrued_days(12, 60), 30.0)

    def test_service_time(self):
        self.assertEqual(
            calc.months_of_service(date(2024, 1, 15), date(2026, 1, 14)), 23
        )
        self.assertEqual(
            calc.months_of_service(date(2024, 1, 15), date(2026, 1, 15)), 24
        )
        self.assertEqual(
            calc.years_of_service(date(2020, 1, 1), date(2026, 6, 1)), 6
        )
        self.assertEqual(calc.months_of_service(None, date(2026, 1, 1)), 0)


class TestVacacionesAging(unittest.TestCase):
    """CT art. 75 (3-period accumulation cap) + art. 74 (100% surcharge)."""

    def test_accumulation_cap_constant(self):
        # CT art. 75: accumulation limited to 3 periods.
        self.assertEqual(calc.VACATION_MAX_ACCUMULATION_YEARS, 3)

    def test_surcharge_constant(self):
        # CT art. 74: "recargo del cien por ciento" → ×2.
        self.assertEqual(calc.VACATION_AGED_SURCHARGE_MULT, 2.0)

    def test_aged_days_pay_double(self):
        # 10 days, 4 of them aged past the art. 75 limit → 6 at 1× + 4 at 2×.
        self.assertEqual(
            calc.vacaciones_pay(480.0, 10, aged_days=4), 224.00
        )
        # Same with the art. 71 perceived base: 6,960/360 × (6 + 8).
        self.assertEqual(
            calc.vacaciones_pay(
                480.0, 10, perceived_year=480.0 * 12 + 1200.0, aged_days=4
            ),
            270.67,
        )

    def test_all_days_aged_pay_double(self):
        self.assertEqual(
            calc.vacaciones_pay(480.0, 10, aged_days=10), 320.00
        )

    def test_fresh_days_unchanged(self):
        self.assertEqual(
            calc.vacaciones_pay(480.0, 10, aged_days=0), 160.00
        )

    def test_aged_days_validated(self):
        with self.assertRaises(ValueError):
            calc.vacaciones_pay(480.0, 10, aged_days=11)
        with self.assertRaises(ValueError):
            calc.vacaciones_pay(480.0, 10, aged_days=-1)


class TestUtilidadesCap(unittest.TestCase):
    """CT art. 97.1: individual participation capped at 24 SBU."""

    def test_cap_constant(self):
        self.assertEqual(calc.UTILIDADES_MAX_SBU, 24.0)

    def test_cap_amount(self):
        self.assertEqual(calc.utilidades_individual_cap(482.0), 11568.0)

    def test_cap_rejects_negative(self):
        with self.assertRaises(ValueError):
            calc.utilidades_individual_cap(-1.0)
        with self.assertRaises(ValueError):
            calc.utilidades_individual_cap(482.0, max_sbu_multiple=-2.0)


class TestAddMonths(unittest.TestCase):
    """Calendar-month arithmetic used by the fondos de reserva window."""

    def test_add_year(self):
        self.assertEqual(
            calc.add_months(date(2020, 1, 1), 12), date(2021, 1, 1)
        )
        self.assertEqual(
            calc.add_months(date(2020, 6, 30), 12), date(2021, 6, 30)
        )

    def test_day_clamped_to_month_length(self):
        # Jan 31 + 1 month → Feb 29 (2020 is a leap year).
        self.assertEqual(
            calc.add_months(date(2020, 1, 31), 1), date(2020, 2, 29)
        )
        # Jan 31 + 1 month in a non-leap year → Feb 28.
        self.assertEqual(
            calc.add_months(date(2021, 1, 31), 1), date(2021, 2, 28)
        )

    def test_cross_year_boundaries(self):
        self.assertEqual(
            calc.add_months(date(2020, 11, 15), 3), date(2021, 2, 15)
        )
        self.assertEqual(
            calc.add_months(date(2020, 2, 29), -2), date(2019, 12, 29)
        )

    def test_rejects_missing_date(self):
        with self.assertRaises(ValueError):
            calc.add_months(None, 12)


class TestAccountMaps(unittest.TestCase):
    """Account code candidates used by the payslip journal posting."""

    def test_aporte_personal_codes(self):
        self.assertEqual(
            calc.APORTE_PERSONAL_ACCOUNT_CODES,
            calc.ACCOUNT_CODES["iess_aporte_personal"],
        )
        self.assertIn("2010301", calc.APORTE_PERSONAL_ACCOUNT_CODES)

    def test_every_key_has_name_pattern(self):
        for key in calc.ACCOUNT_CODES:
            self.assertIn(key, calc.ACCOUNT_NAME_PATTERNS, key)

    def test_loaded_chart_codes_present(self):
        # 6-digit codes from l10n_ec_base/models/template_ec.py
        for key, expected in (
            ("iess_aporte_personal", "2010301"),
            ("iess_aporte_patronal", "2010302"),
            ("iess_fondos_reserva", "2010306"),
            ("gasto_sueldos", "5020101"),
        ):
            self.assertEqual(calc.ACCOUNT_CODES[key][0], expected, key)


class TestCitation(unittest.TestCase):
    """The SBU resolution must be cited consistently repo-wide (MDT-2025-195)."""

    def test_payroll_data_cites_mdt_2025_195(self):
        data_file = os.path.join(
            _REPO_ROOT,
            "l10n_ec_hr_payroll",
            "data",
            "l10n_ec_payroll_data.xml",
        )
        with open(data_file, encoding="utf-8") as fh:
            content = fh.read()
        self.assertIn(
            "MDT-2025-195",
            content,
            "SBU param must cite MDT-2025-195 (repo-wide consensus)",
        )
        self.assertNotIn(
            "MDT-2025-227",
            content,
            "Stale MDT-2025-227 citation must be gone",
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
