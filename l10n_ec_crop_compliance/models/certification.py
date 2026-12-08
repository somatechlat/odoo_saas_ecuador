# -*- coding: utf-8 -*-
"""
Certificación de cultivo por lote — esquemas privados/sostenibilidad.

Certificaciones por lote (GlobalG.A.P., Rainforest Alliance, Orgánico,
FairTrade, 4C) emitidas por un organismo de certificación, con vigencia
y renovación.

F-01/F-02 (auditoría agro/ambiental): ``state`` es un campo de flujo
manual (no computado) y el estado derivado de fechas vive en
``expiry_status``/``is_expiring_soon``/``days_until_expiry`` SIN
almacenar.  El cron diario ``_l10n_ec_check_expirations()`` marca las
certificaciones vencidas y programa ``mail.activity`` para el
responsable, con supresión de duplicados.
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


class L10nEcCropCertification(models.Model):
    """Certificación de sostenibilidad/calidad por lote."""

    _name = "l10n_ec.crop.certification"
    _description = "Crop Certification (GlobalG.A.P./Rainforest/Orgánico)"
    _order = "fecha_vencimiento, id"

    name = fields.Char("Nombre", compute="_compute_name", store=True)
    plot_id = fields.Many2one(
        "l10n_ec.crop.plot",
        "Lote",
        required=True,
        ondelete="cascade",
        help="Lote/Plantación certificado.",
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
        help="Usuario responsable de gestionar la renovación.",
    )

    # --- Certificación ---
    esquema = fields.Selection(
        [
            ("globalgap", "GlobalG.A.P."),
            ("rainforest", "Rainforest Alliance"),
            ("organic", "Orgánico"),
            ("fairtrade", "FairTrade"),
            ("4c", "4C"),
        ],
        string="Esquema",
        required=True,
        default="globalgap",
    )
    entidad = fields.Char(
        "Entidad Certificadora",
        required=True,
        help="Organismo de certificación emisor (ej. ECOCERT, SCS, "
             "Control Union).",
    )
    numero = fields.Char("Nº de Certificado")

    # --- Vigencia ---
    fecha_emision = fields.Date(
        "Fecha de Emisión",
        required=True,
        default=fields.Date.today,
    )
    fecha_vencimiento = fields.Date(
        "Fecha de Vencimiento",
        required=True,
        help="Fin de la vigencia de la certificación.",
    )
    vigencia_months = fields.Integer(
        "Vigencia (meses)",
        help="Vigencia de la certificación en meses.  Se usa al renovar.",
    )
    renewal_date = fields.Date("Fecha de Renovación")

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
        help="Estado de la certificación, gestionado por los métodos de "
             "flujo (action_activate, action_renew, action_expire) y por el "
             "cron de vencimientos.",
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
    is_expiring_soon = fields.Boolean(
        "Próxima a Vencer",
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
    @api.depends("esquema", "entidad", "numero", "plot_id")
    def _compute_name(self):
        esquema_labels = dict(self._fields["esquema"].get_description(
            self.env)["selection"])
        for rec in self:
            rec.name = "%s — %s (%s)" % (
                esquema_labels.get(rec.esquema, ""),
                rec.numero or rec.entidad or _("S/N"),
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

    @api.depends("fecha_vencimiento")
    def _compute_expiry_alert(self):
        today = fields.Date.context_today(self)
        alert_months = self._l10n_ec_alert_months()
        for rec in self:
            if rec.fecha_vencimiento:
                days = (rec.fecha_vencimiento - today).days
                rec.days_until_expiry = days
                rec.is_expiring_soon = 0 <= days <= alert_months * 30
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

    @api.constrains("vigencia_months")
    def _check_vigencia(self):
        for rec in self:
            if rec.vigencia_months < 0:
                raise ValidationError(
                    _("La vigencia no puede ser negativa.")
                )

    # ==================================================================
    # Métodos de configuración
    # ==================================================================
    def _l10n_ec_alert_months(self):
        """Meses de alerta antes del vencimiento (parámetro o defecto 3)."""
        value = self.env["ir.config_parameter"].sudo().get_param(
            "l10n_ec.arcsa_alert_months", "3")
        return int(value or 3)

    def _l10n_ec_default_vigencia_months(self):
        """Vigencia por defecto (parámetro o defecto 12)."""
        value = self.env["ir.config_parameter"].sudo().get_param(
            "l10n_ec.crop_certification_validity_months", "12")
        return int(float(value or 12))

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
        """Activa la certificación (auditada y emitida)."""
        for rec in self:
            rec.state = "active"

    def action_renew(self, new_expiry_date=None):
        """Registra la renovación y devuelve la certificación a ``active``.

        Si no se indica ``new_expiry_date``, la nueva vigencia es de
        ``vigencia_months`` (o el parámetro por defecto) meses a partir
        de la fecha de vencimiento anterior, o de hoy si ya venció.
        """
        today = fields.Date.context_today(self)
        for rec in self:
            months = rec.vigencia_months or rec._l10n_ec_default_vigencia_months()
            if not new_expiry_date:
                base = rec.fecha_vencimiento if (
                    rec.fecha_vencimiento and rec.fecha_vencimiento > today
                ) else today
                new_expiry_date = _l10n_ec_add_months(base, months)
            rec.write({
                "fecha_vencimiento": new_expiry_date,
                "renewal_date": today,
                "state": "active",
            })

    def action_expire(self):
        """Marca la certificación como vencida."""
        for rec in self:
            rec.state = "expired"

    def _l10n_ec_check_expirations(self):
        """Cron diario: marca certificaciones vencidas y alerta.

        * ``fecha_vencimiento`` < hoy con estado ``draft``/``active`` →
          estado ``expired`` + ``mail.activity`` al responsable.
        * Dentro de la ventana de alerta (parámetro
          ``l10n_ec.arcsa_alert_months``) → ``mail.activity`` para
          iniciar la renovación (una sola vez, sin duplicados).
        """
        today = fields.Date.context_today(self)
        for rec in self.search([
            ("fecha_vencimiento", "<", today),
            ("state", "in", ["draft", "active"]),
        ]):
            rec.action_expire()
            rec._l10n_ec_notify_responsible(
                _("Certificación vencida: %s") % rec.display_name,
                _("La certificación %s venció el %s.  Requiere "
                  "recertificación.")
                % (rec.numero or rec.display_name, rec.fecha_vencimiento),
            )
        cutoff = _l10n_ec_add_months(today, self._l10n_ec_alert_months())
        for rec in self.search([
            ("fecha_vencimiento", ">=", today),
            ("fecha_vencimiento", "<=", cutoff),
            ("state", "=", "active"),
        ]):
            rec._l10n_ec_notify_responsible(
                _("Renovación de certificación próxima: %s") % rec.display_name,
                _("La certificación %s vence el %s.  Inicie la renovación.")
                % (rec.numero or rec.display_name, rec.fecha_vencimiento),
            )
        return True
