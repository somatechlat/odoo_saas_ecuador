# -*- coding: utf-8 -*-
{
    "name": "Ecuador — Jornada de Trabajo",
    "version": "18.0.1.0.0",
    "category": "Human Resources",
    "summary": "Jornada laboral ecuatoriana (Código del Trabajo Arts. 47-55)",
    "description": """
Jornada de Trabajo — Ecuador (Código del Trabajo)
=================================================

Implementa las reglas de jornada laboral:

- Jornada máxima: 8 horas/día, 40 horas/semana (Art. 47)
- Horas suplementarias: +55% recargo (hasta 24:00) (Art. 55)
- Horas extraordinarias: +100% recargo (24:00-06:00) (Art. 55)
- Tope horas extras: 4 horas/día, 12 horas/semana (Art. 55)
- Trabajo nocturno: +25% recargo (Art. 49)
- Descanso semanal obligatorio (Art. 53)
- Jornada parcial: ≤20 horas/semana (Art. 47)

Base legal: Código del Trabajo (RO 906, 20-dic-2016 y reformas).
""",
    "author": "Somatech.dev",
    "license": "LGPL-3",
    "depends": ["hr_contract", "l10n_ec_hr_payroll"],
    "data": [
        "security/ir.model.access.csv",
        "views/work_schedule_views.xml",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
}
