# -*- coding: utf-8 -*-
"""Banana pest / disease monitoring.

Tracks scouting observations of the main banana pests and diseases in
Ecuador (Sigatoka, Moko/*Ralstonia*, nematodes) with severity and affected
area, feeding the treatment schedule.

Ecuadorian base:
  * MAGAP — BPA: monitoreo de plagas y enfermedades por lote.
  * ARCSA — manejo integrado de plagas; umbrales de aplicación.
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class L10nEcBananaPest(models.Model):
    _name = "l10n_ec.banana.pest"
    _description = "Banana Pest / Disease Monitoring"
    _order = "date desc, id desc"

    plot_id = fields.Many2one(
        "l10n_ec.crop.plot", "Plot", required=True, ondelete="cascade",
    )
    crop_id = fields.Many2one(related="plot_id.crop_id", store=True, string="Crop")
    date = fields.Date("Observation Date", required=True, default=fields.Date.today)

    pest_type = fields.Selection(
        [
            ("sigatoka", "Sigatoka (amarilla/negra)"),
            ("moko", "Moko (Ralstonia solanacearum)"),
            ("nematodes", "Nemátodos"),
            ("thrips", "Trips"),
            ("weevil", "Picudo"),
            ("other", "Otro"),
        ],
        string="Pest/Disease",
        required=True,
        default="sigatoka",
    )
    severity = fields.Selection(
        [
            ("none", "Sin presencia"),
            ("low", "Baja"),
            ("medium", "Media"),
            ("high", "Alta"),
            ("critical", "Crítica"),
        ],
        string="Severity",
        required=True,
        default="low",
    )
    affected_area_ha = fields.Float("Affected Area (ha)")
    responsible_id = fields.Many2one("hr.employee", "Scout")
    action_taken = fields.Char("Action Taken")
    notes = fields.Text("Notes")
    company_id = fields.Many2one(related="plot_id.company_id", store=True)

    @api.constrains("affected_area_ha", "plot_id")
    def _check_area(self):
        for rec in self:
            if rec.affected_area_ha < 0:
                raise ValidationError(_("The affected area cannot be negative."))
            if rec.plot_id and rec.affected_area_ha > rec.plot_id.area_ha:
                raise ValidationError(
                    _("The affected area (%s ha) cannot exceed the plot area (%s ha).")
                    % (rec.affected_area_ha, rec.plot_id.area_ha)
                )
