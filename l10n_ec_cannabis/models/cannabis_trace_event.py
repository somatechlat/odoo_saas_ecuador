# -*- coding: utf-8 -*-
"""Seed-to-sale traceability event — Acuerdo Ministerial 003-2025.

The regulation covers the whole chain (art. 1): "importación, siembra,
cultivo, cosecha, postcosecha, almacenamiento, transporte, procesamiento
primario, comercialización y exportación de cannabis no psicoactivo y
cáñamo industrial".  Each movement must leave a record: this model is one
link of that chain of custody.

The mandatory stage list (``TRACE_STAGES``) and the completeness arithmetic
live in ``cannabis_rules.py`` — single source of truth.
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

from ..cannabis_rules import (
    TRACE_STAGES,
    missing_trace_stages,
    traceability_complete,
)

STAGE_LABELS = {
    "semilla": "Semilla / Material Vegetal",
    "siembra": "Siembra",
    "cultivo": "Cultivo",
    "cosecha": "Cosecha",
    "postcosecha": "Postcosecha",
    "procesamiento": "Procesamiento Primario",
    "almacenamiento": "Almacenamiento",
    "venta": "Venta / Comercialización",
}


class L10nEcCannabisTraceEvent(models.Model):
    """One link in the seed-to-sale chain of custody."""
    _name = "l10n_ec.cannabis.trace.event"
    _description = "Cannabis Seed-to-Sale Trace Event"
    _order = "date, id"

    name = fields.Char("Event Ref.", required=True)
    stage = fields.Selection(
        [(s, STAGE_LABELS[s]) for s in TRACE_STAGES],
        string="Chain Stage",
        required=True,
    )
    date = fields.Date("Date", required=True, default=fields.Date.today)
    lot_code = fields.Char(
        string="Lot Code", required=True, index=True,
        help="Trace lot identifier carried across the whole chain.",
    )

    plot_id = fields.Many2one(
        "l10n_ec.crop.plot", "Plot (Predio)", ondelete="restrict",
    )
    license_id = fields.Many2one(
        "l10n_ec.cannabis.license", "MAG License",
    )
    company_id = fields.Many2one(related="plot_id.company_id", store=True)

    quantity_kg = fields.Float("Quantity (kg)")
    partner_id = fields.Many2one(
        "res.partner", "Counterparty",
        help="Supplier, carrier, processor or buyer involved in this link.",
    )
    origin_doc = fields.Char(
        "Source Document",
        help="Reference of the supporting document (remisión, factura, "
             "guía, DDS, etc.).",
    )
    notes = fields.Text("Notes")

    @api.constrains("quantity_kg")
    def _check_quantity(self):
        for rec in self:
            if rec.quantity_kg < 0:
                raise ValidationError(
                    _("The quantity cannot be negative.")
                )

    # --- Chain-of-custody helpers -----------------------------------------
    @api.model
    def lot_stages(self, lot_code):
        """Return the set of chain stages recorded for ``lot_code``."""
        events = self.search([("lot_code", "=", lot_code)])
        return {e.stage for e in events}

    @api.model
    def lot_missing_stages(self, lot_code):
        """Mandatory stages not yet recorded for ``lot_code``."""
        return missing_trace_stages(self.lot_stages(lot_code))

    @api.model
    def lot_traceability_complete(self, lot_code):
        """True iff the seed-to-sale chain is legally complete (AM 003)."""
        return traceability_complete(self.lot_stages(lot_code))
