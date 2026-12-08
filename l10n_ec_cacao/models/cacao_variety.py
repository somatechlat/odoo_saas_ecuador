# -*- coding: utf-8 -*-
"""Cacao variety catalog.

Reference data for cacao varieties grown in Ecuador (CCN-51, Nacional,
Trinitario, hybrids) and the propagation method (seed vs. graft), which
drives the productive-age threshold.

Ecuadorian base: MAGAP — Registro de Productor Agropecuario, BPA; INIAP —
material vegetal certificado.
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class L10nEcCacaoVariety(models.Model):
    _name = "l10n_ec.cacao.variety"
    _description = "Cacao Variety"
    _order = "name"

    name = fields.Char("Variety", required=True)
    code = fields.Char("Code", required=True)
    propagation = fields.Selection(
        [
            ("seed", "Semilla"),
            ("graft", "Injerto"),
        ],
        string="Propagation",
        required=True,
        default="seed",
    )
    productive_years = fields.Float(
        string="Years to Productive",
        default=3.0,
        help="Years from planting until the tree is productive "
        "(3 for seed, 2 for graft).",
    )
    description = fields.Text("Description")

    _sql_constraints = [
        ("code_uniq", "unique(code)", "The variety code must be unique."),
    ]

    @api.constrains("productive_years")
    def _check_years(self):
        for rec in self:
            if rec.productive_years < 0:
                raise ValidationError(_("Years to productive cannot be negative."))
