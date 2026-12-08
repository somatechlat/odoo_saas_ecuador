# -*- coding: utf-8 -*-
{
    "name": "Ecuador — Préstamos a Empleados",
    "version": "18.0.1.0.0",
    "category": "Human Resources",
    "summary": "Préstamos empleados, descuentos planilla, tope BIESS 30%",
    "description": """
Préstamos a Empleados — Ecuador (BIESS / Internos)
====================================================

Implementa la gestión de préstamos laborales:

1. Tipos de préstamo (taxonomía completa):
   - Quirografario BIESS (6.50-12.99%, máx 60 meses)
   - Hipotecario BIESS (2.99-8.74%, máx 300 meses)
   - Interno (empresa → empleado)
   - Adelanto de salario
   - Descuento por nómina

2. Reglas legales CRÍTICAS:
   - Tope de cuota BIESS: 30% del salario neto (política BIESS vigente)
   - Sistema de amortización francés (cuota fija)
   - Descuento vía planilla (no puede exceder tope legal)
   - Prioridad de descuentos: IESS → préstamos → otros

3. Tabla de amortización con:
   - Capital, interés, cuota mensual
   - Saldo insoluto
   - Validación de cuotas negativas

Base legal: LSS, Res. BIESS, Código del Trabajo Art. 107.
""",
    "author": "Somatech.dev",
    "license": "LGPL-3",
    "depends": ["hr_contract", "mail", "l10n_ec_hr_payroll"],
    "data": [
        "security/ir.model.access.csv",
        "data/employee_loans_data.xml",
        "data/employee_loans_cron.xml",
        "views/employee_loans_views.xml",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
}
