# -*- coding: utf-8 -*-
"""MAG cultivation/processing license (Acuerdo Ministerial 003-2025).

Cannabis and cáñamo cultivation in Ecuador requires a MAG (Autoridad Agraria
Nacional) license.  The regulation (AM 003-2025, replacing AM 109-2020)
defines 7 license types covering the chain.  This model tracks each license,
its area, its validity window and its lifecycle.

Legal base (Ecuadorian only):
  * AM 003-2025 — Reglamento de Producción y Procesamiento Primario de
    Cannabis No Psicoactivo y Cáñamo Industrial (7 licencias, plan de
    producción agrícola, declaración jurada de THC, demarcación shapefile
    UTM WGS84 17S).
  * AM 141 — tarifario de licencias.

Holder policy (project rule, stricter than the law): the licenciataria is
ALWAYS a persona jurídica — everything runs through CANNACHAIN S.A.S.
(RUC 1793125212001).  AM 003-2025 art. 3 def. 24/36 legally admits
"persona natural o jurídica" as licenciataria/solicitante (and Art. 34
even sets a requirement track for personas naturales); this project
deliberately restricts holders to companies.  The law is documented
truthfully in docs/ISO/10_CANNABIS_REGULACION_ECUADOR.md §2.6 — the
stricter operating rule never falsifies the legal text.
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

from ..cannabis_rules import (
    LICENSE_TYPES,
    CULTIVATION_LICENSE_TYPES,
    authorizes_cultivation,
    validate_demarcation_crs,
)


class L10nEcCannabisLicense(models.Model):
    _name = "l10n_ec.cannabis.license"
    _description = "MAG Cannabis / Cáñamo License"
    _order = "date_issue desc, id desc"

    name = fields.Char("License No.", required=True)
    holder_id = fields.Many2one(
        "res.partner", "Licenciataria", required=True,
        help="License holder. Project rule (stricter than AM 003-2025 def. "
             "24): only persona jurídica — everything runs through "
             "CANNACHAIN S.A.S.",
    )
    license_type = fields.Selection(
        [(str(k), v[0]) for k, v in sorted(LICENSE_TYPES.items())],
        string="License Type",
        required=True,
        default="3",
    )
    license_type_code = fields.Char(
        string="Type Code", compute="_compute_type_code", store=True,
    )
    plot_id = fields.Many2one(
        "l10n_ec.crop.plot", "Plot (Predio)", required=True, ondelete="restrict",
    )
    crop_id = fields.Many2one(related="plot_id.crop_id", store=True, string="Crop")
    company_id = fields.Many2one(related="plot_id.company_id", store=True)

    authorized_area_ha = fields.Float("Authorized Area (ha)", required=True)
    date_issue = fields.Date("Issue Date", required=True)
    date_expiry = fields.Date("Expiry Date", required=True)

    # Tarifario AM 141 (e.g. Categoría 1: 0-5 ha = $375).
    fee_paid = fields.Float("Fee Paid (USD)")
    sworn_thc_declaration = fields.Boolean(
        string="Sworn THC Declaration (<1%)",
        help="Declaración jurada notariada de que el material genético tiene "
        "THC < 1% en peso seco (AM 003-2025).",
    )
    production_plan_ref = fields.Char(
        "Agricultural Production Plan Ref.",
        help="Anexo 3 — Plan de Producción Agrícola.",
    )

    # --- Shapefile demarcation (AM 003-2025) ---
    demarcation_zone = fields.Integer("UTM Zone", default=17)
    demarcation_south = fields.Boolean("UTM South", default=True)
    demarcation_crs = fields.Char("CRS", compute="_compute_crs", store=True)

    state = fields.Selection(
        [
            ("draft", "Borrador"),
            ("active", "Activa"),
            ("expired", "Vencida"),
            ("revoked", "Revocada"),
        ],
        string="State",
        default="draft",
        copy=False,
    )
    notes = fields.Text("Notes")

    @api.depends("license_type")
    def _compute_type_code(self):
        for rec in self:
            rec.license_type_code = LICENSE_TYPES.get(
                int(rec.license_type), ("", "")
            )[1] if rec.license_type else False

    @api.depends("demarcation_zone", "demarcation_south")
    def _compute_crs(self):
        for rec in self:
            rec.demarcation_crs = (
                "EPSG:32717" if validate_demarcation_crs(
                    rec.demarcation_zone, rec.demarcation_south
                ) else "INVALID"
            )

    # --- Lifecycle (explicit workflow methods, NOT computed state) ---
    def action_activate(self):
        for rec in self:
            if rec.state != "draft":
                raise ValidationError(_("Only draft licenses can be activated."))
            rec.state = "active"
        return True

    def action_expire(self):
        for rec in self:
            rec.state = "expired"
        return True

    def action_revoke(self):
        for rec in self:
            rec.state = "revoked"
        return True

    # --- Constraints ---
    @api.constrains("authorized_area_ha", "plot_id")
    def _check_area(self):
        for rec in self:
            if rec.authorized_area_ha <= 0:
                raise ValidationError(_("The authorized area must be positive."))
            if rec.plot_id and rec.authorized_area_ha > rec.plot_id.area_ha:
                raise ValidationError(
                    _("The authorized area (%s ha) cannot exceed the plot area (%s ha).")
                    % (rec.authorized_area_ha, rec.plot_id.area_ha)
                )

    @api.constrains("holder_id")
    def _check_holder_is_company(self):
        """Project rule: no natural person holds a cannabis license.

        AM 003-2025 def. 24/36 legally admit persona natural o jurídica;
        this project deliberately runs everything through a persona
        jurídica (CANNACHAIN S.A.S.).  Stricter operating rule — the law is
        documented truthfully in docs/ISO/10 §2.6.
        """
        for rec in self:
            if rec.holder_id and not rec.holder_id.is_company:
                raise ValidationError(
                    _("%s is a natural person. Project rule: every cannabis "
                      "license is held by a PERSONA JURÍDICA (CANNACHAIN "
                      "S.A.S.) — no natural person operates the crop. "
                      "(AM 003-2025 def. 24 allows both; the project rule is "
                      "stricter by choice.)") % rec.holder_id.display_name
                )

    @api.constrains("date_issue", "date_expiry")
    def _check_dates(self):
        for rec in self:
            if rec.date_issue and rec.date_expiry and rec.date_expiry <= rec.date_issue:
                raise ValidationError(
                    _("The expiry date must be after the issue date.")
                )

    @api.constrains("demarcation_zone", "demarcation_south")
    def _check_demarcation(self):
        for rec in self:
            if not validate_demarcation_crs(rec.demarcation_zone, rec.demarcation_south):
                raise ValidationError(
                    _("Demarcation must be UTM WGS84 Zone 17S (EPSG:32717) "
                      "per Acuerdo Ministerial 003-2025.")
                )

    def authorizes_cultivation(self):
        """True iff this license permits planting/cultivation (types 3/4)."""
        self.ensure_one()
        return authorizes_cultivation(self.license_type)

    def cultivation_license_active(self, on_date):
        """Return an active cultivation license for the plot at ``on_date``."""
        self.ensure_one()
        return self.search([
            ("plot_id", "=", self.plot_id.id),
            ("state", "=", "active"),
            ("license_type", "in", [str(t) for t in CULTIVATION_LICENSE_TYPES]),
            ("date_issue", "<=", on_date),
            ("date_expiry", ">=", on_date),
        ], limit=1)

    # --- Expiry cron (data/cannabis_cron_data.xml) ---
    @api.model
    def cron_expire_licenses(self):
        """Flag active licenses whose expiry date has passed.

        An expired license is no legal authority to cultivate: the cron keeps
        the state honest without manual review.  Returns the number of
        licenses expired by this run.
        """
        today = fields.Date.today()
        expired = self.search([
            ("state", "=", "active"),
            ("date_expiry", "<", today),
        ])
        expired.action_expire()
        return len(expired)
