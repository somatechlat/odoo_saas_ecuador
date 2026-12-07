# -*- coding: utf-8 -*-
{
    "name": "Ecuador — IESS Servicios Complementarios",
    "version": "18.0.1.0.0",
    "category": "Human Resources",
    "summary": "IESS avisos afiliatorios, Seguro Social Campesino, montepío (LSS)",
    "description": """
IESS Servicios Complementarios — Ecuador (LSS)
==============================================

Implementa los servicios complementarios del IESS:

1. Avisos de entrada/salida afiliatorios (IESS en línea):
   - Alta de afiliado al ingresar
   - Baja de afiliado al salir
   - Plazo legal: 15 días (LSS)

2. Seguro Social Campesino (LSS Arts. 128-138):
   - Aportación diferenciada 2-3% del salario mínimo
   - Jubilación vejez/invalidez
   - Viudez/orfandad
   - Auxilio de funerales
   CRÍTICO para vertical agro/plantas medicinales

3. Seguro de Montepío (LSS Art. 15):
   - Viudez/orfandad
   - Aportación del beneficiario

4. Aportes voluntarios (LSS Arts. 152-154):
   - Afiliación voluntaria
   - Tope 300-600% SBU

Base legal: Ley de Seguridad Social (LSS), Res. C.D. IESS.
""",
    "author": "Somatech.dev",
    "license": "LGPL-3",
    "depends": ["hr_contract", "l10n_ec_hr_payroll"],
    "data": [
        "security/ir.model.access.csv",
        "data/iess_complement_data.xml",
        "views/iess_complement_views.xml",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
}
