# -*- coding: utf-8 -*-
"""
Licencia de Funcionamiento de Establecimientos — ARCSA (Ecuador).

F-01/F-02 (auditoría agro/ambiental): ``state`` es un campo de flujo
manual y el estado derivado de fechas vive en ``expiry_status`` sin
almacenar.  El cron diario ``_l10n_ec_check_expirations()`` marca las
licencias vencidas y programa ``mail.activity`` para el responsable.
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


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
    user_id = fields.Many2one(
        "res.users",
        "Responsable",
        default=lambda self: self.env.user,
        help="Usuario responsable de gestionar los vencimientos.",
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

    # --- Estado (flujo manual, ver F-02) ---
    state = fields.Selection(
        [
            ("draft", "Borrador"),
            ("active", "Activa"),
            ("expired", "Vencida"),
            ("revoked", "Revocada"),
        ],
        string="Estado",
        default="draft",
        help="Estado de la licencia, gestionado por los métodos de flujo "
             "y por el cron de vencimientos.",
    )
    # Estado derivado de fechas: SIN almacenar para que nunca se congele.
    expiry_status = fields.Selection(
        [
            ("none", "Sin Vigencia"),
            ("pending", "Por Iniciar"),
            ("current", "En Vigencia"),
            ("expired", "Vencida"),
        ],
        string="Estado de Vigencia",
        compute="_compute_expiry_status",
        help="Derivado de las fechas de emisión/vencimiento.  No almacenado: "
             "se recalcula en cada lectura.",
    )

    # ==================================================================
    # Computes
    # ==================================================================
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

    def _l10n_ec_activate(self):
        """Activa la licencia (emitida y vigente)."""
        self.ensure_one()
        self.state = "active"

    def _l10n_ec_revoke(self):
        """Revoca la licencia de funcionamiento."""
        self.ensure_one()
        self.state = "revoked"

    def _l10n_ec_check_expirations(self):
        """Cron diario: marca licencias vencidas y alerta al responsable.

        * ``expiry_date`` < hoy con estado ``active`` → estado ``expired``
          + ``mail.activity`` al responsable.
        * Licencias por vencer dentro de la ventana de alerta (parámetro
          ``l10n_ec.arcsa_alert_months``) → ``mail.activity``.
        """
        today = fields.Date.context_today(self)
        for rec in self.search([
            ("expiry_date", "<", today),
            ("state", "=", "active"),
        ]):
            rec.write({"state": "expired"})
            rec._l10n_ec_notify_responsible(
                _("Licencia vencida: %s") % rec.display_name,
                _("La licencia %s venció el %s.")
                % (rec.license_number or rec.display_name, rec.expiry_date),
            )
        value = self.env["ir.config_parameter"].sudo().get_param(
            "l10n_ec.arcsa_alert_months", "3")
        alert_months = int(value or 3)
        for rec in self.search([
            ("expiry_date", ">=", today),
            ("expiry_date", "<=", fields.Date.add(today, months=alert_months)),
            ("state", "=", "active"),
        ]):
            rec._l10n_ec_notify_responsible(
                _("Licencia por vencer: %s") % rec.display_name,
                _("La licencia %s vence el %s.")
                % (rec.license_number or rec.display_name, rec.expiry_date),
            )
        return True
