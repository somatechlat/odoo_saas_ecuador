# -*- coding: utf-8 -*-
{
    "name": "Ecuador — Capacitación Laboral",
    "version": "18.0.1.0.0",
    "category": "Human Resources",
    "summary": "Capacitación laboral obligatoria (CT Art. 42.2 + Ley Igualdad Salarial)",
    "description": """
Capacitación Laboral Obligatoria — Ecuador
==========================================

Implementa las obligaciones de capacitación del empleador:

1. CT Art. 42.2 (RO S-38, 14-V-2025):
   - Mínimo 10 horas anuales de capacitación por trabajador
   - Notificar inicio/fin al ente rector (MDT)
   - Someterse a inspección
   - Sanción: USD 10-20 diarios (Art. 42.4 CT)

2. Ley Orgánica para la Igualdad Salarial (RO 481, 19-I-2024) + AM MDT-2025-006:
   - 40 horas anuales de capacitación en igualdad salarial
   - Sensibilización en igualdad
   - Reporte anual en enero al MDT-SUT (primer reporte hasta 30-nov-2026)

Base legal: Código del Trabajo Art. 42, Ley Orgánica para la Igualdad
Salarial entre Mujeres y Hombres (RO 481), AM MDT-2025-006.
""",
    "author": "Somatech.dev",
    "license": "LGPL-3",
    "depends": ["hr_contract", "l10n_ec_hr_payroll"],
    "data": [
        "security/ir.model.access.csv",
        "data/training_data.xml",
        "views/training_views.xml",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
}
