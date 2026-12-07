# -*- coding: utf-8 -*-
"""
Certificado Fitosanitario — MAGAP (Ecuador).
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
from datetime import date


class L10nEcPhytosanitaryCertificate(models.Model):
    """Certificado fitosanitario para exportación de productos agrícolas."""

    _name = "l10n_ec.phytosanitary.certificate"
    _description = "Certificado Fitosanitario MAGAP (Ecuador)"
    _order = "issue_date desc"

    name = fields.Char("Nombre", compute="_compute_name", store=True)
    producer_id = fields.Many2one(
        "l10n_ec.agricultural.producer",
        "Productor",
        required=True,
    )
    company_id = fields.Many2one(
        "res.company",
        "Empresa",
        related="producer_id.company_id",
        store=True,
    )
    product_id = fields.Many2one(
        "product.template",
        "Producto",
        required=True,
    )
    destination_country = fields.Char(
        "País de Destino",
        required=True,
        help="País de destino de la exportación.",
    )

    # --- Certificado ---
    certificate_number = fields.Char("Nº Certificado")
    issue_date = fields.Date("Fecha de Emisión", required=True)
    expiry_date = fields.Date("Fecha de Vencimiento", required=True)

    # --- Inspección ---
    inspection_date = fields.Date("Fecha de Inspección")
    inspector_name = fields.Char("Nombre del Inspector")
    inspection_result = fields.Selection(
        [
            ("approved", "Aprobado"),
            ("rejected", "Rechazado"),
            ("conditional", "Condicional"),
        ],
        string="Resultado de Inspección",
    )

    # --- Estado ---
    state = fields.Selection(
        [
            ("draft", "Borrador"),
            ("requested", "Solicitado"),
            ("inspected", "Inspeccionado"),
            ("issued", "Emitido"),
            ("expired", "Vencido"),
            ("revoked", "Revocado"),
        ],
        string="Estado",
        compute="_compute_state",
        store=True,
    )

    # ==================================================================
    # Computes
    # ==================================================================
    @api.depends("product_id", "certificate_number")
    def _compute_name(self):
        for rec in self:
            rec.name = _("%s — CF %s") % (
                rec.product_id.name or _("Sin producto"),
                rec.certificate_number or _("S/N"),
            )

    @api.depends("expiry_date", "issue_date", "inspection_result")
    def _compute_state(self):
        for rec in self:
            if rec.expiry_date and rec.expiry_date < date.today():
                rec.state = "expired"
            elif rec.inspection_result == "approved" and rec.issue_date:
                rec.state = "issued"
            elif rec.inspection_date:
                rec.state = "inspected"
            elif rec.issue_date:
                rec.state = "requested"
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

    # ==================================================================
    # Métodos
    # ==================================================================
    def _l10n_ec_request(self):
        """Solicita el certificado fitosanitario."""
        self.ensure_one()
        self.state = "requested"

    def _l10n_ec_register_inspection(self, result, inspector_name=""):
        """Registra el resultado de la inspección."""
        self.ensure_one()
        self.write({
            "inspection_date": fields.Date.today(),
            "inspection_result": result,
            "inspector_name": inspector_name,
        })
