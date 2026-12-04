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
