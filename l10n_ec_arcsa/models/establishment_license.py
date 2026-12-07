# -*- coding: utf-8 -*-
"""
Licencia de Funcionamiento de Establecimientos — ARCSA (Ecuador).
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
from datetime import date


class L10nEcEstablishmentLicense(models.Model):
    """Licencia de funcionamiento de establecimiento regulado."""

    _name = "l10n_ec.establishment.license"
    _description = "Licencia de Funcionamiento ARCSA (Ecuador)"
    _order = "establishment_type, name"

    name = fields.Char("Nombre del Establecimiento", required=True)
    company_id = fields.Many2one(
        "res.company",
        "Empresa",
        default=lambda self: self.env.company,
    )
    establishment_type = fields.Selection(
        [
            ("warehouse", "Almacén"),
            ("processing", "Procesamiento"),
            ("distribution", "Distribución"),
            ("retail", "Venta al Detalle"),
            ("other", "Otro"),
        ],
        string="Tipo de Establecimiento",
        required=True,
    )
    address = fields.Char("Dirección")
    license_number = fields.Char("Nº Licencia")
    issue_date = fields.Date("Fecha de Emisión")
    expiry_date = fields.Date("Fecha de Vencimiento")

    # --- Estado ---
    state = fields.Selection(
        [
            ("draft", "Borrador"),
            ("active", "Activa"),
            ("expired", "Vencida"),
            ("revoked", "Revocada"),
        ],
        string="Estado",
        compute="_compute_state",
        store=True,
    )

    # ==================================================================
    # Computes
    # ==================================================================
    @api.depends("expiry_date", "issue_date")
    def _compute_state(self):
        for rec in self:
            if rec.expiry_date and rec.expiry_date < date.today():
                rec.state = "expired"
            elif rec.issue_date and rec.issue_date <= date.today():
                rec.state = "active"
            else:
                rec.state = "draft"

    # ==================================================================
    # Validaciones
    # ==================================================================
    @api.constrains("issue_date", "expiry_date")
    def _check_dates(self):
        for rec in self:
            if rec.issue_date and rec.expiry_date:
                if rec.expiry_date <= rec.issue_date:
                    raise ValidationError(
                        _("La fecha de vencimiento debe ser posterior "
                          "a la fecha de emisión.")
                    )
