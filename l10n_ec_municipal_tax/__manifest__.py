# -*- coding: utf-8 -*-
{
    "name": "Ecuador — Impuestos Municipales (COOTAD)",
    "version": "18.0.1.0.0",
    "category": "Accounting/Localization",
    "summary": "Impuestos municipales: predial, alcabala, ICIVI, patente (COOTAD)",
    "description": """
Impuestos Municipales — Ecuador (COOTAD)
========================================

Implementa los impuestos municipales del COOTAD:

- Impuesto predial (urbano/rural) — Arts. 493-526
  (urbano 0,025%-0,5% Art. 504; rural 0,025%-0,3% Art. 517)
- Alcabala 1% — Arts. 527-537 (Art. 535: tasa 1%; Art. 532: base = mayor
  valor entre el valor de transferencia y el avalúo catastral)
- ICIVI (vehículos) — COOTAD
- Patente municipal + anticipo — Arts. 546-551
  CRÍTICO Art. 551: la patente es requisito para autorización de
  comprobantes ante el SRI.
- 1,5 por mil sobre activos totales — Art. 491
- Descuentos/recargos pronto pago — Art. 512 (ene-jun 1ª/2ª quincena;
  recargo 10% desde julio)

Base legal: COOTAD (Código Orgánico de Organización Territorial,
Autonomía y Descentralización).
""",
    "author": "Somatech.dev",
    "license": "LGPL-3",
    "depends": ["account", "l10n_ec_base"],
    "data": [
        "security/ir.model.access.csv",
        "data/municipal_tax_data.xml",
        "views/municipal_tax_views.xml",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
}
