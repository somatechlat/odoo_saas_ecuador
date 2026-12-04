# -*- coding: utf-8 -*-
"""Reference interest-rate table (audit finding 12).

Verified per-type rates shipped as CITABLE data records — never as silent
code fallbacks. Source: **Tarifario BIESS, vigencia noviembre 2026**
(Banco del IESS, biess.fin.ec — Ley de Transparencia, tarifario
2026/tarifario/TARIFARIO_noviembre-2026.pdf). Rates are nominal annual
and are readjusted every 180 days per the same tarifario.

These records are a REFERENCE: a loan must carry its own explicit
``annual_interest_rate`` (or an explicit interest-free declaration).
Nothing is auto-filled from this table without the user's action.
"""
from odoo import models, fields


class L10nEcLoanRate(models.Model):
    _name = "l10n_ec.loan.rate"
    _description = "Reference Loan Interest Rate (citable)"
    _order = "loan_type, term_from"

    name = fields.Char("Reference", required=True)
    loan_type = fields.Selection(
        [
            ("iess_qui", "IESS Quirografario"),
            ("iess_hip", "IESS Hipotecario"),
            ("company", "Company Advance/Loan"),
        ],
        string="Type",
        required=True,
    )
    product_line = fields.Char(
        "Product Line",
        help="BIESS product line (e.g. Quirografario, Vivienda Premier "
        "Credicasa, Vivienda Terminada, Terreno para Vivienda).",
    )
    term_from = fields.Integer("Term From (months)")
    term_to = fields.Integer("Term To (months)")
    annual_rate = fields.Float(
        "Annual Nominal Rate (%)", digits=(6, 2), required=True
    )
    annual_rate_max = fields.Float(
        "Annual Nominal Rate Max (%)",
        digits=(6, 2),
        help="When the published rate is a RANGE by approved amount, this "
        "is the upper bound; 0 means the rate is exact.",
    )
    source = fields.Char(
        "Legal/Source Citation",
        required=True,
        help="Citable source of the rate (e.g. 'Tarifario BIESS, "
        "vigencia noviembre 2026').",
    )
    notes = fields.Text("Notes")
    active = fields.Boolean(default=True)

    def rate_display(self):
        self.ensure_one()
        if self.annual_rate_max and self.annual_rate_max > self.annual_rate:
            return "%s%%–%s%%" % (self.annual_rate, self.annual_rate_max)
        return "%s%%" % self.annual_rate
