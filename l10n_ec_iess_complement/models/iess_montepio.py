# -*- coding: utf-8 -*-
"""
Seguro de Montepío — Ecuador (LSS Art. 15).

Viudez/orfandad: aportación del beneficiario de montepío.
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class L10nEcIessMontepio(models.Model):
    """Registro de Seguro de Montepío."""

    _name = "l10n_ec.iess.montepio"
    _description = "Seguro de Montepío IESS (Ecuador)"
    _order = "beneficiary_id"

    beneficiary_id = fields.Many2one(
        "res.partner",
        "Beneficiario de Montepío",
        required=True,
        help="Viuda/o u orfandad con derecho a montepío.",
    )
    employee_id = fields.Many2one(
        "hr.employee",
        "Trabajador Fallecido/Retirado",
        help="Trabajador originario del derecho.",
    )
    company_id = fields.Many2one(
        "res.company",
        "Empresa",
        related="employee_id.company_id",
        store=True,
    )

    # --- Tipo ---
    benefit_type = fields.Selection(
        [
            ("viudez", "Viudez"),
            ("orfandad", "Orfandad"),
        ],
        string="Tipo de Beneficio",
        required=True,
    )

    # --- Aportación ---
    contribution_percent = fields.Float(
        "Aportación (%)",
        default=2.0,
        help="LSS Art. 15: aportación del beneficiario de montepío.",
    )
    monthly_amount = fields.Float("Monto Mensual")

    # --- Estado ---
    state = fields.Selection(
        [
            ("draft", "Borrador"),
            ("active", "Activo"),
            ("suspended", "Suspendido"),
        ],
        string="Estado",
        default="draft",
    )
    start_date = fields.Date("Fecha Inicio")
    end_date = fields.Date("Fecha Fin")

    # ==================================================================
    # Validaciones
    # ==================================================================
    @api.constrains("contribution_percent")
    def _check_contribution(self):
        for rec in self:
            if rec.contribution_percent < 0 or rec.contribution_percent > 10:
                raise ValidationError(
                    _("La aportación de montepío debe estar entre 0%% y 10%%.")
                )

    @api.constrains("start_date", "end_date")
    def _check_dates(self):
        for rec in self:
            if rec.start_date and rec.end_date and rec.end_date < rec.start_date:
                raise ValidationError(
                    _("La fecha fin no puede ser anterior a la fecha inicio.")
                )
