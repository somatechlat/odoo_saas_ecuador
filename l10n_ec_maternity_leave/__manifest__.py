# -*- coding: utf-8 -*-
{
    "name": "Ecuador — Licencias de Maternidad y Paternidad",
    "version": "18.0.1.0.0",
    "category": "Human Resources",
    "summary": "Licencias maternidad/paternidad y protección contra despido (Código del Trabajo Arts. 152-155)",
    "description": """
Licencias de Maternidad y Paternidad — Ecuador (Código del Trabajo)
==================================================================

Implementa las licencias y protecciones laborales:

- Licencia materna: 12 semanas (84 días) — 2 semanas pre-parto + 10 post-parto (Art. 152)
- Licencia paterna: 10 días hábiles consecutivos (Art. 153)
- Ampliación por enfermedad: hasta 5 meses adicionales (Art. 154)
- Protección contra despido: desde inicio embarazo hasta 12 meses post-nacimiento
  (Art. 155) — sin justa causa = despido intempestivo con indemnización triple
- Licencia por adopción: 8 semanas (Art. 152.3)
- Madre adolescente: régimen especial (Art. 152)

Base legal: Código del Trabajo (RO 906, 20-dic-2016 y reformas).
""",
    "author": "Somatech.dev",
    "license": "LGPL-3",
    "depends": ["hr_contract", "l10n_ec_hr_payroll"],
    "data": [
        "security/ir.model.access.csv",
        "views/maternity_leave_views.xml",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
}
