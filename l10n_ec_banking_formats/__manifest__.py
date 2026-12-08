# -*- coding: utf-8 -*-
{
    "name": "Ecuador — Formatos Bancarios",
    "version": "18.0.1.0.0",
    "category": "Accounting/Localization",
    "summary": "Generación de archivos de pago para bancos ecuatorianos",
    "description": """
Formatos Bancarios Ecuatorianos
================================

Generación de archivos de pago para los principales bancos:

1. Bancos soportados:
   - Banco Pichincha (formato PICH)
   - Banco Guayaquil (formato GUAY)
   - Produbanco (formato PROD)
   - Banco del Pacífico (formato PACI)
   - Banco Internacional (formato BINT)
   - Coop. JEP (formato COOP)

2. Tipos de pago:
   - Proveedores (transferencias)
   - Planilla (rol de pagos)
   - Impuestos (SRI)
   - IESS (aportes)

3. Formatos:
   - TXT delimitado (pipes, comas, posiciones fijas)
   - Validación de RUC/cédula
   - Control de totales y checksum

Base legal: Res. BCU, convenios bancarios.
""",
    "author": "Somatech.dev",
    "license": "LGPL-3",
    "depends": ["account", "mail", "l10n_ec_base", "l10n_ec_sut"],
    "data": [
        "security/ir.model.access.csv",
        "data/banking_formats_data.xml",
        "data/banking_formats_cron.xml",
        "views/banking_formats_views.xml",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
}
