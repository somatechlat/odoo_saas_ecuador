# -*- coding: utf-8 -*-
"""Crop-protocol task (day-after-sowing) carrying the frozen ``stage_key``.

Each task is one planned/executed protocol step of a plot's crop process.
The ``stage_key`` (related from the frozen stage registry) is the shared
stage identity with SomaFood: the same task can be correlated 1:1 with the
process-pack stage on the SFT side.

``das`` = days after sowing/planting — the day-after-sowing anchor used by
crop protocol schedules (e.g. "replanting inspection at 3 weeks" =
das 21 of ``ban_planting_establishment``).

Ecuadorian base:
  * MAGAP — BPA: registro de labores por lote con fecha y responsable.
  * Traza de la cadena de producción (etapa -> lote -> cosecha).
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

from ..stage_keys import family_for_category


class L10nEcCropProtocolTask(models.Model):
    """One crop-protocol step of a plot (day-after-sowing schedule)."""
    _name = "l10n_ec.crop.protocol.task"
    _description = "Crop Protocol Task (Day-After-Sowing)"
    _order = "plot_id, das, sequence, id"

    name = fields.Char("Task", required=True)
    plot_id = fields.Many2one(
        "l10n_ec.crop.plot", "Plot", required=True, ondelete="cascade",
    )
    crop_id = fields.Many2one(
        related="plot_id.crop_id", store=True, string="Crop",
    )
    company_id = fields.Many2one(
        related="plot_id.company_id", store=True,
    )
    stage_id = fields.Many2one(
        "l10n_ec.crop.stage", "Stage", required=True, ondelete="restrict",
        help="Frozen stage of the shared process contract.",
    )
    stage_key = fields.Char(
        related="stage_id.stage_key", store=True, index=True,
        string="Stage Key",
        help="Frozen shared stage identity (ban_*/cof_*/cac_*) — carried on "
             "every task so both systems share stage identity.",
    )
    cte_class = fields.Selection(
        related="stage_id.cte_class", string="CTE Class",
    )
    sequence = fields.Integer(default=10)

    das = fields.Integer(
        string="Days After Sowing",
        help="Day-after-sowing anchor of the task in the crop protocol "
             "(0 = anchored to sowing/planting day itself).",
    )
    planned_date = fields.Date("Planned Date")
    date_done = fields.Date("Executed On")
    state = fields.Selection(
        [
            ("planned", "Planificada"),
            ("done", "Ejecutada"),
            ("skipped", "Omitida"),
        ],
        string="State",
        default="planned",
        required=True,
    )
    responsible_id = fields.Many2one("hr.employee", "Responsible")
    notes = fields.Text("Notes")

    @api.constrains("das")
    def _check_das(self):
        for rec in self:
            if rec.das < 0:
                raise ValidationError(
                    _("Days after sowing cannot be negative.")
                )

    @api.constrains("plot_id", "stage_id")
    def _check_stage_matches_crop(self):
        """The task's stage family must match the plot's crop family.

        ``banana``/``plantain`` share the ``ban_*`` family; plots whose crop
        category has no frozen stage family (medicinal, cannabis, …) accept
        any stage — SomaFood allows operator-declared generic packs there.
        """
        for rec in self:
            if not rec.plot_id or not rec.stage_id or not rec.crop_id:
                continue
            prefix = family_for_category(rec.crop_id.category)
            if prefix and not rec.stage_id.stage_key.startswith(prefix):
                raise ValidationError(
                    _("Stage '%s' does not belong to the crop family of "
                      "plot '%s'.")
                    % (rec.stage_id.stage_key, rec.plot_id.display_name)
                )

    @api.constrains("state", "date_done")
    def _check_done_date(self):
        for rec in self:
            if rec.state == "done" and not rec.date_done:
                raise ValidationError(
                    _("A task marked as executed needs its execution date.")
                )
