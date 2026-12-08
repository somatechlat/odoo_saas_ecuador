# -*- coding: utf-8 -*-
"""m1/m2 — vacation ledger: accrual idempotency (CT art. 69) and
fraccionamiento / cash-compensation rules (CT arts. 72-73)."""
from datetime import date

from psycopg2 import IntegrityError

from odoo.exceptions import ValidationError
from odoo.tests.common import TransactionCase
from odoo.tools import mute_logger


class TestVacationLedger(TransactionCase):

    def setUp(self):
        super().setUp()
        self.employee = self.env["hr.employee"].create({"name": "Vac Worker"})
        self.contract = self.env["hr.contract"].create(
            {
                "name": "Vac Contract",
                "employee_id": self.employee.id,
                "wage": 600.0,
                "date_start": "2025-01-01",
                "state": "open",
            }
        )
        self.ledger = self.env["l10n_ec.vacation.ledger"]

    def test_monthly_accrual_is_idempotent(self):
        """m1: running the monthly accrual twice creates ONE entry."""
        self.ledger.run_monthly_accrual(date(2026, 3, 15))
        self.ledger.run_monthly_accrual(date(2026, 3, 28))
        entries = self.ledger.search(
            [("contract_id", "=", self.contract.id)]
        )
        self.assertEqual(
            len(entries), 1, "Double monthly accrual must not duplicate"
        )
        self.assertAlmostEqual(entries.days_earned, 1.25)
        self.assertAlmostEqual(entries.balance, 1.25)
        # A different month accrues again.
        self.ledger.run_monthly_accrual(date(2026, 4, 15))
        self.assertEqual(
            self.ledger.search_count([("contract_id", "=", self.contract.id)]),
            2,
        )

    def test_accrual_month_unique_constraint(self):
        """m1: the SQL constraint backstops concurrent accrual runs."""
        vals = {
            "employee_id": self.employee.id,
            "contract_id": self.contract.id,
            "date": "2026-03-31",
            "accrual_month": "2026-03-01",
            "description": "accrual",
            "days_earned": 1.25,
        }
        self.ledger.create(vals)
        # Odoo's assertRaises override takes a single exception class, so
        # accept the two possible surfaces of a unique violation manually:
        # psycopg2.IntegrityError (raw SQL constraint) or ValidationError
        # (ORM-wrapped). The savepoint must roll the failed INSERT back.
        try:
            with self.env.cr.savepoint(), mute_logger("odoo.sql_db"):
                self.ledger.create(dict(vals, date="2026-03-15"))
        except (IntegrityError, ValidationError):
            pass
        else:
            self.fail(
                "duplicate (contract_id, accrual_month) must be rejected"
            )

    def test_cash_compensation_only_at_termination(self):
        """m2 / CT art. 72: vacation cannot be cashed out while employed."""
        vals = {
            "employee_id": self.employee.id,
            "contract_id": self.contract.id,
            "date": "2026-03-31",
            "description": "cash out",
            "days_paid": 5.0,
        }
        with self.assertRaises(ValidationError):
            self.ledger.create(vals)
        # Explicit termination settlement: allowed (CT art. 71 §2).
        entry = self.ledger.create(
            dict(vals, termination_settlement=True)
        )
        self.assertAlmostEqual(entry.days_paid, 5.0)
        # Closed contract: allowed as well.
        self.contract.state = "close"
        entry2 = self.ledger.create(dict(vals, description="cash out 2"))
        self.assertAlmostEqual(entry2.days_paid, 5.0)

    def test_fraction_range_validated(self):
        """m2: a vacation fraction cannot end before it starts."""
        with self.assertRaises(ValidationError):
            self.ledger.create(
                {
                    "employee_id": self.employee.id,
                    "contract_id": self.contract.id,
                    "date": "2026-03-31",
                    "description": "bad fraction",
                    "days_taken": 3.0,
                    "fraction_start": "2026-04-10",
                    "fraction_end": "2026-04-08",
                }
            )
        entry = self.ledger.create(
            {
                "employee_id": self.employee.id,
                "contract_id": self.contract.id,
                "date": "2026-03-31",
                "description": "fraction",
                "days_taken": 3.0,
                "fraction_start": "2026-04-06",
                "fraction_end": "2026-04-08",
            }
        )
        self.assertAlmostEqual(entry.balance, -3.0)

    def test_vacation_notice_three_months(self):
        """m2 / CT art. 73: 3-month notice unless the contract stipulates the
        vacation period."""
        vals = {
            "l10n_ec_vacation_period_start": "2026-07-01",
        }
        with self.assertRaises(ValidationError):
            self.contract.write(vals)
        with self.assertRaises(ValidationError):
            self.contract.write(
                dict(vals, l10n_ec_vacation_notice_date="2026-05-15")
            )  # only 47 days
        self.contract.write(
            dict(vals, l10n_ec_vacation_notice_date="2026-03-30")
        )  # 93 days
        # Stipulated in the written contract: no notice needed.
        self.contract.write(
            {
                "l10n_ec_vacation_period_stipulated": True,
                "l10n_ec_vacation_notice_date": False,
            }
        )


class TestVacationAgingAndAdvance(TransactionCase):
    """m3 (CT arts. 74-75 aging + accumulation cap) and m4 (CT art. 69
    vacation-pay advance) — legal review 2026-12."""

    def setUp(self):
        super().setUp()
        self.employee = self.env["hr.employee"].create({"name": "Aging Worker"})
        self.contract = self.env["hr.contract"].create(
            {
                "name": "Aging Contract",
                "employee_id": self.employee.id,
                "wage": 600.0,
                "date_start": "2025-01-01",
                "state": "open",
            }
        )
        self.ledger = self.env["l10n_ec.vacation.ledger"]

    def _accrual(self, days, accrual_month):
        return self.ledger.create(
            {
                "employee_id": self.employee.id,
                "contract_id": self.contract.id,
                "date": accrual_month,
                "accrual_month": accrual_month,
                "description": "accrual",
                "days_earned": days,
            }
        )

    def _entries(self):
        return self.ledger.search([("employee_id", "=", self.employee.id)])

    # --- V2: aging per accrual year + art. 75 cap --------------------
    def test_aging_split_by_accrual_year(self):
        """Fresh vs aged split with FIFO consumption (oldest first)."""
        self._accrual(15.0, "2025-06-01")
        self._accrual(15.0, "2022-03-01")
        self.ledger.create(
            {
                "employee_id": self.employee.id,
                "contract_id": self.contract.id,
                "date": "2025-09-01",
                "description": "vacation",
                "days_taken": 5.0,
            }
        )
        fresh, aged = self._entries().vacation_aging(as_of=date(2026, 12, 7))
        self.assertAlmostEqual(fresh, 15.0)
        self.assertAlmostEqual(aged, 10.0)

    def test_accrual_year_computed(self):
        entry = self._accrual(1.25, "2024-05-01")
        self.assertEqual(entry.accrual_year, 2024)

    def test_monthly_accrual_blocked_when_aged(self):
        """CT art. 75: no new accrual while un-enjoyed days are older
        than 3 years — the employer must GRANT the vacation."""
        self._accrual(30.0, "2022-01-01")
        before = self.ledger.search_count(
            [("contract_id", "=", self.contract.id)]
        )
        self.ledger.run_monthly_accrual(date(2026, 12, 7))
        self.assertEqual(
            self.ledger.search_count(
                [("contract_id", "=", self.contract.id)]
            ),
            before,
        )

    def test_manual_accrual_rejected_when_aged(self):
        self._accrual(30.0, "2022-01-01")
        with self.assertRaises(ValidationError):
            self._accrual(1.25, "2026-12-01")

    # --- V4: CT art. 69 advance -------------------------------------
    def test_advance_requires_fraction_start(self):
        self._accrual(15.0, "2026-01-01")
        with self.assertRaises(ValidationError):
            self.ledger.create(
                {
                    "employee_id": self.employee.id,
                    "contract_id": self.contract.id,
                    "date": "2026-03-01",
                    "description": "advance",
                    "days_paid_advance": 5.0,
                }
            )

    def test_advance_cannot_exceed_balance(self):
        self._accrual(3.0, "2026-01-01")
        with self.assertRaises(ValidationError):
            self.ledger.create(
                {
                    "employee_id": self.employee.id,
                    "contract_id": self.contract.id,
                    "date": "2026-03-01",
                    "description": "advance",
                    "days_paid_advance": 5.0,
                    "fraction_start": "2026-07-01",
                }
            )

    def test_advance_settled_when_fraction_starts(self):
        self._accrual(15.0, "2026-01-01")
        advance = self.ledger.create(
            {
                "employee_id": self.employee.id,
                "contract_id": self.contract.id,
                "date": "2026-03-01",
                "description": "advance",
                "days_paid_advance": 5.0,
                "fraction_start": "2026-07-01",
            }
        )
        self.assertFalse(advance.advance_settled)
        # Recording the taken fraction settles the advance (art. 69).
        self.ledger.create(
            {
                "employee_id": self.employee.id,
                "contract_id": self.contract.id,
                "date": "2026-07-01",
                "description": "fraction",
                "days_taken": 5.0,
                "fraction_start": "2026-07-01",
                "fraction_end": "2026-07-05",
            }
        )
        self.assertTrue(advance.advance_settled)

    # --- C1 / V3: liquidación wizard --------------------------------
    def test_wizard_preserves_negative_balance(self):
        """C1: excess days taken = worker DEBT — never masked positive."""
        self._accrual(10.0, "2025-01-01")
        self.ledger.create(
            {
                "employee_id": self.employee.id,
                "contract_id": self.contract.id,
                "date": "2025-06-01",
                "description": "excess vacation",
                "days_taken": 15.0,
            }
        )
        wiz = self.env["l10n_ec.termination.wizard"].create(
            {
                "employee_id": self.employee.id,
                "contract_id": self.contract.id,
                "date_start": "2025-01-01",
                "date_end": "2026-06-30",
                "termination_type": "renuncia",
            }
        )
        self.assertAlmostEqual(wiz.vacation_days, -5.0)
        self.assertAlmostEqual(wiz.vacation_pay, 0.0)
        # 5 excess days at the art. 71 rate (600/30 = 20/day).
        self.assertAlmostEqual(wiz.vacation_debt, 100.0, places=2)

    def test_wizard_surcharge_on_aged_days(self):
        """V3 / CT art. 74: aged days paid at ×2."""
        self._accrual(10.0, "2025-06-01")
        self._accrual(10.0, "2022-03-01")
        wiz = self.env["l10n_ec.termination.wizard"].create(
            {
                "employee_id": self.employee.id,
                "contract_id": self.contract.id,
                "date_start": "2025-01-01",
                "date_end": "2026-06-30",
                "termination_type": "renuncia",
            }
        )
        self.assertAlmostEqual(wiz.vacation_days, 20.0)
        # 20/day × (10 fresh + 2 × 10 aged) = 600.
        self.assertAlmostEqual(wiz.vacation_pay, 600.0, places=2)
