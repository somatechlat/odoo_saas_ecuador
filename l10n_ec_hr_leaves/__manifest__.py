{
    "name": "Ecuador - Leave Types (Licencias y Permisos)",
    "version": "18.0.1.0.0",
    "category": "Human Resources/Ecuador",
    "summary": "Ecuadorian leave types: sick leave with IESS subsidio, "
               "unpaid leave, personal leave (CT Art. 45), maternity/paternity "
               "integration with Odoo hr.leave",
    "author": "SomaTech",
    "license": "OEEL-1",
    "depends": ["hr", "hr_holidays", "l10n_ec_hr_payroll"],
    "data": [
        "security/ir.model.access.csv",
        "data/leave_type_data.xml",
        "data/leave_cron.xml",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
}
