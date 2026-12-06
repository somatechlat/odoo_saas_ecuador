# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
#
# Copyright 2026 Somatech.dev
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).

{
    "name": "Ecuador - LOPDP Protección de Datos Personales",
    "version": "18.0.1.0.0",
    "category": "Localization",
    "summary": "Consentimientos, Derechos ARCO y Retención de Datos Personales (LOPDP)",
    "description": """
Ecuador - LOPDP Protección de Datos Personales
==============================================

Cumplimiento de la Ley Orgánica de Protección de Datos Personales
(LOPDP, R.O. 459 de 26-V-2021):

* **Consentimiento** (arts. 8-9): registro del consentimiento por
  finalidad (marketing, analítica, terceros, empleo, otro), con fecha de
  otorgamiento, revocatoria, IP de origen y evidencia de cómo fue obtenido.
  El consentimiento es libre, informado, específico, inequívoco y revocable.
* **Derechos ARCO** (arts. 15-18): solicitudes de acceso, rectificación,
  cancelación u oposición con registro de atención (art. 32: respuesta en
  15 días desde la recepción).
* **Retención** (arts. 45-46): fecha de retención máxima de los datos del
  titular = última actividad + 7 años (parametrizable).

La aritmética legal vive en ``lopdp_logic.py`` (stdlib puro), compartida por
los modelos Odoo y por la suite standalone
``tests/unit/test_lopdp_standalone.py``.
    """,
    "author": "Somatech.dev, Odoo Community Association (OCA)",
    "website": "https://github.com/somatechlat/odoo_saas_ecuador",
    "license": "LGPL-3",
    "depends": [
        "base",
        "l10n_ec_base",
    ],
    "data": [
        "security/ir.model.access.csv",
        "security/lopdp_rules.xml",
        "data/lopdp_policies.xml",
        "views/lopdp_consent_views.xml",
        "views/lopdp_data_request_views.xml",
        "views/res_partner_views.xml",
    ],
    "demo": [],
    "installable": True,
    "application": False,
    "auto_install": False,
}
