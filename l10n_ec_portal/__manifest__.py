# -*- coding: utf-8 -*-
{
    "name": "Ecuador - Employee Portal (Self-Service)",
    "version": "18.0.1.0.0",
    "category": "Human Resources",
    "summary": "Payslips and Loans for Employees in Website Portal",
    "description": """
Ecuador Employee Portal
=======================

**The PacERP Killer Feature.**

Allows employees to log in (website user) and:

1. View and Download their **Payslips (Rol de Pagos)**, including the
   PDF report (Rol de Pagos) with earnings, deductions and net pay.
2. View their **Loans** status and installment plan in a detail page.

Ownership enforced: each employee only sees their own payslips and loans
(record rules + controller checks).

Surpasses competitor "Ease of Use" by eliminating HR email requests.
    """,
    "author": "Somatech.dev",
    "depends": [
        "portal",
        "l10n_ec_hr_payroll",
        "l10n_ec_loans",
    ],
    "data": [
        "security/ir.model.access.csv",
        "security/portal_rules.xml",
        "report/payslip_report.xml",
        "views/portal_templates.xml",
    ],
    "installable": True,
    "license": "LGPL-3",
}
