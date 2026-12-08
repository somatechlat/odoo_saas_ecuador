# -*- coding: utf-8 -*-
"""
Licencias de Maternidad y Paternidad — Ecuador (Código del Trabajo Arts. 152-155).

Validaciones:
- Art. 152: licencia materna 12 semanas (84 días) — 2 pre-parto + 10 post-parto
  · +5 días por parto cesáreo o múltiple (Art. 152)
  · +8 días por parto prematuro (Art. 152)
- Art. 152.3: adopción 8 semanas
- Art. 152: licencia paterna 15 días hábiles consecutivos
- Art. 154: ampliación por enfermedad hasta 5 meses
- Art. 155: protección contra despido desde inicio embarazo hasta 12 meses post-nacimiento
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
from datetime import timedelta

from . import maternity_calc


class L10nEcMaternityLeave(models.Model):
    """Registro de licencias de maternidad/paternidad."""

    _name = "l10n_ec.maternity.leave"
    _description = "Licencia de Maternidad/Paternidad (Ecuador)"
    _order = "date_start desc"

    name = fields.Char("Nombre", compute="_compute_name", store=True)
    employee_id = fields.Many2one(
        "hr.employee",
        "Empleado(a)",
        required=True,
        ondelete="cascade",
    )
    contract_id = fields.Many2one(
        "hr.contract",
        "Contrato",
    )
    company_id = fields.Many2one(
        "res.company",
        "Empresa",
        related="employee_id.company_id",
        store=True,
    )

    # --- Tipo de licencia ---
    leave_type = fields.Selection(
        [
            ("maternity", "Maternidad (Art. 152)"),
            ("paternity", "Paternidad (Art. 152)"),
            ("adoption", "Adopción (Art. 152.3)"),
            ("extension", "Ampliación por enfermedad (Art. 154)"),
        ],
        string="Tipo de Licencia",
        required=True,
        default="maternity",
    )

    # --- Fechas ---
    date_start = fields.Date("Fecha Inicio", required=True)
    date_end = fields.Date("Fecha Fin", help="Se calcula automáticamente según la duración legal si no se especifica.")
    expected_birth_date = fields.Date(
        "Fecha Probable de Parto",
        help="Art. 152 CT: 2 semanas pre-parto + 10 semanas post-parto.",
    )
    actual_birth_date = fields.Date("Fecha Real de Parto")
    child_name = fields.Char("Nombre del Hijo/a")

    # --- Ampliaciones de la licencia de maternidad (Art. 152 CT) ---
    is_cesarean_or_multiple = fields.Boolean(
        "Parto por Cesárea o Múltiple",
        help="Art. 152 CT: parto por cesárea o múltiple amplía la licencia "
             "de maternidad en 5 días.",
    )
    is_premature = fields.Boolean(
        "Parto Prematuro",
        help="Art. 152 CT: parto prematuro amplía la licencia de maternidad "
             "en 8 días.",
    )

    # --- Duración legal ---
    legal_days = fields.Integer(
        "Días Legales",
        compute="_compute_legal_days",
        store=True,
        help="Art. 152 CT: 84 días (12 semanas) + 5 (cesárea/múltiple) "
             "+ 8 (prematuro) maternidad.  "
             "Art. 152 CT: 15 días hábiles paternidad.  "
             "Art. 152.3 CT: 56 días (8 semanas) adopción.  "
             "Art. 154 CT: hasta 150 días (5 meses) ampliación.",
    )

    # --- Protección contra despido (Art. 155) ---
    protection_start = fields.Date(
        "Inicio Protección (Art. 155)",
        compute="_compute_protection",
        store=True,
    )
    protection_end = fields.Date(
        "Fin Protección (Art. 155)",
        compute="_compute_protection",
        store=True,
        help="Art. 155 CT: protección desde inicio embarazo hasta 12 meses "
             "después del nacimiento.  Despido sin justa causa = "
             "indemnización triple (Art. 188 CT).",
    )

    # --- Pago ---
    is_paid = fields.Boolean("Pagado por IESS", default=True)
    iess_claim_number = fields.Char("Nº Reclamo IESS")
    state = fields.Selection(
        [
            ("draft", "Borrador"),
            ("approved", "Aprobada"),
            ("paid", "Pagada"),
            ("rejected", "Rechazada"),
        ],
        string="Estado",
        default="draft",
    )

    # ==================================================================
    # Computes
    # ==================================================================
    @api.depends("employee_id", "leave_type", "date_start")
    def _compute_name(self):
        for rec in self:
            type_labels = dict(rec._fields["leave_type"].selection)
            rec.name = _("%s — %s") % (
                rec.employee_id.name or _("Sin empleado"),
                type_labels.get(rec.leave_type, rec.leave_type),
            )

    @api.depends("leave_type", "is_cesarean_or_multiple", "is_premature")
    def _compute_legal_days(self):
        """Art. 152-154 CT: duración legal según tipo y ampliaciones."""
        for rec in self:
            rec.legal_days = maternity_calc.legal_days(
                rec.leave_type,
                is_cesarean_or_multiple=rec.is_cesarean_or_multiple,
                is_premature=rec.is_premature,
            )

    @api.model_create_multi
    def create(self, vals_list):
        """Calcula date_end automáticamente según la duración legal si no se especifica."""
        for vals in vals_list:
            if not vals.get("date_end") and vals.get("date_start"):
                leave_type = vals.get("leave_type", "maternity")
                days = maternity_calc.legal_days(
                    leave_type,
                    is_cesarean_or_multiple=vals.get("is_cesarean_or_multiple", False),
                    is_premature=vals.get("is_premature", False),
                )
                if days:
                    start = fields.Date.to_date(vals["date_start"])
                    holidays = ()
                    if leave_type == "paternity":
                        # Art. 152 CT: 15 días hábiles — los domingos y los
                        # festivos nacionales (l10n_ec.holiday) no se
                        # computan.  N días hábiles nunca superan 7×N días
                        # naturales: ventana superior garantizada.
                        holidays = set(self.env["l10n_ec.holiday"].search([
                            ("date", ">=", start),
                            ("date", "<=", start + timedelta(days=days * 7)),
                        ]).mapped("date"))
                    vals["date_end"] = maternity_calc.leave_end_date(
                        leave_type,
                        start,
                        holidays,
                        is_cesarean_or_multiple=vals.get(
                            "is_cesarean_or_multiple", False
                        ),
                        is_premature=vals.get("is_premature", False),
                    )
        return super().create(vals_list)

    @api.depends("date_start", "actual_birth_date", "expected_birth_date")
    def _compute_protection(self):
        """Art. 155 CT: protección contra despido."""
        for rec in self:
            birth = rec.actual_birth_date or rec.expected_birth_date
            if birth:
                rec.protection_start = rec.date_start
                rec.protection_end = birth + timedelta(days=365)
            else:
                rec.protection_start = rec.date_start
                rec.protection_end = False

    # ==================================================================
    # Validaciones legales
    # ==================================================================
    @api.constrains("leave_type", "date_start")
    def _check_leave_type_valid(self):
        for rec in self:
            if rec.leave_type == "paternity":
                # Art. 152: solo para padres
                if rec.employee_id.gender == "female":
                    raise ValidationError(
                        _("Art. 152 CT: la licencia de paternidad solo "
                          "aplica a trabajadores varones.")
                    )
            if rec.leave_type == "maternity":
                # Art. 152: solo para madres
                if rec.employee_id.gender == "male":
                    raise ValidationError(
                        _("Art. 152 CT: la licencia de maternidad solo "
                          "aplica a trabajadoras mujeres.")
                    )

    @api.constrains("date_start", "actual_birth_date", "leave_type")
    def _check_maternity_dates(self):
        """Art. 152 CT: 2 semanas pre-parto + 10 post-parto."""
        for rec in self:
            if rec.leave_type != "maternity":
                continue
            if rec.actual_birth_date and rec.date_start:
                # La licencia debe iniciar a más tardar 2 semanas antes del parto
                if rec.date_start > rec.actual_birth_date:
                    raise ValidationError(
                        _("Art. 152 CT: la licencia de maternidad debe "
                          "iniciar a más tardar el día del parto.")
                    )

    @api.constrains("date_start", "date_end", "leave_type")
    def _check_extension_limit(self):
        """Art. 154 CT: ampliación máxima 5 meses."""
        for rec in self:
            if rec.leave_type == "extension" and rec.date_start and rec.date_end:
                duration = (rec.date_end - rec.date_start).days + 1
                if duration > 150:
                    raise ValidationError(
                        _("Art. 154 CT: la ampliación por enfermedad no "
                          "puede exceder 5 meses (150 días).  "
                          "Duración ingresada: %d días.")
                        % duration
                    )

    # ==================================================================
    # Métodos de negocio
    # ==================================================================
    def _l10n_ec_check_protection(self, termination_date):
        """Art. 155 CT: verificar si el despido está protegido.

        :param termination_date: fecha del despido
        :return: dict con estado de protección
        """
        self.ensure_one()
        if not self.protection_end:
            return {"protected": False, "reason": "Sin fecha de nacimiento"}
        if termination_date <= self.protection_end:
            return {
                "protected": True,
                "reason": _("Art. 155 CT: protección activa hasta %s.  "
                            "Despido sin justa causa = indemnización triple.")
                % self.protection_end,
                "multiplier": 3,
            }
        return {"protected": False, "reason": "Fuera del período de protección"}

    def _l10n_ec_get_leave_summary(self):
        """Resumen de la licencia para reportes."""
        self.ensure_one()
        type_labels = dict(self._fields["leave_type"].selection)
        return {
            "employee": self.employee_id.name,
            "type": type_labels.get(self.leave_type, self.leave_type),
            "legal_days": self.legal_days,
            "date_start": self.date_start,
            "date_end": self.date_end,
            "protection_start": self.protection_start,
            "protection_end": self.protection_end,
            "state": self.state,
        }
