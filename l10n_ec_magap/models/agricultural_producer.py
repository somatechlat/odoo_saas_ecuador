# -*- coding: utf-8 -*-
"""
Registro de Productor Agrícola — MAGAP (Ecuador).
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class L10nEcAgriculturalProducer(models.Model):
    """Registro de productor agrícola ante MAGAP."""

    _name = "l10n_ec.agricultural.producer"
    _description = "Productor Agrícola MAGAP (Ecuador)"
    _order = "name"

    name = fields.Char("Nombre del Productor", required=True)
    company_id = fields.Many2one(
        "res.company",
        "Empresa",
        default=lambda self: self.env.company,
    )
    ruc = fields.Char("RUC", required=True)
    activity_type = fields.Selection(
        [
            ("cultivo", "Cultivo Agrícola"),
            ("ganaderia", "Ganadería"),
            ("acuacultura", "Acuacultura"),
            ("pesca", "Pesca"),
            ("forestal", "Forestal"),
            ("mixto", "Mixto"),
        ],
        string="Tipo de Actividad",
        required=True,
    )
    address = fields.Char("Dirección del Predio")
    province = fields.Char("Provincia")
    canton = fields.Char("Cantón")
    parish = fields.Char("Parroquia")
    total_hectares = fields.Float("Hectáreas Totales")

    # --- Estado ---
    state = fields.Selection(
        [
            ("draft", "Borrador"),
            ("registered", "Registrado"),
            ("active", "Activo"),
            ("suspended", "Suspendido"),
        ],
        string="Estado",
        default="draft",
    )
    registration_date = fields.Date("Fecha de Registro")
    magap_code = fields.Char("Código MAGAP")

    # --- Cultivos ---
    crop_ids = fields.One2many(
        "l10n_ec.magap.crop",
        "producer_id",
        "Cultivos Declarados",
    )

    # ==================================================================
    # Validaciones
    # ==================================================================
    @api.constrains("ruc")
    def _check_ruc(self):
        for rec in self:
            if rec.ruc and not rec.ruc.isdigit():
                raise ValidationError(_("El RUC debe contener solo dígitos."))

    def _l10n_ec_register(self):
        """Registra al productor ante MAGAP."""
        self.ensure_one()
        self.write({
            "state": "registered",
            "registration_date": fields.Date.today(),
        })

    def _l10n_ec_activate(self):
        self.ensure_one()
        self.state = "active"


class L10nEcMagapCrop(models.Model):
    """Cultivo declarado por el productor."""

    _name = "l10n_ec.magap.crop"
    _description = "Cultivo Declarado MAGAP (Ecuador)"

    producer_id = fields.Many2one(
        "l10n_ec.agricultural.producer",
        "Productor",
        required=True,
        ondelete="cascade",
    )
    crop_name = fields.Char("Nombre del Cultivo", required=True)
    variety = fields.Char("Variedad")
    hectares = fields.Float("Hectáreas")
    planting_date = fields.Date("Fecha de Siembra")
    estimated_harvest_date = fields.Date("Fecha Estimada de Cosecha")
    estimated_yield_kg = fields.Float("Rendimiento Estimado (kg)")
