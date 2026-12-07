# -*- coding: utf-8 -*-
"""
Cuota Laboral de Discapacidad — Ecuador
(Ley Orgánica de las Personas con Discapacidad Arts. 52-54, 81-83).

Validaciones:
- Art. 52: cuota 4% (≥25 trabajadores)
- Art. 53: sustitutas (tope 25%)
- Art. 54: deducción 150% IR
- Art. 81: exoneración IR (doble fracción básica)
- Art. 82: reintegro IVA (≤90 días, base ≤2 SBU)
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class L10nEcDisabilityQuota(models.Model):
    """Control de cuota laboral de discapacidad."""

    _name = "l10n_ec.disability.quota"
    _description = "Cuota Laboral Discapacidad (Ecuador)"
    _order = "period_year desc, period_month desc"

    name = fields.Char("Nombre", compute="_compute_name", store=True)
    company_id = fields.Many2one(
        "res.company",
        "Empresa",
        required=True,
        default=lambda self: self.env.company,
    )
    period_year = fields.Integer("Año", required=True, default=lambda self: fields.Date.today().year)
    period_month = fields.Integer("Mes", required=True, default=lambda self: fields.Date.today().month)

    # --- Plantilla ---
    total_employees = fields.Integer(
        "Total Trabajadores",
        compute="_compute_quota",
        store=True,
        help="Art. 52 CT: la cuota aplica con ≥25 trabajadores.",
    )
    required_quota_percent = fields.Float(
        "Cuota Requerida (%)",
        default=4.0,
        help="Art. 52 Ley Discapacidades: 4% de la plantilla.",
    )
    required_quota_count = fields.Integer(
        "Trabajadores con Discapacidad (Requeridos)",
        compute="_compute_quota",
        store=True,
    )
    actual_disabled_count = fields.Integer(
        "Trabajadores con Discapacidad (Actuales)",
        compute="_compute_quota",
        store=True,
    )
    substitute_count = fields.Integer(
        "Sustitutas (Art. 53)",
        compute="_compute_quota",
        store=True,
        help="Art. 53: sustitutas, tope 25% de la cuota.",
    )
    max_substitute_percent = fields.Float(
        "Tope Sustitutas (%)",
        default=25.0,
        help="Art. 53 Ley Discapacidades: máximo 25% de la cuota.",
    )

    # --- Estado ---
    is_compliant = fields.Boolean(
        "Cumple Cuota",
        compute="_compute_quota",
        store=True,
    )
    applies_quota = fields.Boolean(
        "Aplica Cuota (≥25 trabajadores)",
        compute="_compute_quota",
        store=True,
    )
    quota_deficit = fields.Integer(
        "Déficit de Cuota",
        compute="_compute_quota",
        store=True,
    )

    # --- Beneficios tributarios ---
    ir_deduction_150 = fields.Boolean(
        "Deducción 150% IR (Art. 54)",
        default=False,
        help="Art. 54 Ley Discapacidades: deducción del 150% adicional "
             "en la base de IR por inclusión laboral más allá de la cuota.",
    )
    ir_exemption = fields.Boolean(
        "Exoneración IR (Art. 81)",
        default=False,
        help="Art. 81 Ley Discapacidades: exoneración de IR hasta el "
             "doble de la fracción básica gravada con tarifa cero.",
    )
    iva_refund = fields.Boolean(
        "Reintegro IVA (Art. 82)",
        default=False,
        help="Art. 82 Ley Discapacidades: reintegro de IVA, ≤90 días, "
             "base ≤2 SBU mensual.",
    )
    property_tax_exemption = fields.Boolean(
        "Exención Predial 50% (Art. 83)",
        default=False,
        help="Art. 83 Ley Discapacidades: 50% de exención de impuesto predial.",
    )

    # ==================================================================
    # Computes
    # ==================================================================
    @api.depends("period_year", "period_month")
    def _compute_name(self):
        for rec in self:
            rec.name = _("Cuota Discapacidad %d/%02d") % (rec.period_year, rec.period_month)

    @api.depends("company_id", "required_quota_percent", "max_substitute_percent")
    def _compute_quota(self):
        """Art. 52 Ley Discapacidades: cuota 4% con ≥25 trabajadores."""
        Employee = self.env["hr.employee"]
        for rec in self:
            # Contar trabajadores activos
            employees = Employee.search([
                ("company_id", "=", rec.company_id.id),
                ("active", "=", True),
            ])
            rec.total_employees = len(employees)

            # Aplica cuota solo con ≥25 trabajadores
            rec.applies_quota = rec.total_employees >= 25

            if not rec.applies_quota:
                rec.required_quota_count = 0
                rec.actual_disabled_count = 0
                rec.substitute_count = 0
                rec.is_compliant = True
                rec.quota_deficit = 0
                continue

            # Cuota requerida
            import math
            rec.required_quota_count = math.ceil(
                rec.total_employees * rec.required_quota_percent / 100.0
            )

            # Trabajadores con discapacidad (campo en hr.employee)
            disabled = employees.filtered("l10n_ec_has_disability")
            rec.actual_disabled_count = len(disabled)

            # Sustitutas (Art. 53)
            substitutes = employees.filtered("l10n_ec_is_disability_substitute")
            rec.substitute_count = len(substitutes)

            # Verificar cumplimiento
            effective = rec.actual_disabled_count + min(
                rec.substitute_count,
                int(rec.required_quota_count * rec.max_substitute_percent / 100.0),
            )
            rec.is_compliant = effective >= rec.required_quota_count
            rec.quota_deficit = max(0, rec.required_quota_count - effective)

    # ==================================================================
    # Validaciones
    # ==================================================================
    @api.constrains("period_month")
    def _check_month(self):
        for rec in self:
            if rec.period_month < 1 or rec.period_month > 12:
                raise ValidationError(
                    _("El mes debe estar entre 1 y 12.")
                )

    @api.constrains("required_quota_percent")
    def _check_quota_percent(self):
        for rec in self:
            if rec.required_quota_percent != 4.0:
                raise ValidationError(
                    _("Art. 52 Ley Discapacidades: la cuota es del 4%%.  "
                      "Valor ingresado: %s%%.")
                    % rec.required_quota_percent
                )

    # ==================================================================
    # Métodos de negocio
    # ==================================================================
    def _l10n_ec_get_quota_report(self):
        """Reporte de cumplimiento de cuota."""
        self.ensure_one()
        return {
            "company": self.company_id.name,
            "period": "%d/%02d" % (self.period_year, self.period_month),
            "total_employees": self.total_employees,
            "applies_quota": self.applies_quota,
            "required_quota_count": self.required_quota_count,
            "actual_disabled_count": self.actual_disabled_count,
            "substitute_count": self.substitute_count,
            "is_compliant": self.is_compliant,
            "quota_deficit": self.quota_deficit,
        }
