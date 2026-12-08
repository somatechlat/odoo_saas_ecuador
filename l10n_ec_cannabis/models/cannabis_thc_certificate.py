# -*- coding: utf-8 -*-
"""THC certificate of harvest sample — Acuerdo Ministerial 003-2025, Anexo 4.

Anexo 4 (Guía Técnica para la Toma de Muestra de Cosecha de Cannabis No
Psicoactivo) mandates that every harvest be sampled and analysed for
delta-9-THC content by an accredited laboratory:

  * def. 23 — "Laboratorio acreditado: Laboratorios habilitados para realizar
    análisis de THC, mismos que deben contar con la acreditación por el SAE
    bajo la norma NTE INEN-ISO/IEC 17025:2018, cuyo alcance incluya la
    determinación de parámetro/analito de THC en muestras de plantas."
  * Disposición General Tercera (LORCOIP): THC < 1% en peso seco = cannabis no
    psicoactivo / cáñamo.  A result >= 1% means the lot is a controlled
    substance and must NOT enter the agro-industrial chain.

This model is the legal record of that analysis.  The arithmetic (the 1%
boundary) lives in ``cannabis_rules.py`` — single source of truth.
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

from ..cannabis_rules import is_non_psychoactive, thc_category

# def. 23 AM 003-2025 — the mandated accreditation.
SAE_ACCREDITATION = "SAE — NTE INEN-ISO/IEC 17025:2018 (THC en plantas)"


class L10nEcCannabisThcCertificate(models.Model):
    """Certificate of THC analysis of a harvest sample (Anexo 4)."""
    _name = "l10n_ec.cannabis.thc.certificate"
    _description = "THC Certificate of Harvest Sample (Anexo 4)"
    _order = "sample_date desc, id desc"

    name = fields.Char("Certificate No.", required=True)
    plot_id = fields.Many2one(
        "l10n_ec.crop.plot", "Plot (Predio)", required=True, ondelete="restrict",
    )
    license_id = fields.Many2one(
        "l10n_ec.cannabis.license", "MAG License",
        help="License under which the sampled crop was cultivated.",
    )
    company_id = fields.Many2one(related="plot_id.company_id", store=True)

    harvest_date = fields.Date("Harvest Date", required=True)
    sample_date = fields.Date("Sample Date", required=True)
    laboratory_name = fields.Char("Accredited Laboratory", required=True)
    laboratory_accreditation = fields.Char(
        string="Accreditation",
        default=lambda self: SAE_ACCREDITATION,
        required=True,
        help="AM 003-2025 def. 23: SAE accreditation under NTE INEN-ISO/IEC "
             "17025:2018 covering THC determination in plant samples.",
    )

    thc_pct = fields.Float(
        string="THC (% dry weight)", required=True,
        help="Delta-9-THC percentage on dry weight basis (Anexo 4).",
    )
    non_psychoactive = fields.Boolean(
        string="THC < 1% (Cannabis No Psicoactivo)",
        compute="_compute_thc", store=True,
    )
    thc_legal_category = fields.Selection(
        [
            ("canamo_no_psicoactivo", "Cáñamo / Cannabis No Psicoactivo (<1%)"),
            ("sustancia_fiscalizada", "Sustancia Fiscalizada (>=1%)"),
        ],
        string="Legal Category",
        compute="_compute_thc", store=True,
    )

    state = fields.Selection(
        [
            ("draft", "Borrador"),
            ("validated", "Validado"),
            ("rejected", "Rechazado"),
        ],
        string="State",
        default="draft",
        copy=False,
    )
    notes = fields.Text("Notes")

    @api.depends("thc_pct")
    def _compute_thc(self):
        for rec in self:
            if rec.thc_pct and rec.thc_pct >= 0:
                rec.non_psychoactive = is_non_psychoactive(rec.thc_pct)
                rec.thc_legal_category = thc_category(rec.thc_pct)
            else:
                rec.non_psychoactive = False
                rec.thc_legal_category = False

    @api.constrains("thc_pct")
    def _check_thc(self):
        for rec in self:
            if rec.thc_pct is False or rec.thc_pct < 0:
                raise ValidationError(
                    _("The THC percentage cannot be negative.")
                )

    @api.constrains("harvest_date", "sample_date")
    def _check_dates(self):
        for rec in self:
            if rec.harvest_date and rec.sample_date and \
                    rec.sample_date < rec.harvest_date:
                raise ValidationError(
                    _("The sample date cannot be before the harvest date.")
                )

    def action_validate(self):
        """Validate the certificate.

        A lot with THC >= 1% is a controlled substance (Disposición General
        Tercera) and can never be validated into the agro-industrial chain —
        it must be rejected and escalated.
        """
        for rec in self:
            if rec.state == "validated":
                continue
            if not rec.non_psychoactive:
                raise ValidationError(
                    _("THC %s%% >= 1%%: this lot is a CONTROLLED SUBSTANCE "
                      "(Disposición General Tercera, LORCOIP). It cannot "
                      "enter the agro-industrial chain — reject the lot and "
                      "notify the authority.") % rec.thc_pct
                )
            rec.state = "validated"
        return True

    def action_reject(self):
        for rec in self:
            rec.state = "rejected"
        return True
