{
    "name": "Ecuador - External Bank & BIESS Loans (Préstamos Bancarios y BIESS)",
    "version": "18.0.1.0.0",
    "category": "Human Resources/Ecuador",
    "summary": "External bank loans and BIESS loans repaid via payroll deduction. "
               "Enforces the 30% net-salary quota cap (BIESS Manual de Crédito) "
               "and CT Art. 107/91 deduction limits.",
    "author": "SomaTech",
    "license": "OEEL-1",
    "depends": ["hr", "l10n_ec_hr_payroll"],
    "data": [
        "security/ir.model.access.csv",
        "data/bank_loan_data.xml",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
}
