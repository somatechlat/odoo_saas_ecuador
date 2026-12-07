# -*- coding: utf-8 -*-
"""M7 — attendance overtime engine, corrected legal behavior.

CT art. 55:
* hours beyond the contract's daily schedule on Monday–Saturday are
  *suplementarias* (+50%) — ordinary Saturday hours are NOT +100%;
* every hour worked on Sunday or an Ecuadorian holiday is
  *extraordinaria* (+100%);
* caps: 4 h suplementarias+extraordinarias per 24 h day, 12 h per week,
  enforced at assignment;
* manual overrides are preserved (the engine only runs on create and on
  the explicit action);
* the weekday/holiday test uses the user's timezone (Odoo stores UTC).
"""
from datetime import datetime

from odoo.exceptions import ValidationError
from odoo.tests.common import TransactionCase


class TestOvertimeFromAttendance(TransactionCase):

    def setUp(self):
        super().setUp()
        self.employee = self.env["hr.employee"].create({"name": "Test Worker"})
        self.contract = self.env["hr.contract"].create(
            {
                "name": "Test Contract",
                "employee_id": self.employee.id,
                "wage": 500.0,
                "date_start": "2025-01-01",
                "state": "open",
            }
        )
        self.payslip_model = self.env["l10n_ec.payslip"]
        self.attendance_model = self.env["hr.attendance"]

    def _attendance(self, check_in, check_out):
        return self.attendance_model.create(
            {
                "employee_id": self.employee.id,
                "check_in": check_in,
                "check_out": check_out,
            }
        )

    def _payslip(self, **vals):
        values = {
            "employee_id": self.employee.id,
            "contract_id": self.contract.id,
            "date_start": "2026-01-01",
            "date_end": "2026-01-31",
        }
        values.update(vals)
        return self.payslip_model.create(values)

    def test_weekday_excess_is_suplementaria(self):
        """Monday 10 h → 2 h suplementarias (+50%), 0 extraordinarias."""
        # 2026-01-05 is a Monday.
        self._attendance(
            datetime(2026, 1, 5, 8, 0), datetime(2026, 1, 5, 18, 0)
        )
        payslip = self._payslip()
        self.assertAlmostEqual(payslip.overtime_hours, 2.0)
        self.assertAlmostEqual(payslip.supplementary_hours, 0.0)

    def test_saturday_all_hours_extraordinaria(self):
        """CT art. 55(4): Saturday work is +100% extraordinaria.

        Art. 55(4): 'El trabajo que se ejecutare el sábado o el domingo
        deberá ser pagado con el ciento por ciento de recargo.'
        Saturday 10 h → 10 h extraordinarias (+100%), 0 suplementarias.
        """
        # 2026-01-10 is a Saturday.
        self._attendance(
            datetime(2026, 1, 10, 8, 0), datetime(2026, 1, 10, 18, 0)
        )
        payslip = self._payslip()
        self.assertAlmostEqual(payslip.overtime_hours, 10.0)
        self.assertAlmostEqual(payslip.supplementary_hours, 0.0)

        # Saturday below the schedule still counts as extraordinaria.
        self.attendance_model.search([]).unlink()
        self._attendance(
            datetime(2026, 1, 10, 9, 0), datetime(2026, 1, 10, 13, 0)
        )
        payslip2 = self._payslip()
        self.assertAlmostEqual(payslip2.overtime_hours, 4.0)
        self.assertAlmostEqual(payslip2.supplementary_hours, 0.0)

    def test_sunday_all_hours_extraordinaria(self):
        """Sunday work → 100% extraordinaria for every hour."""
        # 2026-01-04 is a Sunday.
        self._attendance(
            datetime(2026, 1, 4, 9, 0), datetime(2026, 1, 4, 12, 0)
        )
        payslip = self._payslip()
        self.assertAlmostEqual(payslip.overtime_hours, 0.0)
        self.assertAlmostEqual(payslip.supplementary_hours, 3.0)

    def test_holiday_all_hours_extraordinaria(self):
        """Ecuadorian holiday work → 100% extraordinaria."""
        # 2026-01-01 Año Nuevo (data/l10n_ec_holiday_data.xml).
        self._attendance(
            datetime(2026, 1, 1, 9, 0), datetime(2026, 1, 1, 12, 0)
        )
        payslip = self._payslip()
        self.assertAlmostEqual(payslip.supplementary_hours, 3.0)
        self.assertAlmostEqual(payslip.overtime_hours, 0.0)

    def test_timezone_aware_weekday(self):
        """UTC timestamps are classified on the Ecuadorian calendar day.

        2026-01-11 01:30–04:30 UTC is Sunday in UTC but Saturday 20:30–23:30
        in America/Guayaquil: below the 8 h Saturday schedule it produces NO
        overtime, while naive UTC classification would bill 3 h +100%.
        """
        self.env.user.tz = "America/Guayaquil"
        self._attendance(
            datetime(2026, 1, 11, 1, 30), datetime(2026, 1, 11, 4, 30)
        )
        payslip = self.payslip_model.with_context(
            tz="America/Guayaquil"
        ).create(
            {
                "employee_id": self.employee.id,
                "contract_id": self.contract.id,
                "date_start": "2026-01-01",
                "date_end": "2026-01-31",
            }
        )
        self.assertAlmostEqual(payslip.overtime_hours, 0.0)
        self.assertAlmostEqual(payslip.supplementary_hours, 0.0)

    def test_split_shifts_aggregated_per_day(self):
        """Two attendance records on one day share ONE daily schedule."""
        self._attendance(
            datetime(2026, 1, 5, 8, 0), datetime(2026, 1, 5, 13, 0)
        )  # 5 h
        self._attendance(
            datetime(2026, 1, 5, 14, 0), datetime(2026, 1, 5, 19, 0)
        )  # 5 h → 10 h total → 2 h excess
        payslip = self._payslip()
        self.assertAlmostEqual(payslip.overtime_hours, 2.0)

    def test_contract_daily_schedule_used(self):
        """Excess is measured against the contract's resource calendar."""
        calendar = self.env["resource.calendar"].create({"name": "6h day"})
        calendar.hours_per_day = 6.0
        self.contract.resource_calendar_id = calendar
        # Monday 8 h → 2 h above the 6 h schedule.
        self._attendance(
            datetime(2026, 1, 5, 8, 0), datetime(2026, 1, 5, 16, 0)
        )
        payslip = self._payslip()
        self.assertAlmostEqual(payslip.overtime_hours, 2.0)

    def test_manual_override_preserved(self):
        """Manual hours are never overwritten; the explicit action wins."""
        self._attendance(
            datetime(2026, 1, 5, 8, 0), datetime(2026, 1, 5, 18, 0)
        )
        # Explicit hours at creation = manual override.
        payslip = self._payslip(overtime_hours=1.5, supplementary_hours=0.5)
        self.assertTrue(payslip.overtime_manual)
        self.assertAlmostEqual(payslip.overtime_hours, 1.5)
        self.assertAlmostEqual(payslip.supplementary_hours, 0.5)

        # Editing by hand also flags the record.
        payslip2 = self._payslip()
        payslip2.write({"overtime_hours": 0.75})
        self.assertTrue(payslip2.overtime_manual)

        # The explicit action recomputes and clears the flag.
        payslip.action_compute_overtime_from_attendance()
        self.assertFalse(payslip.overtime_manual)
        self.assertAlmostEqual(payslip.overtime_hours, 2.0)

    def test_overtime_pay_recargo_amounts(self):
        """+50% suplementaria on wage/240 (CT art. 55): 2 h → $6.25."""
        self._attendance(
            datetime(2026, 1, 5, 8, 0), datetime(2026, 1, 5, 18, 0)
        )
        payslip = self._payslip()
        self.assertAlmostEqual(payslip.total_income, 500.0 + 6.25, places=2)

    def test_daily_cap_enforced_at_assignment(self):
        """CT art. 55: 6 h excess in one day (> 4 h) must be rejected."""
        self._attendance(
            datetime(2026, 1, 5, 6, 0), datetime(2026, 1, 5, 20, 0)
        )  # 14 h → 6 h excess
        with self.assertRaises(ValidationError):
            self._payslip()

    def test_weekly_cap_enforced_at_assignment(self):
        """CT art. 55: 14 h in one week (> 12 h) rejected.

        Mon–Thu with 3.5 h excess each: every day respects the 4 h daily
        cap, but the week exceeds 12 h.
        """
        for day in (5, 6, 7, 8):  # Mon–Thu 2026-01-05..08
            self._attendance(
                datetime(2026, 1, day, 6, 30), datetime(2026, 1, day, 18, 0)
            )  # 11.5 h → 3.5 h excess each day
        with self.assertRaises(ValidationError):
            self._payslip()
