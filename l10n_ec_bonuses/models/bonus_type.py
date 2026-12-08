# -*- coding: utf-8 -*-
"""Structured bonus type classification (Ecuador).

Every bonus/payroll concept in Ecuador falls into one of two legal classes
that drive IESS, décimo and vacation treatment:

  * **Remunerative** (constituye remuneración): counted in FULL in the IESS
    contribution base, décimo tercero/cuarto, and vacation pay.
    Legal base: LSS Art. 11 (base = full remuneration), CT Art. 95
    (remuneration = wages + variable pay), CT Art. 111, CT Art. 71.
    Examples: bonificación por producción, por desempeño, incentivos.

  * **Non-remunerative** (no constituye remuneración): EXCLUDED from the
    IESS contribution base up to the statutory monthly cap set by Acuerdos
    del Directorio del IESS.  The excess over the cap becomes remunerative.
    Legal base: LSS Art. 11 + Acuerdos del Directorio del IESS.
    Examples: bonificación de alimentación, de transporte.

The module does NOT invent the exempt caps — they are read from
``ir.config_parameter`` (production-configurable) with documented defaults,
so a change in an IESS Directorio agreement is a config change, not a code
change.
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

# ICP keys for the non-remunerative monthly exemption caps (USD).
ICP_FOOD_CAP = "l10n_ec.bonus.alimentacion_exempt_cap"
ICP_TRANSPORT_CAP = "l10n_ec.bonus.transporte_exempt_cap"


class L10nEcBonusType(models.Model):
    """Legal classification of a payroll bonus concept."""
    _name = "l10n_ec.bonus.type"
    _description = "Bonus Type (Bonificación)"
    _order = "name"

    name = fields.Char("Bonus Name", required=True)
    code = fields.Char("Code", required=True)
    active = fields.Boolean(default=True)
    company_id = fields.Many2one(
        "res.company", default=lambda self: self.env.company
    )

    category = fields.Selection(
        [
            ("production", "Bonificación por Producción"),
            ("performance", "Bonificación por Desempeño"),
            ("food", "Bonificación de Alimentación"),
            ("transport", "Bonificación de Transporte"),
            ("seniority", "Bonificación por Antigüedad"),
            ("representation", "Gastos de Representación"),
            ("other", "Otra Bonificación"),
        ],
        string="Category",
        required=True,
        default="other",
    )

    classification = fields.Selection(
        [
            ("remunerative", "Remunerativa (cuenta para IESS/décimos)"),
            ("non_remunerative", "No Remunerativa (exenta hasta tope)"),
        ],
        string="Legal Classification",
        required=True,
        default="remunerative",
        help="Determines IESS, décimo and vacation treatment.\n"
        "- Remunerativa: full amount in IESS base (LSS Art. 11).\n"
        "- No Remunerative: excluded up to the IESS Directorio cap; "
        "the excess becomes remunerative.",
    )

    # --- Derived legal treatment flags (stored for payroll reads) ---
    iess_base = fields.Boolean(
        string="In IESS Contribution Base",
        compute="_compute_legal_flags",
        store=True,
        help="LSS Art. 11: remuneration is the contribution base. "
        "Non-remunerative concepts are excluded up to the cap.",
    )
    decimos_base = fields.Boolean(
        string="In Décimo Base",
        compute="_compute_legal_flags",
        store=True,
        help="CT Art. 111: décimo tercero/cuarto over perceived "
        "remuneration. Non-remunerative concepts excluded.",
    )
    vacation_base = fields.Boolean(
        string="In Vacation Base",
        compute="_compute_legal_flags",
        store=True,
        help="CT Art. 71: vacation over everything perceived as "
        "remuneration. Non-remunerative concepts excluded.",
    )

    exempt_cap = fields.Float(
        string="Monthly Exempt Cap (USD)",
        compute="_compute_exempt_cap",
        store=True,
        help="Monthly amount excluded from IESS base for non-remunerative "
        "types. Read from ir.config_parameter; 0 for remunerative types.",
    )

    notes = fields.Text("Notes / Legal Basis")

    _sql_constraints = [
        ("code_uniq", "unique(code, company_id)",
         "El código de bonificación debe ser único por compañía."),
    ]

    @api.depends("classification")
    def _compute_legal_flags(self):
        for rec in self:
            rem = rec.classification == "remunerative"
            rec.iess_base = rem
            rec.decimos_base = rem
            rec.vacation_base = rem

    @api.depends("category", "classification")
    def _compute_exempt_cap(self):
        ICP = self.env["ir.config_parameter"].sudo()
        for rec in self:
            if rec.classification != "non_remunerative":
                rec.exempt_cap = 0.0
                continue
            if rec.category == "food":
                rec.exempt_cap = float(ICP.get_param(ICP_FOOD_CAP, "0.0"))
            elif rec.category == "transport":
                rec.exempt_cap = float(ICP.get_param(ICP_TRANSPORT_CAP, "0.0"))
            else:
                rec.exempt_cap = 0.0

    @api.constrains("classification", "category")
    def _check_non_remunerative_category(self):
        """Only food/transport (and representación) may be non-remunerative.

        Production/performance bonuses are always remuneration (LSS Art. 11,
        CT Art. 95) and cannot be reclassified as exempt.
        """
        always_remunerative = ("production", "performance", "seniority")
        for rec in self:
            if (
                rec.classification == "non_remunerative"
                and rec.category in always_remunerative
            ):
                raise ValidationError(
                    _(
                        "LSS Art. 11 / CT Art. 95: las bonificaciones de "
                        "producción, desempeño y antigüedad constituyen "
                        "siempre remuneración y no pueden clasificarse "
                        "como no remunerativas."
                    )
                )
