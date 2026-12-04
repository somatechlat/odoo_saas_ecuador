# -*- coding: utf-8 -*-
{
    "name": "Ecuador - RIMPE Regime",
    "version": "1.0",
    "category": "Accounting/Localizations",
    "summary": "Manage RIMPE (Emprendedores & Negocios Populares)",
    "description": """
        Implements the RIMPE regime (Régimen Simplificado para Emprendedores
        y Negocios Populares), previsto en los arts. 97.1 a 97.10 de la
        Ley de Régimen Tributario Interno (LRTI); normas de aplicación:
        Res. NAC-DGERCGC21-00000060. Tarifas publicadas por el SRI
        (sri.gob.ec/es/rimpe): cuota fija hasta USD 20.000 y tabla
        progresiva para Emprendedores hasta USD 300.000.
        Supports:
        - Partner Classification (Popular vs Entrepreneur) + actividades no
          sujetas al RIMPE (exclusiones del SRI)
        - Document Type 02 (Notas de Venta) logic
        - Retention codes per SRI Tabla 19 (332=0% Negocios Populares,
          343=1% Emprendedores; Res. NAC-DGERCGC26-00000009)
        - Retention Restrictions (0% for Popular; no IVA retention for
          Emprendedores paid electronically)
        - Real RIMPE tax computation (cuota fija + tabla progresiva)
    """,
    "author": "Somatech Ecuador",
    "depends": ["account", "l10n_ec_base", "l10n_ec_withholding"],
    "data": [
        "views/res_partner_views.xml",
    ],
    "installable": True,
    "license": "LGPL-3",
}
