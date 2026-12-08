{
    "name": "Ecuador - Sales Commissions (Comisiones de Venta)",
    "version": "18.0.1.0.0",
    "category": "Sales/Ecuador",
    "summary": "Sales commission plans, tiers, targets with IESS integration. "
               "Commissions are part of remuneration for IESS, décimos, "
               "and vacation (LSS Art. 11, CT Art. 95).",
    "author": "SomaTech",
    "license": "OEEL-1",
    "depends": ["sale", "hr", "l10n_ec_hr_payroll"],
    "data": [
        "security/ir.model.access.csv",
        "data/commission_plan_data.xml",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
}
