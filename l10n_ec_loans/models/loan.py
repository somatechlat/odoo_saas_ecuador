# -*- coding: utf-8 -*-
"""Employee loans (IESS / company) with deduction-cap enforcement.

Audit findings 9, 10 and 12:

* **Caps (finding 9)** are enforced at the loan/installment level BEFORE
  a loan can become active (hard stop on create-with-active-state and on
  activation), using the exact function and ``ir.config_parameter``
  values of the payslip engine
  (``l10n_ec_payroll_calc.check_deduction_caps`` via
  ``models/loan_deduction_caps.py`` — no duplicated constants). A
  per-month ``deduction_cap_preview`` shows the resulting deduction
  against the caps.
* **Citations (finding 10)**: the 30% BIESS quota cap is from the
  parameters grounded on CT art. 91 (remuneración inembargable salvo
  pensiones alimenticias) and the BIESS/IESS credit policy. "art. 119
  CT" is NOT a valid citation for them (art. 119 regulates advances on
  wages) and is never used here for the caps.
* **Interest rates (finding 12)**: there is NO implicit or fallback
  rate. A loan carries an explicit ``annual_interest_rate`` with a
  ``rate_source`` citation, or an explicit ``interest_free``
  declaration. Verified per-type rates ship as citable reference records
  (``l10n_ec.loan.rate``, Tarifario BIESS nov-2026) — never as silent
  defaults.
"""
from datetime import date, timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo import _
from odoo.tools.translate import _lt

from . import loan_deduction_caps as caps

try:
    from odoo.addons.l10n_ec_hr_payroll.models import (
        l10n_ec_payroll_calc as calc,
    )
except ImportError:  # pragma: no cover - standalone lint environments
    calc = None

# IESS contribution parameters read from ir.config_parameter — the same
# keys l10n_ec_payslip._compute_iess uses (no duplicated percentages).
# LSS art. 11: the base de aportación is the worker's TOTAL remuneration —
# there is NO contribution ceiling in Ecuadorian law (the former 25×SBU
# cap was a fabricated, foreign concept). Rates: 9.45% personal /
# 11.15% patronal / 0.5% SECAP / 0.5% IECE, applied to the full wage.
IESS_PARAM_KEYS = (
    "l10n_ec.iess_aporte_personal",
    "l10n_ec.iess_aporte_patronal",
    "l10n_ec.iess_secap",
    "l10n_ec.iess_iece",
)

RATE_MISSING_MESSAGE = _lt(
    "TASA DE INTERÉS REQUERIDA (sin tasa implícita ni fallback):\n\n"
    "Registre la tasa nominal anual del préstamo en 'Annual Interest "
    "Rate' con su fuente en 'Rate Source', o marque 'Interest-Free "
    "(explicit)' si el préstamo no devenga intereses.\n\n"
    "Tasas de referencia verificables: tabla 'Reference Loan Interest "
    "Rate' (l10n_ec.loan.rate) — Tarifario BIESS, vigencia noviembre 2026."
)


class L10nEcLoan(models.Model):
    _name = "l10n_ec.loan"
    _description = "Employee Loan (IESS / Company)"
    _inherit = ["mail.thread", "mail.activity.mixin"]

    name = fields.Char("Description", required=True)
    employee_id = fields.Many2one("hr.employee", string="Employee", required=True)
    loan_type = fields.Selection(
        [
            # 1.2 — Créditos IESS directos
            ("iess_qui", "IESS Quirografario"),
            ("iess_hip", "IESS Hipotecario"),
            ("iess_cesantia", "Anticipo de Cesantía (IESS)"),
            ("iess_educativo", "Crédito Educativo IECE"),
            # 1.3 — Créditos internos de la empresa (patronales)
            ("company", "Company Advance/Loan"),
            ("anticipo_remuneracion", "Anticipo de Remuneración (Art. 119)"),
            ("patronal_consumo", "Préstamo Patronal (Consumo)"),
            ("patronal_emergencia", "Préstamo Patronal (Emergencia)"),
            ("adelanto_vacaciones", "Adelanto de Vacaciones (Art. 69-73)"),
            ("adelanto_decimos", "Adelanto de Décimos (Art. 111/113)"),
            ("adelanto_utilidades", "Adelanto de Utilidades (Art. 97)"),
            ("patronal_vivienda", "Préstamo para Vivienda"),
            ("patronal_educativo", "Préstamo Educativo"),
            ("patronal_salud", "Préstamo Salud / Emergencia"),
            ("descuento_terceros", "Descuento por Planilla (Terceros)"),
            # 1.4 — Créditos bancarios (descuento por planilla)
            ("banco_personal", "Préstamo Personal Bancario"),
            ("banco_tarjeta", "Tarjeta de Crédito (Descuento)"),
            ("banco_hipotecario", "Crédito Hipotecario Bancario"),
            ("banco_vehicular", "Crédito Vehicular"),
            ("banco_educativo", "Crédito Educativo Bancario"),
            ("banco_microcredito", "Microcrédito"),
        ],
        string="Type",
        required=True,
        default="company",
        help="Taxonomía completa de créditos/préstamos ecuatorianos "
        "(ISO-EC-06 §1): IESS directos (§1.2), internos patronales (§1.3), "
        "bancarios por descuento de planilla (§1.4).",
    )

    amount_total = fields.Float("Total Amount", required=True)
    date_start = fields.Date("Start Date", required=True)
    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("active", "Active"),
            ("paid", "Paid"),
            ("cancel", "Cancelled"),
        ],
        default="draft",
        tracking=True,
    )

    # --- Interest rate (finding 12): explicit or explicitly none --------
    annual_interest_rate = fields.Float(
        "Annual Interest Rate (%)",
        digits=(6, 2),
        help="Tasa nominal anual explícita del préstamo. No existe tasa "
        "implícita: si el préstamo no devenga intereses, marque "
        "'Interest-Free (explicit)'. Tasas de referencia verificables en "
        "la tabla l10n_ec.loan.rate (Tarifario BIESS, vigencia "
        "noviembre 2026).",
    )
    rate_source = fields.Char(
        "Rate Source (citation)",
        help="Fuente citable de la tasa (ej. 'Tarifario BIESS nov-2026, "
        "quirografario 13-48m', 'Planilla IESS <archivo>', 'Contrato "
        "laboral').",
    )
    interest_free = fields.Boolean(
        "Interest-Free (explicit)",
        help="Declaración explícita de préstamo sin intereses (ej. anticipo "
        "sobre remuneración). Alternativa al registro de una tasa.",
    )

    installment_ids = fields.One2many(
        "l10n_ec.loan.line", "loan_id", string="Installments"
    )
    installment_count = fields.Integer(
        compute="_compute_installment_count", string="Installments Count"
    )

    deduction_cap_preview = fields.Text(
        "Deduction Cap Preview",
        compute="_compute_deduction_cap_preview",
        help="Resultado del descuento mensual contra los topes legales "
        "(CT art. 91; parámetros l10n_ec.tope_descuento_porcentaje / "
        "l10n_ec.tope_descuento_decreto), usando la misma función que la "
        "validación de la planilla de pagos.",
    )

    # ------------------------------------------------------------------
    # Computed
    # ------------------------------------------------------------------
    @api.depends("installment_ids")
    def _compute_installment_count(self):
        for rec in self:
            rec.installment_count = len(rec.installment_ids)

    @api.depends(
        "installment_ids.amount",
        "installment_ids.date_due",
        "employee_id",
        "state",
    )
    def _compute_deduction_cap_preview(self):
        for rec in self:
            if not rec.employee_id or not rec.installment_ids:
                rec.deduction_cap_preview = False
                continue
            try:
                scenarios = rec._cap_scenarios()
            except UserError as error:
                rec.deduction_cap_preview = str(error)
                continue
            params = rec._cap_params()
            violations = caps.check_cap_scenarios(
                scenarios,
                cap_pct=params[caps.CAP_PARAM_GENERAL],
                decreto_pct=params[caps.CAP_PARAM_CREDIT],
            )
            lines = [
                "Topes: %.2f%% del salario líquido (general) / %.2f%% "
                "(bienes y créditos) — CT art. 91; ver docs/legal_audit_2026.md."
                % (params[caps.CAP_PARAM_GENERAL], params[caps.CAP_PARAM_CREDIT])
            ]
            for scenario in scenarios:
                credit = scenario["credit_deductions"]
                limit = scenario["liquid_salary"] * params[
                    caps.CAP_PARAM_CREDIT
                ] / 100.0
                lines.append(
                    "%s: descuento por créditos $%.2f de un salario líquido "
                    "$%.2f (tope $%.2f) — %s"
                    % (
                        scenario["label"],
                        credit,
                        scenario["liquid_salary"],
                        limit,
                        "EXCEDE" if credit > limit + 1e-9 else "OK",
                    )
                )
            if violations:
                lines.append("")
                lines.extend(violations)
            rec.deduction_cap_preview = "\n".join(lines)

    # ------------------------------------------------------------------
    # Cap enforcement (finding 9)
    # ------------------------------------------------------------------
    @api.model
    def _cap_params(self):
        """The authoritative cap parameters (never hard-coded here)."""
        ICP = self.env["ir.config_parameter"].sudo()
        params = {}
        missing = []
        for key in (caps.CAP_PARAM_GENERAL, caps.CAP_PARAM_CREDIT):
            value = ICP.get_param(key)
            if value in (None, False, ""):
                missing.append(key)
            else:
                params[key] = float(value)
        if missing:
            raise UserError(
                _(
                    "Parámetros de topes de descuento faltantes: %s. Están "
                    "cargados por el módulo l10n_ec_hr_payroll."
                ) % ", ".join(missing)
            )
        return params

    def _unpaid_cap_lines(self):
        """Unpaid installments that count for the cap check.

        This loan (any state — it is being evaluated) plus the unpaid
        installments of the employee's OTHER active loans (those are the
        ones the payslip engine will actually deduct:
        ``l10n_ec_payslip._compute_loans`` filters ``state = active``).
        """
        self.ensure_one()
        Line = self.env["l10n_ec.loan.line"]
        lines = Line.search(
            [
                ("loan_id.employee_id", "=", self.employee_id.id),
                ("is_paid", "=", False),
            ]
        )
        return lines.filtered(
            lambda line: line.loan_id.id == self.id
            or line.loan_id.state == "active"
        )

    def _month_deduction_base(self, year, month):
        """Liquid salary and non-credit deductions of one month.

        Statutory withholdings (IESS personal + income tax) are classified
        as ``non_credit_deductions``: they are NEVER counted against the
        embargo/credit caps (CT art. 91 inembargabilidad + BIESS cuota
        maxima), matching the corrected classification in
        ``l10n_ec_payslip._deduction_limit_error`` (caps govern embargos y
        creditos, never retenciones en la fuente). When a payslip of the
        month exists the amounts are taken from it (same fields); for
        future months it estimates from the employee's latest contract
        wage (IESS personal via ``calc.iess_contributions`` with the same
        ``ir.config_parameter`` values as the payslip engine — LSS art. 11:
        aportación sobre la remuneración total, SIN techo; no existe
        "remuneración máxima aportable" en la ley ecuatoriana);
        income-tax withholding is not estimated at loan level and the
        preview marks the scenario as estimated.
        """
        self.ensure_one()
        Payslip = self.env["l10n_ec.payslip"]
        month_start = date(year, month, 1)
        if month == 12:
            month_end = date(year, 12, 31)
        else:
            month_end = date(year, month + 1, 1) - timedelta(days=1)
        payslip = Payslip.search(
            [
                ("employee_id", "=", self.employee_id.id),
                ("date_start", "<=", month_end),
                ("date_end", ">=", month_start),
            ],
            order="date_start desc",
            limit=1,
        )
        if payslip:
            liquid = max(
                0.0, payslip.total_income - payslip.iess_personal - payslip.income_tax
            )
            return {
                "liquid_salary": liquid,
                "non_credit_deductions": payslip.iess_personal + payslip.income_tax,
                "priority_deductions": payslip.pension_alimenticia,
                "extra_credit": payslip.advances,
                "source": "planilla %s" % (payslip.display_name or payslip.id),
            }

        contract = self.env["hr.contract"].search(
            [("employee_id", "=", self.employee_id.id)],
            order="date_start desc",
            limit=1,
        )
        if not contract:
            raise UserError(
                _(
                    "No se pueden verificar los topes de descuento para %s: "
                    "no existe contrato con salario ni planilla del periodo."
                )
                % self.employee_id.display_name
            )
        ICP = self.env["ir.config_parameter"].sudo()
        values = {}
        missing = []
        for key in IESS_PARAM_KEYS:
            value = ICP.get_param(key)
            if value in (None, False, ""):
                missing.append(key)
            else:
                values[key] = float(value)
        if missing:
            raise UserError(
                _("Parámetros IESS faltantes: %s") % ", ".join(missing)
            )
        if calc is None:
            raise UserError(_("Biblioteca de cálculo de nómina no disponible."))
        # LSS art. 11: aportar sobre la remuneración TOTAL — sin techo de
        # aportación. Idéntico a l10n_ec_payslip._compute_iess: tasas
        # 9.45 personal / 11.15 patronal / 0.5 SECAP / 0.5 IECE sobre todo
        # el salario.
        contrib = calc.iess_contributions(
            contract.wage,
            values["l10n_ec.iess_aporte_personal"],
            values["l10n_ec.iess_aporte_patronal"],
            values["l10n_ec.iess_secap"],
            values["l10n_ec.iess_iece"],
        )
        liquid = max(0.0, contract.wage - contrib["personal"])
        return {
            "liquid_salary": liquid,
            "non_credit_deductions": contrib["personal"],
            "priority_deductions": 0.0,
            "extra_credit": 0.0,
            "source": "estimado sobre contrato %s (sin retención de IR)"
            % (contract.display_name or contract.id),
        }

    def _cap_scenarios(self):
        """One cap-check scenario per month with installments due.

        ``credit_deductions`` of a month = every unpaid installment due
        that month (this loan + other active loans) + any advance recorded
        on the payslip of that month — the same bucket the payslip engine
        validates as credit deductions.
        """
        self.ensure_one()
        profile = caps.monthly_installment_profile(
            [(line.date_due, line.amount) for line in self._unpaid_cap_lines()]
        )
        scenarios = []
        for (year, month), credit in profile.items():
            base = self._month_deduction_base(year, month)
            scenarios.append(
                {
                    "label": "%02d/%04d" % (month, year),
                    "liquid_salary": base["liquid_salary"],
                    "non_credit_deductions": base["non_credit_deductions"],
                    "credit_deductions": credit + base["extra_credit"],
                    "priority_deductions": base["priority_deductions"],
                    "source": base["source"],
                }
            )
        return scenarios

    def _cap_violations(self):
        self.ensure_one()
        params = self._cap_params()
        return caps.check_cap_scenarios(
            self._cap_scenarios(),
            cap_pct=params[caps.CAP_PARAM_GENERAL],
            decreto_pct=params[caps.CAP_PARAM_CREDIT],
        )

    @api.constrains(
        "installment_ids", "employee_id", "state", "annual_interest_rate",
        "interest_free",
    )
    def _check_loan_compliance(self):
        """Hard stop: an ACTIVE loan must satisfy rate + cap rules.

        Draft loans are only previewed (the form shows
        ``deduction_cap_preview``); enforcement happens at the boundary
        where deductions become real — creation in active state (imports)
        and activation.
        """
        for rec in self:
            if rec.state != "active":
                continue
            if not (rec.annual_interest_rate > 0 or rec.interest_free):
                raise ValidationError(RATE_MISSING_MESSAGE)
            if not rec.rate_source:
                raise ValidationError(
                    _(
                        "FUENTE DE LA TASA REQUERIDA: registre en 'Rate "
                        "Source' la cita verificable de la tasa (o de la "
                        "declaración de interés libre)."
                    )
                )
            violations = rec._cap_violations()
            if violations:
                raise ValidationError(
                    _(
                        "LÍMITE DE DESCUENTOS EXCEDIDO — el préstamo no puede "
                        "activarse (CT art. 91: la remuneración es "
                        "inembargable salvo pensiones alimenticias; topes "
                        "administrativos configurables del salario líquido):\n\n"
                    )
                    + "\n".join(violations)
                    + _(
                        "\n\nLas pensiones alimenticias tienen derecho "
                        "preferente: se descuentan primero y no consumen el "
                        "tope. Reduzca las cuotas o programe el descuento en "
                        "otro periodo."
                    )
                )

    # ------------------------------------------------------------------
    # Workflow
    # ------------------------------------------------------------------
    def action_activate(self):
        for loan in self:
            if not (loan.annual_interest_rate > 0 or loan.interest_free):
                raise ValidationError(RATE_MISSING_MESSAGE)
            if not loan.rate_source:
                raise ValidationError(
                    _(
                        "FUENTE DE LA TASA REQUERIDA: registre en 'Rate "
                        "Source' la cita verificable de la tasa (o de la "
                        "declaración de interés libre)."
                    )
                )
            if not loan.installment_ids:
                raise ValidationError(
                    _(
                        "El préstamo %s no tiene cuotas registradas: importe "
                        "o registre el plan de cuotas real antes de "
                        "activarlo."
                    )
                    % loan.display_name
                )
        self.write({"state": "active"})


class L10nEcLoanLine(models.Model):
    _name = "l10n_ec.loan.line"
    _description = "Loan Installment"

    loan_id = fields.Many2one("l10n_ec.loan", required=True, ondelete="cascade")
    date_due = fields.Date("Due Date", required=True)
    amount = fields.Float("Amount", required=True)
    is_paid = fields.Boolean("Paid", default=False)
    payslip_id = fields.Many2one("l10n_ec.payslip", string="Deduced in Payslip")

    @api.constrains("amount")
    def _check_installment_amount(self):
        for rec in self:
            if rec.amount < 0:
                raise ValidationError(
                    _("El monto de la cuota no puede ser negativo.")
                )
