# -*- coding: utf-8 -*-
"""
Buenas Prácticas Agrícolas (BPA) — MAGAP (Ecuador).

F-01/F-02 (auditoría agro/ambiental): ``state`` es un campo de flujo
manual (no computado) y el estado derivado de fechas vive en
``expiry_status`` sin almacenar.  El cron diario
``_l10n_ec_check_expirations()`` marca las certificaciones vencidas y
programa ``mail.activity`` para el responsable.

F-03: el mínimo de aprobación BPA y la vigencia del certificado se
leen de los parámetros ``l10n_ec.bpa_min_score`` y
``l10n_ec.magap_certificate_validity_months``.
"""
import calendar

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
from datetime import date


def _l10n_ec_add_months(base, months):
    """Suma ``months`` meses a ``base`` respetando el fin de mes."""
    month = base.month - 1 + months
    year = base.year + month // 12
    month = month % 12 + 1
    day = min(base.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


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
    user_id = fields.Many2one(
        "res.users",
        "Responsable",
        default=lambda self: self.env.user,
        help="Usuario responsable de gestionar los vencimientos.",
    )

    # --- Certificación ---
    certification_date = fields.Date("Fecha de Certificación", required=True)
    expiry_date = fields.Date(
        "Fecha de Vencimiento",
        required=True,
        default=lambda self: self._l10n_ec_default_expiry_date(),
        help="Vigencia del certificado.  Por defecto: la configurada por el "
             "parámetro l10n_ec.magap_certificate_validity_months.",
    )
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
        help="Porcentaje de cumplimiento de la auditoría BPA (mín configurable "
             "vía parámetro l10n_ec.bpa_min_score para aprobar).",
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

    # --- Estado (flujo manual, ver F-02) ---
    state = fields.Selection(
        [
            ("draft", "Borrador"),
            ("in_progress", "En Implementación"),
            ("audited", "Auditado"),
            ("certified", "Certificado"),
            ("expired", "Vencido"),
        ],
        string="Estado",
        default="draft",
        help="Estado del certificado, gestionado por los métodos de flujo "
             "y por el cron de vencimientos.",
    )
    # Estado derivado de fechas: SIN almacenar para que nunca se congele.
    expiry_status = fields.Selection(
        [
            ("none", "Sin Vigencia"),
            ("pending", "Por Iniciar"),
            ("current", "En Vigencia"),
            ("expired", "Vencido"),
        ],
        string="Estado de Vigencia",
        compute="_compute_expiry_status",
        help="Derivado de las fechas de certificación/vencimiento.  No "
             "almacenado: se recalcula en cada lectura.",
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

    @api.depends("certification_date", "expiry_date")
    def _compute_expiry_status(self):
        today = fields.Date.context_today(self)
        for rec in self:
            if not rec.expiry_date:
                rec.expiry_status = "none"
            elif rec.expiry_date < today:
                rec.expiry_status = "expired"
            elif rec.certification_date and rec.certification_date > today:
                rec.expiry_status = "pending"
            else:
                rec.expiry_status = "current"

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
        min_score = self._l10n_ec_min_audit_score()
        for rec in self:
            if rec.audit_score and rec.audit_score < 0:
                raise ValidationError(
                    _("La puntuación no puede ser negativa.")
                )
            if rec.audit_result == "approved" and rec.audit_score < min_score:
                raise ValidationError(
                    _("BPA: se requiere ≥%s%% de cumplimiento para aprobar.  "
                      "Puntuación actual: %s%%.") % (min_score, rec.audit_score)
                )

    # ==================================================================
    # Métodos
    # ==================================================================
    def _l10n_ec_min_audit_score(self):
        """Puntuación mínima para aprobar (parámetro l10n_ec.bpa_min_score)."""
        value = self.env["ir.config_parameter"].sudo().get_param(
            "l10n_ec.bpa_min_score", "80.0")
        return float(value or 80.0)

    def _l10n_ec_validity_months(self):
        """Vigencia del certificado en meses (parámetro o defecto 12)."""
        value = self.env["ir.config_parameter"].sudo().get_param(
            "l10n_ec.magap_certificate_validity_months", "12")
        return int(float(value or 12))

    def _l10n_ec_default_expiry_date(self):
        """Fecha de vencimiento por defecto: hoy + vigencia configurada."""
        return _l10n_ec_add_months(
            fields.Date.context_today(self), self._l10n_ec_validity_months())

    def _l10n_ec_notify_responsible(self, summary, note=""):
        """Programa una ``mail.activity`` para el responsable (sin duplicados)."""
        self.ensure_one()
        responsible = self.user_id or self.create_uid or self.env.user
        model = self.env["ir.model"]._get(self._name)
        Activity = self.env["mail.activity"].sudo()
        existing = Activity.search([
            ("res_model_id", "=", model.id),
            ("res_id", "=", self.id),
            ("summary", "=", summary),
        ], limit=1)
        if existing:
            return existing
        activity_type = self.env.ref(
            "mail.mail_activity_data_todo", raise_if_not_found=False)
        return Activity.create({
            "activity_type_id": activity_type.id if activity_type else False,
            "res_model_id": model.id,
            "res_id": self.id,
            "user_id": responsible.id,
            "summary": summary,
            "note": note,
            "date_deadline": fields.Date.context_today(self),
        })

    def _l10n_ec_start_implementation(self):
        self.ensure_one()
        self.state = "in_progress"

    def _l10n_ec_register_audit(self, score, result, auditor=""):
        """Registra auditoría BPA y actualiza el estado del certificado."""
        self.ensure_one()
        self.write({
            "audit_date": fields.Date.context_today(self),
            "audit_score": score,
            "audit_result": result,
            "auditor_name": auditor,
            "state": "certified" if result == "approved" else "audited",
        })

    def _l10n_ec_check_expirations(self):
        """Cron diario: marca certificados BPA vencidos y alerta.

        * ``expiry_date`` < hoy (estado distinto de ``expired``) → estado
          ``expired`` + ``mail.activity`` al responsable.
        """
        today = fields.Date.context_today(self)
        for rec in self.search([
            ("expiry_date", "<", today),
            ("state", "!=", "expired"),
        ]):
            rec.write({"state": "expired"})
            rec._l10n_ec_notify_responsible(
                _("Certificado BPA vencido: %s") % rec.display_name,
                _("El certificado BPA %s venció el %s.  Requiere "
                  "recertificación.")
                % (rec.certificate_number or rec.display_name, rec.expiry_date),
            )
        return True
