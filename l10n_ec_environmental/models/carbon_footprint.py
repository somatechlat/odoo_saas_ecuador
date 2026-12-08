# -*- coding: utf-8 -*-
"""
Huella de Carbono — MAATE (Ecuador).
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
from datetime import date


class L10nEcCarbonFootprint(models.Model):
    """Reporte de huella de carbono (GEI)."""

    _name = "l10n_ec.carbon.footprint"
    _description = "Huella de Carbono GEI (Ecuador)"
    _order = "period_year desc"

    name = fields.Char("Nombre", compute="_compute_name", store=True)
    company_id = fields.Many2one(
        "res.company",
        "Empresa",
        required=True,
        default=lambda self: self.env.company,
    )
    period_year = fields.Integer(
        "Año del Reporte",
        required=True,
        default=lambda self: fields.Date.today().year - 1,
    )

    # --- Alcance 1: emisiones directas ---
    scope1_fuel_co2e = fields.Float(
        "Alcance 1 — Combustión (tCO₂e)",
        help="Emisiones directas de combustión de combustibles fósiles.",
    )
    scope1_fleet_co2e = fields.Float(
        "Alcance 1 — Flota (tCO₂e)",
        help="Emisiones directas de vehículos propios.",
    )
    scope1_other_co2e = fields.Float(
        "Alcance 1 — Otros (tCO₂e)",
    )

    # --- Alcance 2: emisiones indirectas (electricidad) ---
    scope2_electricity_co2e = fields.Float(
        "Alcance 2 — Electricidad (tCO₂e)",
        help="Emisiones indirectas por consumo de electricidad.",
    )

    # --- Alcance 3: cadena de valor ---
    scope3_transport_co2e = fields.Float(
        "Alcance 3 — Transporte (tCO₂e)",
    )
    scope3_waste_co2e = fields.Float(
        "Alcance 3 — Residuos (tCO₂e)",
    )
    scope3_other_co2e = fields.Float(
        "Alcance 3 — Otros (tCO₂e)",
    )

    # --- Totales ---
    total_co2e = fields.Float(
        "Total Emisiones (tCO₂e)",
        compute="_compute_totals",
        store=True,
    )
    reduction_target_percent = fields.Float(
        "Meta de Reducción (%)",
        default=lambda self: float(
            self.env["ir.config_parameter"].sudo().get_param(
                "l10n_ec.carbon_reduction_target_percent", "5.0") or 5.0),
        help="Porcentaje de reducción respecto al año base.  Valor por "
             "defecto: parámetro l10n_ec.carbon_reduction_target_percent.",
    )
    reduction_achieved_percent = fields.Float(
        "Reducción Lograda (%)",
    )

    # --- Estado ---
    state = fields.Selection(
        [
            ("draft", "Borrador"),
            ("calculated", "Calculado"),
            ("reported", "Reportado"),
        ],
        string="Estado",
        default="draft",
    )
    report_date = fields.Date("Fecha de Reporte")

    # ==================================================================
    # Computes
    # ==================================================================
    @api.depends("period_year")
    def _compute_name(self):
        for rec in self:
            rec.name = _("Huella de Carbono %d") % rec.period_year

    @api.depends(
        "scope1_fuel_co2e", "scope1_fleet_co2e", "scope1_other_co2e",
        "scope2_electricity_co2e",
        "scope3_transport_co2e", "scope3_waste_co2e", "scope3_other_co2e",
    )
    def _compute_totals(self):
        for rec in self:
            rec.total_co2e = (
                rec.scope1_fuel_co2e
                + rec.scope1_fleet_co2e
                + rec.scope1_other_co2e
                + rec.scope2_electricity_co2e
                + rec.scope3_transport_co2e
                + rec.scope3_waste_co2e
                + rec.scope3_other_co2e
            )

    # ==================================================================
    # Validaciones
    # ==================================================================
    @api.constrains(
        "scope1_fuel_co2e", "scope1_fleet_co2e", "scope1_other_co2e",
        "scope2_electricity_co2e",
        "scope3_transport_co2e", "scope3_waste_co2e", "scope3_other_co2e",
    )
    def _check_positive(self):
        fields_to_check = [
            "scope1_fuel_co2e", "scope1_fleet_co2e", "scope1_other_co2e",
            "scope2_electricity_co2e",
            "scope3_transport_co2e", "scope3_waste_co2e", "scope3_other_co2e",
        ]
        for rec in self:
            for fname in fields_to_check:
                if getattr(rec, fname) < 0:
                    raise ValidationError(
                        _("Las emisiones no pueden ser negativas.")
                    )

    # ==================================================================
    # Métodos
    # ==================================================================
    def _l10n_ec_calculate(self):
        """Marca como calculado."""
        self.ensure_one()
        self.state = "calculated"

    def _l10n_ec_report(self):
        """Reporta la huella de carbono."""
        self.ensure_one()
        self.write({
            "state": "reported",
            "report_date": fields.Date.today(),
        })

    def _l10n_ec_get_scope_summary(self):
        """Resumen de emisiones por alcance."""
        self.ensure_one()
        scope1 = self.scope1_fuel_co2e + self.scope1_fleet_co2e + self.scope1_other_co2e
        scope2 = self.scope2_electricity_co2e
        scope3 = self.scope3_transport_co2e + self.scope3_waste_co2e + self.scope3_other_co2e
        return {
            "scope1": scope1,
            "scope2": scope2,
            "scope3": scope3,
            "total": scope1 + scope2 + scope3,
        }
