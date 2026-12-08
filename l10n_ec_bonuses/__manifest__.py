{
    "name": "Ecuador - Structured Bonus Types (Bonificaciones)",
    "version": "18.0.1.0.0",
    "category": "Human Resources/Ecuador",
    "summary": "Structured bonus types with remunerative vs non-remunerative "
               "classification for IESS, décimos and vacation treatment "
               "(LSS Art. 11, CT Art. 95, Acuerdos del Directorio del IESS).",
    "author": "SomaTech",
    "license": "OEEL-1",
    "depends": ["hr", "l10n_ec_hr_payroll"],
    "data": [
        "security/ir.model.access.csv",
        "data/bonus_type_data.xml",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
}
