# -*- coding: utf-8 -*-
from odoo import models, fields, api
from odoo.exceptions import UserError
from odoo import _

# ============================================================================
# SRI IVA RETENTION BUCKETS — pure legal logic.
#
# Source: Resolución NAC-DGERCGC20-00000061 (RO 473, 29-sep-2020) and its
# reforms (NAC-DGERCGC21-00000037, NAC-DGERCGC23-00000026), still in force
# in 2026 (the March-2026 reform only touched Impuesto a la Renta).
#
# The percentage depends on the CLASS OF WITHHOLDING AGENT and the NATURE OF
# THE OPERATION (document/object type) — never on any RUC digit. There is no
# "4th digit of the RUC" rule anywhere in SRI withholding law; the SRI
# classifies taxpayers by registry status (contribuyente especial, RIMPE,
# exportador habitual, régimen general), so this module keys on
# res.partner.l10n_ec_taxpayer_type instead.
#
# Selection order (Art. 11 > Art. 5 > Art. 3):
#   1. Exportador habitual (agent): 100% on EVERYTHING (Art. 11).
#   2. Absolute-100% operations (Art. 3.c-d): honorarios profesionales,
#      liquidación de compra, importación de servicios, combustibles and
#      arrendamiento to parties NOT obligated to keep accounting (Art. 3.b).
#   3. Arrendamiento to a party obligated to keep accounting: 70% (Art. 3.b).
#   4. Contratos de construcción: 30% ALWAYS (general and between specials).
#   5. Between CONTRIBUTUYENTES ESPECIALES (agent special -> seller special):
#      10% bienes (Art. 5.a) / 20% servicios y consultoría (Art. 5.b).
#   6. General scale: 30% bienes (Art. 3.a) / 70% servicios y consultoría.
#
# Formulario 104 casilleros: 721=10%, 723=20%, 725=30%, 727=50% (only the
# cases expressly provided by rule), 729=70%, 731=100%.
#
# MIRROR CONTRACT: this function MUST return the same
# (percentage, casillero) as mcp_server/rules.py:iva_retention_bucket.
# The regulator test (tests/regulatory/test_sri_2026_rules.py) pins both.
# ============================================================================

IVA_CASILLERO = {10: "721", 20: "723", 30: "725", 50: "727", 70: "729", 100: "731"}

IVA_ABSOLUTE_100 = (
    "honorarios",
    "liquidacion_compra",
    "importacion_servicios",
    "combustibles",
)

# Product activity -> legal category used by the bucket.
ACTIVITY_TO_CATEGORY = {
    "goods": "bienes",
    "services": "servicios",
    "professional": "honorarios",
    "transport": "servicios",
    "liquidacion": "liquidacion_compra",
    "arrendamiento": "arrendamiento",
    "construccion": "construccion",
    "consultoria": "consultoria",
    "importacion_servicios": "importacion_servicios",
    "combustibles": "combustibles",
}


def iva_retention_bucket(
    category="bienes",
    agent_especial=False,
    counterparty_especial=False,
    counterparty_obligated=False,
    is_exportador=False,
):
    """Return (percentage, F104 casillero) of the IVA retention.

    Pure mirror of mcp_server/rules.py:iva_retention_bucket (identical
    numbers and identical selection order; see the header).
    """
    cat = (category or "bienes").strip().lower()

    # 1) Exportador habitual (agent) -> 100% ALWAYS (Art. 11).
    if is_exportador:
        return 100.0, IVA_CASILLERO[100]

    # 2) Absolute-100% operations (Art. 3.c-d) and arrendamiento to a party
    #    not obligated to keep accounting (Art. 3.b).
    if cat in IVA_ABSOLUTE_100 or (cat == "arrendamiento" and not counterparty_obligated):
        return 100.0, IVA_CASILLERO[100]

    # 3) Arrendamiento to a party obligated to keep accounting -> 70%.
    if cat == "arrendamiento":
        return 70.0, IVA_CASILLERO[70]

    # 4) Contratos de construcción -> 30% ALWAYS.
    if cat == "construccion":
        return 30.0, IVA_CASILLERO[30]

    # 5) Between contribuyentes especiales (Art. 5).
    if agent_especial and counterparty_especial:
        if cat == "bienes":
            return 10.0, IVA_CASILLERO[10]
        return 20.0, IVA_CASILLERO[20]

    # 6) General scale (Art. 3.a-b).
    if cat == "bienes":
        return 30.0, IVA_CASILLERO[30]
    return 70.0, IVA_CASILLERO[70]


class L10nEcRetentionTariff(models.Model):
    """Default SRI withholding code per (tax type, nature of the line).

    The table covers the GENERAL case. Two agent-class situations override
    it (they cannot be expressed as static rows) and are computed from
    res.partner.l10n_ec_taxpayer_type via iva_retention_bucket:

      * exportador habitual agent  -> 731 (100%) on everything;
      * contribuyente especial agent buying from a contribuyente especial
        -> 721 (10%) bienes / 723 (20%) servicios y consultoría.
    """

    _name = "l10n_ec.retention.tariff"
    _description = "SRI Withholding Tariff (per document nature)"
    _order = "sequence, id"

    sequence = fields.Integer(default=10)
    tax_type = fields.Selection(
        [("renta", "Impuesto a la Renta (Tabla 19)"), ("iva", "IVA (Tabla 21)")],
        required=True,
    )
    activity = fields.Selection(
        [
            ("goods", "Bienes (goods)"),
            ("services", "Servicios (services)"),
            ("professional", "Honorarios profesionales"),
            ("transport", "Transporte"),
            ("liquidacion", "Liquidación de compra"),
            ("arrendamiento", "Arrendamiento de bienes"),
            ("construccion", "Contratos de construcción"),
            ("consultoria", "Consultoría"),
            ("importacion_servicios", "Importación de servicios"),
            ("combustibles", "Combustibles"),
        ],
        required=True,
    )
    withholding_tax_id = fields.Many2one(
        "l10n_ec.withholding.tax",
        string="SRI Withholding Code",
        required=True,
    )

    # ------------------------------------------------------------------
    # Resolution
    # ------------------------------------------------------------------
    @api.model
    def resolve(self, tax_type, activity, partner):
        """Return the l10n_ec.withholding.tax for ``(tax_type, activity)``.

        ``partner`` is the vendor (counterparty). Agent-class overrides
        (exportador habitual, contribuyente especial) are computed from the
        company and the vendor; otherwise the table row applies.
        """
        row = self.search(
            [("tax_type", "=", tax_type), ("activity", "=", activity)], limit=1
        )
        if tax_type != "iva":
            return row.withholding_tax_id

        # IVA: agent-class situations override the table (they depend on the
        # company's and the vendor's registry class, which rows keyed by
        # activity cannot express). The table row is the GENERAL scale and
        # tests/regulatory/test_sri_2026_rules.py pins
        # row == iva_retention_bucket(category) so both can never drift.
        company_partner = self.env.company.partner_id
        category = ACTIVITY_TO_CATEGORY.get(activity, "bienes")
        actual = iva_retention_bucket(
            category=category,
            agent_especial=company_partner.l10n_ec_taxpayer_type == "special",
            counterparty_especial=bool(partner)
            and partner.l10n_ec_taxpayer_type == "special",
            counterparty_obligated=bool(partner)
            and partner.l10n_ec_obligated_accounting,
            is_exportador=company_partner.l10n_ec_taxpayer_type == "exporter",
        )
        general = iva_retention_bucket(category)
        if actual == general:
            return row.withholding_tax_id
        tax = self.env["l10n_ec.withholding.tax"].search(
            [("type", "=", "iva"), ("code", "=", actual[1])], limit=1
        )
        if not tax:
            raise UserError(
                _("IVA withholding code %s is not configured.") % actual[1]
            )
        return tax
