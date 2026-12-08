# -*- coding: utf-8 -*-
"""Banana phenological growth-stage catalog.

Agronomic reference for the FertiGlobal CMP benchmark: each banana plot
walks through well-defined phenological stages (planting → vegetative →
flowering → filling → harvest).  Stages drive the treatment schedule and
the expected harvest window.

Ecuadorian base: MAGAP — Buenas Prácticas Agrícolas (BPA) require recording
the crop stage per plot for traceability and residue-interval control.
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class L10nEcBananaGrowthStage(models.Model):
    _name = "l10n_ec.banana.growth.stage"
    _description = "Banana Phenological Growth Stage"
    _order = "sequence, id"

    name = fields.Char("Stage Name", required=True)
    code = fields.Char("Code", required=True)
    sequence = fields.Integer(default=10)
    days_from_planting = fields.Integer(
        string="Days From Planting",
        help="Typical days from planting to reach this stage.",
    )
    duration_days = fields.Integer(
        string="Stage Duration (days)",
        help="Typical length of this stage.",
    )
    description = fields.Text("Description")

    _sql_constraints = [
        ("code_uniq", "unique(code)", "The growth-stage code must be unique."),
    ]

    @api.constrains("days_from_planting", "duration_days")
    def _check_positive(self):
        for rec in self:
            if rec.days_from_planting < 0:
                raise ValidationError(_("Days from planting cannot be negative."))
            if rec.duration_days < 0:
                raise ValidationError(_("Stage duration cannot be negative."))
