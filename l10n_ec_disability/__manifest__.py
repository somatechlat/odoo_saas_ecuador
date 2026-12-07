# -*- coding: utf-8 -*-
{
    "name": "Ecuador — Discapacidad Laboral (Cuota 4%)",
    "version": "18.0.1.0.0",
    "category": "Human Resources",
    "summary": "Cuota laboral 4% discapacidad (Ley Org. Personas con Discapacidad Art. 52)",
    "description": """
Cuota Laboral de Discapacidad — Ecuador (Ley Orgánica de las Personas con Discapacidad)
=======================================================================================

Ley Orgánica de las Personas con Discapacidad (RO 73-4S, 03-VII-2025;
reforma RO 85-4S, 21-VII-2025):

- Art. 52: cuota 4% de personas con discapacidad en empleadores con ≥25 trabajadores
- Art. 53: sustitutas (tope 25% de la cuota)
- Art. 54: deducción del 150% adicional en base de IR por inclusión laboral
- Art. 81: exoneración de IR hasta doble fracción básica gravada con tarifa cero
- Art. 82: reintegro de IVA (≤90 días, base ≤2 SBU mensual)
- Art. 83: 50% exención de impuesto predial

Base legal: Ley Orgánica de las Personas con Discapacidad (RO 73-4S,
03-VII-2025), reforma RO 85-4S, 21-VII-2025.
""",
    "author": "Somatech.dev",
    "license": "LGPL-3",
    "depends": ["hr_contract", "l10n_ec_hr_payroll"],
    "data": [
        "security/ir.model.access.csv",
        "data/disability_data.xml",
        "views/disability_views.xml",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
}
