# -*- coding: utf-8 -*-
"""
Expediente de cumplimiento normativo por cultivo/lote — Ecuador.

Registro transversal de cumplimiento agrícola por lote: ARCSA (registro
sanitario / uso de agroquímicos), MAGAP (Buenas Prácticas Agrícolas),
MAATE (Acuerdo 367 — residuos de envases de agroquímicos) y
certificaciones privadas.

F-01/F-02 (auditoría agro/ambiental): ``state`` es un campo de flujo
manual (no computado) y el estado derivado de fechas vive en
``expiry_status``/``is_expiring_soon``/``days_until_expiry`` SIN
almacenar, de modo que nunca se congelan en el tiempo.  El cron diario
``_l10n_ec_check_expirations()`` marca los vencidos y programa
``mail.activity`` para el responsable.

Los umbrales de alerta/renovación se leen de los parámetros
``l10n_ec.arcsa_alert_months`` (defecto 3) y
``l10n_ec.arcsa_renewal_months`` (defecto 6) con valores por defecto
codificados como respaldo.
"""
import calendar

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
from datetime import date, timedelta


def _l10n_ec_add_months(base, months):
    """Suma ``months`` meses a ``base`` respetando el fin de mes."""
    month = base.month - 1 + months
    year = base.year + month // 12
    month = month % 12 + 1
    day = min(base.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


class L10nEcCropComplianceRecord(models.Model):
    """Expediente de cumplimiento (ARCSA/MAGAP/MAATE/certificación)."""

    _name = "l10n_ec.crop.compliance.record"
    _description = "Crop Compliance Record (ARCSA/MAGAP/MAATE)"
    _order = "fecha_vencimiento, id"

    name = fields.Char("Nombre", compute="_compute_name", store=True)
    plot_id = fields.Many2one(
        "l10n_ec.crop.plot",
        "Lote",
        required=True,
        ondelete="cascade",
        help="Lote/Plantación al que aplica el expediente de cumplimiento.",
    )
    crop_id = fields.Many2one(
        related="plot_id.crop_id", store=True, string="Cultivo",
    )
    company_id = fields.Many2one(
        related="plot_id.company_id", store=True,
    )
    user_id = fields.Many2one(
        "res.users",
        "Responsable",
        default=lambda self: self.env.user,
        help="Usuario responsable de gestionar vencimientos y renovaciones.",
    )

    # --- Expediente ---
    tipo = fields.Selection(
        [
            ("arcsa", "ARCSA — Registro Sanitario / Fitosanitario"),
            ("magap_bpa", "MAGAP — Buenas Prácticas Agrícolas (BPA)"),
            ("maate", "MAATE — Residuos / Ambiente"),
            ("certificacion", "Certificación / Otro"),
        ],
        string="Tipo",
        required=True,
        default="arcsa",
        help="Entidad o esquema bajo el cual se emite el expediente.",
    )
    numero = fields.Char(
        "Nº de Expediente / Resolución",
        required=True,
        help="Número del registro, certificado o resolución emitido por "
             "la entidad competente (ARCSA / MAGAP / MAATE).",
    )

    # --- Vigencia ---
    fecha_emision = fields.Date(
        "Fecha de Emisión",
        required=True,
        default=fields.Date.today,
    )
    fecha_vencimiento = fields.Date(
        "Fecha de Vencimiento",
        required=True,
        help="Fecha de vencimiento del expediente o certificación.",
    )
    renewal_date = fields.Date("Fecha de Renovación")
    months_before_expiry_alert = fields.Integer(
        "Alerta (meses antes de vencer)",
        default=lambda self: self._l10n_ec_alert_months(),
        help="Meses antes del vencimiento para generar alerta.  Valor por "
             "defecto: parámetro l10n_ec.arcsa_alert_months.",
    )

    # --- Estado (flujo manual, ver F-02) ---
    state = fields.Selection(
        [
            ("draft", "Borrador"),
            ("active", "Activo"),
            ("expired", "Vencido"),
            ("revoked", "Revocado"),
        ],
        string="Estado",
        default="draft",
        help="Estado del expediente, gestionado por los métodos de flujo "
             "(action_activate, action_renew, action_expire) y por el cron "
             "de vencimientos.",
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
        help="Derivado de las fechas de emisión/vencimiento.  No almacenado: "
             "se recalcula en cada lectura.",
    )
    is_expiring_soon = fields.Boolean(
        "Próximo a Vencer",
        compute="_compute_expiry_alert",
    )
    days_until_expiry = fields.Integer(
        "Días hasta Vencimiento",
        compute="_compute_expiry_alert",
    )

    notes = fields.Text("Notas")

    # ==================================================================
    # Computes
    # ==================================================================
    @api.depends("tipo", "numero", "plot_id")
    def _compute_name(self):
        tipo_labels = dict(self._fields["tipo"].get_description(
            self.env)["selection"])
        for rec in self:
            rec.name = "%s — %s (%s)" % (
                tipo_labels.get(rec.tipo, ""),
                rec.numero or _("S/N"),
                rec.plot_id.name or _("Sin lote"),
            )

    @api.depends("fecha_emision", "fecha_vencimiento")
    def _compute_expiry_status(self):
        today = fields.Date.context_today(self)
        for rec in self:
            if not rec.fecha_vencimiento:
                rec.expiry_status = "none"
            elif rec.fecha_vencimiento < today:
                rec.expiry_status = "expired"
            elif rec.fecha_emision and rec.fecha_emision > today:
                rec.expiry_status = "pending"
            else:
                rec.expiry_status = "current"

    @api.depends("fecha_vencimiento", "months_before_expiry_alert")
    def _compute_expiry_alert(self):
        today = fields.Date.context_today(self)
        for rec in self:
            if rec.fecha_vencimiento:
                days = (rec.fecha_vencimiento - today).days
                rec.days_until_expiry = days
                rec.is_expiring_soon = (
                    0 <= days <= rec.months_before_expiry_alert * 30
                )
            else:
                rec.days_until_expiry = 0
                rec.is_expiring_soon = False

    # ==================================================================
    # Validaciones
    # ==================================================================
    @api.constrains("fecha_emision", "fecha_vencimiento")
    def _check_dates(self):
        for rec in self:
            if rec.fecha_emision and rec.fecha_vencimiento:
                if rec.fecha_vencimiento <= rec.fecha_emision:
                    raise ValidationError(
                        _("La fecha de vencimiento debe ser posterior "
                          "a la fecha de emisión.")
                    )

    # ==================================================================
    # Métodos de configuración
    # ==================================================================
    def _l10n_ec_alert_months(self):
        """Meses de alerta antes del vencimiento (parámetro o defecto 3)."""
        value = self.env["ir.config_parameter"].sudo().get_param(
            "l10n_ec.arcsa_alert_months", "3")
        return int(value or 3)

    def _l10n_ec_renewal_months(self):
        """Meses de anticipación para iniciar la renovación (defecto 6)."""
        value = self.env["ir.config_parameter"].sudo().get_param(
            "l10n_ec.arcsa_renewal_months", "6")
        return int(value or 6)

    # ==================================================================
    # Métodos
    # ==================================================================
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

    # --- Flujo explícito (state NUNCA computado, ver F-02) ---
    def action_activate(self):
        """Activa el expediente (emitido y vigente)."""
        for rec in self:
            rec.state = "active"

    def action_renew(self, new_expiry_date=None):
        """Registra la renovación y devuelve el expediente a ``active``.

        Si no se indica ``new_expiry_date``, la nueva vigencia es de
        ``l10n_ec.arcsa_renewal_months`` meses a partir de hoy.
        """
        for rec in self:
            if not new_expiry_date:
                new_expiry_date = _l10n_ec_add_months(
                    fields.Date.context_today(rec),
                    rec._l10n_ec_renewal_months(),
                )
            rec.write({
                "fecha_vencimiento": new_expiry_date,
                "renewal_date": fields.Date.context_today(rec),
                "state": "active",
            })

    def action_expire(self):
        """Marca el expediente como vencido."""
        for rec in self:
            rec.state = "expired"

    def _l10n_ec_check_expirations(self):
        """Cron diario: marca vencidos y alerta al responsable.

        * ``fecha_vencimiento`` < hoy con estado ``draft``/``active`` →
          estado ``expired`` + ``mail.activity`` al responsable.
        * Dentro de la ventana de renovación (parámetro
          ``l10n_ec.arcsa_renewal_months``) → ``mail.activity`` para
          iniciar la renovación (una sola vez, sin duplicados).
        """
        today = fields.Date.context_today(self)
        for rec in self.search([
            ("fecha_vencimiento", "<", today),
            ("state", "in", ["draft", "active"]),
        ]):
            rec.action_expire()
            rec._l10n_ec_notify_responsible(
                _("Expediente de cumplimiento vencido: %s") % rec.display_name,
                _("El expediente %s venció el %s.  Requiere renovación.")
                % (rec.numero or rec.display_name, rec.fecha_vencimiento),
            )
        cutoff = _l10n_ec_add_months(today, self._l10n_ec_renewal_months())
        for rec in self.search([
            ("fecha_vencimiento", ">=", today),
            ("fecha_vencimiento", "<=", cutoff),
            ("state", "=", "active"),
        ]):
            rec._l10n_ec_notify_responsible(
                _("Renovación próxima: %s") % rec.display_name,
                _("El expediente %s vence el %s.  Inicie la renovación.")
                % (rec.numero or rec.display_name, rec.fecha_vencimiento),
            )
        return True
