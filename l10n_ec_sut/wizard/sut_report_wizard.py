# -*- coding: utf-8 -*-
"""
SUT Report Generator - MDT Integration.

Scope: TXT/CSV helpers for the three MDT "SUT" (Sistema Único de
Trabajo) reporting extracts that this repo supports:
  * Décimo Tercero (13th)   — earnings ÷ 12 (KB_LABOR_SBU_DECIMOS §2.1)
  * Décimo Cuarto (14th)    — SBU/360 × days, region-dependent window
                              (KB_LABOR_SBU_DECIMOS §3)
  * Utilidades (art. 97-106) — 15% of the AFTER-tax profit: 10% by days
                              + 5% by cargas familiares.

IMPORTANT (audit finding 7): the Ministerio del Trabajo does not publish
an official column layout for these extracts. The generated files are
INTERNAL EXTRACTS ("extracto interno — sin formato oficial MDT
vigente") for manual upload to Salarios en Línea (trámite MT-044-03-10).
Every row is validated (cédula mod-10 / RUC mod-11) and invalid rows
abort the generation with an explicit error — rows are never silently
dropped.

Legal basis (texts verified 2026-12-04 — see
``wizard/sut_utilidades_calc.py`` for the full citations):
- CT art. 97: 15% of the utilidades LÍQUIDAS = 10% (proportional to days
  worked) + 5% (proportional to family loads). When nobody has family
  loads the 5% is redistributed among ALL workers proportionally to
  time worked.
- CT art. 97.1: individual share capped at 24 SBU (24 × 482 = USD
  11,568 for 2026); the excess goes to the IESS régimen de prestaciones
  solidarias.
- CT art. 104: the distribution base follows the income-tax
  determination → AFTER the income-tax provision, not pre-tax.
- CT art. 105: liquidación by March 31; payment within 15 days of the
  liquidación.
- CT art. 106: unclaimed amounts deposited with the Ministry of Labor
  within 30 days after the payment deadline (double surcharge if not).
- Filing (Salarios en Línea): by April 15; late legalization is
  sanctioned per CT arts. 628-629.
- CT art. 98 (as cited by the legal audit 2026): exclusion check for
  companies with ≤ 3 workers and < 2 years of operation — reported as a
  verified warning, never applied silently.

Décimo Cuarto deadlines (KB §3.1): Costa/Galápagos → 15 marzo;
Sierra/Amazonía → 15 agosto. Calculation periods (KB §3.2): Costa
1 mar prev → 28/29 feb; Sierra 1 ago prev → 31 jul.
"""
import base64
from datetime import date

from odoo import models, fields, api, _
from odoo.exceptions import UserError
from collections import defaultdict

from . import sut_utilidades_calc as util

try:
    from odoo.addons.l10n_ec_hr_payroll.models import (
        l10n_ec_payroll_calc as calc,
    )
except ImportError:  # pragma: no cover - standalone lint environments
    calc = None


class L10nEcSutReportWizard(models.TransientModel):
    _name = "l10n_ec.sut.report.wizard"
    _description = "MDT SUT Report Generator"

    report_type = fields.Selection(
        [
            ("13th", "Décimo Tercero"),
            ("14th", "Décimo Cuarto"),
            ("utilidades", "Utilidades"),
        ],
        string="Report Type",
        required=True,
    )

    date_start = fields.Date("Start Date", required=True)
    date_end = fields.Date("End Date", required=True)

    # For utilidades - AUTO-CALCULATED from accounting P&L
    fiscal_year_profit = fields.Float(
        "Utilidad Neta del Ejercicio (antes de impuesto)",
        compute="_compute_fiscal_profit",
        help="Auto-calculado desde cuentas de Ingresos - Gastos del período. "
        "Base ANTES de la provisión del impuesto a la renta.",
    )
    income_tax_amount = fields.Float(
        "Impuesto a la Renta del Ejercicio (provisión)",
        help="CT art. 104: la utilidad a repartir se determina sobre las "
        "declaraciones del impuesto a la renta, es decir DESPUÉS del "
        "impuesto. Si el impuesto ya está registrado como gasto contable "
        "del período, deje este valor en 0.",
    )
    liquid_profit = fields.Float(
        "Utilidad Líquida (después de impuesto)",
        compute="_compute_fiscal_profit",
        help="CT arts. 97 + 104: utilidad neta menos la provisión del "
        "impuesto a la renta. Base real del reparto del 15%.",
    )
    company_profit = fields.Float(
        "Utilidad a Repartir (15%)",
        compute="_compute_fiscal_profit",
        help="Código Trabajo Art. 97: 15% de la utilidad LÍQUIDA "
        "(después del impuesto a la renta).",
    )

    # Deadlines / compliance (CT arts. 105-106 + SUT filing)
    liquidation_date = fields.Date(
        "Fecha de Liquidación",
        help="CT art. 105: la liquidación debe hacerse hasta el 31 de marzo "
        "del año siguiente al ejercicio.",
    )
    filing_date = fields.Date(
        "Fecha de Registro (Salarios en Línea)",
        help="Fecha de declaración/registro en el SUT. Fecha límite: "
        "15 de abril del año siguiente al ejercicio.",
    )
    company_worker_count = fields.Integer(
        "Nro. de Trabajadores de la Empresa",
        help="Para la verificación de exclusión del reparto (art. 98 CT, "
        "citado en la auditoría legal 2026).",
    )
    company_years_operation = fields.Float(
        "Años de Funcionamiento",
        help="Para la verificación de exclusión del reparto (art. 98 CT, "
        "citado en la auditoría legal 2026).",
    )
    warning_text = fields.Text(
        "Advertencias Legales", compute="_compute_fiscal_profit"
    )

    # Generated File
    filename = fields.Char("Filename")
    file_data = fields.Binary("Report File")

    @api.depends(
        "date_start",
        "date_end",
        "income_tax_amount",
        "company_worker_count",
        "company_years_operation",
    )
    def _compute_fiscal_profit(self):
        """
        Auto-calculate company profit from accounting:
        - Income accounts (type: income, income_other)
        - Expense accounts (type: expense, expense_depreciation, expense_direct_cost)

        The 15% is computed over the AFTER-tax profit (CT arts. 97 + 104):
        ``liquid_profit = fiscal_year_profit - income_tax_amount``.
        """
        for rec in self:
            warnings = []
            if not rec.date_start or not rec.date_end:
                rec.fiscal_year_profit = 0.0
                rec.liquid_profit = 0.0
                rec.company_profit = 0.0
                rec.warning_text = False
                continue

            # Get income and expense totals from account.move.line
            self.env.cr.execute(
                """
                SELECT
                    COALESCE(SUM(CASE WHEN aa.account_type IN ('income', 'income_other')
                             THEN -aml.balance ELSE 0 END), 0) as total_income,
                    COALESCE(SUM(CASE WHEN aa.account_type IN ('expense', 'expense_depreciation', 'expense_direct_cost')
                             THEN aml.balance ELSE 0 END), 0) as total_expense
                FROM account_move_line aml
                JOIN account_account aa ON aml.account_id = aa.id
                JOIN account_move am ON aml.move_id = am.id
                WHERE am.state = 'posted'
                  AND am.date >= %s AND am.date <= %s
                  AND am.company_id = %s
            """,
                (rec.date_start, rec.date_end, self.env.company.id),
            )

            result = self.env.cr.fetchone()
            total_income = result[0] if result else 0
            total_expense = result[1] if result else 0

            # Net profit (before income-tax provision) = Income - Expenses
            net_profit = total_income - total_expense
            rec.fiscal_year_profit = max(net_profit, 0.0)

            # CT arts. 97 + 104: distribute AFTER the income-tax provision.
            rec.liquid_profit = max(
                0.0, rec.fiscal_year_profit - max(0.0, rec.income_tax_amount)
            )
            rec.company_profit = rec.liquid_profit * 0.15

            exclusion = util.exclusion_warning(
                rec.company_worker_count or None,
                rec.company_years_operation if rec.company_worker_count else None,
            )
            if exclusion:
                warnings.append(exclusion)
            rec.warning_text = "\n".join(warnings) if warnings else False

    @api.constrains("income_tax_amount", "company_worker_count", "company_years_operation")
    def _check_utilidades_inputs(self):
        for rec in self:
            if rec.income_tax_amount < 0:
                raise UserError(
                    _("La provisión del impuesto a la renta no puede ser negativa.")
                )
            if rec.income_tax_amount > rec.fiscal_year_profit:
                raise UserError(
                    _(
                        "La provisión del impuesto a la renta ($%.2f) no puede "
                        "exceder la utilidad neta del ejercicio ($%.2f)."
                    )
                    % (rec.income_tax_amount, rec.fiscal_year_profit)
                )
            if rec.company_worker_count < 0 or rec.company_years_operation < 0:
                raise UserError(
                    _("El número de trabajadores y los años de funcionamiento no pueden ser negativos.")
                )

    # ------------------------------------------------------------------
    # Report scaffolding
    # ------------------------------------------------------------------
    def _company_registry_lines(self):
        company = self.env.company
        return [
            "# Empleador RUC: %s" % (company.vat or "NO INFORMADO"),
            "# Razón social: %s" % (company.name or ""),
            "# Período: %s a %s" % (self.date_start, self.date_end),
        ]

    def _report_header(self, legal_basis):
        """Honest header: internal extract, employer registry, legal basis."""
        lines = [util.REPORT_DISCLAIMER]
        lines.extend(self._company_registry_lines())
        lines.append("# Base legal: %s" % legal_basis)
        return "\n".join(lines) + "\n"

    def _validate_rows_or_raise(self, rows):
        errors = util.validate_report_rows(rows)
        if errors:
            raise UserError(
                _(
                    "Filas inválidas en el reporte (cédula mod-10 / RUC "
                    "mod-11 y montos). Corrija los datos antes de generar: \n"
                )
                + "\n".join(errors)
            )

    def action_generate(self):
        self.ensure_one()

        # 1. Fetch relevant Payslips
        domain = [
            ("state", "=", "done"),
            ("date_end", ">=", self.date_start),
            ("date_start", "<=", self.date_end),
        ]
        payslips = self.env["l10n_ec.payslip"].search(domain)

        if not payslips:
            raise UserError(_("No payslips found for the selected period."))

        content = ""

        if self.report_type == "13th":
            content = self._generate_13th_report(payslips)

        elif self.report_type == "14th":
            content = self._generate_14th_report(payslips)

        elif self.report_type == "utilidades":
            content = self._generate_utilidades_report(payslips)

        self.filename = f"SUT_{self.report_type}_{self.date_end}.txt"
        self.file_data = base64.b64encode(content.encode("utf-8"))

        return {
            "type": "ir.actions.act_window",
            "res_model": "l10n_ec.sut.report.wizard",
            "view_mode": "form",
            "res_id": self.id,
            "target": "new",
        }

    def _generate_13th_report(self, payslips):
        """Décimo Tercero report for SUT."""
        content = self._report_header(
            "CT décimo tercero (KB_LABOR_SBU_DECIMOS §2.1) — extracto interno"
        )
        rows = [
            {
                "identification": p.employee_id.identification_id or "",
                "amounts": [p.total_income, p.thirteenth],
            }
            for p in payslips
        ]
        self._validate_rows_or_raise(rows)
        content += "Cedula,Nombres,Dias_Trabajados,Total_Ganado,Valor_Decimo\n"
        for p in payslips:
            content += f"{p.employee_id.identification_id},{p.employee_id.name},{p.days_worked},{p.total_income},{p.thirteenth}\n"
        return content

    def _generate_14th_report(self, payslips):
        """Décimo Cuarto report for SUT.

        Region + deadlines come from the shared calc library
        (KB_LABOR_SBU_DECIMOS §3.1/§3.2): Costa/Galápagos pays by
        15 marzo (period 1 mar prev → 28/29 feb); Sierra/Amazonía pays
        by 15 agosto (period 1 ago prev → 31 jul).
        """
        content = self._report_header(
            "CT décimo cuarto (KB_LABOR_SBU_DECIMOS §3.1/§3.2) — extracto interno"
        )
        rows = [
            {
                "identification": p.employee_id.identification_id or "",
                "amounts": [p.fourteenth],
            }
            for p in payslips
        ]
        self._validate_rows_or_raise(rows)
        content += (
            "Cedula,Nombres,Region,Dias_Trabajados,"
            "Valor_Decimo,Fecha_Limite_Pago\n"
        )
        payment_year = (self.date_end or date.today()).year
        for p in payslips:
            emp = p.employee_id
            # Prefer the computed employee field (province-based, see
            # l10n_ec_hr_payroll/models/hr_employee_ec.py); fall back to
            # the home address state name; "sierra" is the legal default.
            region = (
                getattr(emp, "l10n_ec_decimo_cuarto_region", False)
                or emp.private_state_id.name
                or "sierra"
            )
            region_key = (
                calc.normalize_decimo_cuarto_region(region)
                if calc
                else "sierra"
            )
            deadline = (
                calc.decimo_cuarto_deadline(payment_year, region_key).isoformat()
                if calc
                else ""
            )
            content += (
                f"{emp.identification_id},{emp.name},{region_key},"
                f"{p.days_worked},{p.fourteenth},{deadline}\n"
            )
        return content

    def _generate_utilidades_report(self, payslips):
        """
        Utilidades report per Código Trabajo arts. 97-106 (see
        ``sut_utilidades_calc`` for the verified citations):

        - 10% component: proportional to DAYS WORKED.
        - 5% component: proportional to DAYS WORKED × FAMILY LOADS;
          redistributed among ALL workers by days when nobody has
          family loads (art. 97 CT).
        - Base: AFTER the income-tax provision (art. 104 CT).
        - Art. 97.1 CT: individual cap of 24 SBU; excess routed to the
          IESS régimen de prestaciones solidarias.
        - Deadlines: liquidación ≤ 31-mar, pago ≤ +15 días (art. 105),
          depósito de no cobrados ≤ +30 días (art. 106), registro SUT ≤
          15-abr.
        """
        fiscal_year = (self.date_end or date.today()).year

        # Deadline guards (audit finding 8 / scope addition b).
        violations = util.check_utilidades_dates(
            fiscal_year,
            liquidation_date=self.liquidation_date,
            filing_date=self.filing_date,
        )
        if violations:
            raise UserError(
                _(
                    "PLAZOS LEGALES DE UTILIDADES EXCEDIDOS (CT arts. 105-106 "
                    "y arts. 628-629):\n\n"
                )
                + "\n".join(violations)
            )

        if self.company_profit <= 0:
            raise UserError(
                _(
                    "No hay utilidad a repartir. La utilidad líquida del "
                    "ejercicio es: $%.2f"
                )
                % self.liquid_profit
            )

        # Aggregate by employee
        employee_data = defaultdict(
            lambda: {
                "name": "",
                "cedula": "",
                "days": 0.0,
                "cargas": 0.0,
            }
        )

        for p in payslips:
            emp_id = p.employee_id.id
            employee_data[emp_id]["name"] = p.employee_id.name
            employee_data[emp_id]["cedula"] = p.employee_id.identification_id or ""
            employee_data[emp_id]["days"] += p.days_worked or 0
            # Get cargas familiares from employee or contract
            employee_data[emp_id]["cargas"] = (
                getattr(p.employee_id, "l10n_ec_family_loads", 0) or 0
            )

        workers = [
            {
                "identification": data["cedula"],
                "name": data["name"],
                "days": data["days"],
                "cargas": data["cargas"],
            }
            for data in employee_data.values()
        ]

        sbu = 482.0
        param_sbu = (
            self.env["ir.config_parameter"]
            .sudo()
            .get_param("l10n_ec.sbu", False)
        )
        if param_sbu:
            try:
                sbu = float(param_sbu)
            except (TypeError, ValueError):
                pass

        result = util.build_distribution(
            workers,
            profit_before_tax=self.liquid_profit + max(0.0, self.income_tax_amount),
            income_tax=max(0.0, self.income_tax_amount),
            sbu=sbu,
        )

        self._validate_rows_or_raise(
            [
                {
                    "identification": row["identification"],
                    "amounts": [row["capped_total"]],
                }
                for row in result["rows"]
            ]
        )

        deadlines = util.utilidades_deadlines(fiscal_year)
        content = self._report_header(
            "CT arts. 97, 97.1, 104, 105 y 106; Acuerdo MDT-2023-140 art. 16 "
            "(cargas familiares) — extracto interno"
        )
        content += (
            "Cedula,Nombres,Dias_Trabajados,Cargas_Familiares,"
            "Utilidad_10pct,Utilidad_5pct,Total_Utilidad,Total_A_Pagar,"
            "Excedente_IESS_Prestaciones_Solidarias\n"
        )
        for row in result["rows"]:
            content += (
                f"{row['identification']},"
                f"{row['name']},"
                f"{row['days']},"
                f"{row['cargas']},"
                f"{row['utilidad_10']:.2f},"
                f"{row['utilidad_5']:.2f},"
                f"{row['total']:.2f},"
                f"{row['capped_total']:.2f},"
                f"{row['excess']:.2f}\n"
            )

        # Summary lines — nothing is dropped silently.
        content += "\n# RESUMEN\n"
        content += "# Utilidad neta del ejercicio (antes de impuesto): %.2f\n" % (
            result["profit_before_tax"] - result["income_tax"],
        )
        content += "# Impuesto a la renta del ejercicio (provisión): %.2f\n" % result[
            "income_tax"
        ]
        content += "# Utilidad líquida (base art. 104 CT): %.2f\n" % result["liquid_profit"]
        content += "# 15%% a repartir (art. 97 CT): %.2f\n" % result["distributable"]
        content += "# - 10%% por días trabajados: %.2f\n" % result["equal_portion"]
        content += "# - 5%% por cargas familiares: %.2f\n" % result["cargas_portion"]
        content += (
            "# Excedente art. 97.1 CT (tope 24 SBU = %.2f) destinado al IESS, "
            "régimen de prestaciones solidarias: %.2f\n"
            % (result["cap_per_worker"], result["excess_to_iess"])
        )
        content += "# Fecha límite de liquidación (art. 105 CT): %s\n" % (
            deadlines["liquidation_limit"],
        )
        content += "# Fecha límite de pago (art. 105 CT, liquidación + 15 días): %s\n" % (
            deadlines["payment_deadline"],
        )
        content += (
            "# Depósito de utilidades no cobradas en el Ministerio del Trabajo "
            "(art. 106 CT, pago + 30 días — duplo de recargo si no se deposita): %s\n"
            % deadlines["deposit_deadline"]
        )
        content += "# Fecha límite de registro en Salarios en Línea: %s\n" % (
            deadlines["filing_limit"],
        )

        if result["warnings"]:
            content += "\n# ADVERTENCIAS\n"
            for warning in result["warnings"]:
                content += "# %s\n" % warning
        if self.warning_text:
            content += "# %s\n" % self.warning_text.replace("\n", "\n# ")

        return content
