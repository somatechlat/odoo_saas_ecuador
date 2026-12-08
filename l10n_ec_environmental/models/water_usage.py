# -*- coding: utf-8 -*-
"""
Uso de Agua y Vertidos — MAATE/ANHA (Ecuador).

F-03: la frecuencia de reporte ANHA se lee del parámetro
``l10n_ec.water_report_frequency`` (defecto ``monthly``) y determina la
fecha límite de reporte de cada período.  El cron
``_l10n_ec_check_expirations()`` avisa al responsable cuando un
período queda sin reportar después de su fecha límite.
"""
import calendar

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
from datetime import date

_REPORT_FREQUENCY_MONTHS = {
    "monthly": 1,
    "quarterly": 3,
    "annual": 12,
}


class L10nEcWaterUsage(models.Model):
    """Registro de uso de agua y vertidos."""

    _name = "l10n_ec.water.usage"
    _description = "Uso de Agua y Vertidos (Ecuador)"
    _order = "period_year desc, period_month desc"

    name = fields.Char("Nombre", compute="_compute_name", store=True)
    company_id = fields.Many2one(
        "res.company",
        "Empresa",
        required=True,
        default=lambda self: self.env.company,
    )
    user_id = fields.Many2one(
        "res.users",
        "Responsable",
        default=lambda self: self.env.user,
        help="Usuario responsable de reportar a ANHA.",
    )
    period_year = fields.Integer("Año", required=True, default=lambda self: fields.Date.today().year)
    period_month = fields.Integer("Mes", required=True, default=lambda self: fields.Date.today().month)

    # --- Uso de agua ---
    water_source = fields.Selection(
        [
            ("surface", "Superficial"),
            ("groundwater", "Subterránea"),
            ("municipal", "Municipal"),
            ("rain", "Pluvial"),
        ],
        string="Fuente de Agua",
        required=True,
    )
    water_volume_m3 = fields.Float("Volumen Usado (m³)")
    water_use_type = fields.Selection(
        [
            ("irrigation", "Riego"),
            ("industrial", "Industrial"),
            ("domestic", "Doméstico"),
            ("livestock", "Ganadero"),
        ],
        string="Tipo de Uso",
    )

    # --- Vertidos ---
    effluent_volume_m3 = fields.Float("Volumen de Efluentes (m³)")
    effluent_quality = fields.Selection(
        [
            ("within_norm", "Dentro de Norma"),
            ("exceeds_norm", "Excede Norma"),
        ],
        string="Calidad de Efluentes",
    )

    # --- Registro ANHA ---
    anha_permit_number = fields.Char("Nº Permiso ANHA")
    anha_report_date = fields.Date("Fecha de Reporte ANHA")
    report_frequency = fields.Selection(
        [
            ("monthly", "Mensual"),
            ("quarterly", "Trimestral"),
            ("annual", "Anual"),
        ],
        string="Frecuencia de Reporte ANHA",
        default=lambda self: self._l10n_ec_default_report_frequency(),
        help="Frecuencia de reporte a ANHA.  Por defecto: la configurada por "
             "el parámetro l10n_ec.water_report_frequency.",
    )

    state = fields.Selection(
        [
            ("draft", "Borrador"),
            ("reported", "Reportado"),
            ("approved", "Aprobado"),
        ],
        string="Estado",
        default="draft",
    )

    # ==================================================================
    # Computes
    # ==================================================================
    @api.depends("period_year", "period_month")
    def _compute_name(self):
        months = [
            "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
            "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre",
        ]
        for rec in self:
            month_name = months[rec.period_month - 1] if 1 <= rec.period_month <= 12 else "?"
            rec.name = _("Uso de Agua %s %d") % (month_name, rec.period_year)

    # ==================================================================
    # Validaciones
    # ==================================================================
    @api.constrains("period_month")
    def _check_month(self):
        for rec in self:
            if rec.period_month and not (1 <= rec.period_month <= 12):
                raise ValidationError(_("El mes debe estar entre 1 y 12."))

    @api.constrains("water_volume_m3", "effluent_volume_m3")
    def _check_volumes(self):
        for rec in self:
            if rec.water_volume_m3 < 0:
                raise ValidationError(_("El volumen de agua no puede ser negativo."))
            if rec.effluent_volume_m3 < 0:
                raise ValidationError(_("El volumen de efluentes no puede ser negativo."))

    # ==================================================================
    # Métodos
    # ==================================================================
    def _l10n_ec_default_report_frequency(self):
        """Frecuencia de reporte ANHA (parámetro o defecto ``monthly``)."""
        value = self.env["ir.config_parameter"].sudo().get_param(
            "l10n_ec.water_report_frequency", "monthly")
        value = (value or "monthly").strip().lower()
        return value if value in _REPORT_FREQUENCY_MONTHS else "monthly"

    def _l10n_ec_report_due_date(self):
        """Fecha límite para reportar el período a ANHA.

        Es el último día del mes resultante de sumar la frecuencia de
        reporte (en meses) al mes del período.  Mensual: el reporte de
        enero vence a fin de febrero; trimestral (período declarado en el
        último mes del trimestre): el de Q1 vence a fin de Q2; anual: el
        de diciembre vence a fin de diciembre siguiente.
        """
        self.ensure_one()
        months = _REPORT_FREQUENCY_MONTHS.get(
            (self.report_frequency or "monthly").lower(), 1)
        period_month = self.period_month if 1 <= self.period_month <= 12 else 1
        base = date(self.period_year, period_month, 1)
        month = base.month - 1 + months
        due_year = base.year + month // 12
        due_month = month % 12 + 1
        return date(
            due_year, due_month,
            calendar.monthrange(due_year, due_month)[1],
        )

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

    def _l10n_ec_report_to_anha(self):
        """Reporta el uso de agua a ANHA."""
        self.ensure_one()
        self.write({
            "state": "reported",
            "anha_report_date": fields.Date.context_today(self),
        })

    def _l10n_ec_check_expirations(self):
        """Cron diario: avisa reportes ANHA vencidos por presentar.

        Períodos sin ``anha_report_date`` cuya fecha límite (según la
        frecuencia de reporte configurada) ya pasó → ``mail.activity``
        al responsable.
        """
        today = fields.Date.context_today(self)
        for rec in self.search([("anha_report_date", "=", False)]):
            if rec._l10n_ec_report_due_date() < today:
                rec._l10n_ec_notify_responsible(
                    _("Reporte ANHA vencido: %s") % rec.display_name,
                    _("El reporte de %s debía presentarse a más tardar el %s "
                      "(frecuencia %s).")
                    % (rec.display_name, rec._l10n_ec_report_due_date(),
                       rec.report_frequency or "monthly"),
                )
        return True
