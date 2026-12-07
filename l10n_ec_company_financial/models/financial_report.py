# -*- coding: utf-8 -*-
"""
Informe Anual SCVS — Ecuador (Ley de Compañías Arts. 20, 23).

Incluye: estados financieros, anexo, informe gestión, nómina administradores.
Plazo: primer cuatrimestre (30 de abril).
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
from datetime import date


class L10nEcFinancialReport(models.Model):
    """Informe anual ante la Superintendencia de Compañías."""

    _name = "l10n_ec.financial.report"
    _description = "Informe Anual SCVS (Ecuador)"
    _order = "period_year desc"

    name = fields.Char("Nombre", compute="_compute_name", store=True)
    company_id = fields.Many2one(
        "res.company",
        "Empresa",
        required=True,
        default=lambda self: self.env.company,
    )
    period_year = fields.Integer(
        "Año Fiscal",
        required=True,
        default=lambda self: fields.Date.today().year - 1,
    )

    # --- Documentos (Art. 20 Ley de Compañías) ---
    balance_sheet = fields.Boolean(
        "Balance General",
        help="Art. 20 Ley de Compañías: estado de situación financiera.",
    )
    income_statement = fields.Boolean(
        "Estado de Resultados",
        help="Art. 20: estado de resultados integral.",
    )
    cash_flow = fields.Boolean(
        "Flujo de Efectivo",
        help="Art. 20: estado de flujos de efectivo.",
    )
    equity_changes = fields.Boolean(
        "Cambios en el Patrimonio",
        help="Art. 20: estado de cambios en el patrimonio.",
    )
    notes = fields.Boolean(
        "Notas a los Estados Financieros",
        help="Art. 20: notas explicativas.",
    )
    annex = fields.Boolean(
        "Anexo de Estados Financieros",
        help="Res. SCVS Art. 4: detalle de cuentas para la aplicación SCVS.",
    )
    management_report = fields.Boolean(
        "Informe de Gestión",
        help="Art. 20.a Ley de Compañías: informe de gestión de administradores.",
    )
    shareholders_list = fields.Boolean(
        "Nómina Administradores/Beneficiarios",
        help="Res. SCVS: nómina de administradores, representantes legales, "
             "socios y beneficiarios efectivos.",
    )
    commissioner_report = fields.Boolean(
        "Informe de Comisario",
        help="Informe del comisario de cuentas.",
    )
    legal_representative_declaration = fields.Boolean(
        "Declaración Representante Legal",
        help="Declaración juramentada del representante legal.",
    )

    # --- Auditoría externa ---
    requires_external_audit = fields.Boolean(
        "Requiere Auditoría Externa",
        help="Arts. 318-324: obligación de contratar auditoría externa.",
    )
    external_audit_id = fields.Many2one(
        "l10n_ec.external.audit",
        "Auditoría Externa",
    )

    # --- Fechas ---
    deadline_date = fields.Date(
        "Fecha Límite (30 Abril)",
        compute="_compute_deadline",
        store=True,
        help="Reglamento SCVS: primer cuatrimestre = 30 de abril.",
    )
    submission_date = fields.Date("Fecha de Presentación")

    # --- Estado ---
    state = fields.Selection(
        [
            ("draft", "Borrador"),
            ("in_progress", "En Preparación"),
            ("ready", "Listo para Presentar"),
            ("submitted", "Presentado"),
            ("rejected", "Rechazado"),
        ],
        string="Estado",
        default="draft",
    )
    scvs_response = fields.Char("Respuesta SCVS")
    fine_amount = fields.Float("Multa (SBU)")

    # ==================================================================
    # Computes
    # ==================================================================
    @api.depends("period_year")
    def _compute_name(self):
        for rec in self:
            rec.name = _("Informe Anual SCVS %d") % rec.period_year

    @api.depends("period_year")
    def _compute_deadline(self):
        """Reglamento SCVS: 30 de abril del año siguiente."""
        for rec in self:
            rec.deadline_date = date(rec.period_year + 1, 4, 30)

    # ==================================================================
    # Validaciones
    # ==================================================================
    @api.constrains("state", "submission_date", "deadline_date")
    def _check_submission_deadline(self):
        """Reglamento SCVS: presentación antes del 30 de abril."""
        for rec in self:
            if rec.state == "submitted" and rec.submission_date and rec.deadline_date:
                if rec.submission_date > rec.deadline_date:
                    # Multa por mora (Art. 457 Ley de Compañías)
                    days_late = (rec.submission_date - rec.deadline_date).days
                    rec.fine_amount = min(12.0, days_late * 0.5)  # Máx 12 SBU

    # ==================================================================
    # Métodos
    # ==================================================================
    def _l10n_ec_check_completeness(self):
        """Verifica que todos los documentos estén completos."""
        self.ensure_one()
        required = [
            ("balance_sheet", "Balance General"),
            ("income_statement", "Estado de Resultados"),
            ("cash_flow", "Flujo de Efectivo"),
            ("equity_changes", "Cambios en el Patrimonio"),
            ("notes", "Notas"),
            ("annex", "Anexo de Estados Financieros"),
            ("management_report", "Informe de Gestión"),
            ("shareholders_list", "Nómina Administradores"),
        ]
        missing = [label for field, label in required if not getattr(self, field)]
        return {
            "complete": len(missing) == 0,
            "missing": missing,
            "deadline": self.deadline_date,
            "days_remaining": (self.deadline_date - date.today()).days
            if self.deadline_date else None,
        }

    def _l10n_ec_submit(self):
        """Marca como presentado ante SCVS."""
        self.ensure_one()
        self.write({
            "state": "submitted",
            "submission_date": fields.Date.today(),
        })
