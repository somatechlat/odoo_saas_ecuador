# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
#
# Copyright 2026 Somatech.dev
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
"""LOPDP arts. 8-9: registro de consentimientos para tratamiento de datos.

Cada registro documenta UN consentimiento del titular para UNA finalidad
específica (art. 8), con la evidencia de cómo fue obtenido (art. 9: el
responsable del tratamiento debe poder demostrar que el titular lo otorgó).
"""
from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

from .. import lopdp_logic


class LopdpConsent(models.Model):
    _name = "lopdp.consent"
    _description = "Consentimiento LOPDP de tratamiento de datos personales"
    _order = "granted_date desc, id desc"
    _rec_name = "name"

    name = fields.Char(
        string="Referencia",
        required=True,
        readonly=True,
        copy=False,
        default=lambda self: self.env["ir.sequence"].next_by_code("lopdp.consent") or _("New"),
    )
    partner_id = fields.Many2one(
        "res.partner",
        string="Titular",
        required=True,
        ondelete="cascade",
        index=True,
        help="Titular de los datos personales cuyo consentimiento se registra.",
    )
    company_id = fields.Many2one(
        "res.company",
        string="Compañía",
        required=True,
        default=lambda self: self.env.company,
        index=True,
    )
    purpose = fields.Selection(
        [
            ("marketing", "Marketing"),
            ("analytics", "Analítica"),
            ("third_party", "Terceros"),
            ("employment", "Empleo"),
            ("other", "Otro"),
        ],
        string="Finalidad",
        required=True,
        help="Finalidad específica del tratamiento para la que se otorgó el "
        "consentimiento (LOPDP art. 8: consentimiento específico).",
    )
    granted = fields.Boolean(
        string="Consentimiento vigente",
        default=False,
        help="Marcado: consentimiento otorgado y no revocado.  Use los "
        "botones Otorgar/Revocar para transiciones con sello de tiempo.",
    )
    granted_date = fields.Datetime(
        string="Fecha de otorgamiento",
        readonly=True,
        help="Momento en que el titular otorgó el consentimiento vigente.",
    )
    revoked_date = fields.Datetime(
        string="Fecha de revocatoria",
        readonly=True,
        help="Momento en que el titular revocó el consentimiento "
        "(LOPDP art. 8: el consentimiento es revocable).",
    )
    ip_address = fields.Char(
        string="Dirección IP",
        help="IP desde la que se registró el consentimiento (evidencia).",
    )
    evidence = fields.Text(
        string="Evidencia",
        help="Cómo fue obtenido el consentimiento: formulario web, correo, "
        "acta firmada, etc.  Requerido cuando el consentimiento está vigente "
        "(LOPDP art. 9: el responsable debe poder demostrarlo).",
    )

    # ------------------------------------------------------------------
    # Ciclo de vida: otorgar → revocar (lopdp_logic.apply_consent_action)
    # ------------------------------------------------------------------
    def action_grant(self):
        """Otorga (o re-otorga) el consentimiento."""
        now = fields.Datetime.now()
        for consent in self:
            consent.write(consent._lopdp_next_state("grant", now))
        return True

    def action_revoke(self):
        """Revoca el consentimiento; la fecha de otorgamiento queda como
        evidencia histórica."""
        now = fields.Datetime.now()
        for consent in self:
            consent.write(consent._lopdp_next_state("revoke", now))
        return True

    def _lopdp_next_state(self, action, now):
        """Estado resultante de aplicar ``action`` (fuente única: lopdp_logic)."""
        return lopdp_logic.apply_consent_action(
            {
                "granted": self.granted,
                "granted_date": self.granted_date,
                "revoked_date": self.revoked_date,
            },
            action,
            now,
        )

    # ------------------------------------------------------------------
    # Validaciones
    # ------------------------------------------------------------------
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("granted") and not vals.get("granted_date"):
                vals["granted_date"] = fields.Datetime.now()
        return super().create(vals_list)

    @api.constrains("granted", "granted_date", "revoked_date", "evidence", "ip_address")
    def _check_lopdp_consent(self):
        for consent in self:
            if consent.granted:
                if not consent.granted_date:
                    raise ValidationError(
                        _("Un consentimiento vigente debe registrar la fecha "
                          "de otorgamiento (LOPDP art. 9).")
                    )
                if consent.revoked_date:
                    raise ValidationError(
                        _("Un consentimiento vigente no puede tener fecha de "
                          "revocatoria: use el botón 'Revocar'.")
                    )
                if not (consent.evidence or "").strip():
                    raise ValidationError(
                        _("El consentimiento vigente requiere evidencia de cómo "
                          "fue obtenido (LOPDP art. 9: el responsable debe poder "
                          "demostrar que el titular lo otorgó).")
                    )
            elif consent.granted_date and not consent.revoked_date:
                raise ValidationError(
                    _("Un consentimiento otorgado solo puede quedar sin efecto "
                      "mediante revocatoria: registre la fecha de revocatoria "
                      "(botón 'Revocar').")
                )
            if (
                consent.granted_date
                and consent.revoked_date
                and consent.revoked_date < consent.granted_date
            ):
                raise ValidationError(
                    _("La fecha de revocatoria no puede ser anterior a la "
                      "fecha de otorgamiento.")
                )
            if consent.ip_address and not lopdp_logic.is_valid_ip(consent.ip_address):
                raise ValidationError(
                    _("Dirección IP inválida: %s") % consent.ip_address
                )
