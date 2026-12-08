# -*- coding: utf-8 -*-
"""
Auditoría Externa — Ecuador (Ley de Compañías Arts. 318-324).

- Contratación hasta 90 días antes del cierre (Art. 321): la contratación
  debe efectuarse a más tardar 90 días antes de la fecha de cierre del
  ejercicio (contratación oportuna = ≥90 días de anticipación).
- Notificación a SCVS ≤30 días (Art. 321)
- Presentación del informe (Art. 324)
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
from datetime import date, timedelta


class L10nEcExternalAudit(models.Model):
    """Registro de auditoría externa."""

    _name = "l10n_ec.external.audit"
    _description = "Auditoría Externa SCVS (Ecuador)"
    _order = "period_year desc"

    name = fields.Char("Nombre", compute="_compute_name", store=True)
    company_id = fields.Many2one(
        "res.company",
        "Empresa",
        required=True,
        default=lambda self: self.env.company,
    )
    period_year = fields.Integer(
        "Año Fiscal Auditado",
        required=True,
        default=lambda self: fields.Date.today().year - 1,
    )

    # --- Auditor ---
    auditor_name = fields.Char("Nombre del Auditor", required=True)
    auditor_firm = fields.Char("Firma de Auditoría")
    auditor_ruc = fields.Char("RUC Auditor")
    auditor_license = fields.Char("Nº Licencia SuperCIAS")

    # --- Fechas (Arts. 321-324) ---
    engagement_date = fields.Date(
        "Fecha de Contratación",
        help="Art. 321: la contratación debe efectuarse hasta 90 días antes "
             "de la fecha de cierre del ejercicio; es decir, a más tardar 90 "
             "días antes del cierre contable.",
    )
    fiscal_year_end = fields.Date(
        "Cierre Contable",
        help="Fecha de cierre del ejercicio fiscal.",
    )
    notification_date = fields.Date(
        "Fecha Notificación SCVS",
        help="Art. 321: notificación a SCVS ≤30 días de la contratación.",
    )
    report_delivery_date = fields.Date(
        "Fecha Entrega del Informe",
        help="Art. 324: presentación del informe de auditoría.",
    )

    # --- Validación legal ---
    engagement_within_deadline = fields.Boolean(
        "Contratación hasta 90 días antes del cierre",
        compute="_compute_deadlines",
        store=True,
    )
    notification_within_deadline = fields.Boolean(
        "Notificación ≤30 días",
        compute="_compute_deadlines",
        store=True,
    )

    # --- Estado ---
    state = fields.Selection(
        [
            ("draft", "Borrador"),
            ("engaged", "Contratado"),
            ("notified", "Notificado a SCVS"),
            ("in_progress", "En Ejecución"),
            ("delivered", "Informe Entregado"),
        ],
        string="Estado",
        default="draft",
    )
    report_document = fields.Binary("Informe de Auditoría")
    report_filename = fields.Char("Nombre del Archivo")

    # ==================================================================
    # Computes
    # ==================================================================
    @api.depends("period_year")
    def _compute_name(self):
        for rec in self:
            rec.name = _("Auditoría Externa %d") % rec.period_year

    @api.depends("engagement_date", "fiscal_year_end", "notification_date")
    def _compute_deadlines(self):
        """Arts. 321: contratación hasta 90 días antes del cierre,
        notificación ≤30 días."""
        for rec in self:
            # Contratación: Art. 321 exige contratar hasta 90 días antes del
            # cierre, es decir la fecha de contratación debe estar al menos
            # 90 días antes de la fecha de cierre del ejercicio.
            if rec.engagement_date and rec.fiscal_year_end:
                days_before = (rec.fiscal_year_end - rec.engagement_date).days
                rec.engagement_within_deadline = days_before >= 90
            else:
                rec.engagement_within_deadline = True

            # Notificación ≤30 días de la contratación
            if rec.notification_date and rec.engagement_date:
                days_after = (rec.notification_date - rec.engagement_date).days
                rec.notification_within_deadline = 0 <= days_after <= 30
            else:
                rec.notification_within_deadline = True

    # ==================================================================
    # Validaciones
    # ==================================================================
    @api.constrains("engagement_date", "fiscal_year_end")
    def _check_engagement_deadline(self):
        """Art. 321: contratación hasta 90 días antes del cierre."""
        for rec in self:
            if rec.engagement_date and rec.fiscal_year_end:
                days_before = (rec.fiscal_year_end - rec.engagement_date).days
                if days_before < 90:
                    raise ValidationError(
                        _("Art. 321: la contratación del auditor debe "
                          "efectuarse a más tardar 90 días antes del cierre "
                          "contable.  Días de anticipación: %d.") % days_before
                    )

    @api.constrains("notification_date", "engagement_date")
    def _check_notification_deadline(self):
        """Art. 321: notificación a SCVS ≤30 días de la contratación."""
        for rec in self:
            if rec.notification_date and rec.engagement_date:
                days_after = (rec.notification_date - rec.engagement_date).days
                if not (0 <= days_after <= 30):
                    raise ValidationError(
                        _("Art. 321: la notificación a SCVS debe ser "
                          "≤30 días de la contratación.  "
                          "Días transcurridos: %d.") % days_after
                    )

    # ==================================================================
    # Métodos
    # ==================================================================
    def _l10n_ec_notify_scvs(self):
        """Art. 321: notifica la contratación del auditor."""
        self.ensure_one()
        self.write({
            "state": "notified",
            "notification_date": fields.Date.today(),
        })

    def _l10n_ec_deliver_report(self):
        """Art. 324: entrega del informe de auditoría."""
        self.ensure_one()
        self.write({
            "state": "delivered",
            "report_delivery_date": fields.Date.today(),
        })
