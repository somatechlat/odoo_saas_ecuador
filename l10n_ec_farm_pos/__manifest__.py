# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
#
# Copyright 2026 Somatech.dev
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).

{
    "name": "Ecuador - Farm POS (Medicinal Plants)",
    "version": "18.0.1.0.0",
    "category": "Sales/Point of Sale",
    "summary": "POS + agricultural traceability for medicinal plant farms",
    "description": """
Farm POS — Medicinal Plants (CADENA PEÑA ADRIAN RAFAEL)
======================================================

Glue module tying the SRI-compliant POS to the agricultural traceability
vertical (l10n_ec_agro) for the medicinal plant farm:

* POS config with SRI electronic invoicing ACTIVE (establecimiento 001,
  punto de emisión 001, facturación en línea).
* Payment methods mapped to SRI Tabla 01 (forma de pago).
* Farm products available in POS (ortiga, menta, manzanilla, hierba luisa,
  uña de gato).
* Agricultural profile: predio + ciclos de cultivo + lotes de producción
  + análisis de laboratorio + eventos de trazabilidad seed-to-sale.

RUC: 1713488185001 (CADENA PEÑA ADRIAN RAFAEL — cultivo de plantas
medicinales, SRI data verified 2026-12-06).

**Regulatory Compliance**: SRI 2026
    """,
    "author": "Somatech.dev",
    "website": "https://github.com/somatechlat/odoo_saas_ecuador",
    "license": "LGPL-3",
    "depends": [
        "l10n_ec_pos",
        "l10n_ec_agro",
    ],
    "data": [],
    "demo": [
        "data/farm_pos_data.xml",
    ],
    "assets": {
        "point_of_sale._assets_pos": [
            "l10n_ec_farm_pos/static/src/css/**/*",
            "l10n_ec_farm_pos/static/src/js/**/*",
            "l10n_ec_farm_pos/static/src/xml/**/*",
        ],
    },
    "installable": True,
    "application": False,
    "auto_install": False,
}
