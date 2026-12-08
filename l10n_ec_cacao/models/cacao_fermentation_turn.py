# -*- coding: utf-8 -*-
"""Fermentation turning record — one row per turn (box/heap transfer).

The turning schedule is a documented control of the ``cac_fermentation``
stage ([S47]): first turn 24–48 h after loading, then every 2–3 days.
Each row records the measured temperature and pH at the turn — reality
as measured, judged afterwards by ``cacao_processing_rules``.

Ecuadorian base: MAGAP BPA — registro de fermentación por lote con
volteos, temperatura y pH.
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class L10nEcCacaoFermentationTurn(models.Model):
    _name = "l10n_ec.cacao.fermentation.turn"
    _description = "Cacao Fermentation Turn Record"
    _order = "turn_datetime, id"

    processing_id = fields.Many2one(
        "l10n_ec.cacao.processing", "Processing Run",
        required=True, ondelete="cascade", index=True,
    )
    turn_datetime = fields.Datetime("Turn Time", required=True)
    hours_after_load = fields.Float(
        string="Hours After Load", compute="_compute_hours",
        help="Hours from the fermentation load time (first turn: "
             "documented 24–48 h [S47]).",
    )
    temp_c = fields.Float("Temperature (°C)")
    ph = fields.Float("pH")
    notes = fields.Text("Notes")
    company_id = fields.Many2one(
        related="processing_id.company_id", store=True,
    )

    @api.depends("turn_datetime", "processing_id.fermentation_start")
    def _compute_hours(self):
        for rec in self:
            start = rec.processing_id.fermentation_start
            if start and rec.turn_datetime:
                delta = rec.turn_datetime - start
                rec.hours_after_load = delta.total_seconds() / 3600.0
            else:
                rec.hours_after_load = 0.0

    @api.constrains("ph", "temp_c")
    def _check_measurements(self):
        for rec in self:
            if rec.ph and not 0.0 <= rec.ph <= 14.0:
                raise ValidationError(_("pH must be within 0–14."))
            if rec.temp_c and rec.temp_c < 0.0:
                raise ValidationError(
                    _("Temperature cannot be negative."))
