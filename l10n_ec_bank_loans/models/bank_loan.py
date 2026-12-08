# -*- coding: utf-8 -*-
"""External bank & BIESS loans repaid through payroll deduction.

Distinguishes from ``l10n_ec_employee_loans`` (internal company→worker loans):
this module tracks loans the worker owes to a **third-party bank or BIESS**,
repaid via payroll deduction routed to the lender.

Legal base (Ecuadorian law only):
  * BIESS Manual de Crédito: quota ≤ **30% of net salary** (haberes líquidos).
  * CT Art. 91: inembargabilidad — a worker's salary is unattachable except
    for pensiones alimenticias (preferent, exempt from cap) and agreed loan
    deductions within the cap.
  * CT Art. 107: discount priority waterfall (IESS → pensiones → préstamos →
    otros) — implemented in the payslip deduction engine.
  * BIESS rate bands: quirografario 6.50–12.99% (≤60 months);
    hipotecario 2.99–8.74% (≤300 months).

The quota cap is enforced at activation and on every edit — it is NOT a
configurable default the user can raise for BIESS loans.
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

# BIESS statutory rate bands and terms (Manual de Crédito).
BIESS_BANDS = {
    "biess_quirografario": {
        "min_rate": 6.50, "max_rate": 12.99, "max_term_months": 60,
    },
    "biess_hipotecario": {
        "min_rate": 2.99, "max_rate": 8.74, "max_term_months": 300,
    },
}

# Hard legal quota cap (BIESS Manual de Crédito): 30% of net salary.
QUOTA_CAP_PCT = 30.0


class L10nEcBankLoan(models.Model):
    """External bank / BIESS loan repaid by payroll deduction."""
    _name = "l10n_ec.bank.loan"
    _description = "External Bank / BIESS Loan"
    _order = "date_start desc, id desc"

    name = fields.Char("Loan Reference", required=True)
    employee_id = fields.Many2one("hr.employee", "Employee", required=True)
    lender = fields.Char(
        "Lender (Bank / BIESS)", required=True,
        help="Financial institution holding the loan (bank or BIESS).",
    )

    loan_type = fields.Selection(
        [
            ("bank_quirografario", "Bank — Quirografario"),
            ("bank_hipotecario", "Bank — Hipotecario"),
            ("biess_quirografario", "BIESS — Quirografario"),
            ("biess_hipotecario", "BIESS — Hipotecario"),
        ],
        string="Loan Type",
        required=True,
        default="bank_quirografario",
    )

    principal = fields.Float("Principal (USD)", required=True)
    annual_rate = fields.Float(
        "Annual Rate (%)", required=True,
        help="Nominal annual interest rate.",
    )
    term_months = fields.Integer("Term (months)", required=True)
    date_start = fields.Date("Start Date", required=True, default=fields.Date.today)

    monthly_quota = fields.Float(
        "Monthly Quota (USD)",
        compute="_compute_monthly_quota",
        store=True,
        readonly=False,
        help="Fixed monthly installment deducted from payroll.",
    )

    outstanding_balance = fields.Float(
        "Outstanding Balance",
        compute="_compute_outstanding",
        store=True,
        readonly=False,
    )

    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("active", "Active (Deducting)"),
            ("paid", "Paid Off"),
            ("cancelled", "Cancelled"),
        ],
        default="draft",
        string="Status",
    )

    is_biess = fields.Boolean(
        string="Is BIESS Loan",
        compute="_compute_is_biess",
        store=True,
    )

    company_id = fields.Many2one(
        related="employee_id.company_id", store=True
    )

    notes = fields.Text("Notes")

    # ---------------------------------------------------------------
    # Computes
    # ---------------------------------------------------------------
    @api.depends("loan_type")
    def _compute_is_biess(self):
        for rec in self:
            rec.is_biess = rec.loan_type.startswith("biess_")

    @api.depends("principal", "annual_rate", "term_months")
    def _compute_monthly_quota(self):
        """Amortizing installment: P·i / (1 − (1+i)^−n), i = annual/12/100.

        Falls back to principal/n when rate is 0.  Does not overwrite a
        manually-set quota on existing records (store + readonly=False).
        """
        for rec in self:
            if rec.principal <= 0 or rec.term_months <= 0:
                rec.monthly_quota = 0.0
                continue
            i = (rec.annual_rate or 0.0) / 100.0 / 12.0
            n = rec.term_months
            if i <= 0.0:
                rec.monthly_quota = round(rec.principal / n, 2)
            else:
                quota = rec.principal * i / (1 - (1 + i) ** -n)
                rec.monthly_quota = round(quota, 2)

    @api.depends("principal")
    def _compute_outstanding(self):
        for rec in self:
            if not rec.outstanding_balance:
                rec.outstanding_balance = rec.principal

    # ---------------------------------------------------------------
    # Constraints — the legal gates
    # ---------------------------------------------------------------
    @api.constrains("annual_rate", "loan_type", "term_months")
    def _check_biess_band(self):
        """BIESS loans must respect statutory rate bands and terms."""
        for rec in self:
            band = BIESS_BANDS.get(rec.loan_type)
            if not band:
                continue
            if not (band["min_rate"] <= rec.annual_rate <= band["max_rate"]):
                raise ValidationError(
                    _(
                        "BIESS Manual de Crédito: la tasa para %s debe estar "
                        "entre %.2f%% y %.2f%%. Registrada: %.2f%%."
                    )
                    % (
                        rec.loan_type,
                        band["min_rate"],
                        band["max_rate"],
                        rec.annual_rate,
                    )
                )
            if rec.term_months > band["max_term_months"]:
                raise ValidationError(
                    _(
                        "BIESS Manual de Crédito: el plazo máximo para %s es "
                        "%d meses. Registrado: %d meses."
                    )
                    % (rec.loan_type, band["max_term_months"], rec.term_months)
                )

    @api.constrains("principal", "term_months", "annual_rate")
    def _check_positive(self):
        for rec in self:
            if rec.principal <= 0:
                raise ValidationError(_("El principal debe ser positivo."))
            if rec.term_months <= 0:
                raise ValidationError(_("El plazo debe ser positivo."))

    # ---------------------------------------------------------------
    # Quota cap (30% net) — the core BIESS rule
    # ---------------------------------------------------------------
    def _get_net_salary(self, employee):
        """Net salary = wage − mandatory deductions (approx. for quota)."""
        contract = employee.contract_id
        wage = float(contract.wage if contract else 0.0)
        # Mandatory IESS personal 9.45% + income tax approximated by the
        # engine; for the quota we use wage − IESS personal as haberes
        # líquidos baseline (CT Art. 91 / BIESS Manual).
        iess_personal_pct = 9.45
        net = wage * (1 - iess_personal_pct / 100.0)
        return net

    def _other_active_loan_deduction(self, employee, exclude_id=None):
        """Sum of other active loan quotas already deducted from payroll."""
        domain = [
            ("employee_id", "=", employee.id),
            ("state", "=", "active"),
        ]
        if exclude_id:
            domain.append(("id", "!=", exclude_id))
        others = self.search(domain)
        return sum(others.mapped("monthly_quota"))

    def _check_quota_limit(self, net_salary, exclude_id=None):
        """BIESS Manual: total loan quota ≤ 30% of net salary.

        Returns (ok: bool, message: str).  Pensiones alimenticias are NOT
        counted here — they are preferent and exempt (CT Art. 91).
        """
        self.ensure_one()
        cap = net_salary * QUOTA_CAP_PCT / 100.0
        total = self.monthly_quota + self._other_active_loan_deduction(
            self.employee_id, exclude_id=self.id
        )
        if total > cap + 1e-6:
            return (
                False,
                _(
                    "BIESS Manual de Crédito: la cuota total de préstamos "
                    "(%.2f) excede el 30%% de los haberes líquidos (%.2f). "
                    "Tope permitido: %.2f."
                )
                % (total, net_salary, cap),
            )
        return (True, "")

    @api.constrains("monthly_quota", "state", "employee_id")
    def _enforce_quota_on_write(self):
        """Enforce the 30% cap whenever a loan becomes active or changes."""
        for rec in self:
            if rec.state != "active":
                continue
            net = rec._get_net_salary(rec.employee_id)
            if net <= 0:
                continue
            ok, msg = rec._check_quota_limit(net, exclude_id=rec.id)
            if not ok:
                raise ValidationError(msg)

    def action_activate(self):
        """Activate the loan after re-validating the quota cap."""
        for rec in self:
            if rec.state != "draft":
                raise ValidationError(
                    _("Solo se pueden activar préstamos en borrador.")
                )
            net = rec._get_net_salary(rec.employee_id)
            if net > 0:
                ok, msg = rec._check_quota_limit(net, exclude_id=rec.id)
                if not ok:
                    raise ValidationError(msg)
            rec.outstanding_balance = rec.principal
            rec.state = "active"

    def action_mark_paid(self):
        for rec in self:
            rec.outstanding_balance = 0.0
            rec.state = "paid"

    def action_cancel(self):
        for rec in self:
            rec.state = "cancelled"
