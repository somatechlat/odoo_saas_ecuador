# -*- coding: utf-8 -*-
"""
Liquidación de Beneficios Sociales / Auxilio de Cesantía
========================================================

Wizard that computes the termination settlement ("liquidación por salida")
per the Código del Trabajo:

* Salario proporcional del último periodo          (KB_LABOR_TERMINATION §2.1)
* Décimo tercero proporcional  = ingresos ÷ 12     (KB_LABOR_SBU_DECIMOS §2.1)
* Décimo cuarto proporcional   = (SBU ÷ 360) × días, con periodo regional
  Costa/Galápagos → 15 marzo | Sierra/Amazonía → 15 agosto
                                                     (KB_LABOR_SBU_DECIMOS §3)
* Vacaciones devengadas no disfrutadas = sueldo ÷ 24 × días
                                                     (KB_LABOR_TERMINATION §3.3)
* Fondos de reserva pendientes (8.33%, solo "acumulado"/retenido por el
  empleador; mensualizado se paga vía IESS)          (KB_LABOR_FONDOS_RESERVA)
* Utilidades (parte individual, 10% de la utilidad neta por días
  trabajados — CT art. 100; tope individual 24 SBU — CT art. 97.1;
  distribución completa en el reporte SUT "Utilidades" de l10n_ec_sut)
                                                      (KB_MINISTERIO_TRABAJO §5)
* Cesantía moderna: cuenta individual del IESS (LSS arts. 274 ss.) — no es
  una prestación pagada por el empleador al liquidar.
* Bonificación por desahucio = 25% de la última remuneración mensual por
  cada año COMPLETO de servicio — CT art. 185 (el art. 186 fue derogado)
* Indemnización por despido intempestivo = 3 remuneraciones hasta 3 años;
  1 remuneración por año a partir del cuarto, máx. 25; la fracción de año
  cuenta como año completo — CT art. 188
* Vacaciones: base CT art. 71 = 1/24 de TODO lo percibido en el año
  (horas ordinarias, suplementarias, extraordinarias y retribuciones
  accesorias normales). Días no gozados fuera del límite de acumulación
  de 3 períodos (CT art. 75) pagan recargo del 100% — ×2 (CT art. 74).
  Saldo NEGATIVO = días de más gozados (CT art. 72): deuda del trabajador
  DEDUCIDA del total, jamás sustituida por la fórmula de devengado.

La escala fabricada de "auxilio de cesantía" (25/50/75/100/110/120%)
fue eliminada en la revisión legal 2026-12: NO existe en la ley
ecuatoriana (ver docs/legal_audit_2026.md).

All percentages/divisors/SBU are read from ``ir.config_parameter`` — no
hardcoded legal values.
"""
from datetime import date

from odoo import models, fields, api, _
from odoo.exceptions import UserError

from ..models import l10n_ec_payroll_calc as calc


class L10nEcLiquidacionWizard(models.TransientModel):
    _name = "l10n_ec.termination.wizard"
    _description = "Liquidación de Beneficios Sociales (Ecuador)"

    employee_id = fields.Many2one(
        "hr.employee", string="Employee", required=True
    )
    contract_id = fields.Many2one(
        "hr.contract", string="Contract", required=True
    )
    date_start = fields.Date(
        string="Hire Date",
        compute="_compute_date_start",
        store=True,
        readonly=False,
        help="Start of the service relationship (defaults to the contract "
        "start date).",
    )
    date_end = fields.Date(
        string="Termination Date",
        required=True,
        default=fields.Date.today,
    )
    termination_type = fields.Selection(
        [
            ("renuncia", "Voluntary Resignation"),
            ("desahucio_empleador", "Desahucio (Employer, 15-day notice)"),
            ("desahucio_trabajador", "Desahucio (Employee, 15-day notice)"),
            ("despido_intempestivo", "Unfair Dismissal"),
            ("mutuo_acuerdo", "Mutual Agreement"),
            ("visto_bueno", "Visto Bueno"),
            ("fin_contrato", "End of Contract"),
        ],
        string="Termination Type",
        default="renuncia",
        required=True,
    )
    obra_within_giro = fields.Boolean(
        string="Obra Cierta Within Company Giro",
        default=False,
        help="CT Art. 16.1: obra cierta within the company's regular activity\n"
             "(giro del negocio) is treated as an indefinite contract —\n"
             "the worker is entitled to bonificación por desahucio (Art. 185).",
    )
    contract_severance_type = fields.Char(
        string="Severance from Contract Type",
        compute="_compute_contract_severance",
        help="Auto-read from contract type (l10n_ec_contract_types). "
        "Drives which liquidación components apply.",
    )

    def _compute_contract_severance(self):
        """Read severance_type from contract type (cross-module)."""
        for rec in self:
            contract = rec.contract_id
            ctype = getattr(contract, "l10n_ec_contract_type_id", None)
            if ctype:
                rec.contract_severance_type = getattr(ctype, "severance_type", "")
            else:
                rec.contract_severance_type = ""
    region = fields.Selection(
        [
            ("costa", "Costa / Galápagos (pago 15 marzo)"),
            ("sierra", "Sierra / Amazonía (pago 15 agosto)"),
        ],
        string="Décimo 14 Region",
        compute="_compute_region",
        store=True,
        readonly=False,
    )

    # --- service time -----------------------------------------------------
    wage = fields.Float(
        string="Monthly Wage", compute="_compute_service", store=True
    )
    months_service = fields.Integer(
        string="Months of Service", compute="_compute_service", store=True
    )
    years_service = fields.Integer(
        string="Years of Service", compute="_compute_service", store=True
    )
    salary_days = fields.Integer(
        string="Pending Salary Days", compute="_compute_service", store=True
    )
    salary_proportional = fields.Float(
        string="Proportional Salary", compute="_compute_service", store=True
    )

    # --- benefits ----------------------------------------------------------
    decimo_13 = fields.Float(
        string="Décimo Tercero Proporcional", compute="_compute_decimos", store=True
    )
    decimo_14 = fields.Float(
        string="Décimo Cuarto Proporcional", compute="_compute_decimos", store=True
    )
    decimo_14_deadline = fields.Date(
        string="Décimo 14 Deadline", compute="_compute_decimos", store=True
    )
    vacation_days = fields.Float(
        string="Unused Vacation Days",
        compute="_compute_vacation_days",
        store=True,
        readonly=False,
    )
    vacation_pay = fields.Float(
        string="Vacaciones No Disfrutadas", compute="_compute_vacation_pay", store=True
    )
    vacation_debt = fields.Float(
        string="Vacation Debt (Worker)",
        compute="_compute_vacation_pay",
        store=True,
        help="CT art. 72: excess vacation days taken (negative balance) and "
        "unsettled CT art. 69 vacation-pay advances — money already held by "
        "the worker. Deducted from the settlement total.",
    )
    fondos_reserva = fields.Float(
        string="Fondos de Reserva Pendientes",
        compute="_compute_fondos_reserva",
        store=True,
    )
    utilidades = fields.Float(
        string="Utilidades (parte individual)",
        compute="_compute_utilidades",
        store=True,
        readonly=False,
    )
    bonificacion_desahucio = fields.Float(
        string="Bonificación por Desahucio (CT art. 185)",
        compute="_compute_indemnizaciones",
        store=True,
        help="25% of the last monthly remuneration per FULL year of service "
        "(CT art. 185) — paid on desahucio (either party), mutual agreement "
        "and alongside the art. 188 indemnización.",
    )
    indemnizacion = fields.Float(
        string="Indemnización (CT art. 188)",
        compute="_compute_indemnizaciones",
        store=True,
        readonly=False,
        help="Computed automatically for unfair dismissal: 3 remunerations "
        "up to 3 years of service; 1 remuneration per year beyond that, "
        "capped at 25; a fraction of a year counts as a full year. Editable "
        "for agreed improvements (art. 188, 6th paragraph).",
    )
    total_a_pagar = fields.Float(
        string="TOTAL A PAGAR", compute="_compute_total", store=True
    )
    state = fields.Selection(
        [("draft", "Draft"), ("done", "Confirmed")], default="draft"
    )

    # ------------------------------------------------------------------
    @api.depends("contract_id")
    def _compute_date_start(self):
        for rec in self:
            rec.date_start = rec.contract_id.date_start or rec.date_end

    @api.depends("employee_id")
    def _compute_region(self):
        for rec in self:
            rec.region = (
                rec.employee_id.l10n_ec_decimo_cuarto_region or "sierra"
            )

    @api.depends("date_start", "date_end", "contract_id")
    def _compute_service(self):
        for rec in self:
            start = rec.date_start
            end = rec.date_end
            rec.wage = rec.contract_id.wage if rec.contract_id else 0.0
            rec.months_service = calc.months_of_service(start, end)
            rec.years_service = rec.months_service // 12
            # Pending salary: from the 1st of the termination month (or the
            # hire date when it is later) up to the termination date.
            if start and end:
                month_start = max(
                    date(start.year, start.month, 1), start
                )
                rec.salary_days = calc.days_inclusive(month_start, end)
            else:
                rec.salary_days = 0
            rec.salary_proportional = calc._money(
                rec.wage / 30.0 * rec.salary_days
            )

    def _get_required_param(self, *keys):
        ICP = self.env["ir.config_parameter"].sudo()
        values = {key: ICP.get_param(key) for key in keys}
        missing = sorted(k for k, v in values.items() if not v)
        if missing:
            raise UserError(
                _(
                    "Missing payroll configuration: %(keys)s. Install "
                    "l10n_ec_hr_payroll properly."
                )
                % {"keys": ", ".join(missing)}
            )
        return {key: float(values[key]) for key in keys}

    @api.depends("date_start", "date_end", "region", "contract_id")
    def _compute_decimos(self):
        params = self._get_required_param(
            "l10n_ec.sbu",
            "l10n_ec.decimo_tercero_divisor",
        )
        sbu = params["l10n_ec.sbu"]
        divisor = params["l10n_ec.decimo_tercero_divisor"]
        ICP = self.env["ir.config_parameter"].sudo()

        for rec in self:
            start = rec.date_start
            end = rec.date_end or fields.Date.today()
            region = rec.region or "sierra"

            # --- Décimo 13: period Dec 1 (prior year) → termination, ÷ 12.
            d13_start = max(start or end, date(end.year - 1, 12, 1))
            payslips = self.env["l10n_ec.payslip"].search(
                [
                    ("employee_id", "=", rec.employee_id.id),
                    ("date_start", ">=", d13_start),
                    ("date_end", "<=", end),
                ]
            )
            if payslips:
                earnings = sum(payslips.mapped("total_income"))
            else:
                # Fallback: wage × months elapsed (30-day months convention).
                days = calc.days_inclusive(d13_start, end)
                earnings = rec.wage * days / 30.0
            rec.decimo_13 = calc.decimo_tercero_proporcional(earnings, divisor)

            # --- Décimo 14: regional period + deadline.
            year = end.year
            period_start, period_end = calc.decimo_cuarto_period(year, region)
            if end > period_end:
                year += 1
                period_start, period_end = calc.decimo_cuarto_period(
                    year, region
                )
            accrual_start = max(start or period_start, period_start)
            days14 = calc.days_inclusive(
                accrual_start, min(end, period_end)
            )
            rec.decimo_14 = calc.decimo_cuarto_proporcional(sbu, days14)
            deadline_param = (
                "l10n_ec.decimo_cuarto_deadline_costa"
                if region == "costa"
                else "l10n_ec.decimo_cuarto_deadline_sierra"
            )
            month_day = (ICP.get_param(deadline_param) or "").split("-")
            if len(month_day) == 2 and month_day[0].isdigit():
                rec.decimo_14_deadline = date(
                    int(year), int(month_day[0]), int(month_day[1])
                )
            else:
                rec.decimo_14_deadline = calc.decimo_cuarto_deadline(
                    year, region
                )

    @api.depends("employee_id", "date_start", "date_end")
    def _compute_vacation_days(self):
        """Unused vacation days: from the vacation ledger when
        l10n_ec_vacation is installed, otherwise the Art. 69 formula.

        The ledger is the source of truth whenever it holds entries for the
        employee — including a NEGATIVE balance (CT art. 72: the worker
        took more days than accrued; it is a debt deductible from the
        liquidación). Falling back to the accrual formula whenever the
        ledger sum is <= 0 would replace the real debt with a positive
        number and OVERPAY an over-advantaged worker (C1): the formula is
        used ONLY when the ledger has no data at all.
        """
        for rec in self:
            entries = None
            if "l10n_ec.vacation.ledger" in self.env and rec.employee_id:
                entries = self.env["l10n_ec.vacation.ledger"].search(
                    [("employee_id", "=", rec.employee_id.id)]
                )
            if entries:
                days = sum(
                    entry.days_earned - entry.days_taken - entry.days_paid
                    for entry in entries
                )
            else:
                # No ledger data (module absent or no entries for this
                # employee): statutory accrual formula (CT art. 69).
                days = calc.vacaciones_accrued_days(
                    rec.months_service or 0,
                    rec.years_service or 0,
                )
            rec.vacation_days = days

    @api.depends("vacation_days", "contract_id")
    def _compute_vacation_pay(self):
        """CT art. 71 base (m3): 1/24 of EVERYTHING perceived in the year —
        wages plus horas suplementarias/extraordinarias and every other
        accessory remuneration of a normal character. Aggregated from the
        real payslips of the reference year (fallback: wage × 12).

        * CT art. 74 (V3): days aged past the art. 75 accumulation limit
          (3 periods) are paid with a 100% surcharge (×2).
        * CT art. 72 (C1): a negative balance (excess days taken) is a
          worker DEBT — never paid; it is deducted from the settlement
          total through ``vacation_debt``, together with any unsettled
          CT art. 69 vacation-pay advance (money already anticipated).
        """
        for rec in self:
            wage = rec.contract_id.wage if rec.contract_id else 0.0
            perceived = 0.0
            end = rec.date_end or fields.Date.today()
            if rec.employee_id:
                year_start = date(end.year - 1, end.month, end.day)
                payslips = self.env["l10n_ec.payslip"].search(
                    [
                        ("employee_id", "=", rec.employee_id.id),
                        ("date_start", ">=", year_start),
                        ("date_end", "<=", end),
                        ("state", "!=", "cancel"),
                    ]
                )
                perceived = sum(
                    p.total_income + p.thirteenth + p.fourteenth
                    for p in payslips
                )
            if perceived <= 0.0:
                perceived = wage * 12.0
            payable = max(rec.vacation_days, 0.0)
            excess = max(-rec.vacation_days, 0.0)
            aged_days = 0.0
            advance_debt = 0.0
            if "l10n_ec.vacation.ledger" in self.env and rec.employee_id:
                ledger = self.env["l10n_ec.vacation.ledger"].search(
                    [("employee_id", "=", rec.employee_id.id)]
                )
                fresh_days, aged_days = ledger.vacation_aging(as_of=end)
                # Never surcharge more days than are actually payable.
                aged_days = min(aged_days, payable)
                # CT art. 69 advances not yet settled (fraction not
                # started): money already in the worker's hands — exact
                # amount when recorded, else valued at the settlement rate.
                for entry in ledger:
                    if entry.days_paid_advance > 0 and not entry.advance_settled:
                        if entry.vacation_pay_advance > 0:
                            advance_debt += entry.vacation_pay_advance
                        else:
                            advance_debt += calc.vacaciones_pay(
                                wage,
                                entry.days_paid_advance,
                                perceived_year=perceived,
                            )
            rec.vacation_pay = calc.vacaciones_pay(
                wage, payable, perceived_year=perceived, aged_days=aged_days
            )
            rec.vacation_debt = (
                calc.vacaciones_pay(
                    wage, excess, perceived_year=perceived
                )
                + advance_debt
            )

    @api.depends("date_start", "date_end", "contract_id")
    def _compute_fondos_reserva(self):
        """Only pending when the employer RETAINS the fondos (acumulado);
        the monthly option is deposited to the IESS and has no balance due
        at termination (KB_IESS_2026 §3.2).

        CT arts. 196/197: the monthly provision begins in month 13 of
        continuous service and accumulates for the WHOLE relationship —
        the liquidación must pay EVERY pending provision across all years
        of service, not just the termination year's (P7: a calendar-year
        clamp underpaid multi-year "acumulado" contracts).
        """
        params = self._get_required_param(
            "l10n_ec.fondos_reserva",
            "l10n_ec.fondos_reserva_meses",
        )
        eligibility_months = int(params["l10n_ec.fondos_reserva_meses"])
        for rec in self:
            rec.fondos_reserva = 0.0
            contract = rec.contract_id
            if not contract or not contract.l10n_ec_accumulate_reserve:
                continue
            if not contract.date_start or not rec.date_end:
                continue
            total_months = calc.months_of_service(
                contract.date_start, rec.date_end
            )
            if total_months < eligibility_months:
                continue
            monthly = calc.fondos_reserva_amount(
                contract.wage,
                params["l10n_ec.fondos_reserva"],
                total_months,
                eligibility_months,
            )
            # The first provision corresponds to month `eligibility_months`
            # (13): provisions cover every month AFTER the first
            # `eligibility_months - 1` (12) months of service, across ALL
            # years of the relationship — no calendar-year clamp.
            pending_start = calc.add_months(
                contract.date_start, eligibility_months - 1
            )
            pending_months = calc.months_of_service(
                pending_start, rec.date_end
            )
            rec.fondos_reserva = calc._money(monthly * pending_months)

    @api.depends("employee_id", "date_end")
    def _compute_utilidades(self):
        """Individual utilities share (CT art. 100): 10% of the net profit
        of the last closed fiscal year distributed by days worked, capped
        at 24 SBU per worker (CT art. 97.1).

        The complete distribution (10% days + 5% family loads) is produced
        by the SUT "Utilidades" report (l10n_ec_sut). Amount is editable.
        """
        for rec in self:
            rec.utilidades = 0.0
            if not rec.employee_id or not rec.date_end:
                continue
            # Profits of the previous calendar year (paid by April 15).
            year = rec.date_end.year - 1
            year_start = date(year, 1, 1)
            year_end = date(year, 12, 31)

            self.env.cr.execute(
                """
                SELECT
                    COALESCE(SUM(CASE WHEN aa.account_type IN ('income', 'income_other')
                             THEN -aml.balance ELSE 0 END), 0),
                    COALESCE(SUM(CASE WHEN aa.account_type IN
                                 ('expense', 'expense_depreciation', 'expense_direct_cost')
                             THEN aml.balance ELSE 0 END), 0)
                FROM account_move_line aml
                JOIN account_account aa ON aml.account_id = aa.id
                JOIN account_move am ON aml.move_id = am.id
                WHERE am.state = 'posted'
                  AND am.date >= %s AND am.date <= %s
                  AND am.company_id = %s
                """,
                (year_start, year_end, self.env.company.id),
            )
            row = self.env.cr.fetchone()
            profit = max(0.0, (row[0] or 0.0) - (row[1] or 0.0))
            if profit <= 0:
                continue

            slips = self.env["l10n_ec.payslip"].search(
                [
                    ("date_start", ">=", year_start),
                    ("date_end", "<=", year_end),
                ]
            )
            if not slips:
                continue
            total_days = sum(slips.mapped("days_worked")) or 0.0
            employee_days = sum(
                slip.days_worked
                for slip in slips
                if slip.employee_id == rec.employee_id
            )
            if total_days <= 0 or employee_days <= 0:
                continue
            share = (employee_days / total_days) * profit * 0.10
            # CT art. 97.1: the individual share is capped at 24 SBU.
            sbu = self._get_required_param("l10n_ec.sbu")["l10n_ec.sbu"]
            rec.utilidades = calc._money(
                min(share, calc.utilidades_individual_cap(sbu))
            )

    @api.depends(
        "date_start", "date_end", "contract_id", "termination_type",
        "years_service", "months_service", "wage",
    )
    def _compute_indemnizaciones(self):
        """Real termination régime (legal review 2026-12).

        Replaces the fabricated "auxilio de cesantía" age/service schedule
        (NO_ES_LEY — it does not exist in Ecuadorian law; its
        ir.config_parameter records were removed from
        data/l10n_ec_payroll_data.xml):

        * Bonificación por desahucio (CT art. 185): 25% of the last monthly
          remuneration per FULL year of service — due on desahucio (either
          party), on mutual agreement, and "sin perjuicio" alongside the
          art. 188 indemnización.
        * Indemnización por despido intempestivo (CT art. 188): 3 monthly
          remunerations up to 3 years of service; 1 remuneration per year
          beyond that, capped at 25 remunerations; a fraction of a year
          counts as a full year (art. 188, 3rd paragraph).
        * Cesantía: the modern régime is the worker's IESS individual
          account (LSS arts. 274 ss., Fondo de Seguro de Desempleo) — there
          is NO employer-paid "auxilio de cesantía" to compute here.
        """
        desahucio_types = (
            "desahucio_empleador",
            "desahucio_trabajador",
            "mutuo_acuerdo",
            "despido_intempestivo",
        )
        for rec in self:
            years_full = calc.years_of_service(rec.date_start, rec.date_end)
            # CT Art. 16.1: obra cierta within giro = indefinite contract
            # → bonificación por desahucio (Art. 185) applies.
            pay_bonificacion = (
                rec.termination_type in desahucio_types
                or (rec.termination_type == "fin_contrato" and rec.obra_within_giro)
            )
            rec.bonificacion_desahucio = (
                calc.bonificacion_desahucio(rec.wage, years_full)
                if pay_bonificacion
                else 0.0
            )
            rec.indemnizacion = (
                calc.indemnizacion_despido_intempestivo(
                    rec.wage, rec.months_service / 12.0
                )
                if rec.termination_type == "despido_intempestivo"
                else 0.0
            )

    @api.depends(
        "salary_proportional",
        "decimo_13",
        "decimo_14",
        "vacation_pay",
        "vacation_debt",
        "fondos_reserva",
        "utilidades",
        "bonificacion_desahucio",
        "indemnizacion",
    )
    def _compute_total(self):
        for rec in self:
            rec.total_a_pagar = calc._money(
                rec.salary_proportional
                + rec.decimo_13
                + rec.decimo_14
                + rec.vacation_pay
                + rec.fondos_reserva
                + rec.utilidades
                + rec.bonificacion_desahucio
                + rec.indemnizacion
                # CT art. 72 / art. 69: excess days taken and unsettled
                # vacation-pay advances are worker debt — subtracted.
                - rec.vacation_debt
            )

    # ------------------------------------------------------------------
    def action_confirm(self):
        self.ensure_one()
        if self.date_end and self.date_start and self.date_end < self.date_start:
            raise UserError(
                _("The termination date cannot be before the hire date.")
            )
        if self.total_a_pagar <= 0:
            raise UserError(
                _(
                    "The settlement total is zero — check the hire/termination "
                    "dates and the employee's payslips."
                )
            )
        self.write({"state": "done"})
        return True
