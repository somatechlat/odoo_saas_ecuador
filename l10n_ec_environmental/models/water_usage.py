# -*- coding: utf-8 -*-
"""
Uso de Agua y Vertidos — MAATE/ANHA (Ecuador).
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
from datetime import date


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
    def _l10n_ec_report_to_anha(self):
        """Reporta el uso de agua a ANHA."""
        self.ensure_one()
        self.write({
            "state": "reported",
            "anha_report_date": fields.Date.today(),
        })
