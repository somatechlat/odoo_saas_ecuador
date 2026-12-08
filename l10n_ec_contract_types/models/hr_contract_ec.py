# -*- coding: utf-8 -*-
"""
Extensiones a hr.contract para tipos de contrato ecuatorianos.

Validaciones legales (Código del Trabajo):
- Art. 15: período de prueba máx 90 días (15 doméstico), un solo período,
  tope 15% plantilla simultánea.
- Art. 16.1: obra dentro del giro → bonificación desahucio (Art. 185).
- Art. 17: eventual máx 180 días/365, ocasional máx 30 días/año,
  recargo +35% valor hora.
- Art. 19: forma escrita obligatoria para eventual/ocasional/temporada/
  aprendizaje/prueba.
- Art. 21: cláusulas obligatorias (8 campos).
- Art. 47: jornada parcial ≤20 h/semana, beneficios proporcionales.
"""
import datetime
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError

from . import contract_rules


class HrContract(models.Model):
    _inherit = "hr.contract"

    # ==================================================================
    # Campos de tipo de contrato
    # ==================================================================
    l10n_ec_contract_type_id = fields.Many2one(
        "l10n_ec.hr.contract.type",
        "Tipo de Contrato (Ecuador)",
        help="Tipo de contrato según Código del Trabajo ecuatoriano "
             "(Arts. 14-17).  Determina duración máxima, recargos, "
             "indemnización y beneficios proporcionales.",
    )
    l10n_ec_contract_type_code = fields.Char(
        related="l10n_ec_contract_type_id.code",
        string="Código Tipo Contrato",
        store=True,
    )
    l10n_ec_is_trial = fields.Boolean(
        related="l10n_ec_contract_type_id.is_trial",
        string="Es Período de Prueba",
        store=True,
    )
    l10n_ec_is_part_time = fields.Boolean(
        related="l10n_ec_contract_type_id.is_part_time",
        string="Es Jornada Parcial",
        store=True,
    )
    l10n_ec_proportional_benefits = fields.Boolean(
        related="l10n_ec_contract_type_id.proportional_benefits",
        string="Beneficios Proporcionales",
        store=True,
    )
    l10n_ec_surcharge_percent = fields.Float(
        related="l10n_ec_contract_type_id.surcharge_percent",
        string="Recargo Valor Hora (%)",
        store=True,
    )

    # --- Período de prueba (Art. 15 CT) ---
    l10n_ec_trial_start = fields.Date(
        "Inicio Período de Prueba",
        help="Art. 15 CT: fecha de inicio del período de prueba.",
    )
    l10n_ec_trial_end = fields.Date(
        "Fin Período de Prueba",
        help="Art. 15 CT: fecha de fin del período de prueba.",
    )
    l10n_ec_is_domestic = fields.Boolean(
        "Servicio Doméstico",
        default=False,
        help="Art. 15 CT: servicio doméstico tiene tope de 15 días de prueba.",
    )

    # --- Forma escrita (Art. 19 CT) ---
    l10n_ec_has_written_contract = fields.Boolean(
        "Consta por Escrito",
        default=False,
        help="Art. 19 CT: eventual, ocasional, temporada, aprendizaje y "
             "prueba DEBEN constar por escrito.",
    )
    l10n_ec_contract_document = fields.Binary(
        "Documento del Contrato",
        help="PDF del contrato firmado (Art. 19 CT).",
    )
    l10n_ec_contract_filename = fields.Char("Nombre del Archivo")

    # --- Cláusulas obligatorias (Art. 21 CT) ---
    l10n_ec_clause_nature = fields.Char(
        "Naturaleza del Servicio",
        help="Art. 21 CT: cláusula obligatoria — naturaleza del servicio.",
    )
    l10n_ec_clause_execution_form = fields.Char(
        "Forma de Ejecución del Trabajo",
        help="Art. 21 CT: cláusula obligatoria — forma de ejecución del trabajo.",
    )
    l10n_ec_clause_workplace = fields.Char(
        "Lugar de Prestación del Servicio",
        help="Art. 21 CT: cláusula obligatoria — lugar de trabajo.",
    )
    l10n_ec_clause_salary_payment = fields.Char(
        "Forma y Lugar de Pago",
        help="Art. 21 CT: cláusula obligatoria — forma y lugar de pago del salario.",
    )
    l10n_ec_clause_duration = fields.Char(
        "Duración del Contrato",
        help="Art. 21 CT: cláusula obligatoria — duración del contrato.",
    )
    l10n_ec_clause_schedule = fields.Char(
        "Jornada de Trabajo",
        help="Art. 21 CT: cláusula obligatoria — jornada de trabajo.",
    )
    l10n_ec_clause_sanctions = fields.Char(
        "Faltas y Sanciones",
        help="Art. 21 CT: cláusula obligatoria — faltas y sanciones.",
    )
    l10n_ec_clause_other = fields.Text(
        "Otras Estipulaciones",
        help="Art. 21 CT: cláusula obligatoria — otras estipulaciones pactadas.",
    )

    # --- Jornada parcial (Art. 47 CT) ---
    l10n_ec_weekly_hours = fields.Float(
        "Horas Semanales",
        help="Art. 47 CT: jornada parcial ≤20 horas/semana.",
    )

    # --- Duración ---
    l10n_ec_contract_duration_days = fields.Integer(
        "Duración del Contrato (días)",
        compute="_compute_contract_duration_days",
        store=True,
        help="Duración en días desde el inicio hasta el fin del contrato.",
    )

    # ==================================================================
    # Computes
    # ==================================================================
    @api.depends("date_start", "date_end")
    def _compute_contract_duration_days(self):
        for contract in self:
            if contract.date_start and contract.date_end:
                delta = contract.date_end - contract.date_start
                contract.l10n_ec_contract_duration_days = delta.days + 1
            else:
                contract.l10n_ec_contract_duration_days = 0

    # ==================================================================
    # Validaciones legales
    # ==================================================================
    def _l10n_ec_prior_contract_days(self, contract, ctype):
        """Art. 17 CT: durations of the prior contracts of the same type
        and employee started inside the 365-day reference window.

        Returns the list of durations (days, inclusive) so the caller can
        apply the accumulated-limit rule (contract_rules).
        """
        window_start = contract.date_start - datetime.timedelta(
            days=contract_rules.ART_17_WINDOW_DAYS
        )
        prev_contracts = self.search([
            ("l10n_ec_contract_type_id", "=", ctype.id),
            ("employee_id", "=", contract.employee_id.id),
            ("date_start", ">=", window_start),
            ("date_start", "<", contract.date_start),
            ("id", "!=", contract.id),
        ])
        prior_days = []
        for prev in prev_contracts:
            prev_end = prev.date_end or fields.Date.today()
            prior_days.append((prev_end - prev.date_start).days + 1)
        return prior_days

    @api.constrains("l10n_ec_contract_type_id", "date_start", "date_end")
    def _check_contract_type_duration(self):
        """Art. 17 CT: topes de duración por tipo de contrato."""
        for contract in self:
            ctype = contract.l10n_ec_contract_type_id
            if not ctype or not contract.date_start:
                continue

            # Calcular duración
            end_date = contract.date_end or fields.Date.today()
            duration = (end_date - contract.date_start).days + 1

            # Eventual: máx 180 días en 365
            if ctype.code == "eventual" and ctype.max_duration_days > 0:
                prior_days = self._l10n_ec_prior_contract_days(contract, ctype)
                if contract_rules.exceeds_accumulated_limit(
                    duration, prior_days, ctype.max_duration_days
                ):
                    raise ValidationError(
                        _("Art. 17 CT: el contrato eventual no puede exceder "
                          "%d días en un período de 365 días.\n"
                          "Duración total acumulada: %d días.\n"
                          "El contrato se convertirá automáticamente en "
                          "temporada si excede 2 períodos anuales.")
                        % (ctype.max_duration_days,
                           contract_rules.accumulated_duration_days(
                               duration, prior_days))
                    )

            # Ocasional: máx 30 días en un año (acumulados por trabajador,
            # no por contrato — Art. 17 CT)
            if ctype.code == "ocasional" and ctype.max_duration_days > 0:
                prior_days = self._l10n_ec_prior_contract_days(contract, ctype)
                if contract_rules.exceeds_accumulated_limit(
                    duration, prior_days, ctype.max_duration_days
                ):
                    raise ValidationError(
                        _("Art. 17 CT: el contrato ocasional no puede exceder "
                          "%d días en un año.  Duración total acumulada: "
                          "%d días.")
                        % (ctype.max_duration_days,
                           contract_rules.accumulated_duration_days(
                               duration, prior_days))
                    )

            # Aprendizaje: máx 2 años (730 días)
            if ctype.code == "aprendizaje" and ctype.max_duration_days > 0:
                if duration > ctype.max_duration_days:
                    raise ValidationError(
                        _("Art. 14 c) CT: el contrato de aprendizaje no puede "
                          "exceder %d días (2 años).  Duración: %d días.")
                        % (ctype.max_duration_days, duration)
                    )

            # Período de prueba: máx 90 días (15 doméstico)
            if ctype.is_trial and ctype.trial_max_days > 0:
                max_days = 15 if contract.l10n_ec_is_domestic else ctype.trial_max_days
                if duration > max_days:
                    raise ValidationError(
                        _("Art. 15 CT: el período de prueba no puede exceder "
                          "%d días%s.  Duración: %d días.")
                        % (max_days,
                           " (servicio doméstico)" if contract.l10n_ec_is_domestic else "",
                           duration)
                    )

    @api.constrains("l10n_ec_contract_type_id", "employee_id")
    def _check_single_trial(self):
        """Art. 15 CT: un solo período de prueba entre las mismas partes."""
        for contract in self:
            ctype = contract.l10n_ec_contract_type_id
            if not ctype or not ctype.is_trial or not contract.employee_id:
                continue

            existing = self.search([
                ("l10n_ec_contract_type_id.is_trial", "=", True),
                ("employee_id", "=", contract.employee_id.id),
                ("id", "!=", contract.id),
            ], limit=1)
            if existing:
                raise ValidationError(
                    _("Art. 15 CT: solo se permite UN período de prueba "
                      "entre las mismas partes.\n"
                      "El empleado %s ya tuvo un período de prueba en el "
                      "contrato %s (%s a %s).")
                    % (contract.employee_id.name,
                       existing.name,
                       existing.date_start,
                       existing.date_end or "actual")
                )

    @api.constrains("l10n_ec_contract_type_id", "state")
    def _check_trial_headcount(self):
        """Art. 15 CT: máx 15% de la plantilla simultáneamente a prueba.

        Counts the open trial contracts (state draft/open) and raises when
        they exceed ``trial_max_percent`` of the active workforce — the
        cap is a headcount rule, not just a configuration value.
        """
        for contract in self:
            ctype = contract.l10n_ec_contract_type_id
            if not ctype or not ctype.is_trial:
                continue
            trial_domain = [
                ("l10n_ec_contract_type_id.is_trial", "=", True),
                ("state", "in", ("draft", "open")),
            ]
            employee_domain = [("active", "=", True)]
            if contract.company_id:
                trial_domain.append(
                    ("company_id", "=", contract.company_id.id)
                )
                employee_domain.append(
                    ("company_id", "=", contract.company_id.id)
                )
            trial_count = self.search_count(trial_domain)
            active_employees = self.env["hr.employee"].search_count(
                employee_domain
            )
            ctype._l10n_ec_check_trial_headcount(trial_count, active_employees)

    @api.constrains("l10n_ec_contract_type_id", "l10n_ec_weekly_hours")
    def _check_part_time_hours(self):
        """Art. 47 CT: jornada parcial ≤20 horas/semana."""
        for contract in self:
            ctype = contract.l10n_ec_contract_type_id
            if not ctype or not ctype.is_part_time:
                continue
            if contract.l10n_ec_weekly_hours > 20:
                raise ValidationError(
                    _("Art. 47 CT: la jornada parcial no puede exceder "
                      "20 horas semanales.  Horas ingresadas: %s.")
                    % contract.l10n_ec_weekly_hours
                )
            if contract.l10n_ec_weekly_hours <= 0:
                raise ValidationError(
                    _("Art. 47 CT: debe especificar las horas semanales "
                      "para contratos de jornada parcial.")
                )

    @api.constrains("l10n_ec_contract_type_id", "l10n_ec_has_written_contract")
    def _check_written_form(self):
        """Art. 19 CT: forma escrita obligatoria."""
        for contract in self:
            ctype = contract.l10n_ec_contract_type_id
            if not ctype or not ctype.requires_written_form:
                continue
            if not contract.l10n_ec_has_written_contract:
                raise ValidationError(
                    _("Art. 19 CT: el contrato %s DEBE constar por escrito.\n"
                      "Marque 'Consta por Escrito' y adjunte el documento "
                      "del contrato firmado.\n"
                      "Tipos que requieren forma escrita: eventual, ocasional, "
                      "temporada, aprendizaje, prueba.")
                    % ctype.name
                )

    @api.constrains(
        "l10n_ec_contract_type_id",
        "l10n_ec_clause_nature",
        "l10n_ec_clause_workplace",
        "l10n_ec_clause_salary_payment",
        "l10n_ec_clause_schedule",
        "l10n_ec_clause_execution_form",
        "l10n_ec_clause_duration",
        "l10n_ec_clause_sanctions",
    )
    def _check_mandatory_clauses(self):
        """Art. 21 CT: cláusulas obligatorias."""
        for contract in self:
            ctype = contract.l10n_ec_contract_type_id
            if not ctype:
                continue
            # Solo validar si el tipo requiere cláusulas (todos los tipos)
            missing = contract_rules.missing_mandatory_clauses({
                "l10n_ec_clause_nature": contract.l10n_ec_clause_nature,
                "l10n_ec_clause_execution_form":
                    contract.l10n_ec_clause_execution_form,
                "l10n_ec_clause_salary_payment":
                    contract.l10n_ec_clause_salary_payment,
                "l10n_ec_clause_duration": contract.l10n_ec_clause_duration,
                "l10n_ec_clause_workplace": contract.l10n_ec_clause_workplace,
                "l10n_ec_clause_schedule": contract.l10n_ec_clause_schedule,
                "l10n_ec_clause_sanctions": contract.l10n_ec_clause_sanctions,
            })
            if missing:
                raise ValidationError(
                    _("Art. 21 CT: faltan cláusulas obligatorias:\n• %s\n\n"
                      "Complete todas las cláusulas requeridas.")
                    % "\n• ".join(missing)
                )

    # ==================================================================
    # Métodos de negocio
    # ==================================================================
    def _l10n_ec_get_severance_type(self):
        """Retorna el tipo de indemnización según el contrato."""
        self.ensure_one()
        if self.l10n_ec_contract_type_id:
            return self.l10n_ec_contract_type_id.severance_type
        return "art_188"

    def _l10n_ec_is_obra_giro(self):
        """Art. 16.1 CT: obra o servicio dentro del giro → bonificación."""
        self.ensure_one()
        return (
            self.l10n_ec_contract_type_id
            and self.l10n_ec_contract_type_id.severance_type == "art_188_plus_185"
        )

    def _l10n_ec_get_proportional_factor(self):
        """Factor de proporcionalidad para beneficios (jornada parcial)."""
        self.ensure_one()
        if not self.l10n_ec_is_part_time or not self.l10n_ec_weekly_hours:
            return 1.0
        # Art. 47 CT: proporcional a las horas trabajadas vs 40 h/semana
        return min(self.l10n_ec_weekly_hours / 40.0, 1.0)
