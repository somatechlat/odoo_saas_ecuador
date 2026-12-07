# -*- coding: utf-8 -*-
"""
Capacitación Laboral — Ecuador (CT Art. 42.2 + Ley Igualdad Salarial).

Modelo de capacitaciones con control de horas obligatorias.
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class L10nEcTraining(models.Model):
    """Registro de capacitaciones laborales."""

    _name = "l10n_ec.training"
    _description = "Capacitación Laboral (Ecuador)"
    _order = "date_start desc"

    name = fields.Char("Nombre de la Capacitación", required=True)
    date_start = fields.Date("Fecha Inicio", required=True)
    date_end = fields.Date("Fecha Fin")
    duration_hours = fields.Float(
        "Duración (Horas)",
        required=True,
        help="Horas de capacitación.  CT Art. 42.2: mínimo 10 horas anuales.",
    )
    trainer = fields.Char("Facilitador/Entidad")
    company_id = fields.Many2one(
        "res.company",
        "Empresa",
        default=lambda self: self.env.company,
    )

    # --- Tipo de capacitación ---
    training_type = fields.Selection(
        [
            ("general", "General (CT Art. 42.2)"),
            ("equal_pay", "Igualdad Salarial (Ley Igualdad)"),
            ("safety", "Seguridad Laboral"),
            ("technical", "Técnica/Especializada"),
            ("other", "Otra"),
        ],
        string="Tipo",
        required=True,
        default="general",
        help="CT Art. 42.2: capacitación general (mín 10h/año).  "
             "Ley Igualdad Salarial: 40h/año en igualdad salarial.",
    )

    # --- Evidencia ---
    evidence_document = fields.Binary("Evidencia (PDF/Imagen)")
    evidence_filename = fields.Char("Nombre del Archivo")
    notified_mdt = fields.Boolean(
        "Notificado al MDT",
        default=False,
        help="CT Art. 42.2: notificar inicio/fin al ente rector.",
    )
    mdt_notification_date = fields.Date("Fecha Notificación MDT")
    mdt_notification_number = fields.Char("Nº Notificación MDT")

    # --- Asistencia ---
    attendance_ids = fields.One2many(
        "l10n_ec.training.attendance",
        "training_id",
        "Asistencias",
    )
    attendance_count = fields.Integer(
        "Nº Asistentes",
        compute="_compute_attendance_count",
    )

    state = fields.Selection(
        [
            ("draft", "Borrador"),
            ("in_progress", "En Curso"),
            ("completed", "Completada"),
            ("reported", "Reportada al MDT"),
        ],
        string="Estado",
        default="draft",
    )

    # ==================================================================
    # Computes
    # ==================================================================
    @api.depends("attendance_ids")
    def _compute_attendance_count(self):
        for rec in self:
            rec.attendance_count = len(rec.attendance_ids)

    # ==================================================================
    # Validaciones
    # ==================================================================
    @api.constrains("duration_hours")
    def _check_duration(self):
        for rec in self:
            if rec.duration_hours <= 0:
                raise ValidationError(
                    _("La duración debe ser mayor a 0 horas.")
                )

    @api.constrains("date_start", "date_end")
    def _check_dates(self):
        for rec in self:
            if rec.date_start and rec.date_end and rec.date_end < rec.date_start:
                raise ValidationError(
                    _("La fecha fin no puede ser anterior a la fecha inicio.")
                )

    # ==================================================================
    # Métodos de negocio
    # ==================================================================
    def _l10n_ec_annual_training_report(self, year=None):
        """Genera reporte anual de capacitación (CT Art. 42.2).

        :param year: año del reporte (default: año actual)
        :return: dict con resumen de horas por empleado
        """
        if not year:
            year = fields.Date.today().year
        start = fields.Date.to_date(f"{year}-01-01")
        end = fields.Date.to_date(f"{year}-12-31")

        trainings = self.search([
            ("date_start", ">=", start),
            ("date_start", "<=", end),
        ])

        employee_hours = {}
        for training in trainings:
            for attendance in training.attendance_ids:
                emp_id = attendance.employee_id.id
                if emp_id not in employee_hours:
                    employee_hours[emp_id] = {
                        "employee": attendance.employee_id.name,
                        "total_hours": 0.0,
                        "general_hours": 0.0,
                        "equal_pay_hours": 0.0,
                    }
                hours = attendance.hours_attended or training.duration_hours
                employee_hours[emp_id]["total_hours"] += hours
                if training.training_type == "equal_pay":
                    employee_hours[emp_id]["equal_pay_hours"] += hours
                else:
                    employee_hours[emp_id]["general_hours"] += hours

        # Agregar cumplimiento
        for emp_id, data in employee_hours.items():
            data["meets_10h"] = data["general_hours"] >= 10.0
            data["meets_40h_equal_pay"] = data["equal_pay_hours"] >= 40.0

        return {
            "year": year,
            "employees": employee_hours,
            "total_trainings": len(trainings),
            "total_hours": sum(d["total_hours"] for d in employee_hours.values()),
        }

    def _l10n_ec_notify_mdt(self):
        """CT Art. 42.2: notificar inicio/fin al ente rector (MDT).

        Marca la capacitación como notificada con fecha actual.
        """
        self.ensure_one()
        self.write({
            "notified_mdt": True,
            "mdt_notification_date": fields.Date.today(),
            "state": "reported",
        })
