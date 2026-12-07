# -*- coding: utf-8 -*-
"""
Expediente de Registro Sanitario — ARCSA (Ecuador).

Registro sanitario de productos regulados con vigencia y alertas.
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
from datetime import date, timedelta


class L10nEcSanitaryRegistry(models.Model):
    """Expediente de registro sanitario ARCSA."""

    _name = "l10n_ec.sanitary.registry"
    _description = "Registro Sanitario ARCSA (Ecuador)"
    _order = "product_id, resolution_date desc"

    name = fields.Char("Nombre", compute="_compute_name", store=True)
    product_id = fields.Many2one(
        "product.template",
        "Producto",
        required=True,
        help="Producto regulado por ARCSA.",
    )
    company_id = fields.Many2one(
        "res.company",
        "Empresa",
        default=lambda self: self.env.company,
    )

    # --- Registro ---
    registry_number = fields.Char(
        "Nº Registro Sanitario",
        required=True,
        help="Número asignado por ARCSA.",
    )
    holder_name = fields.Char(
        "Titular del Registro",
        required=True,
        help="Persona natural o jurídica titular del registro sanitario.",
    )
    holder_ruc = fields.Char("RUC del Titular")

    # --- Resolución ---
    resolution_number = fields.Char("Nº Resolución ARCSA")
    resolution_date = fields.Date("Fecha de Resolución")

    # --- Vigencia ---
    issue_date = fields.Date("Fecha de Emisión", required=True)
    expiry_date = fields.Date(
        "Fecha de Vencimiento",
        required=True,
        help="Fecha de vencimiento del registro sanitario.",
    )
    renewal_date = fields.Date("Fecha de Renovación")
    months_before_expiry_alert = fields.Integer(
        "Alerta (meses antes de vencer)",
        default=3,
        help="Meses antes del vencimiento para generar alerta.",
    )

    # --- Estado ---
    state = fields.Selection(
        [
            ("draft", "Borrador"),
            ("active", "Activo"),
            ("expired", "Vencido"),
            ("renewing", "En Renovación"),
            ("revoked", "Revocado"),
        ],
        string="Estado",
        compute="_compute_state",
        store=True,
    )
    is_expiring_soon = fields.Boolean(
        "Próximo a Vencer",
        compute="_compute_expiry_alert",
        store=True,
    )
    days_until_expiry = fields.Integer(
        "Días hasta Vencimiento",
        compute="_compute_expiry_alert",
        store=True,
    )

    # --- Documentos ---
    resolution_document = fields.Binary("Resolución ARCSA")
    resolution_filename = fields.Char("Nombre del Archivo")

    # ==================================================================
    # Computes
    # ==================================================================
    @api.depends("product_id", "registry_number")
    def _compute_name(self):
        for rec in self:
            rec.name = _("%s — Reg. %s") % (
                rec.product_id.name or _("Sin producto"),
                rec.registry_number or _("S/N"),
            )

    @api.depends("expiry_date", "issue_date")
    def _compute_state(self):
        for rec in self:
            if rec.expiry_date and rec.expiry_date < date.today():
                rec.state = "expired"
            elif rec.issue_date and rec.issue_date <= date.today():
                rec.state = "active"
            else:
                rec.state = "draft"

    @api.depends("expiry_date", "months_before_expiry_alert")
    def _compute_expiry_alert(self):
        for rec in self:
            if rec.expiry_date:
                days = (rec.expiry_date - date.today()).days
                rec.days_until_expiry = days
                rec.is_expiring_soon = 0 <= days <= rec.months_before_expiry_alert * 30
            else:
                rec.days_until_expiry = 0
                rec.is_expiring_soon = False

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

    # ==================================================================
    # Métodos
    # ==================================================================
    def _l10n_ec_get_expiring_registries(self, days=90):
        """Retorna registros próximos a vencer."""
        cutoff = date.today() + timedelta(days=days)
        return self.search([
            ("expiry_date", "<=", cutoff),
            ("expiry_date", ">=", date.today()),
            ("state", "=", "active"),
        ])

    def _l10n_ec_renew(self, new_expiry_date):
        """Registra la renovación del registro."""
        self.ensure_one()
        self.write({
            "expiry_date": new_expiry_date,
            "renewal_date": date.today(),
            "state": "renewing",
        })
