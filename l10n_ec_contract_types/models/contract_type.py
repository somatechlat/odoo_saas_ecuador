# -*- coding: utf-8 -*-
"""
Tipos de Contrato de Trabajo — Ecuador (Código del Trabajo).

Modelo catálogo + validaciones legales.  Todo valor legal está citado
contra el artículo correspondiente del Código del Trabajo (CT).
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

from . import contract_rules


class L10nEcContractType(models.Model):
    """Catálogo de tipos de contrato del Código del Trabajo ecuatoriano."""

    _name = "l10n_ec.hr.contract.type"
    _description = "Tipo de Contrato de Trabajo (Ecuador)"
    _order = "sequence, name"

    name = fields.Char(
        "Nombre",
        required=True,
        translate=True,
    )
    code = fields.Char(
        "Código",
        required=True,
        size=20,
        help="Código único del tipo de contrato (ej: indefinido, eventual).",
    )
    sequence = fields.Integer("Orden", default=10)
    active = fields.Boolean("Activo", default=True)

    # --- Base legal ---
    legal_article = fields.Char(
        "Artículo (Código del Trabajo)",
        help="Artículo del Código del Trabajo que regula este tipo.",
    )
    legal_description = fields.Text(
        "Descripción Legal",
        help="Descripción del artículo aplicable.",
    )

    # --- Duración ---
    max_duration_days = fields.Integer(
        "Duración Máxima (días)",
        help="0 = sin límite.  Eventual: 180 días/365.  Ocasional: 30 días/año.  "
             "Aprendizaje: 730 días (2 años).  Prueba: 90 días (15 doméstico).",
    )
    max_duration_in_period = fields.Integer(
        "Período de Referencia (días)",
        help="Ventana sobre la que aplica la duración máxima.  "
             "Eventual: 365 días.  Ocasional: 365 días.  0 = sin ventana.",
    )
    renewable = fields.Boolean(
        "Renovable",
        default=False,
        help="Si el contrato puede renovarse al vencer.",
    )
    auto_convert_to = fields.Many2one(
        "l10n_ec.hr.contract.type",
        "Se convierte en (al exceder duración)",
        help="Tipo al que se convierte automáticamente al exceder la "
             "duración máxima (ej: eventual → temporada tras 2 períodos).",
    )
    auto_convert_after_periods = fields.Integer(
        "Períodos antes de conversión",
        default=0,
        help="Número de períodos anuales antes de la conversión automática.",
    )

    # --- Recargo ---
    surcharge_percent = fields.Float(
        "Recargo sobre Valor Hora (%)",
        default=0.0,
        help="Recargo legal sobre el valor hora sectorial.  "
             "Eventual/ocasional: +35% (Art. 17 CT).",
    )

    # --- Beneficios proporcionales ---
    proportional_benefits = fields.Boolean(
        "Beneficios Proporcionales",
        default=False,
        help="Si los beneficios (décimos, vacaciones, utilidades) se "
             "calculan proporcionalmente.  Jornada parcial: SÍ (Art. 47).",
    )

    # --- Forma escrita ---
    requires_written_form = fields.Boolean(
        "Forma Escrita Obligatoria",
        default=False,
        help="Art. 19 CT: eventual, ocasional, temporada, aprendizaje y "
             "prueba DEBEN constar por escrito.",
    )

    # --- Indemnización ---
    severance_type = fields.Selection(
        [
            ("none", "Sin indemnización"),
            ("art_188", "Art. 188 (3 rems ≤3 años, +1/año, máx 25)"),
            ("art_188_plus_185", "Art. 188 + Bonificación Art. 185"),
            ("proportional", "Proporcional"),
        ],
        string="Tipo de Indemnización",
        default="art_188",
        help="Art. 188 CT: 3 remuneraciones hasta 3 años de servicio, "
             "1 remuneración adicional por cada año posterior, máximo 25.  "
             "Art. 16.1: obra dentro del giro → SÍ bonificación desahucio.",
    )

    # --- Trial period ---
    is_trial = fields.Boolean(
        "Es Período de Prueba",
        default=False,
        help="Art. 15 CT: período de prueba máximo 90 días (15 doméstico), "
             "un solo período entre las mismas partes, tope 15% plantilla.",
    )
    trial_max_days = fields.Integer(
        "Días Máximos de Prueba",
        default=90,
        help="Art. 15 CT: 90 días general, 15 días servicio doméstico.",
    )
    trial_max_percent = fields.Float(
        "Tope Plantilla en Prueba (%)",
        default=15.0,
        help="Art. 15 CT: máximo 15% de la plantilla simultáneamente a prueba. "
             "El tope se valida como headcount al crear contratos de prueba.",
    )

    # --- Jornada parcial ---
    is_part_time = fields.Boolean(
        "Es Jornada Parcial",
        default=False,
        help="Art. 47 CT: jornada parcial ≤20 horas/semana.",
    )
    max_weekly_hours = fields.Integer(
        "Horas Semanales Máximas",
        default=0,
        help="0 = sin límite.  Jornada parcial: 20 horas/semana.",
    )

    # --- Trabajo juvenil ---
    is_youth = fields.Boolean(
        "Es Trabajo Juvenil",
        default=False,
        help="Arts. 34.1-34.4 CT: 18-26 años, ≤2 SBU contribución cubierta "
             "por el Estado, tope 20%.",
    )

    # --- Contratos ---
    contract_ids = fields.One2many(
        "hr.contract",
        "l10n_ec_contract_type_id",
        "Contratos",
    )
    contract_count = fields.Integer(
        "Nº Contratos",
        compute="_compute_contract_count",
    )

    # ==================================================================
    # Computes
    # ==================================================================
    @api.depends("contract_ids")
    def _compute_contract_count(self):
        for rec in self:
            rec.contract_count = len(rec.contract_ids)

    # ==================================================================
    # Constraints
    # ==================================================================
    @api.constrains("code")
    def _check_code_unique(self):
        for rec in self:
            if not rec.code:
                continue
            existing = self.search(
                [("code", "=", rec.code), ("id", "!=", rec.id)], limit=1
            )
            if existing:
                raise ValidationError(
                    _("El código '%s' ya está en uso por el tipo '%s'.")
                    % (rec.code, existing.name)
                )

    @api.constrains("surcharge_percent")
    def _check_surcharge(self):
        for rec in self:
            if rec.surcharge_percent < 0 or rec.surcharge_percent > 200:
                raise ValidationError(
                    _("El recargo debe estar entre 0%% y 200%%.  "
                      "Art. 17 CT: +35%% para eventual/ocasional.")
                )

    @api.constrains("trial_max_percent")
    def _check_trial_percent(self):
        for rec in self:
            if rec.trial_max_percent < 0 or rec.trial_max_percent > 100:
                raise ValidationError(
                    _("El tope de plantilla en prueba debe estar entre "
                      "0%% y 100%%.  Art. 15 CT: máximo 15%%.")
                )
            if rec.is_trial and rec.trial_max_percent > 15.0:
                raise ValidationError(
                    _("Art. 15 CT: máximo 15%% de la plantilla puede estar "
                      "simultáneamente a prueba.  Valor ingresado: %s%%.")
                    % rec.trial_max_percent
                )

    # ==================================================================
    # Métodos de negocio
    # ==================================================================
    def _l10n_ec_check_trial_headcount(self, trial_count, active_employees):
        """Art. 15 CT: enforce the plantilla cap for simultaneous trials.

        Raises ``ValidationError`` when ``trial_count`` open trial
        contracts exceed ``trial_max_percent`` of ``active_employees``.
        Called from the hr.contract constraint when a trial contract is
        created or activated.
        """
        self.ensure_one()
        error = contract_rules.trial_headcount_violation(
            trial_count,
            active_employees,
            self.trial_max_percent or contract_rules.TRIAL_CAP_PERCENT,
        )
        if error:
            raise ValidationError(error)
