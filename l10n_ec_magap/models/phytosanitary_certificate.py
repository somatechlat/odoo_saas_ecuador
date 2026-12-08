# -*- coding: utf-8 -*-
"""
Certificado Fitosanitario — MAGAP (Ecuador).

F-01/F-02 (auditoría agro/ambiental): ``state`` es un campo de flujo
manual (no computado) y el estado derivado de fechas vive en
``expiry_status`` sin almacenar.  El cron diario
``_l10n_ec_check_expirations()`` marca los certificados vencidos y
programa ``mail.activity`` para el responsable.

F-03: la vigencia por defecto del certificado se lee del parámetro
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
    user_id = fields.Many2one(
        "res.users",
        "Responsable",
        default=lambda self: self.env.user,
        help="Usuario responsable de gestionar los vencimientos.",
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
    expiry_date = fields.Date(
        "Fecha de Vencimiento",
        required=True,
        default=lambda self: self._l10n_ec_default_expiry_date(),
        help="Vigencia del certificado.  Por defecto: la configurada por el "
             "parámetro l10n_ec.magap_certificate_validity_months.",
    )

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

    # --- Estado (flujo manual, ver F-02) ---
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
        help="Derivado de las fechas de emisión/vencimiento.  No almacenado: "
             "se recalcula en cada lectura.",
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

    def _l10n_ec_request(self):
        """Solicita el certificado fitosanitario."""
        self.ensure_one()
        self.state = "requested"

    def _l10n_ec_register_inspection(self, result, inspector_name=""):
        """Registra el resultado de la inspección."""
        self.ensure_one()
        self.write({
            "inspection_date": fields.Date.context_today(self),
            "inspection_result": result,
            "inspector_name": inspector_name,
            "state": "inspected",
        })

    def _l10n_ec_issue(self, certificate_number=""):
        """Emite el certificado fitosanitario."""
        self.ensure_one()
        vals = {"state": "issued"}
        if certificate_number:
            vals["certificate_number"] = certificate_number
        self.write(vals)

    def _l10n_ec_revoke(self):
        """Revoca el certificado fitosanitario."""
        self.ensure_one()
        self.state = "revoked"

    def _l10n_ec_check_expirations(self):
        """Cron diario: marca certificados vencidos y alerta al responsable.

        * ``expiry_date`` < hoy (estado distinto de ``expired``/``revoked``)
          → estado ``expired`` + ``mail.activity`` al responsable.
        """
        today = fields.Date.context_today(self)
        for rec in self.search([
            ("expiry_date", "<", today),
            ("state", "not in", ["expired", "revoked"]),
        ]):
            rec.write({"state": "expired"})
            rec._l10n_ec_notify_responsible(
                _("Certificado fitosanitario vencido: %s") % rec.display_name,
                _("El certificado %s venció el %s.")
                % (rec.certificate_number or rec.display_name, rec.expiry_date),
            )
        return True
