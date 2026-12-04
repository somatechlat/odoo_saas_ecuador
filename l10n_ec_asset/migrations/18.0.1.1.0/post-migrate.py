# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
#
# Copyright 2026 Somatech.dev
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).

"""Migrate legacy asset categories to the only implemented method.

The selection value for the never-implemented decreasing-balance method was
removed from ``l10n_ec.asset.category.depreciation_method`` (it silently
behaved as straight line).  Rows still holding that value are mapped to
``linear`` here so no legacy data is silently broken after the upgrade.

Runs on module upgrade 18.0.1.0.0 -> 18.0.1.1.0 (post stage).
"""

import logging

_logger = logging.getLogger(__name__)

LEGACY_VALUE = "degressive"


def migrate(cr, version):
    if not version:
        return
    cr.execute(
        "SELECT 1 FROM information_schema.columns "
        " WHERE table_name = 'l10n_ec_asset_category' "
        "   AND column_name = 'depreciation_method'"
    )
    if not cr.fetchone():
        return
    cr.execute(
        "UPDATE l10n_ec_asset_category"
        "   SET depreciation_method = 'linear'"
        " WHERE depreciation_method = %s",
        (LEGACY_VALUE,),
    )
    if cr.rowcount:
        _logger.warning(
            "l10n_ec_asset: migrated %s categorías from el método no "
            "implementado (%s) a 'linear' (línea recta).",
            cr.rowcount, LEGACY_VALUE,
        )
