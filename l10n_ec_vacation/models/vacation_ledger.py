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
* m3 — aging (CT arts. 74-75):
  - art. 75: accumulation is limited to 3 periods — once un-enjoyed days
    older than ``VACATION_MAX_ACCUMULATION_YEARS`` (3) exist, further
    accrual is BLOCKED (``run_monthly_accrual`` skips the contract with a
    warning; the ``_check_accumulation_cap`` constraint rejects manual
    accruals). The vacation must be GRANTED, not accumulated.
  - ``vacation_aging()`` splits the balance per accrual year into
    (fresh, aged) — consumption is applied FIFO against the oldest
    accruals first;
  - art. 74: aged days paid out at termination carry a 100% surcharge —
    the liquidación wizard (``l10n_ec_hr_payroll``) applies the ×2
    multiplier via ``vacaciones_pay(..., aged_days=...)``.
* m4 — pago anticipado (CT art. 69): the vacation remuneration is
  advanced to the worker when the enjoyment fraction starts. Recorded in
  ``days_paid_advance`` / ``vacation_pay_advance`` and SETTLED
  (``advance_settled``) when the fraction actually starts — it is the
  ordinary vacation pay, anticipated, NOT cash compensation (art. 72).
"""
from odoo import models, fields, api
from odoo.exceptions import ValidationError
from odoo.tools.translate import _

import logging

from odoo.addons.l10n_ec_hr_payroll.models import l10n_ec_payroll_calc as calc

_logger = logging.getLogger(__name__)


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

    # m4 — CT art. 69 pago anticipado: the vacation remuneration is paid in
    # advance when the enjoyment fraction starts. It is the ordinary
    # vacation pay, anticipated — NOT cash compensation of days (art. 72):
    # it does not reduce the day balance; the days are consumed when they
    # are actually taken (days_taken).
    days_paid_advance = fields.Float(
        "Vacation Pay Advanced (days)",
        default=0.0,
        help="CT art. 69: days whose vacation remuneration was ANTICIPATED "
        "to the worker when the enjoyment fraction was about to start. "
        "Settled (advance_settled) when the fraction actually starts; an "
        "unsettled advance at termination is deducted from the liquidación "
        "(money already held by the worker).",
    )
    vacation_pay_advance = fields.Float(
        "Vacation Pay Advanced (USD)",
        default=0.0,
        help="Money actually advanced to the worker (CT art. 69). When set, "
        "the liquidación deducts this exact amount; when zero, the advance "
        "is valued at the settlement per-day rate.",
    )
    advance_settled = fields.Boolean(
        "Advance Settled",
        default=False,
        help="Checked when the enjoyment fraction started: from that moment "
        "the advance is the ordinary vacation remuneration of the days "
        "enjoyed (CT art. 69), and it is no longer deducted at liquidation.",
    )

    # m1 — idempotency of the monthly accrual (first day of the accrual month)
    accrual_month = fields.Date(
        "Accrual Month",
        index=True,
        help="First day of the month this accrual belongs to. Set only on "
        "accrual entries; the unique constraint (contract_id, accrual_month) "
        "guarantees one monthly accrual per contract.",
    )

    # m3 — CT art. 75 aging: group balances per accrual year so the
    # 3-period accumulation cap can be enforced and the art. 74 surcharge
    # applied to the days aged past it.
    accrual_year = fields.Integer(
        "Accrual Year",
        compute="_compute_accrual_year",
        store=True,
        index=True,
        help="Year the accrual belongs to (accrual_month, else the entry "
        "date). Used to age the balance per accrual year (CT art. 75 caps "
        "accumulation at 3 periods; CT art. 74 surcharges aged days).",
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

    @api.depends("accrual_month", "date")
    def _compute_accrual_year(self):
        for rec in self:
            accrual_date = rec.accrual_month or rec.date
            rec.accrual_year = accrual_date.year if accrual_date else 0

    def vacation_aging(self, as_of=None, limit_years=None):
        """Split THIS recordset's positive balance into (fresh, aged) days.

        CT art. 75 caps vacation accumulation at 3 periods: days accrued
        more than ``limit_years`` (default
        ``calc.VACATION_MAX_ACCUMULATION_YEARS`` = 3) before ``as_of`` that
        remain un-enjoyed are "aged" — beyond the legal accumulation cap.
        CT art. 74: those days carry a 100% surcharge when paid out at
        termination (applied by the liquidación wizard).

        Consumption (days_taken + days_paid) is applied FIFO against the
        OLDEST accruals first — vacation periods are enjoyed from the
        oldest forward — so the aged remainder is exact. Negative balances
        are not returned here: the liquidación wizard handles them as
        worker debt (CT art. 72).

        :return: ``(fresh_days, aged_days)``.
        """
        if as_of is None:
            as_of = fields.Date.today()
        if limit_years is None:
            limit_years = calc.VACATION_MAX_ACCUMULATION_YEARS
        cutoff = calc.add_months(as_of, -12 * int(limit_years))
        remaining = sum(e.days_taken + e.days_paid for e in self)
        fresh = 0.0
        aged = 0.0
        for entry in self.sorted(
            key=lambda e: (e.accrual_month or e.date, e.id)
        ):
            if entry.days_earned <= 0:
                continue
            consumed = min(max(remaining, 0.0), entry.days_earned)
            remaining -= consumed
            leftover = entry.days_earned - consumed
            accrual_date = entry.accrual_month or entry.date
            if accrual_date and accrual_date < cutoff:
                aged += leftover
            else:
                fresh += leftover
        return fresh, aged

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

    @api.constrains("days_earned", "accrual_month", "date")
    def _check_accumulation_cap(self):
        """CT art. 75: vacation accumulation is capped at 3 periods.

        Once the worker holds un-enjoyed days accrued more than
        ``VACATION_MAX_ACCUMULATION_YEARS`` (3) years ago, NEW accrual is
        rejected: the employer must GRANT the vacation instead of
        accumulating it (and any aged day paid out at termination carries
        the art. 74 100% surcharge).
        """
        for rec in self:
            if rec.days_earned <= 0:
                continue
            others = self.search(
                [
                    ("employee_id", "=", rec.employee_id.id),
                    ("id", "!=", rec.id),
                ]
            )
            fresh, aged = others.vacation_aging(
                as_of=rec.accrual_month or rec.date
            )
            if aged > 0:
                raise ValidationError(
                    _(
                        "CT art. 75: vacation accumulation is limited to "
                        "%(years)d periods. The worker already holds "
                        "%(aged).2f un-enjoyed days accrued more than "
                        "%(years)d years ago — grant the vacation instead "
                        "of accumulating more (aged days paid at "
                        "termination carry the art. 74 100%% surcharge)."
                    )
                    % {
                        "years": calc.VACATION_MAX_ACCUMULATION_YEARS,
                        "aged": aged,
                    }
                )

    @api.constrains(
        "days_paid_advance",
        "vacation_pay_advance",
        "advance_settled",
        "fraction_start",
        "days_paid",
        "termination_settlement",
        "contract_id",
    )
    def _check_advance_payment(self):
        """CT art. 69 pago anticipado of the vacation remuneration.

        The advance is NOT cash compensation of vacation (art. 72 forbids
        that while the contract is in force): no day is liquidated — the
        money is the ordinary vacation pay of a fraction that is about to
        start, and it is settled (``settle_advances``) when the fraction
        actually starts.
        """
        for rec in self:
            if rec.days_paid_advance <= 0 or rec.advance_settled:
                continue
            if rec.days_paid > 0 or rec.termination_settlement:
                raise ValidationError(
                    _(
                        "CT art. 69: a vacation-pay advance cannot be "
                        "combined with cash-liquidated days (days_paid / "
                        "termination settlement) — art. 72 only allows "
                        "money compensation at the termination of the "
                        "relationship."
                    )
                )
            if not rec.fraction_start:
                raise ValidationError(
                    _(
                        "CT art. 69: the vacation-pay advance must record "
                        "the enjoyment fraction it anticipates "
                        "(fraction_start) so it can be settled when the "
                        "fraction starts."
                    )
                )
            if rec.contract_id and rec.contract_id.state != "open":
                raise ValidationError(
                    _(
                        "CT art. 69: the vacation-pay advance anticipates "
                        "the remuneration of a fraction about to start — it "
                        "requires a contract in force."
                    )
                )
            others = self.search(
                [
                    ("employee_id", "=", rec.employee_id.id),
                    ("id", "!=", rec.id),
                ]
            )
            available = sum(
                e.days_earned - e.days_taken - e.days_paid for e in others
            )
            if rec.days_paid_advance > available + 1e-6:
                raise ValidationError(
                    _(
                        "CT art. 69: the advance (%(adv).2f days) exceeds "
                        "the accrued vacation balance (%(bal).2f days)."
                    )
                    % {"adv": rec.days_paid_advance, "bal": available}
                )

    def settle_advances(self, reference_date=None, employee_id=None):
        """CT art. 69: settle the vacation-pay advances whose enjoyment
        fraction has started.

        From the moment the fraction starts, the anticipated money is the
        ordinary vacation remuneration of the days enjoyed — it stops
        being an advance (``advance_settled``) and is no longer deducted
        at liquidation.

        :param reference_date: settle advances whose ``fraction_start`` is
            up to this date (default: today).
        :param employee_id: restrict the settlement to one employee.
        :return: the entries settled by this call.
        """
        if not reference_date:
            reference_date = fields.Date.today()
        domain = [
            ("days_paid_advance", ">", 0),
            ("advance_settled", "=", False),
            ("fraction_start", "<=", reference_date),
        ]
        if employee_id:
            domain.append(("employee_id", "=", employee_id))
        pending = self.search(domain)
        if pending:
            pending.write({"advance_settled": True})
        return pending

    @api.model_create_multi
    def create(self, vals_list):
        entries = super().create(vals_list)
        # CT art. 69: the advance is settled when the enjoyment fraction
        # starts — an entry recording taken days with its fraction start
        # date settles every advance anticipated for that employee.
        for entry in entries:
            if entry.days_taken > 0 and entry.fraction_start:
                self.settle_advances(
                    reference_date=entry.fraction_start,
                    employee_id=entry.employee_id.id,
                )
        return entries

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

        CT art. 75 (m3): contracts whose workers already hold un-enjoyed
        days older than 3 years are SKIPPED with a warning — the vacation
        must be granted, not accumulated. CT art. 69 (m4): vacation-pay
        advances whose enjoyment fraction started are settled at the end
        of the run.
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

            # m3 / CT art. 75: accumulation is capped at 3 periods. When
            # the worker already holds un-enjoyed days accrued more than 3
            # years ago, further accrual is BLOCKED for this contract and
            # the employer warned: the vacation must be GRANTED, not
            # accumulated (aged days paid at termination carry the art. 74
            # 100% surcharge).
            existing = self.search(
                [("employee_id", "=", contract.employee_id.id)]
            )
            fresh, aged = existing.vacation_aging(as_of=reference_date)
            if aged > 0:
                _logger.warning(
                    "l10n_ec_vacation: CT art. 75 — monthly accrual BLOCKED "
                    "for contract %s (employee %s): %.2f un-enjoyed vacation "
                    "days are older than %d years. Grant the vacation "
                    "instead of accumulating it.",
                    contract.id,
                    contract.employee_id.name,
                    aged,
                    calc.VACATION_MAX_ACCUMULATION_YEARS,
                )
                continue

            # 1. Base Accrual (15 days / 12 months)
            base_monthly = calc.VACATION_BASE_DAYS / 12.0

            # 2. Seniority Bonus, shared logic with payslip/wizard:
            #    CT art. 69 — "+1 day for each EXCEEDING year" after "más
            #    de cinco años" (first extra day with the 6th completed
            #    year), capped at +15.  calc.vacaciones_seniority_days is
            #    the single source of truth for that boundary.
            years_service = calc.years_of_service(
                contract.date_start, reference_date
            )
            seniority_days_yearly = calc.vacaciones_seniority_days(
                years_service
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

        # m4 / CT art. 69: settle every vacation-pay advance whose
        # enjoyment fraction has started.
        self.settle_advances(reference_date)
