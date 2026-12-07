# -*- coding: utf-8 -*-
"""
Asistencia a capacitaciones — registro por empleado.
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class L10nEcTrainingAttendance(models.Model):
    """Registro de asistencia a capacitaciones por empleado."""

    _name = "l10n_ec.training.attendance"
    _description = "Asistencia a Capacitación (Ecuador)"
    _order = "training_id, employee_id"

    training_id = fields.Many2one(
        "l10n_ec.training",
        "Capacitación",
        required=True,
        ondelete="cascade",
    )
    employee_id = fields.Many2one(
        "hr.employee",
        "Empleado",
        required=True,
        ondelete="cascade",
    )
    hours_attended = fields.Float(
        "Horas Asistidas",
        help="Horas efectivamente asistidas por el empleado.",
    )
    attended = fields.Boolean("Asistió", default=True)
    certificate = fields.Binary("Certificado")
    certificate_filename = fields.Char("Nombre del Archivo")
    company_id = fields.Many2one(
        "res.company",
        "Empresa",
        related="training_id.company_id",
        store=True,
    )

    # ==================================================================
    # Validaciones
    # ==================================================================
    @api.constrains("hours_attended", "training_id")
    def _check_hours(self):
        for rec in self:
            if rec.hours_attended < 0:
                raise ValidationError(
                    _("Las horas asistidas no pueden ser negativas.")
                )
            if (
                rec.training_id
                and rec.hours_attended > rec.training_id.duration_hours
            ):
                raise ValidationError(
                    _("Las horas asistidas (%s) no pueden exceder la "
                      "duración de la capacitación (%s horas).")
                    % (rec.hours_attended, rec.training_id.duration_hours)
                )

    @api.constrains("training_id", "employee_id")
    def _check_unique(self):
        for rec in self:
            existing = self.search([
                ("training_id", "=", rec.training_id.id),
                ("employee_id", "=", rec.employee_id.id),
                ("id", "!=", rec.id),
            ], limit=1)
            if existing:
                raise ValidationError(
                    _("El empleado %s ya está registrado en esta capacitación.")
                    % rec.employee_id.name
                )
