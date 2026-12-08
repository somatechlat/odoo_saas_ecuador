# -*- coding: utf-8 -*-
"""Coffee traceability chain (finca → beneficio → secado → tostado →
empaque → cliente).

Each record is a node in the chain.  ``mock_recall()`` traverses from a
client-facing node back to the source plot, returning the full chain
(target: < 30 minutes for a mock recall).

Ecuadorian base:
  * MAGAP — trazabilidad de lote (BPA).
  * EUDR-style — trazabilidad al lote de origen (GPS) y balance de masa.
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

STAGES = [
    ("farm", "Finca / Origen"),
    ("benefit", "Beneficio"),
    ("drying", "Secado"),
    ("roasting", "Tostado"),
    ("packing", "Empaque"),
    ("client", "Cliente"),
]


class L10nEcCoffeeTraceability(models.Model):
    _name = "l10n_ec.coffee.traceability"
    _description = "Coffee Traceability Chain"
    _order = "date desc, id desc"

    lot_id = fields.Many2one(
        "l10n_ec.coffee.lot", "Lot", required=True, ondelete="cascade",
    )
    plot_id = fields.Many2one("l10n_ec.crop.plot", "Source Plot (EUDR)")
    stage = fields.Selection(
        STAGES, string="Stage", required=True, default="farm",
    )
    date = fields.Date("Date", required=True, default=fields.Date.today)
    quantity_kg = fields.Float("Quantity (kg)", default=0.0)
    reference = fields.Char("Reference (doc / lot / invoice)")
    notes = fields.Text("Notes")

    @api.constrains("quantity_kg")
    def _check_qty(self):
        for rec in self:
            if rec.quantity_kg < 0:
                raise ValidationError(_("Quantity cannot be negative."))

    def mock_recall(self):
        """Return the full chain for this lot, ordered from source to client.

        Traverses every traceability node of the lot (finca → cliente),
        including the source plot, so a mock recall can be executed from the
        client-facing record back to the origin plot.
        """
        self.ensure_one()
        chain = self.search([("lot_id", "=", self.lot_id.id)], order="date, id")
        stage_rank = {code: i for i, (code, _l) in enumerate(STAGES)}
        ordered = sorted(chain, key=lambda r: (stage_rank.get(r.stage, 99), r.date, r.id))
        return [
            {
                "stage": node.stage,
                "date": node.date.isoformat() if node.date else None,
                "quantity_kg": node.quantity_kg,
                "plot": node.plot_id.name if node.plot_id else (
                    self.lot_id.plot_id.name if self.lot_id.plot_id else None
                ),
                "reference": node.reference,
            }
            for node in ordered
        ]
