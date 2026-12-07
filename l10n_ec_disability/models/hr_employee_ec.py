# -*- coding: utf-8 -*-
"""
Extensiones a hr.employee para discapacidad laboral.

Ley Orgánica de las Personas con Discapacidad (RO 73-4S, 03-VII-2025).
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class HrEmployee(models.Model):
    _inherit = "hr.employee"

    # --- Discapacidad (Ley Org. Personas con Discapacidad) ---
    l10n_ec_has_disability = fields.Boolean(
        "Persona con Discapacidad",
        help="Art. 52 Ley Discapacidades: cuota 4% para empleadores ≥25 trabajadores.",
    )
    l10n_ec_disability_percent = fields.Float(
        "Porcentaje de Discapacidad (%)",
        help="Porcentaje de discapacidad certificado por CONADIS.",
    )
    l10n_ec_disability_card = fields.Char(
        "Nº Carnet CONADIS",
        help="Número de carnet de discapacidad del CONADIS.",
    )
    l10n_ec_is_disability_substitute = fields.Boolean(
        "Es Sustituto (Art. 53)",
        help="Art. 53 Ley Discapacidades: sustitutas, tope 25% de la cuota.",
    )

    # ==================================================================
    # Validaciones
    # ==================================================================
    @api.constrains("l10n_ec_has_disability", "l10n_ec_disability_percent", "l10n_ec_disability_card")
    def _check_disability_fields(self):
        for rec in self:
            if rec.l10n_ec_has_disability:
                if rec.l10n_ec_disability_percent < 30.0:
                    raise ValidationError(
                        _("Art. 52 Ley Discapacidades: el porcentaje de "
                          "discapacidad debe ser ≥30%% para ser considerado "
                          "persona con discapacidad.  Valor: %s%%.")
                        % rec.l10n_ec_disability_percent
                    )
                if not rec.l10n_ec_disability_card:
                    raise ValidationError(
                        _("Debe ingresar el Nº de carnet CONADIS para "
                          "personas con discapacidad.")
                    )

    @api.constrains("l10n_ec_is_disability_substitute", "l10n_ec_has_disability")
    def _check_substitute(self):
        for rec in self:
            if rec.l10n_ec_is_disability_substitute and rec.l10n_ec_has_disability:
                raise ValidationError(
                    _("Un trabajador no puede ser sustituto y persona con "
                      "discapacidad simultáneamente.")
                )
