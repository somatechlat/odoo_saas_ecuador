# -*- coding: utf-8 -*-
"""Tests for Ecuadorian leave types (licencias y permisos).

Legal base verified:
  * CT Art. 45: paid personal leave (marriage=3, death=3, illness=15 days)
  * CT Art. 46: unpaid leave (no pay, reduces days_worked)
  * LSS Art. 42-44: IESS subsidio (75% from day 4 sickness; 75% from day 1 work accident)
  * CT Art. 152: maternity 12 weeks, paternity 15 days
  * LSS Art. 43: medical certificate mandatory
"""
from odoo.tests import TransactionCase
from odoo.exceptions import ValidationError


class TestECLeaveType(TransactionCase):
    """Test leave type classification and payroll rules."""

    def setUp(self):
        super().setUp()
        self.leave_type_model = self.env["hr.leave.type"]
        self.employee_model = self.env["hr.employee"]

        self.employee = self.employee_model.create({
            "name": "Test Employee EC",
        })

        # Create contract with wage
        self.contract = self.env["hr.contract"].create({
            "name": "Test Contract",
            "employee_id": self.employee.id,
            "wage": 900.0,
            "date_start": "2025-01-01",
        })
        self.employee.contract_id = self.contract.id

    def _create_leave_type(self, category, **kwargs):
        vals = {
            "name": "Test %s" % category,
            "l10n_ec_leave_category": category,
        }
        vals.update(kwargs)
        return self.leave_type_model.create(vals)

    # --- Classification tests ---

    def test_01_paid_personal_category(self):
        """Art. 45: paid personal leave — paid, counts as worked, no IESS."""
        lt = self._create_leave_type("paid_personal")
        self.assertTrue(lt.l10n_ec_is_paid)
        self.assertTrue(lt.l10n_ec_counts_as_worked)
        self.assertFalse(lt.l10n_ec_iess_subsidy)
        self.assertFalse(lt.l10n_ec_job_protection)

    def test_02_unpaid_category(self):
        """Art. 46: unpaid leave — no pay, doesn't count as worked."""
        lt = self._create_leave_type("unpaid_personal")
        self.assertFalse(lt.l10n_ec_is_paid)
        self.assertFalse(lt.l10n_ec_counts_as_worked)
        self.assertFalse(lt.l10n_ec_iess_subsidy)

    def test_03_sick_leave_category(self):
        """LSS Art. 42: sick leave — IESS subsidio, job protection."""
        lt = self._create_leave_type(
            "sick_leave", l10n_ec_requires_certificate=True
        )
        self.assertTrue(lt.l10n_ec_is_paid)
        self.assertFalse(lt.l10n_ec_counts_as_worked)
        self.assertTrue(lt.l10n_ec_iess_subsidy)
        self.assertTrue(lt.l10n_ec_job_protection)

    def test_04_maternity_category(self):
        """Art. 152: maternity — paid, counts as worked, IESS, protection."""
        lt = self._create_leave_type("maternity")
        self.assertTrue(lt.l10n_ec_is_paid)
        self.assertTrue(lt.l10n_ec_counts_as_worked)
        self.assertTrue(lt.l10n_ec_iess_subsidy)
        self.assertTrue(lt.l10n_ec_job_protection)

    def test_05_paternity_category(self):
        """Art. 152: paternity 15 days — paid, no IESS subsidio."""
        lt = self._create_leave_type("paternity")
        self.assertTrue(lt.l10n_ec_is_paid)
        self.assertTrue(lt.l10n_ec_counts_as_worked)
        self.assertFalse(lt.l10n_ec_iess_subsidy)
        self.assertTrue(lt.l10n_ec_job_protection)

    def test_06_work_accident_category(self):
        """LSS Art. 42: work accident — IESS subsidio from day 1."""
        lt = self._create_leave_type(
            "work_accident", l10n_ec_requires_certificate=True
        )
        self.assertTrue(lt.l10n_ec_iess_subsidy)
        self.assertTrue(lt.l10n_ec_job_protection)

    def test_07_vacation_category(self):
        """Art. 69: vacation — paid, counts as worked."""
        lt = self._create_leave_type("vacation")
        self.assertTrue(lt.l10n_ec_is_paid)
        self.assertTrue(lt.l10n_ec_counts_as_worked)

    # --- Constraint tests ---

    def test_08_sick_leave_requires_certificate(self):
        """LSS Art. 43: sick leave without certificate → ValidationError."""
        with self.assertRaises(ValidationError):
            self._create_leave_type(
                "sick_leave", l10n_ec_requires_certificate=False
            )

    def test_09_work_accident_requires_certificate(self):
        """LSS Art. 43: work accident without certificate → ValidationError."""
        with self.assertRaises(ValidationError):
            self._create_leave_type(
                "work_accident", l10n_ec_requires_certificate=False
            )

    def test_10_paid_personal_no_cert_needed(self):
        """Art. 45: paid personal leave doesn't require certificate."""
        lt = self._create_leave_type("paid_personal")
        self.assertFalse(lt.l10n_ec_requires_certificate)

    # --- Max days tests ---

    def test_11_marriage_max_3_days(self):
        """Art. 45: marriage leave max 3 days."""
        lt = self._create_leave_type(
            "paid_personal", l10n_ec_max_days_per_year=3
        )
        self.assertEqual(lt.l10n_ec_max_days_per_year, 3)

    def test_12_paternity_max_15_days(self):
        """Art. 152: paternity leave 15 days."""
        lt = self._create_leave_type(
            "paternity", l10n_ec_max_days_per_year=15
        )
        self.assertEqual(lt.l10n_ec_max_days_per_year, 15)

    # --- Payroll impact tests ---

    def test_13_unpaid_leave_deduction(self):
        """Art. 46: unpaid leave generates salary deduction."""
        lt = self._create_leave_type("unpaid_personal")
        leave = self.env["hr.leave"].create({
            "employee_id": self.employee.id,
            "holiday_status_id": lt.id,
            "date_from": "2026-03-01 08:00:00",
            "date_to": "2026-03-05 17:00:00",
            "number_of_days": 5,
        })
        self.assertEqual(leave.l10n_ec_unpaid_days, 5.0)
        self.assertEqual(leave.l10n_ec_iess_subsidy_amount, 0.0)

    def test_14_paid_leave_no_deduction(self):
        """Art. 45: paid leave generates no deduction."""
        lt = self._create_leave_type("paid_personal")
        leave = self.env["hr.leave"].create({
            "employee_id": self.employee.id,
            "holiday_status_id": lt.id,
            "date_from": "2026-03-01 08:00:00",
            "date_to": "2026-03-03 17:00:00",
            "number_of_days": 3,
        })
        self.assertEqual(leave.l10n_ec_unpaid_days, 0.0)

    def test_15_sick_leave_iess_subsidy(self):
        """LSS Art. 43: sickness subsidio 75% from day 4.
        10 days sick → 7 subsidy days × 75% × daily wage (900/30=30).
        Expected: 30 × 0.75 × 7 = 157.50"""
        lt = self._create_leave_type(
            "sick_leave", l10n_ec_requires_certificate=True
        )
        leave = self.env["hr.leave"].create({
            "employee_id": self.employee.id,
            "holiday_status_id": lt.id,
            "date_from": "2026-03-01 08:00:00",
            "date_to": "2026-03-10 17:00:00",
            "number_of_days": 10,
            "l10n_ec_certificate_number": "CERT-001",
        })
        self.assertAlmostEqual(leave.l10n_ec_iess_subsidy_base, 30.0, places=2)
        self.assertAlmostEqual(
            leave.l10n_ec_iess_subsidy_amount, 157.50, places=2
        )

    def test_16_work_accident_subsidy_from_day_1(self):
        """LSS: work accident subsidio from day 1 (75%).
        5 days → 5 × 75% × 30 = 112.50"""
        lt = self._create_leave_type(
            "work_accident", l10n_ec_requires_certificate=True
        )
        leave = self.env["hr.leave"].create({
            "employee_id": self.employee.id,
            "holiday_status_id": lt.id,
            "date_from": "2026-03-01 08:00:00",
            "date_to": "2026-03-05 17:00:00",
            "number_of_days": 5,
            "l10n_ec_certificate_number": "CERT-002",
        })
        self.assertAlmostEqual(
            leave.l10n_ec_iess_subsidy_amount, 112.50, places=2
        )

    def test_17_sick_leave_3_days_no_subsidy(self):
        """LSS Art. 43: first 3 days of sickness have no IESS subsidio."""
        lt = self._create_leave_type(
            "sick_leave", l10n_ec_requires_certificate=True
        )
        leave = self.env["hr.leave"].create({
            "employee_id": self.employee.id,
            "holiday_status_id": lt.id,
            "date_from": "2026-03-01 08:00:00",
            "date_to": "2026-03-03 17:00:00",
            "number_of_days": 3,
            "l10n_ec_certificate_number": "CERT-003",
        })
        self.assertEqual(leave.l10n_ec_iess_subsidy_amount, 0.0)

    # --- Leave request constraints ---

    def test_18_leave_requires_certificate(self):
        """LSS Art. 43: leave without certificate raises error."""
        lt = self._create_leave_type(
            "sick_leave", l10n_ec_requires_certificate=True
        )
        with self.assertRaises(ValidationError):
            self.env["hr.leave"].create({
                "employee_id": self.employee.id,
                "holiday_status_id": lt.id,
                "date_from": "2026-03-01 08:00:00",
                "date_to": "2026-03-05 17:00:00",
                "number_of_days": 5,
            })

    def test_19_max_days_enforced(self):
        """Art. 45: marriage leave max 3 days — 5 days raises error."""
        lt = self._create_leave_type(
            "paid_personal", l10n_ec_max_days_per_year=3
        )
        with self.assertRaises(ValidationError):
            self.env["hr.leave"].create({
                "employee_id": self.employee.id,
                "holiday_status_id": lt.id,
                "date_from": "2026-03-01 08:00:00",
                "date_to": "2026-03-05 17:00:00",
                "number_of_days": 5,
            })

    def test_20_paternity_within_limit(self):
        """Art. 152: paternity 15 days within limit."""
        lt = self._create_leave_type(
            "paternity", l10n_ec_max_days_per_year=15
        )
        leave = self.env["hr.leave"].create({
            "employee_id": self.employee.id,
            "holiday_status_id": lt.id,
            "date_from": "2026-03-01 08:00:00",
            "date_to": "2026-03-15 17:00:00",
            "number_of_days": 15,
        })
        self.assertEqual(leave.l10n_ec_unpaid_days, 0.0)
        self.assertTrue(leave.l10n_ec_is_paid)
