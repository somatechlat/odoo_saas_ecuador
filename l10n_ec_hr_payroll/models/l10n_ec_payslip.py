# -*- coding: utf-8 -*-
import logging
import re
from datetime import date

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError

from . import l10n_ec_payroll_calc as calc

_logger = logging.getLogger(__name__)


# ===========================================================================
# CT art. 107 — ORDER OF PAYMENT of the worker's obligations (deduction
# waterfall).  When the pay of the period cannot cover every deduction, the
# deductions are satisfied in strict priority and the ones that do not fit
# are DEFERRED (never deducted) — the net pay never goes below zero:
#
#   1. IESS personal + impuesto a la renta (statutory withholdings at
#      source — legal obligations, deducted first).
#   2. Pensiones alimenticias (derecho preferente: deducted before any
#      voluntary discount and EXEMPT from the quota cap).
#   3. Préstamo installments (IESS/company loans) up to the BIESS quota
#      cap (configurable ``l10n_ec.tope_descuento_decreto``, default 30%
#      of the liquid salary — the same credit quota enforced by
#      ``l10n_ec_payroll_calc.check_deduction_caps``).
#   4. Other discounts (salary advances and similar), within the quota
#      room left after the loan installments.
#
# The math is a PURE function (:func:`deduction_waterfall`) so it can be
# unit-tested standalone; the model wires it into the net wage, the
# applied/deferred split and the confirmation gate.
# ===========================================================================

def deduction_waterfall(
    gross_pay,
    iess_personal=0.0,
    income_tax=0.0,
    pension_alimenticia=0.0,
    loan_installments=0.0,
    other_deductions=0.0,
    quota_pct=30.0,
):
    """Apply the CT art. 107 deduction waterfall to one period (pure).

    ``gross_pay`` is the full pay of the period (income + cash décimos).
    Every deduction is applied in the documented priority order and is
    capped by what is actually left of the pay and, for the credit-type
    deductions (préstamos + otros), by ``quota_pct``% of the liquid
    salary (salario líquido = gross − IESS personal − income tax).
    Pensiones alimenticias do NOT consume the quota.

    Amounts that do not fit are returned as ``*_deferred`` — the caller
    must not withhold them this period (block or reschedule them to a
    later period).  All money is rounded to cents.  Raises ``ValueError``
    for negative inputs.

    Returns a dict with the per-bucket ``*_applied`` / ``*_deferred``
    amounts, ``liquid_salary``, ``quota_limit``, ``total_applied`` and
    ``net_pay`` (= gross − everything applied, never negative).
    """
    if float(gross_pay) < 0:
        raise ValueError("gross_pay cannot be negative")
    requested = {
        "iess_personal": float(iess_personal),
        "income_tax": float(income_tax),
        "pension_alimenticia": float(pension_alimenticia),
        "loan_installments": float(loan_installments),
        "other_deductions": float(other_deductions),
    }
    for name, value in requested.items():
        if value < 0:
            raise ValueError("%s cannot be negative" % name)
    if float(quota_pct) < 0:
        raise ValueError("quota_pct cannot be negative")
    for name, value in list(requested.items()):
        requested[name] = calc._money(value)

    gross = calc._money(float(gross_pay))
    liquid = calc._money(
        max(
            0.0,
            gross - requested["iess_personal"] - requested["income_tax"],
        )
    )
    quota_limit = calc._money(liquid * float(quota_pct) / 100.0)

    remaining = gross

    def _apply(name, budget):
        """Applied part of ``name``: min(requested, budget, remaining)."""
        nonlocal remaining
        applied = calc._money(
            max(0.0, min(requested[name], max(0.0, float(budget)), remaining))
        )
        remaining = calc._money(remaining - applied)
        return applied

    # 1. Statutory withholdings at source (priority).
    iess_applied = _apply("iess_personal", remaining)
    tax_applied = _apply("income_tax", remaining)
    # 2. Pensiones alimenticias — derecho preferente, exempt from the quota.
    pension_applied = _apply("pension_alimenticia", remaining)
    # 3. Préstamo installments, within the quota cap.
    loan_applied = _apply("loan_installments", quota_limit)
    # 4. Other discounts, within the quota room left after the loans.
    other_applied = _apply("other_deductions", quota_limit - loan_applied)

    return {
        "gross_pay": gross,
        "liquid_salary": liquid,
        "quota_limit": quota_limit,
        "iess_personal_applied": iess_applied,
        "iess_personal_deferred": calc._money(
            requested["iess_personal"] - iess_applied
        ),
        "income_tax_applied": tax_applied,
        "income_tax_deferred": calc._money(
            requested["income_tax"] - tax_applied
        ),
        "statutory_applied": calc._money(iess_applied + tax_applied),
        "pension_applied": pension_applied,
        "pension_deferred": calc._money(
            requested["pension_alimenticia"] - pension_applied
        ),
        "loan_applied": loan_applied,
        "loan_deferred": calc._money(
            requested["loan_installments"] - loan_applied
        ),
        "other_applied": other_applied,
        "other_deferred": calc._money(
            requested["other_deductions"] - other_applied
        ),
        "total_applied": calc._money(
            iess_applied + tax_applied + pension_applied
            + loan_applied + other_applied
        ),
        "net_pay": remaining,
    }


class L10nEcPayslip(models.Model):
    _name = "l10n_ec.payslip"
    _description = "Ecuadorian Payslip"
    _inherit = ["mail.thread", "mail.activity.mixin"]

    name = fields.Char(readonly=True)  # e.g. "Cedula - Month/Year"
    employee_id = fields.Many2one("hr.employee", required=True)
    contract_id = fields.Many2one("hr.contract", required=True)

    date_start = fields.Date(required=True)
    date_end = fields.Date(required=True)

    days_worked = fields.Float(default=30.0)

    # Earnings
    wage = fields.Float(
        "Base Wage", compute="_compute_wage", store=True, readonly=False
    )
    # Legal surcharges are applied to the ordinary hour rate (SBU/240):
    #   overtime_hours      -> suplementaria   +50%  (CT art. 55)
    #   supplementary_hours -> extraordinaria  +100% (CT art. 55)
    #   night_hours         -> nocturna        +25%
    overtime_hours = fields.Float("Suplementary (50%) Hours")
    supplementary_hours = fields.Float("Extraordinary (100%) Hours")
    night_hours = fields.Float("Night (25%) Hours")
    overtime_from_attendance = fields.Boolean(
        "Overtime from Attendance",
        default=True,
        help="Compute the overtime hour fields automatically from "
        "hr.attendance records (period create and the explicit action). "
        "Uncheck for fully manual overtime entry.",
    )
    overtime_manual = fields.Boolean(
        "Manual Overtime Override",
        readonly=True,
        copy=False,
        help="Set automatically when the overtime hour fields are edited "
        "manually; the attendance engine never overwrites them afterwards.",
    )
    commission = fields.Float("Commissions")
    bonus = fields.Float("Bonuses")

    # Computations
    total_income = fields.Float("Total Income", compute="_compute_totals", store=True)

    # Deductions
    iess_personal = fields.Float(
        "IESS Personal (9.45%)", compute="_compute_iess", store=True
    )
    income_tax = fields.Float(
        "Impuesto Renta",
        compute="_compute_income_tax",
        store=True,
        readonly=False,
        help="Cumulative YTD-based withholding (Res. NAC-DGERCGC25-00000043): "
        "the annual projection is rebuilt from what has been perceived "
        "year-to-date, not a flat monthly×12 every month.",
    )
    advances = fields.Float("Salary Advances")
    pension_alimenticia = fields.Float(
        "Pensión Alimenticia",
        default=0.0,
        help="Court-ordered alimony. Legally priority deduction: deducted "
        "first and EXEMPT from the 40% monthly deduction cap.",
    )

    # CT art. 107 deduction waterfall — what was actually withheld of each
    # bucket (``*_applied``) and what could not fit in the pay of the period
    # (``*_deferred``: blocked from deduction now, to be rescheduled to a
    # later period — never silently dropped, never driving the net below
    # zero).
    deduction_statutory_applied = fields.Float(
        "IESS + Renta Withheld",
        compute="_compute_deduction_split",
        store=True,
        help="IESS personal + income tax actually withheld (CT art. 107 "
        "priority 1: statutory withholdings at source).",
    )
    pension_deduction_applied = fields.Float(
        "Pensión Alimenticia Withheld",
        compute="_compute_deduction_split",
        store=True,
    )
    pension_deduction_deferred = fields.Float(
        "Pensión Alimenticia Deferred",
        compute="_compute_deduction_split",
        store=True,
    )
    loan_deduction_applied = fields.Float(
        "Loan Installments Withheld",
        compute="_compute_deduction_split",
        store=True,
        help="Préstamo installments actually withheld: up to the BIESS "
        "quota cap and the remaining net (CT art. 107 priority 3).",
    )
    loan_deduction_deferred = fields.Float(
        "Loan Installments Deferred",
        compute="_compute_deduction_split",
        store=True,
        help="Préstamo installments that did not fit in this period's net "
        "pay. They are NOT withheld and must be rescheduled to a later "
        "period before the payslip can be confirmed.",
    )
    other_deduction_applied = fields.Float(
        "Other Discounts Withheld",
        compute="_compute_deduction_split",
        store=True,
    )
    other_deduction_deferred = fields.Float(
        "Other Discounts Deferred",
        compute="_compute_deduction_split",
        store=True,
    )

    # Employer Costs / IESS breakdown
    iess_contribution_base = fields.Float(
        "IESS Contribution Base",
        compute="_compute_iess",
        store=True,
        help="Full remuneration of the period (LSS art. 11: the materia de "
        "aportación is the worker's total remuneration — Ecuadorian law has "
        "NO contribution ceiling; the former 25×SBU cap was a fabricated "
        "parameter removed in the 2026-12 legal convergence review).",
    )
    iess_employer = fields.Float(
        "IESS Patronal (11.15%)", compute="_compute_iess", store=True
    )
    iess_secap = fields.Float(
        "IESS SECAP (0.5%)", compute="_compute_iess", store=True
    )
    iess_iece = fields.Float(
        "IESS IECE (0.5%)", compute="_compute_iess", store=True
    )
    iess_employer_total = fields.Float(
        "IESS Employer Total (12.15%)", compute="_compute_iess", store=True
    )

    # Benefits (Provisions)
    thirteenth = fields.Float("13th Salary", compute="_compute_benefits", store=True)
    fourteenth = fields.Float("14th Salary", compute="_compute_benefits", store=True)
    reserve_funds = fields.Float(
        "Reserve Funds (IESS)", compute="_compute_benefits", store=True
    )

    net_wage = fields.Float("Net Wage", compute="_compute_net_wage", store=True)
    total_benefits_cash = fields.Float(
        "Benefits (Cash)", compute="_compute_benefits", store=True
    )

    # Accounting
    move_id = fields.Many2one(
        "account.move",
        string="Journal Entry",
        readonly=True,
        copy=False,
        ondelete="set null",
    )
    journal_entry = fields.Char(
        "Journal Entry Number", readonly=True, copy=False
    )

    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("verify", "Verification"),
            ("done", "Done"),
            ("cancel", "Cancelled"),
        ],
        default="draft",
        tracking=True,
    )

    # ------------------------------------------------------------------
    # Parameter helpers — ALL legal values come from ir.config_parameter
    # (data/l10n_ec_payroll_data.xml). No hardcoded fallbacks.
    # ------------------------------------------------------------------
    def _get_required_param(self, *keys):
        """Read float-able params; raise when any is missing."""
        ICP = self.env["ir.config_parameter"].sudo()
        values = {key: ICP.get_param(key) for key in keys}
        missing = sorted(key for key, value in values.items() if not value)
        if missing:
            raise ValueError(
                "Missing payroll configuration: %s. "
                "Install l10n_ec_hr_payroll properly "
                "(data/l10n_ec_payroll_data.xml) or set the parameters in "
                "Settings > Technical > Parameters." % ", ".join(missing)
            )
        return {key: float(values[key]) for key in keys}

    @api.depends("contract_id")
    def _compute_wage(self):
        for rec in self:
            rec.wage = rec.contract_id.wage if rec.contract_id else 0.0

    # ------------------------------------------------------------------
    # TOTALS / NET / INCOME TAX
    #
    # Compute methods are PURE (B1): they only write to their own fields.
    # The attendance overtime engine, the income tax and the net wage each
    # live in their own compute — never write to another field inside a
    # compute (forbidden in Odoo 18 and it breaks batching).
    # ------------------------------------------------------------------
    @api.depends(
        "wage",
        "overtime_hours",
        "supplementary_hours",
        "night_hours",
        "commission",
        "bonus",
        "contract_id.l10n_ec_contract_surcharge_pct",
    )
    def _compute_totals(self):
        for rec in self:
            # Recargos from parameters (50 / 100 / 25) applied to the
            # ordinary hour rate = wage / 240 (CT art. 55).
            recargos = rec._get_required_param(
                "l10n_ec.horas_suplementarias_recargo",
                "l10n_ec.horas_extraordinarias_recargo",
                "l10n_ec.trabajo_nocturno_recargo",
            )
            # Art. 17 CT: eventual/ocasional contracts pay the hour value
            # with the legal surcharge (e.g. +35%) — the whole hour base
            # (ordinary wage included: wage = hours × valor hora) is
            # multiplied by (1 + surcharge_pct/100).
            surcharge_pct = float(
                getattr(rec.contract_id, "l10n_ec_contract_surcharge_pct", 0.0)
                or 0.0
            )
            hour_base_wage = rec.wage * calc.art_17_surcharge_factor(
                surcharge_pct
            )
            ot_pay = calc.overtime_amount(
                rec.overtime_hours, hour_base_wage,
                recargos["l10n_ec.horas_suplementarias_recargo"],
            )
            supp_pay = calc.overtime_amount(
                rec.supplementary_hours, hour_base_wage,
                recargos["l10n_ec.horas_extraordinarias_recargo"],
            )
            night_pay = calc.overtime_amount(
                rec.night_hours, hour_base_wage,
                recargos["l10n_ec.trabajo_nocturno_recargo"],
            )

            rec.total_income = (
                hour_base_wage
                + ot_pay
                + supp_pay
                + night_pay
                + rec.commission
                + rec.bonus
            )

    @api.depends(
        "total_income",
        "total_benefits_cash",
        "iess_personal",
        "income_tax",
        "pension_alimenticia",
        "advances",
    )
    def _compute_net_wage(self):
        for rec in self:
            # CT art. 107 deduction waterfall: IESS/renta → pensiones
            # alimenticias → préstamos (up to the quota) → otros.  Anything
            # that does not fit in the pay of the period is DEFERRED, never
            # deducted — the net never goes below zero.
            rec.net_wage = rec._deduction_waterfall()["net_pay"]

    @api.depends(
        "total_income",
        "total_benefits_cash",
        "iess_personal",
        "income_tax",
        "pension_alimenticia",
        "advances",
    )
    def _compute_deduction_split(self):
        """Applied/deferred split of every CT art. 107 waterfall bucket."""
        for rec in self:
            wf = rec._deduction_waterfall()
            rec.deduction_statutory_applied = wf["statutory_applied"]
            rec.pension_deduction_applied = wf["pension_applied"]
            rec.pension_deduction_deferred = wf["pension_deferred"]
            rec.loan_deduction_applied = wf["loan_applied"]
            rec.loan_deduction_deferred = wf["loan_deferred"]
            rec.other_deduction_applied = wf["other_applied"]
            rec.other_deduction_deferred = wf["other_deferred"]

    def _deduction_waterfall(self):
        """CT art. 107 waterfall of this payslip (pure math + live quota).

        The loan installments come from ``l10n_ec_loans`` via ``getattr``
        (the field only exists when that module is installed) and the
        quota cap from ``ir.config_parameter``
        (``l10n_ec.tope_descuento_decreto``) — no hardcoded percentages.
        """
        self.ensure_one()
        params = self._get_required_param("l10n_ec.tope_descuento_decreto")
        return deduction_waterfall(
            gross_pay=self.total_income + self.total_benefits_cash,
            iess_personal=self.iess_personal,
            income_tax=self.income_tax,
            pension_alimenticia=self.pension_alimenticia,
            loan_installments=float(getattr(self, "loan_deduction", 0.0) or 0.0),
            other_deductions=self.advances,
            quota_pct=params["l10n_ec.tope_descuento_decreto"],
        )

    @api.depends(
        "total_income",
        "iess_personal",
        "employee_id",
        "date_start",
        "date_end",
        "contract_id.l10n_ec_projected_expenses",
    )
    def _compute_income_tax(self):
        """Impuesto a la renta — cumulative YTD re-projection (M8)."""
        for rec in self:
            rec.income_tax = rec._income_tax_withholding()

    def _income_tax_withholding(self):
        """Cumulative withholding per Res. NAC-DGERCGC25-00000043 (M8).

        The annual projection is rebuilt from what has actually been
        perceived year-to-date (not a flat monthly×12 every month) and the
        tax already withheld is discounted — see
        ``calc.income_tax_withholding_ytd`` for the pure algorithm.
        """
        self.ensure_one()
        if not (self.employee_id and self.date_start):
            return 0.0
        year = self.date_start.year
        months_elapsed = max(1, min(12, (self.date_end or self.date_start).month))

        prior = self.env["l10n_ec.payslip"].sudo().search(
            [
                ("employee_id", "=", self.employee_id.id),
                ("date_start", ">=", date(year, 1, 1)),
                ("date_start", "<=", date(year, 12, 31)),
                ("state", "!=", "cancel"),
                ("id", "not in", self.ids),
            ]
        )
        ytd_gross = sum(p.total_income for p in prior)
        ytd_iess = sum(p.iess_personal for p in prior)
        ytd_tax = sum(p.income_tax for p in prior)

        # Rebaja tributaria (LORTI art. 10 / family loads).
        basket_model = self.env["l10n_ec.family.basket"]
        projected_expenses = 0.0
        if self.contract_id:
            projected_expenses = self.contract_id.l10n_ec_projected_expenses
        loads = self.employee_id.l10n_ec_family_loads or 0
        catastrophic_disease = self.employee_id.l10n_ec_catastrophic_disease
        rebate = basket_model.calculate_rebate(
            projected_expenses, loads, catastrophic_disease, year=year
        )

        tax_table = self.env["l10n_ec.tax.table"]
        return calc.income_tax_withholding_ytd(
            self.total_income,
            self.iess_personal,
            ytd_gross,
            ytd_iess,
            ytd_tax,
            months_elapsed,
            lambda base: tax_table.get_tax_for_base(base, year=year),
            rebate,
        )

    # ------------------------------------------------------------------
    # OVERTIME FROM ATTENDANCE (M7) — runs on create and from the explicit
    # action, NEVER inside a compute. Manual overrides are preserved and
    # CT art. 55 caps are enforced at assignment.
    # ------------------------------------------------------------------
    def _compute_overtime_from_attendance(self):
        """Assign overtime hour fields from attendance.

        Classification (CT art. 55):
        * Sunday or Ecuadorian holiday: every hour is extraordinaria
          (+100%);
        * Monday–Saturday: hours beyond the contract's daily schedule are
          suplementarias (+50%) — ordinary Saturday hours are NOT +100%.

        Skips records with a manual override or with the engine disabled.
        """
        for rec in self:
            if rec.overtime_manual or not rec.overtime_from_attendance:
                continue
            by_day = rec._attendance_overtime_by_day()
            supp = sum(supp for supp, _extra in by_day.values())
            extra = sum(extra for _supp, extra in by_day.values())
            error = rec._overtime_buckets_error(by_day)
            if error:
                raise ValidationError(error)
            rec.with_context(l10n_ec_auto_overtime=True).write(
                {
                    "overtime_hours": supp,
                    "supplementary_hours": extra,
                }
            )

    def action_compute_overtime_from_attendance(self):
        """Explicit (re)compute from attendance, overriding manual values."""
        for rec in self:
            rec.with_context(l10n_ec_auto_overtime=True).write(
                {"overtime_manual": False}
            )
        self._compute_overtime_from_attendance()
        return True

    def _attendance_overtime_by_day(self):
        """Local-date → (suplementarias +50%, extraordinarias +100%).

        Daily schedule hours come from the contract's resource calendar
        (fallback 8 h/day). The weekday/holiday test uses the attendance
        converted to the user's timezone (Odoo stores UTC), so a 00:30 UTC
        check-in is classified with the correct Ecuadorian calendar day.
        """
        self.ensure_one()
        by_day = {}
        if not (self.employee_id and self.date_start and self.date_end):
            return by_day
        schedule_hours = 8.0
        calendar = getattr(self.contract_id, "resource_calendar_id", None)
        if calendar and calendar.hours_per_day:
            schedule_hours = calendar.hours_per_day
        holidays = self._ec_holiday_dates(self.date_start, self.date_end)

        attendances = self.env["hr.attendance"].search(
            [
                ("employee_id", "=", self.employee_id.id),
                ("check_in", ">=", self.date_start),
                ("check_out", "<=", self.date_end),
            ]
        )
        # Aggregate total hours per LOCAL calendar day first (split shifts
        # must not dodge the daily schedule), then classify the day.
        day_hours = {}
        day_is_extraordinary = {}
        for att in attendances:
            if not att.check_in or not att.check_out:
                continue
            local_in = fields.Datetime.context_timestamp(att, att.check_in)
            day = local_in.date()
            hours = (att.check_out - att.check_in).total_seconds() / 3600.0
            if hours <= 0:
                continue
            day_hours[day] = day_hours.get(day, 0.0) + hours
            day_is_extraordinary[day] = (
                day.weekday() in (5, 6) or day in holidays  # Art. 55(4): Sat + Sun = +100%
            )

        by_day = {}
        for day, hours in day_hours.items():
            if day_is_extraordinary[day]:
                by_day[day] = (0.0, hours)
            else:
                by_day[day] = (max(0.0, hours - schedule_hours), 0.0)
        return by_day

    def _ec_holiday_dates(self, date_from, date_to):
        """Ecuadorian national holidays within [date_from, date_to].

        Source of truth: ``l10n_ec.holiday`` records
        (data/l10n_ec_holiday_data.xml — official national calendar).
        Years without records fall back to the pure Easter-based
        computation in ``calc.ec_holidays``.
        """
        self.ensure_one()
        Holiday = self.env["l10n_ec.holiday"]
        holidays = set()
        for year in range(date_from.year, date_to.year + 1):
            year_records = Holiday.search(
                [
                    ("date", ">=", date(year, 1, 1)),
                    ("date", "<=", date(year, 12, 31)),
                ]
            )
            if year_records:
                holidays.update(rec.date for rec in year_records)
            else:
                holidays.update(calc.ec_holidays(year))
        return {d for d in holidays if date_from <= d <= date_to}

    def _overtime_buckets_error(self, by_day):
        """CT art. 55 caps over the per-day split: 4 h/24h day, 12 h/week."""
        self.ensure_one()
        params = self._get_required_param(
            "l10n_ec.horas_max_dia", "l10n_ec.horas_max_semana"
        )
        max_day = params["l10n_ec.horas_max_dia"]
        max_week = params["l10n_ec.horas_max_semana"]

        weekly = {}
        violations = []
        for day, (supp, extra) in sorted(by_day.items()):
            total = supp + extra
            if total <= 0:
                continue
            day_error = calc.check_daily_overtime(
                total, max_day, day.strftime("%d/%m/%Y")
            )
            if day_error:
                violations.append(day_error)
            iso = day.isocalendar()
            weekly[(iso[0], iso[1])] = weekly.get((iso[0], iso[1]), 0.0) + total
        for (iso_year, iso_week), total in sorted(weekly.items()):
            week_error = calc.check_weekly_overtime(
                total, max_week, "Semana ISO %d/%02d" % (iso_year, iso_week)
            )
            if week_error:
                violations.append(week_error)
        if not violations:
            return None
        return (
            "LÍMITE LEGAL DE HORAS EXTRAS EXCEDIDO "
            "(art. 55 Código del Trabajo)\n\n" + "\n\n".join(violations)
        )

    # ------------------------------------------------------------------
    # IESS — LSS art. 11 / CUMPLIMIENTO §5.3
    #   personal 9.45% | patronal 11.15% + SECAP 0.5% + IECE 0.5% = 12.15%
    #   base = FULL remuneration (no ceiling exists in Ecuadorian law — the
    #   former 25×SBU cap was fabricated and removed in the 2026-12 legal
    #   convergence review)
    # ------------------------------------------------------------------
    @api.depends("total_income")
    def _compute_iess(self):
        """Compute every IESS contribution on the full remuneration.

        All rates (9.45/11.15/0.5/0.5) are read from ir.config_parameter —
        nothing is hardcoded.
        """
        params = self._get_required_param(
            "l10n_ec.iess_aporte_personal",
            "l10n_ec.iess_aporte_patronal",
            "l10n_ec.iess_secap",
            "l10n_ec.iess_iece",
        )

        for rec in self:
            contrib = calc.iess_contributions(
                rec.total_income,
                params["l10n_ec.iess_aporte_personal"],
                params["l10n_ec.iess_aporte_patronal"],
                params["l10n_ec.iess_secap"],
                params["l10n_ec.iess_iece"],
            )
            rec.iess_contribution_base = contrib["base"]
            rec.iess_personal = contrib["personal"]
            rec.iess_employer = contrib["patronal"]
            rec.iess_secap = contrib["secap"]
            rec.iess_iece = contrib["iece"]
            rec.iess_employer_total = contrib["employer_total"]

    # ------------------------------------------------------------------
    # BENEFITS — décimos, fondos de reserva (KB_LABOR_SBU_DECIMOS /
    # KB_LABOR_FONDOS_RESERVA)
    # ------------------------------------------------------------------
    @api.depends(
        "total_income",
        "days_worked",
        "date_start",
        "date_end",
        "contract_id.l10n_ec_accumulate_13",
        "contract_id.l10n_ec_accumulate_14",
        "contract_id.l10n_ec_accumulate_reserve",
        "contract_id.date_start",
    )
    def _compute_benefits(self):
        params = self._get_required_param(
            "l10n_ec.sbu",
            "l10n_ec.decimo_tercero_divisor",
            "l10n_ec.fondos_reserva",
            "l10n_ec.fondos_reserva_meses",
        )
        sbu = params["l10n_ec.sbu"]
        divisor = params["l10n_ec.decimo_tercero_divisor"]
        fondos_rate = params["l10n_ec.fondos_reserva"]
        fondos_months = int(params["l10n_ec.fondos_reserva_meses"])

        for rec in self:
            # Décimo Tercero: Total Income / 12 (KB §2.1)
            rec.thirteenth = calc.decimo_tercero_proporcional(
                rec.total_income, divisor
            )

            # Décimo Cuarto: SBU / 360 × days worked (KB §3.4)
            rec.fourteenth = calc.decimo_cuarto_proporcional(
                sbu, rec.days_worked
            )

            # Fondos de Reserva: 8.33% from month 13 onwards, on the full
            # remuneration (CT arts. 196/197; LSS art. 11 — no ceiling).
            months = 0
            contract = rec.contract_id
            if contract and contract.date_start:
                months = calc.months_of_service(
                    contract.date_start, rec.date_end or fields.Date.today()
                )
            rec.reserve_funds = calc.fondos_reserva_amount(
                rec.total_income,
                fondos_rate,
                months,
                fondos_months,
            )

            # Cash payout (Mensualizado) for décimos only.
            cash_total = 0.0
            if contract and not contract.l10n_ec_accumulate_13:
                cash_total += rec.thirteenth
            if contract and not contract.l10n_ec_accumulate_14:
                cash_total += rec.fourteenth

            # Fondos de Reserva are NEVER paid as cash in the rol de pagos:
            # since the 2009 monthly-payment reform they are deposited to the
            # IESS with the monthly planilla (KB_IESS_2026 §3.2 — "Mensualizado
            # (IESS): paid monthly through IESS (default)"; CUMPLIMIENTO §5.4
            # "Mensual vía IESS"). The amount is an employer obligation, not
            # part of the employee's net wage.
            rec.total_benefits_cash = cash_total

    # ------------------------------------------------------------------
    # OVERTIME CAPS — Código del Trabajo art. 55
    #   * max 4 supplementary+extraordinary hours per 24h day
    #   * max 12 supplementary+extraordinary hours per week
    # ------------------------------------------------------------------
    @api.constrains(
        "overtime_hours",
        "supplementary_hours",
        "days_worked",
        "date_start",
        "date_end",
    )
    def _check_overtime_limits(self):
        for rec in self:
            message = rec._overtime_limit_error()
            if message:
                raise ValidationError(message)

    def _overtime_limit_error(self):
        """Hard validation of both art. 55 caps.

        Layer 1 — attendance based (precise): per calendar day and per ISO
        week built from the attendance records of the period.
        Layer 2 — prorated period validation for manually entered hours
        (daily = 4 h × days, weekly = 12 h × days / 7).
        """
        self.ensure_one()
        params = self._get_required_param(
            "l10n_ec.horas_max_dia", "l10n_ec.horas_max_semana"
        )
        max_day = params["l10n_ec.horas_max_dia"]
        max_week = params["l10n_ec.horas_max_semana"]

        messages = []

        # Layer 1: precise daily/weekly buckets from attendance.
        daily, weekly = self._attendance_overtime_buckets()
        bad_days = sorted(
            (day, hours)
            for day, hours in daily.items()
            if hours > max_day + 1e-9
        )
        if bad_days:
            detail = ", ".join(
                "%s (%.1f h)" % (day.strftime("%d/%m/%Y"), hours)
                for day, hours in bad_days[:5]
            )
            extra = "" if len(bad_days) <= 5 else " …"
            messages.append(
                "Días que exceden las %.0f horas suplementarias+"
                "extraordinarias en 24 horas:\n  %s%s" % (max_day, detail, extra)
            )

        bad_weeks = sorted(
            (key, hours)
            for key, hours in weekly.items()
            if hours > max_week + 1e-9
        )
        if bad_weeks:
            detail = ", ".join(
                "semana ISO %s/%02d (%.1f h)" % (key[0], key[1], hours)
                for key, hours in bad_weeks[:5]
            )
            extra = "" if len(bad_weeks) <= 5 else " …"
            messages.append(
                "Semanas que exceden las %.0f horas suplementarias+"
                "extraordinarias por semana consecutiva:\n  %s%s"
                % (max_week, detail, extra)
            )

        # Layer 2: prorated period limits (manual entries / no attendance).
        period_message = calc.check_overtime_caps(
            self.overtime_hours + self.supplementary_hours,
            self.days_worked
            or calc.days_inclusive(self.date_start, self.date_end),
            max_day,
            max_week,
        )
        if period_message:
            messages.append(period_message)

        if not messages:
            return None
        return (
            "LÍMITE LEGAL DE HORAS EXTRAS EXCEDIDO "
            "(art. 55 Código del Trabajo)\n\n" + "\n\n".join(messages)
        )

    def _attendance_overtime_buckets(self):
        """Overtime hours aggregated per day and per ISO week.

        Uses the same corrected classification as the assignment engine
        (M7): Sunday/holiday hours are extraordinarias, weekday/Saturday
        hours beyond the contract schedule are suplementarias. Only
        suplementarias+extraordinarias are subject to the art. 55 caps (the
        nocturna +25% surcharge applies to regular night shift hours, not
        to overtime).
        """
        self.ensure_one()
        daily = {}
        weekly = {}
        for day, (supp, extra) in self._attendance_overtime_by_day().items():
            overtime = supp + extra
            if overtime <= 0:
                continue
            iso = day.isocalendar()
            week_key = (iso[0], iso[1])
            daily[day] = daily.get(day, 0.0) + overtime
            weekly[week_key] = weekly.get(week_key, 0.0) + overtime
        return daily, weekly

    # ------------------------------------------------------------------
    # DEDUCTION CAPS — 40% of the liquid salary (IESS + other obligations)
    # and 30% BIESS quota for general assets/credit cases (BIESS Manual);
    # pensiones alimenticias are legally priority and EXEMPT.
    # ------------------------------------------------------------------
    @api.constrains(
        "advances",
        "pension_alimenticia",
        "total_income",
        "income_tax",
        "iess_personal",
    )
    def _check_deduction_limits(self):
        for rec in self:
            message = rec._deduction_limit_error()
            if message:
                raise ValidationError(message)

    def _deduction_limit_error(self):
        """Validate the monthly deduction caps against the liquid salary.

        Liquid salary (salario líquido) = total income − IESS personal −
        income tax. ``loan_deduction`` (l10n_ec_loans) is included through
        getattr and is re-validated in ``action_confirm`` because a computed
        field of another module cannot be declared in ``@api.constrains``.
        """
        self.ensure_one()
        params = self._get_required_param(
            "l10n_ec.tope_descuento_porcentaje",
            "l10n_ec.tope_descuento_decreto",
        )
        liquid = max(
            0.0, self.total_income - self.iess_personal - self.income_tax
        )
        loans = float(getattr(self, "loan_deduction", 0.0) or 0.0)
        credit_deductions = loans + self.advances
        # Caps target embargos / credit installments ONLY. The statutory
        # withholdings (IESS personal, income tax) are legal obligations
        # collected at source — they are NOT "descuentos" and never
        # consume the caps (basis: CT art. 91 inembargabilidad salvo
        # pensiones + BIESS credit policy "cuota máxima de haberes
        # líquidos", which govern loan capacity). Pensiones alimenticias
        # are priority and exempt — included in total, subtracted by the
        # pure check as priority.
        total_deductions = credit_deductions + self.pension_alimenticia
        violations = calc.check_deduction_caps(
            liquid,
            total_deductions,
            credit_deductions,
            cap_pct=params["l10n_ec.tope_descuento_porcentaje"],
            decreto_pct=params["l10n_ec.tope_descuento_decreto"],
            priority_deductions=self.pension_alimenticia,
        )
        if not violations:
            return None
        return (
            "LÍMITE DE DESCUENTOS EXCEDIDO (CT art. 91: la remuneración es "
            "inembargable salvo pensiones alimenticias; topes "
            "administrativos configurables del salario líquido)\n\n"
            + "\n\n".join(violations)
            + "\n\nLas pensiones alimenticias tienen derecho preferente: se "
            "descuentan primero y no consumen el tope. Reduzca los préstamos/"
            "anticipos o programe su descuento en otro periodo."
        )

    def _check_deduction_waterfall(self):
        """Block confirmation while CT art. 107 installments are deferred.

        The waterfall withholds the préstamo installments / other discounts
        only up to the quota cap and the remaining net; the excess is
        DEFERRED.  Confirming with a deferral would mark loan installments
        as paid without having withheld them, so the payslip is blocked
        until the deferred amounts are rescheduled to a later period (or
        the discounts are reduced).
        """
        self.ensure_one()
        wf = self._deduction_waterfall()
        loan_deferred = wf["loan_deferred"]
        other_deferred = wf["other_deferred"]
        if loan_deferred <= 0.0 and other_deferred <= 0.0:
            return
        raise UserError(
            _(
                "DESCUENTOS DIFERIDOS — NETO INSUFICIENTE (CT art. 107: "
                "los descuentos se pagan por orden de prelación IESS/"
                "impuesto a la renta → pensiones alimenticias → préstamos "
                "(hasta la cuota) → otros).\n\n"
                "Prestamos diferidos: $%(loans)s\n"
                "Otros descuentos diferidos: $%(others)s\n\n"
                "Estos montos NO se descuentan en este periodo y las cuotas "
                "afectadas NO se marcarán como pagadas. Reprograme las cuotas "
                "a periodos posteriores o reduzca los descuentos y confirme "
                "de nuevo."
            )
            % {"loans": "%.2f" % loan_deferred, "others": "%.2f" % other_deferred}
        )

    # ------------------------------------------------------------------
    # FORM 107 / RDEP — annual casilleros aggregated from ACTUAL payslips
    # (M2b). No ×12 projections: every figure is summed over the real payslips
    # of the fiscal year. The official SRI Form 107 is produced by the
    # l10n_ec_reports wizard (report_lib.form107_calculate); this report is
    # the employer-side annual summary per employee.
    # ------------------------------------------------------------------
    def _overtime_pay_split(self):
        """(suplementarias, extraordinarias, nocturnas) pay of the period."""
        self.ensure_one()
        recargos = self._get_required_param(
            "l10n_ec.horas_suplementarias_recargo",
            "l10n_ec.horas_extraordinarias_recargo",
            "l10n_ec.trabajo_nocturno_recargo",
        )
        return (
            calc.overtime_amount(
                self.overtime_hours, self.wage,
                recargos["l10n_ec.horas_suplementarias_recargo"],
            ),
            calc.overtime_amount(
                self.supplementary_hours, self.wage,
                recargos["l10n_ec.horas_extraordinarias_recargo"],
            ),
            calc.overtime_amount(
                self.night_hours, self.wage,
                recargos["l10n_ec.trabajo_nocturno_recargo"],
            ),
        )

    def get_rdep_data(self, year=None):
        """RDEP/Form 107 casilleros per employee and fiscal year.

        Aggregates the real payslips of the year (state ≠ cancel) — never a
        monthly × 12 projection. Returns one dict per employee/year:

        * ``301`` sueldos y salarios (wage + commissions + bonuses)
        * ``303`` horas suplementarias/extraordinarias/nocturnas (recargos)
        * ``311`` décimo tercero, ``313`` décimo cuarto, ``315`` fondos de
          reserva (provisiones del ejercicio)
        * ``349`` total ingresos percibidos (301+303+311+313+315)
        * ``351`` aporte personal IESS, ``381`` impuesto a la renta retenido
        """
        rows = []
        for rec in self:
            fiscal_year = int(year or rec.date_start.year)
            if any(
                row["employee"] == rec.employee_id
                and row["year"] == fiscal_year
                for row in rows
            ):
                continue
            slips = self.sudo().search(
                [
                    ("employee_id", "=", rec.employee_id.id),
                    ("date_start", ">=", date(fiscal_year, 1, 1)),
                    ("date_start", "<=", date(fiscal_year, 12, 31)),
                    ("state", "!=", "cancel"),
                ]
            )
            c301 = sum(s.wage + s.commission + s.bonus for s in slips)
            c303 = 0.0
            for s in slips:
                sup, extra, night = s._overtime_pay_split()
                c303 += sup + extra + night
            c311 = sum(s.thirteenth for s in slips)
            c313 = sum(s.fourteenth for s in slips)
            c315 = sum(s.reserve_funds for s in slips)
            rows.append(
                {
                    "employee": rec.employee_id,
                    "year": fiscal_year,
                    "casillero_301": c301,
                    "casillero_303": c303,
                    "casillero_311": c311,
                    "casillero_313": c313,
                    "casillero_315": c315,
                    "casillero_349": c301 + c303 + c311 + c313 + c315,
                    "casillero_351": sum(s.iess_personal for s in slips),
                    "casillero_381": sum(s.income_tax for s in slips),
                    "payslips": len(slips),
                }
            )
        return rows

    # ------------------------------------------------------------------
    # POSTING — journal entry on confirmation.
    #
    # The aporte personal is credited to the SAME "IESS Aporte Personal por
    # Pagar" account (see l10n_ec_payroll_calc.ACCOUNT_CODES) that the 70%
    # of the IVA retention destined to the IESS must use (l10n_ec_withholding,
    # owned by another agent — coordinate through those constants only).
    # ------------------------------------------------------------------
    def _resolve_account(self, key):
        """Resolve an account by ordered candidate codes + name pattern."""
        codes = list(calc.ACCOUNT_CODES[key])
        pattern = calc.ACCOUNT_NAME_PATTERNS[key]
        company = self.contract_id.company_id or self.env.company
        # Odoo 18 removed account.account.company_id in favour of the
        # company_ids Many2many + record rules (see the identical pattern
        # in l10n_ec_customs._l10n_ec_account_domain): filter on
        # company_ids — accounts shared with several companies match too.
        candidates = self.env["account.account"].sudo().search(
            [("code", "in", codes), ("company_ids", "in", company.id)],
            order="code",
        )
        for account in candidates:
            if re.search(pattern, account.name or "", re.IGNORECASE):
                return account
        if len(candidates) == 1:
            # Single candidate with a different name (custom CoA): accept it
            # but make it visible in the log for the accountants.
            _logger.warning(
                "l10n_ec payroll: using account %s (%s) for '%s' — name does "
                "not match the expected pattern %r.",
                candidates.code, candidates.name, key, pattern,
            )
            return candidates[0]
        return self.env["account.account"]

    def _resolve_payroll_accounts(self):
        """Resolve every account needed for the payslip journal entry.

        Returns ``None`` when the chart of accounts is not installed yet
        (nothing to post against), otherwise a dict ``key -> record``.
        """
        keys = (
            "gasto_sueldos",
            "gasto_decimo_13",
            "gasto_decimo_14",
            "gasto_aporte_patronal",
            "gasto_fondos_reserva",
            "iess_aporte_personal",
            "iess_aporte_patronal",
            "iess_fondos_reserva",
            "iess_prestamos",
            "impuesto_renta",
            "otras_cuentas_por_cobrar",
            "decimo_13_por_pagar",
            "decimo_14_por_pagar",
            "sueldos_por_pagar",
        )
        accounts = {key: self._resolve_account(key) for key in keys}
        core = ("gasto_sueldos", "iess_aporte_personal", "sueldos_por_pagar")
        if all(not accounts[key] for key in core):
            return None
        return accounts

    def _get_payroll_journal(self):
        company = self.contract_id.company_id or self.env.company
        code = (
            self.env["ir.config_parameter"]
            .sudo()
            .get_param("l10n_ec.payroll_journal_code", "")
        )
        domain = [("company_id", "=", company.id), ("type", "=", "general")]
        if code:
            journal = self.env["account.journal"].sudo().search(
                domain + [("code", "=", code.strip())], limit=1
            )
            if journal:
                return journal
        return self.env["account.journal"].sudo().search(domain, limit=1)

    def _create_account_move(self):
        """Create/post the payroll journal entry (NEC chart of accounts)."""
        self.ensure_one()
        if self.move_id:
            return
        accounts = self._resolve_payroll_accounts()
        if accounts is None:
            _logger.warning(
                "l10n_ec.payslip '%s': Ecuador payroll accounts not found in "
                "the chart of accounts — journal entry skipped. Install/"
                "configure the EC chart (l10n_ec_base) to post payroll.",
                self.name,
            )
            return

        contract = self.contract_id
        d13_cash = self.thirteenth if (
            contract and not contract.l10n_ec_accumulate_13
        ) else 0.0
        d14_cash = self.fourteenth if (
            contract and not contract.l10n_ec_accumulate_14
        ) else 0.0
        loans_iess = 0.0
        loans_company = 0.0
        if "loan_deduction_iess" in self._fields:
            loans_iess = float(self.loan_deduction_iess or 0.0)
            loans_company = float(self.loan_deduction_company or 0.0)
        elif "loan_deduction" in self._fields:
            # Fallback: whole loan deduction treated as credit/asset case.
            loans_company = float(self.loan_deduction or 0.0)

        # CT art. 107 waterfall: only the APPLIED part of each deduction is
        # withheld from the pay, so the liabilities are credited with the
        # applied amounts (deferred installments are neither withheld nor
        # marked paid — confirmation is blocked while a deferral exists).
        wf = self._deduction_waterfall()
        total_loans = loans_iess + loans_company
        if total_loans > 0.0:
            loans_iess_applied = calc._money(
                wf["loan_applied"] * loans_iess / total_loans
            )
        else:
            loans_iess_applied = 0.0
        loans_company_applied = calc._money(
            wf["loan_applied"] - loans_iess_applied
        )

        # (account key, debit, credit) — amounts must balance exactly:
        #   gross + accrued décimos + employer IESS + reserve    (debits)
        #   = IESS withholdings + tax + loans + advances + net payable
        #     + un-paid décimo provisions                        (credits)
        raw_lines = [
            ("gasto_sueldos", self.total_income, 0.0),
            ("gasto_decimo_13", self.thirteenth, 0.0),
            ("gasto_decimo_14", self.fourteenth, 0.0),
            ("gasto_aporte_patronal", self.iess_employer_total, 0.0),
            ("gasto_fondos_reserva", self.reserve_funds, 0.0),
            ("iess_aporte_personal", 0.0, wf["iess_personal_applied"]),
            ("iess_aporte_patronal", 0.0, self.iess_employer_total),
            ("iess_fondos_reserva", 0.0, self.reserve_funds),
            ("impuesto_renta", 0.0, wf["income_tax_applied"]),
            ("iess_prestamos", 0.0, loans_iess_applied),
            (
                "otras_cuentas_por_cobrar",
                0.0,
                loans_company_applied + wf["other_applied"],
            ),
            # Provision of the décimos NOT paid in cash this period
            # (acumulado mode); the cash part flows through net_wage.
            ("decimo_13_por_pagar", 0.0, self.thirteenth - d13_cash),
            ("decimo_14_por_pagar", 0.0, self.fourteenth - d14_cash),
            (
                "sueldos_por_pagar",
                0.0,
                self.net_wage + wf["pension_applied"],
            ),
        ]

        missing = sorted(
            key
            for key, debit, credit in raw_lines
            if (debit or credit) and not accounts.get(key)
        )
        if missing:
            raise UserError(
                _(
                    "Cannot post the payroll journal entry: missing account(s) "
                    "%(keys)s in the chart of accounts. Expected codes: "
                    "%(codes)s."
                )
                % {
                    "keys": ", ".join(missing),
                    "codes": "; ".join(
                        "%s=%s"
                        % (key, "/".join(calc.ACCOUNT_CODES[key]))
                        for key in missing
                    ),
                }
            )

        journal = self._get_payroll_journal()
        if not journal:
            raise UserError(
                _(
                    "No 'Miscellaneous' (general) journal found for company "
                    "%(company)s. Create one so the payroll can be posted."
                )
                % {"company": (self.contract_id.company_id or self.env.company).display_name}
            )

        label = _("Payroll %(name)s") % {"name": self.name or ""}
        line_ids = []
        total_debit = 0.0
        total_credit = 0.0
        wages_line_index = None
        for key, debit, credit in raw_lines:
            debit = round(debit or 0.0, 2)
            credit = round(credit or 0.0, 2)
            if debit == 0.0 and credit == 0.0:
                continue
            if key == "sueldos_por_pagar":
                wages_line_index = len(line_ids)
            total_debit = round(total_debit + debit, 2)
            total_credit = round(total_credit + credit, 2)
            line_ids.append(
                (
                    0,
                    0,
                    {
                        "name": label,
                        "account_id": accounts[key].id,
                        "debit": debit,
                        "credit": credit,
                    },
                )
            )

        # Rounding residual goes to the wages-payable (balancing) line.
        residual = round(total_debit - total_credit, 2)
        if residual and wages_line_index is not None:
            vals = line_ids[wages_line_index][2]
            new_credit = round(vals["credit"] + residual, 2)
            if new_credit >= 0:
                vals["credit"] = new_credit
            else:
                vals["credit"] = 0.0
                vals["debit"] = round(-new_credit, 2)
        elif residual:
            # No payable line to absorb it: create one.
            line_ids.append(
                (
                    0,
                    0,
                    {
                        "name": label,
                        "account_id": accounts["sueldos_por_pagar"].id,
                        "debit": round(-residual, 2) if residual < 0 else 0.0,
                        "credit": round(residual, 2) if residual > 0 else 0.0,
                    },
                )
            )

        move = (
            self.env["account.move"]
            .sudo()
            .create(
                {
                    "journal_id": journal.id,
                    "date": self.date_end or fields.Date.today(),
                    "ref": self.name or "",
                    "line_ids": line_ids,
                }
            )
        )
        try:
            move.action_post()
        except Exception:
            _logger.exception(
                "l10n_ec.payslip '%s': could not post journal entry %s "
                "(kept as draft).", self.name, move.name,
            )
        self.write({"move_id": move.id, "journal_entry": move.name})
        _logger.info(
            "l10n_ec.payslip '%s': journal entry %s created (aporte personal "
            "$%.2f → %s).",
            self.name,
            move.name,
            self.iess_personal,
            accounts["iess_aporte_personal"].display_name,
        )

    # ------------------------------------------------------------------
    def action_confirm(self):
        for rec in self:
            # Hard validations (art. 55 caps + deduction caps incl. loans
            # + CT art. 107: no deferred installment may be marked paid)
            rec._check_overtime_limits()
            rec._check_deduction_limits()
            rec._check_deduction_waterfall()
            rec._create_account_move()
        self.write({"state": "done"})

    # ------------------------------------------------------------------
    # ORM overrides — batched create (Odoo 18 requires @api.model_create_multi)
    # and manual-overtime bookkeeping.
    # ------------------------------------------------------------------
    @api.model_create_multi
    def create(self, vals_list):
        hour_fields = ("overtime_hours", "supplementary_hours", "night_hours")
        for vals in vals_list:
            if any(field in vals for field in hour_fields) and "overtime_manual" not in vals:
                # Hours given explicitly on creation = manual override.
                vals["overtime_manual"] = True
        records = super().create(vals_list)
        for res in records:
            if not res.name:
                res.name = f"{res.employee_id.name} - {res.date_start}"
        # Attendance overtime engine runs on creation (never in a compute).
        records._compute_overtime_from_attendance()
        return records

    def write(self, vals):
        hour_fields = {"overtime_hours", "supplementary_hours", "night_hours"}
        if hour_fields & set(vals) and not self.env.context.get(
            "l10n_ec_auto_overtime"
        ):
            # Manual edit: the attendance engine must not overwrite it.
            vals = dict(vals, overtime_manual=True)
        return super().write(vals)
