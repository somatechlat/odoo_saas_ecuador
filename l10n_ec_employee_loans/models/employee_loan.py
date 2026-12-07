# -*- coding: utf-8 -*-
"""
Préstamos a Empleados — Ecuador (BIESS / Internos).

Tope de cuota BIESS: 30% del salario neto (política BIESS vigente).
Sistema de amortización francés (cuota fija).
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
from datetime import date
import math


class L10nEcEmployeeLoan(models.Model):
    """Préstamo laboral a empleado."""

    _name = "l10n_ec.employee.loan"
    _description = "Préstamo a Empleado (Ecuador)"
    _order = "date_start desc"

    name = fields.Char("Nombre", compute="_compute_name", store=True)
    employee_id = fields.Many2one(
        "hr.employee",
        "Empleado",
        required=True,
        ondelete="cascade",
    )
    company_id = fields.Many2one(
        "res.company",
        "Empresa",
        related="employee_id.company_id",
        store=True,
    )

    # --- Tipo de préstamo ---
    loan_type = fields.Selection(
        [
            ("quirografario_biess", "Quirografario BIESS"),
            ("hipotecario_biess", "Hipotecario BIESS"),
            ("interno", "Préstamo Interno (Empresa)"),
            ("adelanto_salario", "Adelanto de Salario"),
            ("descuento_nomina", "Descuento por Nómina"),
        ],
        string="Tipo de Préstamo",
        required=True,
        default="interno",
    )

    # --- Montos ---
    principal_amount = fields.Float(
        "Monto del Préstamo",
        required=True,
        help="Capital original del préstamo.",
    )
    annual_interest_rate = fields.Float(
        "Tasa Anual (%)",
        help="Tasa de interés anual.  BIESS: quirografario 6.50-12.99%, "
             "hipotecario 2.99-8.74%.  Interno: definido por la empresa.",
    )
    term_months = fields.Integer(
        "Plazo (meses)",
        required=True,
        help="BIESS quirografario: máx 60 meses.  Hipotecario: máx 300 meses.",
    )

    # --- Fechas ---
    date_start = fields.Date("Fecha de Inicio", required=True, default=fields.Date.today)
    date_end = fields.Date("Fecha de Fin", compute="_compute_end_date", store=True)

    # --- Cuota ---
    monthly_payment = fields.Float(
        "Cuota Mensual",
        compute="_compute_monthly_payment",
        store=True,
        help="Cuota fija mensual (sistema francés).",
    )
    max_quota_percent = fields.Float(
        "Tope de Cuota (%) del Salario Neto",
        default=30.0,
        help="Política BIESS vigente: la cuota no puede exceder 30% del "
             "salario neto del trabajador.",
    )

    # --- Estado ---
    state = fields.Selection(
        [
            ("draft", "Borrador"),
            ("approved", "Aprobado"),
            ("active", "Activo"),
            ("paid", "Pagado"),
            ("cancelled", "Cancelado"),
        ],
        string="Estado",
        default="draft",
    )

    # --- Cuotas ---
    installment_ids = fields.One2many(
        "l10n_ec.loan.installment",
        "loan_id",
        "Tabla de Amortización",
    )

    # --- Totales ---
    total_interest = fields.Float(
        "Interés Total",
        compute="_compute_totals",
        store=True,
    )
    total_amount = fields.Float(
        "Total a Pagar",
        compute="_compute_totals",
        store=True,
    )

    # ==================================================================
    # Computes
    # ==================================================================
    @api.depends("employee_id", "loan_type")
    def _compute_name(self):
        for rec in self:
            rec.name = _("%s — %s") % (
                rec.employee_id.name or _("Sin empleado"),
                dict(rec._fields["loan_type"].selection).get(rec.loan_type, ""),
            )

    @api.depends("date_start", "term_months")
    def _compute_end_date(self):
        for rec in self:
            if rec.date_start and rec.term_months:
                month = rec.date_start.month + rec.term_months
                year = rec.date_start.year + (month - 1) // 12
                month = (month - 1) % 12 + 1
                day = min(rec.date_start.day, 28)
                rec.date_end = date(year, month, day)
            else:
                rec.date_end = False

    @api.depends("principal_amount", "annual_interest_rate", "term_months")
    def _compute_monthly_payment(self):
        """Sistema francés: cuota = P × [r(1+r)^n] / [(1+r)^n - 1]."""
        for rec in self:
            if rec.principal_amount <= 0 or rec.term_months <= 0:
                rec.monthly_payment = 0.0
                continue
            r = rec.annual_interest_rate / 100.0 / 12.0
            n = rec.term_months
            if r == 0:
                rec.monthly_payment = rec.principal_amount / n
            else:
                factor = (1 + r) ** n
                rec.monthly_payment = rec.principal_amount * (r * factor) / (factor - 1)

    @api.depends("principal_amount", "monthly_payment", "term_months")
    def _compute_totals(self):
        for rec in self:
            rec.total_amount = rec.monthly_payment * rec.term_months
            rec.total_interest = rec.total_amount - rec.principal_amount

    # ==================================================================
    # Validaciones
    # ==================================================================
    @api.constrains("principal_amount")
    def _check_principal(self):
        for rec in self:
            if rec.principal_amount <= 0:
                raise ValidationError(
                    _("El monto del préstamo debe ser positivo.")
                )

    @api.constrains("term_months", "loan_type")
    def _check_term(self):
        for rec in self:
            if rec.term_months <= 0:
                raise ValidationError(
                    _("El plazo debe ser positivo.")
                )
            # BIESS: quirografario máx 60 meses, hipotecario máx 300 meses
            if rec.loan_type == "quirografario_biess" and rec.term_months > 60:
                raise ValidationError(
                    _("BIESS: el préstamo quirografario tiene plazo máximo "
                      "de 60 meses.  Solicitado: %d meses.") % rec.term_months
                )
            if rec.loan_type == "hipotecario_biess" and rec.term_months > 300:
                raise ValidationError(
                    _("BIESS: el préstamo hipotecario tiene plazo máximo "
                      "de 300 meses.  Solicitado: %d meses.") % rec.term_months
                )

    @api.constrains("annual_interest_rate", "loan_type")
    def _check_interest_rate(self):
        for rec in self:
            if rec.annual_interest_rate < 0:
                raise ValidationError(
                    _("La tasa de interés no puede ser negativa.")
                )
            # BIESS: quirografario 6.50-12.99%, hipotecario 2.99-8.74%
            if rec.loan_type == "quirografario_biess":
                if rec.annual_interest_rate < 6.50 or rec.annual_interest_rate > 12.99:
                    raise ValidationError(
                        _("BIESS: la tasa quirografaria está entre 6.50%% "
                          "y 12.99%%.  Ingresada: %s%%.") % rec.annual_interest_rate
                    )
            if rec.loan_type == "hipotecario_biess":
                if rec.annual_interest_rate < 2.99 or rec.annual_interest_rate > 8.74:
                    raise ValidationError(
                        _("BIESS: la tasa hipotecaria está entre 2.99%% "
                          "y 8.74%%.  Ingresada: %s%%.") % rec.annual_interest_rate
                    )

    def _check_quota_limit(self, net_salary):
        """BIESS: cuota no puede exceder 30% del salario neto."""
        self.ensure_one()
        if net_salary > 0:
            max_quota = net_salary * self.max_quota_percent / 100.0
            if self.monthly_payment > max_quota:
                raise ValidationError(
                    _("BIESS: la cuota mensual ($%s) excede el %s%% "
                      "del salario neto ($%s).  Tope: $%s.")
                    % (
                        self.monthly_payment,
                        self.max_quota_percent,
                        net_salary,
                        max_quota,
                    )
                )
        return True

    # ==================================================================
    # Métodos
    # ==================================================================
    def _l10n_ec_approve(self):
        self.ensure_one()
        self.state = "approved"

    def _l10n_ec_activate(self):
        """Activa el préstamo y genera tabla de amortización."""
        self.ensure_one()
        self.state = "active"
        self._l10n_ec_generate_installments()

    def _l10n_ec_generate_installments(self):
        """Genera la tabla de amortización (sistema francés)."""
        self.ensure_one()
        self.installment_ids.unlink()
        r = self.annual_interest_rate / 100.0 / 12.0
        n = self.term_months
        balance = self.principal_amount
        installment_vals = []
        for i in range(1, n + 1):
            interest = balance * r
            capital = self.monthly_payment - interest
            balance -= capital
            installment_vals.append({
                "loan_id": self.id,
                "sequence": i,
                "due_date": self._installment_date(i),
                "capital_amount": round(capital, 2),
                "interest_amount": round(interest, 2),
                "total_payment": round(self.monthly_payment, 2),
                "remaining_balance": round(max(0, balance), 2),
            })
        self.env["l10n_ec.loan.installment"].create(installment_vals)

    def _installment_date(self, sequence):
        """Fecha de la cuota N (mes a mes desde date_start)."""
        month = self.date_start.month + sequence
        year = self.date_start.year + (month - 1) // 12
        month = (month - 1) % 12 + 1
        day = min(self.date_start.day, 28)
        return date(year, month, day)

    def _l10n_ec_cancel(self):
        self.ensure_one()
        self.state = "cancelled"
