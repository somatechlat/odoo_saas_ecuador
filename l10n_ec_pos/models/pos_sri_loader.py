# -*- coding: utf-8 -*-
"""
POS data-loading extensions for the SRI receipt feed (F1/F3).

Odoo 18 ships the POS data loader as `_load_pos_data_fields()` per model
(``pos.load.mixin``).  ``res.company`` and ``res.partner`` declare an
EXPLICIT field list, so the Ecuadorian fields used by the SRI receipt
(ambiente, obligadoContabilidad, tipo de identificación del comprador)
never reach the POS frontend unless they are added here.  Without this
file the receipt templates would silently print empty legal fields.

``pos.order`` and ``pos.config`` need no override: their loader list is
empty, which means "all fields", so ``l10n_ec_*`` fields already flow.
"""
from odoo import api, models


class ResCompany(models.Model):
    _inherit = "res.company"

    @api.model
    def _load_pos_data_fields(self, config_id):
        fields = super()._load_pos_data_fields(config_id)
        fields += [
            "l10n_ec_sri_environment",
            "l10n_ec_forced_accounting",
            "l10n_ec_taxpayer_type",
        ]
        return fields


class ResPartner(models.Model):
    _inherit = "res.partner"

    @api.model
    def _load_pos_data_fields(self, config_id):
        fields = super()._load_pos_data_fields(config_id)
        fields += ["l10n_ec_identifier_type"]
        return fields
