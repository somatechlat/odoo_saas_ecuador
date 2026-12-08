# -*- coding: utf-8 -*-
"""
Préstamos a Empleados — Ecuador (BIESS / Internos).

Tope de cuota BIESS: 30% del salario neto (política BIESS vigente).
Sistema de amortización francés (cuota fija).
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
from datetime import date

from . import loan_amortization

# Tipos BIESS: el tope de cuota (30% de los haberes líquidos) es una
# política BIESS vigente (Manual de Crédito) y aplica a estos tipos.
BIESS_LOAN_TYPES = ("quirografario_biess", "hipotecario_biess")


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
        default=lambda self: float(
            self.env["ir.config_parameter"].sudo().get_param(
                "l10n_ec.biess_max_quota_percent", "30.0") or 30.0),
        help="Política BIESS vigente: la cuota no puede exceder el porcentaje "
             "configurado (parámetro l10n_ec.biess_max_quota_percent, "
             "defecto 30%) del salario neto del trabajador.",
    )
    user_id = fields.Many2one(
        "res.users",
        "Responsable",
        default=lambda self: self.env.user,
        help="Usuario responsable de gestionar el préstamo y sus alertas.",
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
            rec.monthly_payment = loan_amortization.french_monthly_payment(
                rec.principal_amount,
                rec.annual_interest_rate,
                rec.term_months,
            )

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
        # BIESS: quirografario y hipotecario con rangos configurables
        # (parámetros l10n_ec.biess_* con valores por defecto BIESS).
        ICP = self.env["ir.config_parameter"].sudo()
        quiro_min = float(ICP.get_param(
            "l10n_ec.biess_quirografario_min_rate", "6.50") or 6.50)
        quiro_max = float(ICP.get_param(
            "l10n_ec.biess_quirografario_max_rate", "12.99") or 12.99)
        hipo_min = float(ICP.get_param(
            "l10n_ec.biess_hipotecario_min_rate", "2.99") or 2.99)
        hipo_max = float(ICP.get_param(
            "l10n_ec.biess_hipotecario_max_rate", "8.74") or 8.74)
        for rec in self:
            if rec.annual_interest_rate < 0:
                raise ValidationError(
                    _("La tasa de interés no puede ser negativa.")
                )
            if rec.loan_type == "quirografario_biess":
                if not (quiro_min <= rec.annual_interest_rate <= quiro_max):
                    raise ValidationError(
                        _("BIESS: la tasa quirografaria está entre %s%% "
                          "y %s%%.  Ingresada: %s%%.")
                        % (quiro_min, quiro_max, rec.annual_interest_rate)
                    )
            if rec.loan_type == "hipotecario_biess":
                if not (hipo_min <= rec.annual_interest_rate <= hipo_max):
                    raise ValidationError(
                        _("BIESS: la tasa hipotecaria está entre %s%% "
                          "y %s%%.  Ingresada: %s%%.")
                        % (hipo_min, hipo_max, rec.annual_interest_rate)
                    )

    @api.constrains("max_quota_percent", "loan_type")
    def _check_max_quota_percent(self):
        """BIESS: el tope de cuota no puede exceder el 30% de los haberes
        líquidos (política BIESS vigente — Manual de Crédito).

        El campo es de solo lectura para tipos BIESS en la vista, y esta
        restricción lo blinda también contra escrituras vía API/ORM: un
        usuario no puede elevar el tope al 90% para evadir el control de
        cuota.
        """
        for rec in self:
            if rec.loan_type in BIESS_LOAN_TYPES and not (
                0 < rec.max_quota_percent <= 30.0
            ):
                raise ValidationError(
                    _("BIESS: el tope de cuota debe estar entre 0%% y 30%% "
                      "de los haberes líquidos.  Ingresado: %s%%.")
                    % rec.max_quota_percent
                )

    @api.onchange("loan_type")
    def _onchange_loan_type_quota(self):
        """Los tipos BIESS quedan fijados en el tope legal del 30%."""
        for rec in self:
            if rec.loan_type in BIESS_LOAN_TYPES:
                rec.max_quota_percent = 30.0

    def _check_quota_limit(self, net_salary, other_quota=0.0):
        """BIESS: la cuota no puede exceder el tope del salario neto.

        ``other_quota`` suma las cuotas mensuales de los DEMÁS préstamos
        activos del empleado: el tope se evalúa sobre el descuento total
        por préstamos, no sobre la cuota del préstamo individual.
        """
        self.ensure_one()
        total_quota = self.monthly_payment + other_quota
        if net_salary > 0:
            max_quota = net_salary * self.max_quota_percent / 100.0
            if total_quota > max_quota:
                raise ValidationError(
                    _("BIESS: el descuento total por préstamos ($%s = cuota "
                      "$%s + otros préstamos $%s) excede el %s%% de los "
                      "haberes líquidos ($%s).  Tope: $%s.")
                    % (
                        total_quota,
                        self.monthly_payment,
                        other_quota,
                        self.max_quota_percent,
                        net_salary,
                        max_quota,
                    )
                )
        return True

    # ==================================================================
    # Métodos
    # ==================================================================
    def _l10n_ec_get_net_salary(self):
        """Haberes líquidos del empleado para el control de cuota.

        Fuente primaria: ``net_wage`` de la última nómina procesada
        (``l10n_ec.payslip``).  Sin nómina: salario del contrato más
        reciente.  Devuelve 0.0 si no hay forma de verificarlo.
        """
        self.ensure_one()
        slip = self.env["l10n_ec.payslip"].sudo().search(
            [("employee_id", "=", self.employee_id.id)],
            order="date_end desc, id desc",
            limit=1,
        )
        if slip and slip.net_wage > 0:
            return slip.net_wage
        contract = self.env["hr.contract"].sudo().search(
            [("employee_id", "=", self.employee_id.id)],
            order="date_start desc, id desc",
            limit=1,
        )
        return contract.wage if contract else 0.0

    def _l10n_ec_other_active_quota(self):
        """Suma de las cuotas mensuales de los demás préstamos activos del
        empleado (la capacidad de endeudamiento considera todos los
        descuentos por préstamos, no solo el préstamo nuevo)."""
        self.ensure_one()
        others = self.search([
            ("employee_id", "=", self.employee_id.id),
            ("state", "=", "active"),
            ("id", "!=", self.id),
        ])
        return sum(others.mapped("monthly_payment"))

    def _l10n_ec_approve(self):
        self.ensure_one()
        self.state = "approved"

    def _l10n_ec_activate(self):
        """Activa el préstamo y genera tabla de amortización.

        ANTES de activar se verifica el tope de cuota (BIESS: 30% de los
        haberes líquidos) sobre el descuento TOTAL por préstamos del
        empleado, incluidas las cuotas de los demás préstamos activos.
        Para tipos BIESS la activación sin haberes líquidos verificables
        se rechaza: no se puede certificar el tope legal sin salario.
        """
        self.ensure_one()
        net_salary = self._l10n_ec_get_net_salary()
        if net_salary > 0:
            self._check_quota_limit(
                net_salary, self._l10n_ec_other_active_quota()
            )
        elif self.loan_type in BIESS_LOAN_TYPES:
            raise ValidationError(
                _("BIESS: no se puede activar el préstamo sin haberes "
                  "líquidos verificables (nómina procesada o contrato "
                  "vigente) para controlar el tope de cuota del %s%%.")
                % self.max_quota_percent
            )
        self.state = "active"
        self._l10n_ec_generate_installments()

    def _l10n_ec_generate_installments(self):
        """Genera la tabla de amortización (sistema francés).

        La última cuota absorbe el residuo de redondeo: su capital es el
        saldo insoluto previo redondeado y el saldo final queda en 0.00
        (ver ``loan_amortization.amortization_rows``).
        """
        self.ensure_one()
        self.installment_ids.unlink()
        rows = loan_amortization.amortization_rows(
            self.principal_amount,
            self.annual_interest_rate,
            self.term_months,
        )
        installment_vals = []
        for row in rows:
            installment_vals.append({
                "loan_id": self.id,
                "sequence": row["sequence"],
                "due_date": self._installment_date(row["sequence"]),
                "capital_amount": row["capital_amount"],
                "interest_amount": row["interest_amount"],
                "total_payment": row["total_payment"],
                "remaining_balance": row["remaining_balance"],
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

    def _l10n_ec_settle(self):
        """Cierra el préstamo como pagado (todas las cuotas canceladas)."""
        self.ensure_one()
        unpaid = self.installment_ids.filtered(lambda i: not i.paid)
        if unpaid:
            raise ValidationError(
                _("No se puede cerrar el préstamo: hay %d cuota(s) "
                  "pendiente(s) de pago.") % len(unpaid)
            )
        self.state = "paid"

    def _l10n_ec_notify_responsible(self, summary, note=""):
        """Programa una ``mail.activity`` para el responsable (sin duplicados)."""
        self.ensure_one()
        responsible = self.user_id or self.create_uid or self.env.user
        model = self.env["ir.model"]._get(self._name)
        Activity = self.env["mail.activity"].sudo()
        existing = Activity.search([
            ("res_model_id", "=", model.id),
            ("res_id", "=", self.id),
            ("summary", "=", summary),
        ], limit=1)
        if existing:
            return existing
        activity_type = self.env.ref(
            "mail.mail_activity_data_todo", raise_if_not_found=False)
        return Activity.create({
            "activity_type_id": activity_type.id if activity_type else False,
            "res_model_id": model.id,
            "res_id": self.id,
            "user_id": responsible.id,
            "summary": summary,
            "note": note,
            "date_deadline": fields.Date.context_today(self),
        })

    def _l10n_ec_check_expirations(self):
        """Cron diario: alerta préstamos y cuotas vencidas.

        * ``date_end`` < hoy con estado ``active``:
            - todas las cuotas pagadas → estado ``paid`` (cierre);
            - cuotas pendientes → ``mail.activity`` al responsable.
        * Cuotas con ``due_date`` < hoy y sin pagar (préstamo ``active``)
          → ``mail.activity`` al responsable.
        """
        today = fields.Date.context_today(self)
        for loan in self.search([("date_end", "<", today), ("state", "=", "active")]):
            unpaid = loan.installment_ids.filtered(lambda i: not i.paid)
            if not unpaid:
                loan._l10n_ec_settle()
            else:
                loan._l10n_ec_notify_responsible(
                    _("Préstamo vencido con cuotas pendientes: %s") % loan.display_name,
                    _("El préstamo %s venció el %s con %d cuota(s) "
                      "pendiente(s) de pago.")
                    % (loan.display_name, loan.date_end, len(unpaid)),
                )
        installments = self.env["l10n_ec.loan.installment"].search([
            ("due_date", "<", today),
            ("paid", "=", False),
            ("loan_id.state", "=", "active"),
        ])
        for installment in installments:
            installment.loan_id._l10n_ec_notify_responsible(
                _("Cuota vencida: %s #%s")
                % (installment.loan_id.display_name, installment.sequence),
                _("La cuota %s del préstamo %s venció el %s (monto: %s).")
                % (installment.sequence, installment.loan_id.display_name,
                   installment.due_date, installment.total_payment),
            )
        return True
