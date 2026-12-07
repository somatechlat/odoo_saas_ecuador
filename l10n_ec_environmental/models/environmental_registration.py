# -*- coding: utf-8 -*-
"""
Registro Ambiental de Actividades — MAATE (Ecuador).
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
from datetime import date


class L10nEcEnvironmentalRegistration(models.Model):
    """Registro ambiental de actividad económica ante MAATE."""

    _name = "l10n_ec.environmental.registration"
    _description = "Registro Ambiental MAATE (Ecuador)"
    _order = "activity_name"

    activity_name = fields.Char("Nombre de la Actividad", required=True)
    company_id = fields.Many2one(
        "res.company",
        "Empresa",
        default=lambda self: self.env.company,
    )
    activity_classification = fields.Selection(
        [
            ("i", "Tipo I — Bajo Impacto"),
            ("ii", "Tipo II — Impacto Moderado"),
            ("iii", "Tipo III — Alto Impacto"),
        ],
        string="Clasificación",
        required=True,
        help="LOABRM: clasificación por nivel de impacto ambiental.",
    )
    address = fields.Char("Dirección")
    province = fields.Char("Provincia")
    canton = fields.Char("Cantón")

    # --- Registro ---
    registration_number = fields.Char("Nº Registro Ambiental")
    registration_date = fields.Date("Fecha de Registro")
    expiry_date = fields.Date("Fecha de Vencimiento")

    # --- Plan de manejo ---
    environmental_plan = fields.Boolean(
        "Plan de Manejo Ambiental",
        help="Plan de manejo ambiental aprobado por MAATE.",
    )
    plan_approval_date = fields.Date("Fecha Aprobación del Plan")

    # --- Estado ---
    state = fields.Selection(
        [
            ("draft", "Borrador"),
            ("submitted", "Presentado"),
            ("approved", "Aprobado"),
            ("expired", "Vencido"),
        ],
        string="Estado",
        compute="_compute_state",
        store=True,
    )

    # ==================================================================
    # Computes
    # ==================================================================
    @api.depends("expiry_date", "registration_date")
    def _compute_state(self):
        for rec in self:
            if rec.expiry_date and rec.expiry_date < date.today():
                rec.state = "expired"
            elif rec.registration_date:
                rec.state = "approved"
            else:
                rec.state = "draft"

    # ==================================================================
    # Validaciones
    # ==================================================================
    @api.constrains("registration_date", "expiry_date")
    def _check_dates(self):
        for rec in self:
            if rec.registration_date and rec.expiry_date:
                if rec.expiry_date <= rec.registration_date:
                    raise ValidationError(
                        _("La fecha de vencimiento debe ser posterior "
                          "a la fecha de registro.")
                    )

    # ==================================================================
    # Métodos
    # ==================================================================
    def _l10n_ec_submit(self):
        """Presenta el registro ambiental."""
        self.ensure_one()
        self.state = "submitted"

    def _l10n_ec_approve(self, registration_number=""):
        """Aprueba el registro ambiental."""
        self.ensure_one()
        self.write({
            "state": "approved",
            "registration_date": fields.Date.today(),
            "registration_number": registration_number,
        })


class L10nEcWasteManifest(models.Model):
    """Manifiesto de residuos peligrosos."""

    _name = "l10n_ec.waste.manifest"
    _description = "Manifiesto de Residuos Peligrosos (Ecuador)"
    _order = "manifest_date desc"

    name = fields.Char("Nº Manifiesto")
    company_id = fields.Many2one(
        "res.company",
        "Empresa",
        default=lambda self: self.env.company,
    )
    waste_type = fields.Selection(
        [
            ("biologico", "Biológico/Infeccioso"),
            ("quimico", "Químico"),
            ("radioactivo", "Radiactivo"),
            ("industrial", "Industrial"),
            ("organico", "Orgánico"),
            ("otro", "Otro"),
        ],
        string="Tipo de Residuo",
        required=True,
    )
    waste_description = fields.Char("Descripción del Residuo")
    quantity_kg = fields.Float("Cantidad (kg)")
    manifest_date = fields.Date("Fecha del Manifiesto")
    disposal_company = fields.Char("Empresa Autorizada de Disposición")
    disposal_date = fields.Date("Fecha de Disposición")
    manifest_document = fields.Binary("Manifiesto Firmado")
    manifest_filename = fields.Char("Nombre del Archivo")

    state = fields.Selection(
        [
            ("draft", "Borrador"),
            ("generated", "Generado"),
            ("transported", "Transportado"),
            ("disposed", "Disposición Final"),
        ],
        string="Estado",
        default="draft",
    )

    def _l10n_ec_mark_disposed(self):
        self.ensure_one()
        self.write({
            "state": "disposed",
            "disposal_date": fields.Date.today(),
        })
