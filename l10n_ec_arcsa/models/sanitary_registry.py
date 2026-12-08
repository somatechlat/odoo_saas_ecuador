# -*- coding: utf-8 -*-
"""
Expediente de Registro Sanitario — ARCSA (Ecuador).

Registro sanitario de productos regulados con vigencia y alertas.

F-01/F-02 (auditoría agro/ambiental): ``state`` es un campo de flujo
manual (no computado) y el estado derivado de fechas vive en
``expiry_status``/``is_expiring_soon``/``days_until_expiry`` SIN
almacenar, de modo que nunca se congelan en el tiempo.  El cron diario
``_l10n_ec_check_expirations()`` marca los vencidos y programa
``mail.activity`` para el responsable.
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
    user_id = fields.Many2one(
        "res.users",
        "Responsable",
        default=lambda self: self.env.user,
        help="Usuario responsable de gestionar vencimientos y renovaciones.",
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
        default=lambda self: self._l10n_ec_alert_months(),
        help="Meses antes del vencimiento para generar alerta.  "
             "Valor por defecto: parámetro l10n_ec.arcsa_alert_months.",
    )

    # --- Estado (flujo manual, ver F-02) ---
    state = fields.Selection(
        [
            ("draft", "Borrador"),
            ("active", "Activo"),
            ("expired", "Vencido"),
            ("renewing", "En Renovación"),
            ("revoked", "Revocado"),
        ],
        string="Estado",
        default="draft",
        help="Estado del expediente, gestionado por los métodos de flujo "
             "(activar, renovar, revocar) y por el cron de vencimientos.",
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

    @api.depends("issue_date", "expiry_date")
    def _compute_expiry_status(self):
        today = fields.Date.context_today(self)
        for rec in self:
            if not rec.expiry_date:
                rec.expiry_status = "none"
            elif rec.expiry_date < today:
                rec.expiry_status = "expired"
            elif rec.issue_date and rec.issue_date > today:
                rec.expiry_status = "pending"
            else:
                rec.expiry_status = "current"

    @api.depends("expiry_date", "months_before_expiry_alert")
    def _compute_expiry_alert(self):
        today = fields.Date.context_today(self)
        for rec in self:
            if rec.expiry_date:
                days = (rec.expiry_date - today).days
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

    def _l10n_ec_get_expiring_registries(self, days=90):
        """Retorna registros próximos a vencer."""
        cutoff = fields.Date.context_today(self) + timedelta(days=days)
        return self.search([
            ("expiry_date", "<=", cutoff),
            ("expiry_date", ">=", fields.Date.context_today(self)),
            ("state", "=", "active"),
        ])

    def _l10n_ec_activate(self):
        """Activa el registro (expediente otorgado y vigente)."""
        self.ensure_one()
        self.state = "active"

    def _l10n_ec_start_renewal(self):
        """Marca el expediente como en trámite de renovación."""
        self.ensure_one()
        self.state = "renewing"

    def _l10n_ec_renew(self, new_expiry_date=None):
        """Registra la renovación del registro y lo devuelve a ``active``.

        Si no se indica ``new_expiry_date``, la nueva vigencia es de
        ``l10n_ec.arcsa_renewal_months`` meses a partir de hoy.
        """
        self.ensure_one()
        if not new_expiry_date:
            new_expiry_date = _l10n_ec_add_months(
                fields.Date.context_today(self), self._l10n_ec_renewal_months())
        self.write({
            "expiry_date": new_expiry_date,
            "renewal_date": fields.Date.context_today(self),
            "state": "active",
        })

    def _l10n_ec_revoke(self):
        """Revoca el registro sanitario."""
        self.ensure_one()
        self.state = "revoked"

    def _l10n_ec_check_expirations(self):
        """Cron diario: marca vencidos y alerta al responsable.

        * ``expiry_date`` < hoy con estado ``active``/``renewing`` →
          estado ``expired`` + ``mail.activity`` al responsable.
        * Dentro de la ventana de renovación (parámetro
          ``l10n_ec.arcsa_renewal_months``) → ``mail.activity`` para
          iniciar la renovación (una sola vez, sin duplicados).
        """
        today = fields.Date.context_today(self)
        for rec in self.search([
            ("expiry_date", "<", today),
            ("state", "in", ["active", "renewing"]),
        ]):
            rec.write({"state": "expired"})
            rec._l10n_ec_notify_responsible(
                _("Registro sanitario vencido: %s") % rec.display_name,
                _("El registro sanitario %s venció el %s.")
                % (rec.registry_number or rec.display_name, rec.expiry_date),
            )
        cutoff = _l10n_ec_add_months(today, self._l10n_ec_renewal_months())
        for rec in self.search([
            ("expiry_date", ">=", today),
            ("expiry_date", "<=", cutoff),
            ("state", "=", "active"),
        ]):
            rec._l10n_ec_notify_responsible(
                _("Iniciar renovación: %s") % rec.display_name,
                _("El registro sanitario %s vence el %s.  Ventana de "
                  "renovación: %d meses.")
                % (rec.registry_number or rec.display_name,
                   rec.expiry_date, self._l10n_ec_renewal_months()),
            )
        return True
