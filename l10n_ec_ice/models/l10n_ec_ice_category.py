# -*- coding: utf-8 -*-
from odoo import models, fields


class L10nEcIceCategory(models.Model):
    _name = "l10n_ec.ice.category"
    _description = "ICE Tax Category (SRI)"
    _rec_name = "name"

    code = fields.Char(
        "Internal Code",
        size=4,
        required=True,
        help="Internal reference (SRI Tabla 6 style). Verify against the "
        "SRI electronic invoice tax catalogue before using it in "
        "comprobantes electrónicos.",
    )
    name = fields.Char("Description", required=True)

    type = fields.Selection(
        [
            ("specific", "Specific Rate (Amount per Unit)"),
            ("specific_content", "Specific Rate with Content (Alcohol, Sugar)"),
            ("ad_valorem", "Ad Valorem (Percentage of Price)"),
            (
                "mixed_content",
                "Mixed (Specific with Content + Ad Valorem over Reference)",
            ),
        ],
        string="ICE Type",
        required=True,
        default="ad_valorem",
    )

    # For Specific Rates
    specific_rate = fields.Float(
        "Specific Rate ($)", digits=(12, 4), help="Dollar amount per unit/liter/gram"
    )

    # For Ad Valorem Rates
    ad_valorem_rate = fields.Float("Ad Valorem Rate (%)", digits=(12, 2))

    # For Mixed (GRUPO IV): ad valorem applies to the excess over a
    # reference value per liter of beverage (Res. NAC-DGERCGC25-00000042).
    price_threshold = fields.Float(
        "Reference Value per Unit ($)",
        digits=(12, 4),
        help="Valor de referencia por unidad (litro de bebida) bajo el cual "
        "no se liquida el componente ad valorem de la tarifa mixta. "
        "Res. NAC-DGERCGC25-00000042: USD 4,72 por litro de bebida.",
    )

    # Legal traceability (audit finding: every rate must be citable).
    ice_group = fields.Char(
        "LRTI art. 82 Group",
        help="GRUPO I..V of the LRTI art. 82 tariff table.",
    )
    resolution = fields.Char(
        "Legal Basis",
        required=True,
        help="Resolution/law that establishes this rate (e.g. Res. "
        "NAC-DGERCGC25-00000040, LRTI art. 82 GRUPO II.1).",
    )
    year = fields.Integer(
        "Fiscal Year",
        required=True,
        help="Fiscal period the rate applies to (specific rates are "
        "adjusted annually by IPC per LRTI art. 82).",
    )
    notes = fields.Text("Notes")

    active = fields.Boolean(default=True)

    _sql_constraints = [("code_uniq", "unique(code)", "The SRI Code must be unique!")]
