# -*- coding: utf-8 -*-
"""
Avisos de Entrada/Salida Afiliatorios — IESS en línea (LSS).

Plazo legal: 15 días para notificar altas y bajas.
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class L10nEcIessNotice(models.Model):
    """Aviso de entrada/salida afiliatorio IESS."""

    _name = "l10n_ec.iess.notice"
    _description = "Aviso Afiliatorio IESS (Ecuador)"
    _order = "date desc"

    employee_id = fields.Many2one(
        "hr.employee",
        "Empleado",
        required=True,
        ondelete="cascade",
    )
    notice_type = fields.Selection(
        [
            ("alta", "Alta (Entrada)"),
            ("baja", "Baja (Salida)"),
            ("modificacion", "Modificación"),
        ],
        string="Tipo de Aviso",
        required=True,
        default="alta",
    )
    date = fields.Date(
        "Fecha del Aviso",
        required=True,
        default=fields.Date.today,
    )
    contract_date = fields.Date(
        "Fecha del Contrato",
        help="Fecha de inicio (alta) o fin (baja) del contrato.",
    )
    company_id = fields.Many2one(
        "res.company",
        "Empresa",
        related="employee_id.company_id",
        store=True,
    )

    # --- Estado ---
    state = fields.Selection(
        [
            ("draft", "Borrador"),
            ("sent", "Enviado al IESS"),
            ("confirmed", "Confirmado por IESS"),
            ("rejected", "Rechazado"),
        ],
        string="Estado",
        default="draft",
    )
    iess_response = fields.Char("Respuesta IESS")
    iess_date_sent = fields.Date("Fecha Envío")
    iess_date_confirmed = fields.Date("Fecha Confirmación")

    # --- Validación legal ---
    is_within_deadline = fields.Boolean(
        "Dentro de Plazo (15 días)",
        compute="_compute_deadline",
        store=True,
        help="LSS: plazo de 15 días para notificar altas/bajas al IESS.",
    )

    # ==================================================================
    # Computes
    # ==================================================================
    @api.depends("date", "contract_date", "notice_type")
    def _compute_deadline(self):
        """LSS: 15 días para notificar."""
        for rec in self:
            if rec.date and rec.contract_date:
                delta = abs((rec.date - rec.contract_date).days)
                rec.is_within_deadline = delta <= 15
            else:
                rec.is_within_deadline = True

    # ==================================================================
    # Validaciones
    # ==================================================================
    @api.constrains("date", "contract_date")
    def _check_deadline(self):
        """LSS: aviso fuera de plazo genera mora."""
        for rec in self:
            if rec.date and rec.contract_date:
                delta = abs((rec.date - rec.contract_date).days)
                if delta > 30:
                    raise ValidationError(
                        _("LSS: el aviso afiliatorio excede 30 días.  "
                          "Plazo legal: 15 días.  Riesgo de mora IESS.")
                    )

    # ==================================================================
    # Métodos
    # ==================================================================
    def _l10n_ec_send_to_iess(self):
        """Marca como enviado al IESS."""
        self.ensure_one()
        self.write({
            "state": "sent",
            "iess_date_sent": fields.Date.today(),
        })

    def _l10n_ec_confirm(self, response="OK"):
        """Confirma respuesta del IESS."""
        self.ensure_one()
        self.write({
            "state": "confirmed",
            "iess_response": response,
            "iess_date_confirmed": fields.Date.today(),
        })
