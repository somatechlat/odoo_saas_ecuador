# -*- coding: utf-8 -*-
"""
Registro Ambiental de Actividades — MAATE (Ecuador).

F-01/F-02 (auditoría agro/ambiental): ``state`` es un campo de flujo
manual (no computado) y el estado derivado de fechas vive en
``expiry_status`` sin almacenar.  El cron diario
``_l10n_ec_check_expirations()`` marca los registros vencidos y
programa ``mail.activity`` para el responsable.
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class L10nEcEnvironmentalRegistration(models.Model):
    """Registro ambiental de actividad económica ante MAATE."""

    _name = "l10n_ec.environmental.registration"
    _description = "Registro Ambiental MAATE (Ecuador)"
    _order = "activity_name"

    activity_name = fields.Char("Nombre de la Actividad", required=True)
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
    activity_classification = fields.Selection(
        [
            ("i", "Tipo I — Bajo Impacto"),
            ("ii", "Tipo II — Impacto Moderado"),
            ("iii", "Tipo III — Alto Impacto"),
        ],
        string="Clasificación",
        required=True,
        help="LOABRM: clasificación por nivel de impacto ambiental.",
    )
    address = fields.Char("Dirección")
    province = fields.Char("Provincia")
    canton = fields.Char("Cantón")

    # --- Registro ---
    registration_number = fields.Char("Nº Registro Ambiental")
    registration_date = fields.Date("Fecha de Registro")
    expiry_date = fields.Date("Fecha de Vencimiento")

    # --- Plan de manejo ---
    environmental_plan = fields.Boolean(
        "Plan de Manejo Ambiental",
        help="Plan de manejo ambiental aprobado por MAATE.",
    )
    plan_approval_date = fields.Date("Fecha Aprobación del Plan")

    # --- Estado (flujo manual, ver F-02) ---
    state = fields.Selection(
        [
            ("draft", "Borrador"),
            ("submitted", "Presentado"),
            ("approved", "Aprobado"),
            ("expired", "Vencido"),
        ],
        string="Estado",
        default="draft",
        help="Estado del registro, gestionado por los métodos de flujo "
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
        help="Derivado de las fechas de registro/vencimiento.  No almacenado: "
             "se recalcula en cada lectura.",
    )

    # ==================================================================
    # Computes
    # ==================================================================
    @api.depends("registration_date", "expiry_date")
    def _compute_expiry_status(self):
        today = fields.Date.context_today(self)
        for rec in self:
            if not rec.expiry_date:
                rec.expiry_status = "none"
            elif rec.expiry_date < today:
                rec.expiry_status = "expired"
            elif not rec.registration_date or rec.registration_date > today:
                rec.expiry_status = "pending"
            else:
                rec.expiry_status = "current"

    # ==================================================================
    # Validaciones
    # ==================================================================
    @api.constrains("registration_date", "expiry_date")
    def _check_dates(self):
        for rec in self:
            if rec.registration_date and rec.expiry_date:
                if rec.expiry_date <= rec.registration_date:
                    raise ValidationError(
                        _("La fecha de vencimiento debe ser posterior "
                          "a la fecha de registro.")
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

    def _l10n_ec_submit(self):
        """Presenta el registro ambiental."""
        self.ensure_one()
        self.state = "submitted"

    def _l10n_ec_approve(self, registration_number=""):
        """Aprueba el registro ambiental."""
        self.ensure_one()
        vals = {
            "state": "approved",
            "registration_date": fields.Date.context_today(self),
        }
        if registration_number:
            vals["registration_number"] = registration_number
        self.write(vals)

    def _l10n_ec_check_expirations(self):
        """Cron diario: marca registros vencidos y alerta al responsable.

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
                _("Registro ambiental vencido: %s") % rec.display_name,
                _("El registro ambiental %s venció el %s.")
                % (rec.registration_number or rec.display_name, rec.expiry_date),
            )
        return True


class L10nEcWasteManifest(models.Model):
    """Manifiesto de residuos peligrosos."""

    _name = "l10n_ec.waste.manifest"
    _description = "Manifiesto de Residuos Peligrosos (Ecuador)"
    _order = "manifest_date desc"

    name = fields.Char("Nº Manifiesto")
    company_id = fields.Many2one(
        "res.company",
        "Empresa",
        default=lambda self: self.env.company,
    )
    waste_type = fields.Selection(
        [
            ("biologico", "Biológico/Infeccioso"),
            ("quimico", "Químico"),
            ("radioactivo", "Radiactivo"),
            ("industrial", "Industrial"),
            ("organico", "Orgánico"),
            ("otro", "Otro"),
        ],
        string="Tipo de Residuo",
        required=True,
    )
    waste_description = fields.Char("Descripción del Residuo")
    quantity_kg = fields.Float("Cantidad (kg)")
    manifest_date = fields.Date("Fecha del Manifiesto")
    disposal_company = fields.Char("Empresa Autorizada de Disposición")
    disposal_date = fields.Date("Fecha de Disposición")
    manifest_document = fields.Binary("Manifiesto Firmado")
    manifest_filename = fields.Char("Nombre del Archivo")

    state = fields.Selection(
        [
            ("draft", "Borrador"),
            ("generated", "Generado"),
            ("transported", "Transportado"),
            ("disposed", "Disposición Final"),
        ],
        string="Estado",
        default="draft",
    )

    def _l10n_ec_mark_disposed(self):
        self.ensure_one()
        self.write({
            "state": "disposed",
            "disposal_date": fields.Date.context_today(self),
        })
