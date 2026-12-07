# -*- coding: utf-8 -*-
"""
Buenas Prácticas Agrícolas (BPA) — MAGAP (Ecuador).
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
from datetime import date


class L10nEcGoodAgriculturalPractices(models.Model):
    """Certificación de Buenas Prácticas Agrícolas (BPA)."""

    _name = "l10n_ec.good.agricultural.practices"
    _description = "Buenas Prácticas Agrícolas BPA (Ecuador)"
    _order = "certification_date desc"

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

    # --- Certificación ---
    certification_date = fields.Date("Fecha de Certificación", required=True)
    expiry_date = fields.Date("Fecha de Vencimiento", required=True)
    certifying_entity = fields.Char(
        "Entidad Certificadora",
        help="Entidad auditora de BPA (ej. SGS, Bureau Veritas, etc.)",
    )
    certificate_number = fields.Char("Nº Certificado BPA")

    # --- Auditoría ---
    audit_date = fields.Date("Fecha de Auditoría")
    auditor_name = fields.Char("Auditor")
    audit_score = fields.Float(
        "Puntuación de Auditoría (%)",
        help="Porcentaje de cumplimiento de la auditoría BPA (mín 80% para aprobar).",
    )
    audit_result = fields.Selection(
        [
            ("approved", "Aprobado"),
            ("conditional", "Condicional"),
            ("rejected", "Rechazado"),
        ],
        string="Resultado de Auditoría",
    )

    # --- Protocolo ---
    protocol_items = fields.Text(
        "Ítems del Protocolo BPA",
        help="Checklist de implementación del protocolo BPA.",
    )

    # --- Estado ---
    state = fields.Selection(
        [
            ("draft", "Borrador"),
            ("in_progress", "En Implementación"),
            ("audited", "Auditado"),
            ("certified", "Certificado"),
            ("expired", "Vencido"),
        ],
        string="Estado",
        compute="_compute_state",
        store=True,
    )

    # ==================================================================
    # Computes
    # ==================================================================
    @api.depends("producer_id", "certificate_number")
    def _compute_name(self):
        for rec in self:
            rec.name = _("BPA %s — %s") % (
                rec.producer_id.name or _("Sin productor"),
                rec.certificate_number or _("S/N"),
            )

    @api.depends("expiry_date", "audit_result", "certification_date")
    def _compute_state(self):
        for rec in self:
            if rec.expiry_date and rec.expiry_date < date.today():
                rec.state = "expired"
            elif rec.audit_result == "approved" and rec.certification_date:
                rec.state = "certified"
            elif rec.audit_date:
                rec.state = "audited"
            elif rec.certification_date:
                rec.state = "in_progress"
            else:
                rec.state = "draft"

    # ==================================================================
    # Validaciones
    # ==================================================================
    @api.constrains("certification_date", "expiry_date")
    def _check_dates(self):
        for rec in self:
            if rec.certification_date and rec.expiry_date:
                if rec.expiry_date <= rec.certification_date:
                    raise ValidationError(
                        _("La fecha de vencimiento debe ser posterior "
                          "a la fecha de certificación.")
                    )

    @api.constrains("audit_score", "audit_result")
    def _check_audit_score(self):
        for rec in self:
            if rec.audit_score and rec.audit_score < 0:
                raise ValidationError(
                    _("La puntuación no puede ser negativa.")
                )
            if rec.audit_result == "approved" and rec.audit_score < 80.0:
                raise ValidationError(
                    _("BPA: se requiere ≥80%% de cumplimiento para aprobar.  "
                      "Puntuación actual: %s%%.") % rec.audit_score
                )

    # ==================================================================
    # Métodos
    # ==================================================================
    def _l10n_ec_start_implementation(self):
        self.ensure_one()
        self.state = "in_progress"

    def _l10n_ec_register_audit(self, score, result, auditor=""):
        """Registra auditoría BPA."""
        self.ensure_one()
        self.write({
            "audit_date": fields.Date.today(),
            "audit_score": score,
            "audit_result": result,
            "auditor_name": auditor,
        })
