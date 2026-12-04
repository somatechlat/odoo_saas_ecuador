# -*- coding: utf-8 -*-
"""Vacation ledger — Ecuadorian accrued/paid vacation control.

Accrual math follows CT art. 69 (via ``l10n_ec_payroll_calc``):
  * base: 15 days/year → 1.25 days/month
  * seniority: +1 day per completed year after year 5, capped at +15
    (total never exceeds 30 days).
The seniority/cap constants live in ``l10n_ec_payroll_calc`` so the
payslip engine, the liquidación wizard and this ledger share them.

Legal review 2026-12:

* m1 — monthly accrual idempotency: one accrual per (contract, month),
  enforced by a SQL unique constraint and checked by
  ``run_monthly_accrual`` before creating anything.
* m2 — fraccionamiento / programación (CT arts. 72-73):
  - art. 72: vacation is an irrenunciable right, it CANNOT be compensated
    in money except at the termination of the relationship (art. 71 §2) —
    enforced on ``days_paid`` entries;
  - art. 73: the employer fixes the vacation period and, when the written
    contract does not stipulate it, must notify the worker 3 months in
    advance (see ``hr.contract.l10n_ec_vacation_notice_date``);
  - enjoyment may be recorded in fractions (``fraction_start`` /
    ``fraction_end``) as long as every day taken is granted.
"""
from odoo import models, fields, api
from odoo.exceptions import ValidationError
from odoo.tools.translate import _

from odoo.addons.l10n_ec_hr_payroll.models import l10n_ec_payroll_calc as calc


class L10nEcVacationLedger(models.Model):
    _name = "l10n_ec.vacation.ledger"
    _description = "Ecuadorian Vacation Ledger"
    _order = "date desc"

    employee_id = fields.Many2one("hr.employee", string="Employee", required=True)
    contract_id = fields.Many2one("hr.contract", string="Contract", required=True)

    date = fields.Date("Date", default=fields.Date.today, required=True)
    description = fields.Char("Description", required=True)

    # Ledger columns
    days_earned = fields.Float(
        "Days Earned (+)", default=0.0, help="Accrual (1.25/month + seniority)"
    )
    days_taken = fields.Float(
        "Days Taken (-)", default=0.0, help="Vacation days enjoyed"
    )
    days_paid = fields.Float(
        "Days Paid (-)",
        default=0.0,
        help="Liquidated days (cash). CT art. 72: only at the termination of "
        "the relationship — vacation is an irrenunciable right that cannot "
        "be compensated in money while the contract is in force.",
    )

    # m1 — idempotency of the monthly accrual (first day of the accrual month)
    accrual_month = fields.Date(
        "Accrual Month",
        index=True,
        help="First day of the month this accrual belongs to. Set only on "
        "accrual entries; the unique constraint (contract_id, accrual_month) "
        "guarantees one monthly accrual per contract.",
    )

    # m2 — fraccionamiento (CT arts. 72-73): enjoyed vacation may be split
    # into fractions; each fraction is recorded with its date range.
    fraction_start = fields.Date("Fraction Start")
    fraction_end = fields.Date("Fraction End")
    termination_settlement = fields.Boolean(
        "Termination Settlement",
        default=False,
        help="Set when the cash payment is part of the termination "
        "liquidation (CT art. 71 §2 / art. 72 exception).",
    )

    balance = fields.Float("Balance", compute="_compute_balance", store=True)

    _sql_constraints = [
        (
            "accrual_month_uniq",
            "unique(contract_id, accrual_month)",
            "A contract can only have one vacation accrual per month.",
        ),
    ]

    @api.depends("employee_id")
    def _compute_balance(self):
        # Rolling balance calculation is tricky in stored compute without strict ordering.
        # For simplicity in V1, we verify balance per employee.
        # A better approach for Ledger is usually on-the-fly or sequential triggers.
        # Here we will just sum for the employee.
        for rec in self:
            domain = [("employee_id", "=", rec.employee_id.id)]
            ledgers = self.search(domain)
            earned = sum(l.days_earned for l in ledgers)
            taken = sum(l.days_taken for l in ledgers)
            paid = sum(l.days_paid for l in ledgers)
            rec.balance = earned - taken - paid

    @api.constrains("days_paid", "termination_settlement", "contract_id")
    def _check_cash_compensation(self):
        """CT art. 72: vacation cannot be compensated in money while the
        contract is in force (exception: termination liquidation, art. 71 §2)."""
        for rec in self:
            if rec.days_paid <= 0:
                continue
            contract_open = rec.contract_id.state == "open"
            if contract_open and not rec.termination_settlement:
                raise ValidationError(
                    _(
                        "CT art. 72: vacation is an irrenunciable right and "
                        "cannot be compensated in money while the contract is "
                        "in force. Record days taken instead, or mark the "
                        "entry as part of the termination settlement."
                    )
                )

    @api.constrains("fraction_start", "fraction_end")
    def _check_fraction_range(self):
        for rec in self:
            if rec.fraction_start and rec.fraction_end:
                if rec.fraction_end < rec.fraction_start:
                    raise ValidationError(
                        _("The vacation fraction end cannot be before its start.")
                    )

    @api.model
    def run_monthly_accrual(self, reference_date=None):
        """
        Scheduled Action to run accruals (CT art. 69):

        1. Find active contracts.
        2. Seniority = completed years of service (calc.years_of_service).
        3. Base = 1.25 days/month (15 days/year).
        4. Seniority bonus = +1 day/year after year 5, capped at +15
           extra days (total never exceeds 30); monthly portion =
           bonus / 12.

        Idempotent (m1): contracts already accrued for the reference month
        are skipped, and the (contract_id, accrual_month) unique constraint
        backstops concurrent runs.
        """
        if not reference_date:
            reference_date = fields.Date.today()

        # Month-start date. NOTE: `fields.Date(...)` is the Odoo Field
        # constructor — use `fields.Date.to_date()` for conversions.
        accrual_month = fields.Date.to_date(reference_date).replace(day=1)
        contracts = self.env["hr.contract"].search([("state", "=", "open")])

        for contract in contracts:
            # m1 — idempotency guard: skip already-accrued contracts.
            already = self.search(
                [
                    ("contract_id", "=", contract.id),
                    ("accrual_month", "=", accrual_month),
                ],
                limit=1,
            )
            if already:
                continue

            # 1. Base Accrual (15 days / 12 months)
            base_monthly = calc.VACATION_BASE_DAYS / 12.0

            # 2. Seniority Bonus, shared logic with payslip/wizard:
            #    +1 day per completed year after year 5, capped at +15.
            years_service = calc.years_of_service(
                contract.date_start, reference_date
            )
            seniority_days_yearly = 0.0
            if years_service > 5:
                seniority_days_yearly = min(
                    years_service - 5, calc.VACATION_MAX_EXTRA_DAYS
                )

            seniority_monthly = seniority_days_yearly / 12.0
            total_earned = base_monthly + seniority_monthly

            self.create(
                {
                    "employee_id": contract.employee_id.id,
                    "contract_id": contract.id,
                    "date": reference_date,
                    "accrual_month": accrual_month,
                    "description": f"Monthly Accrual ({reference_date.strftime('%B %Y')}) - Base: {base_monthly:.2f}, Seniority: {seniority_monthly:.2f}",
                    "days_earned": total_earned,
                }
            )
