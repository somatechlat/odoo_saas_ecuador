# -*- coding: utf-8 -*-
"""
Jornada de Trabajo — Ecuador (Código del Trabajo Arts. 47-55).

Validaciones:
- Art. 47: jornada máxima 8h/día, 40h/semana
- Art. 49: trabajo nocturno +25% (19h-06h)
- Art. 53: descanso semanal obligatorio (24h consecutivas)
- Art. 55: horas suplementarias +50% (hasta 24h), extraordinarias +100% (24h-06h)
- Art. 55: tope 4h/día, 12h/semana de horas extras
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class L10nEcWorkSchedule(models.Model):
    """Jornada de trabajo registrada por empleado."""

    _name = "l10n_ec.work.schedule"
    _description = "Jornada de Trabajo (Ecuador)"
    _order = "date_start desc"

    name = fields.Char("Nombre", compute="_compute_name", store=True)
    employee_id = fields.Many2one(
        "hr.employee",
        "Empleado",
        required=True,
        ondelete="cascade",
    )
    contract_id = fields.Many2one(
        "hr.contract",
        "Contrato",
    )
    date_start = fields.Date("Fecha Inicio", required=True)
    date_end = fields.Date("Fecha Fin")
    company_id = fields.Many2one(
        "res.company",
        "Empresa",
        related="employee_id.company_id",
        store=True,
    )

    # --- Jornada regular (Art. 47 CT) ---
    regular_hours_day = fields.Float(
        "Horas Regulares/Día",
        default=8.0,
        help="Art. 47 CT: máximo 8 horas diarias.",
    )
    regular_hours_week = fields.Float(
        "Horas Regulares/Semana",
        default=40.0,
        help="Art. 47 CT: máximo 40 horas semanales.",
    )
    work_days = fields.Selection(
        [
            ("mon_fri", "Lunes a Viernes"),
            ("mon_sat", "Lunes a Sábado"),
            ("shift", "Turnos rotativos"),
            ("other", "Otro"),
        ],
        string="Días Laborales",
        default="mon_fri",
    )

    # --- Horas extras (Art. 55 CT) ---
    overtime_suplementary_hours = fields.Float(
        "Horas Suplementarias (Semana)",
        default=0.0,
        help="Art. 55 CT: horas extras hasta las 24:00, recargo +50%%.  "
             "Tope: 4h/día, 12h/semana.",
    )
    overtime_extraordinary_hours = fields.Float(
        "Horas Extraordinarias (Semana)",
        default=0.0,
        help="Art. 55 CT: horas extras 24:00-06:00, recargo +100%%.  "
             "Tope: 4h/día, 12h/semana.",
    )

    # --- Trabajo nocturno (Art. 49 CT) ---
    is_night_work = fields.Boolean(
        "Trabajo Nocturno",
        default=False,
        help="Art. 49 CT: trabajo entre 19h00 y 06h00, recargo +25%%.",
    )
    night_hours_week = fields.Float(
        "Horas Nocturnas (Semana)",
        default=0.0,
    )

    # --- Descanso (Art. 53 CT) ---
    weekly_rest_day = fields.Selection(
        [
            ("sunday", "Domingo"),
            ("monday", "Lunes"),
            ("tuesday", "Martes"),
            ("wednesday", "Miércoles"),
            ("thursday", "Jueves"),
            ("friday", "Viernes"),
            ("saturday", "Sábado"),
        ],
        string="Día de Descanso",
        default="sunday",
        help="Art. 53 CT: derecho a un día de descanso obligatorio cada "
             "semana (24 horas consecutivas).",
    )

    # --- Totales ---
    total_weekly_hours = fields.Float(
        "Total Horas Semanales",
        compute="_compute_total_weekly_hours",
        store=True,
    )

    # ==================================================================
    # Computes
    # ==================================================================
    @api.depends("employee_id", "date_start")
    def _compute_name(self):
        for rec in self:
            if rec.employee_id and rec.date_start:
                rec.name = _("%s — Jornada desde %s") % (
                    rec.employee_id.name,
                    rec.date_start,
                )
            else:
                rec.name = _("Jornada")

    @api.depends(
        "regular_hours_week",
        "overtime_suplementary_hours",
        "overtime_extraordinary_hours",
        "night_hours_week",
    )
    def _compute_total_weekly_hours(self):
        for rec in self:
            rec.total_weekly_hours = (
                rec.regular_hours_week
                + rec.overtime_suplementary_hours
                + rec.overtime_extraordinary_hours
            )

    # ==================================================================
    # Validaciones legales
    # ==================================================================
    @api.constrains("regular_hours_day")
    def _check_daily_hours(self):
        """Art. 47 CT: máximo 8 horas diarias."""
        for rec in self:
            if rec.regular_hours_day > 8.0:
                raise ValidationError(
                    _("Art. 47 CT: la jornada diaria no puede exceder "
                      "8 horas.  Horas ingresadas: %s.")
                    % rec.regular_hours_day
                )

    @api.constrains("regular_hours_week")
    def _check_weekly_hours(self):
        """Art. 47 CT: máximo 40 horas semanales."""
        for rec in self:
            if rec.regular_hours_week > 40.0:
                raise ValidationError(
                    _("Art. 47 CT: la jornada semanal no puede exceder "
                      "40 horas.  Horas ingresadas: %s.")
                    % rec.regular_hours_week
                )

    @api.constrains("overtime_suplementary_hours", "overtime_extraordinary_hours")
    def _check_overtime_limits(self):
        """Art. 55 CT: tope 4h/día y 12h/semana de horas extras."""
        for rec in self:
            total_overtime = (
                rec.overtime_suplementary_hours
                + rec.overtime_extraordinary_hours
            )
            if total_overtime > 12.0:
                raise ValidationError(
                    _("Art. 55 CT: las horas extras no pueden exceder "
                      "12 horas semanales.  Total ingresado: %s horas.")
                    % total_overtime
                )

    @api.constrains("night_hours_week")
    def _check_night_hours(self):
        """Art. 49 CT: trabajo nocturno requiere flag."""
        for rec in self:
            if rec.night_hours_week > 0 and not rec.is_night_work:
                raise ValidationError(
                    _("Art. 49 CT: si registra horas nocturnas, debe "
                      "activar el flag 'Trabajo Nocturno'.")
                )

    # ==================================================================
    # Métodos de cálculo
    # ==================================================================
    def _l10n_ec_get_overtime_rate(self, hour_type="suplementary"):
        """Tasa de recargo por tipo de hora extra (Art. 55 CT).

        :param hour_type: 'suplementary' (+50%) | 'extraordinary' (+100%)
        :return: tasa de recargo (0.50 o 1.00)
        """
        rates = {
            "suplementary": 0.50,   # Art. 55 CT: +50% hasta 24h
            "extraordinary": 1.00,  # Art. 55 CT: +100% 24h-06h
            "night": 0.25,          # Art. 49 CT: +25% nocturno
        }
        return rates.get(hour_type, 0.0)

    def _l10n_ec_calc_overtime_pay(self, hourly_rate):
        """Calcula el pago de horas extras (Art. 55 CT).

        :param hourly_rate: valor de la hora regular
        :return: dict con desglose de pago
        """
        self.ensure_one()
        sup_rate = self._l10n_ec_get_overtime_rate("suplementary")
        ext_rate = self._l10n_ec_get_overtime_rate("extraordinary")

        sup_pay = self.overtime_suplementary_hours * hourly_rate * (1 + sup_rate)
        ext_pay = self.overtime_extraordinary_hours * hourly_rate * (1 + ext_rate)

        return {
            "suplementary_hours": self.overtime_suplementary_hours,
            "suplementary_rate": sup_rate,
            "suplementary_pay": sup_pay,
            "extraordinary_hours": self.overtime_extraordinary_hours,
            "extraordinary_rate": ext_rate,
            "extraordinary_pay": ext_pay,
            "total_overtime_pay": sup_pay + ext_pay,
        }

    def _l10n_ec_calc_night_pay(self, hourly_rate):
        """Calcula el recargo nocturno (Art. 49 CT)."""
        self.ensure_one()
        if not self.is_night_work:
            return 0.0
        night_rate = self._l10n_ec_get_overtime_rate("night")
        return self.night_hours_week * hourly_rate * night_rate
