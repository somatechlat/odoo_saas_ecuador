# -*- coding: utf-8 -*-
"""
Seguro Social Campesino — Ecuador (LSS Arts. 128-138).

Aportación diferenciada 2-3% del salario mínimo de aportación.
Prestaciones: jubilación vejez/invalidez, viudez/orfandad, funerales.
CRÍTICO para vertical agro/plantas medicinales.
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class L10nEcIessCampesino(models.Model):
    """Afiliación al Seguro Social Campesino."""

    _name = "l10n_ec.iess.campesino"
    _description = "Seguro Social Campesino IESS (Ecuador)"
    _order = "employee_id"

    employee_id = fields.Many2one(
        "hr.employee",
        "Trabajador Campesino",
        required=True,
        ondelete="cascade",
    )
    company_id = fields.Many2one(
        "res.company",
        "Empresa",
        related="employee_id.company_id",
        store=True,
    )

    # --- Aportación ---
    aportation_percent = fields.Float(
        "Aportación (%)",
        default=2.0,
        help="LSS Arts. 128-138: aportación diferenciada 2-3%% del "
             "salario mínimo de aportación.",
    )
    base_amount = fields.Float(
        "Salario Mínimo de Aportación",
        help="Base para el cálculo del aporte campesino.",
    )
    monthly_contribution = fields.Float(
        "Aporte Mensual",
        compute="_compute_contribution",
        store=True,
    )
    employer_contribution = fields.Float(
        "Aporte Patronal",
        compute="_compute_contribution",
        store=True,
    )

    # --- Estado ---
    state = fields.Selection(
        [
            ("draft", "Borrador"),
            ("active", "Activo"),
            ("suspended", "Suspendido"),
            ("retired", "Jubilado"),
        ],
        string="Estado",
        default="draft",
    )
    affiliation_date = fields.Date("Fecha de Afiliación")
    iess_number = fields.Char("Nº Afiliado IESS")

    # ==================================================================
    # Computes
    # ==================================================================
    @api.depends("aportation_percent", "base_amount")
    def _compute_contribution(self):
        for rec in self:
            rec.monthly_contribution = rec.base_amount * rec.aportation_percent / 100.0
            # LSS: aporte patronal adicional para campesino
            rec.employer_contribution = rec.base_amount * 2.0 / 100.0

    # ==================================================================
    # Validaciones
    # ==================================================================
    @api.constrains("aportation_percent")
    def _check_aportation(self):
        for rec in self:
            if rec.aportation_percent < 2.0 or rec.aportation_percent > 3.0:
                raise ValidationError(
                    _("LSS Arts. 128-138: la aportación campesina está "
                      "entre 2%% y 3%%.  Valor: %s%%.")
                    % rec.aportation_percent
                )

    # ==================================================================
    # Métodos
    # ==================================================================
    def _l10n_ec_activate(self):
        self.ensure_one()
        self.state = "active"

    def _l10n_ec_get_benefits_summary(self):
        """Resumen de prestaciones del Seguro Campesino."""
        self.ensure_one()
        return {
            "employee": self.employee_id.name,
            "aportation_percent": self.aportation_percent,
            "monthly_contribution": self.monthly_contribution,
            "employer_contribution": self.employer_contribution,
            "benefits": [
                "Jubilación por vejez",
                "Jubilación por invalidez",
                "Pensión de viudez",
                "Pensión de orfandad",
                "Auxilio de funerales",
            ],
        }
