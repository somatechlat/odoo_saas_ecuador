# -*- coding: utf-8 -*-
{
    "name": "Ecuador - Loans & IESS Extension",
    "version": "18.0.1.0.0",
    "category": "Human Resources",
    "summary": "Manage Company Loans and IESS Deductions",
    "description": """
Ecuador Loans
=============

1. **IESS Import**: Wizard to upload CSV/TXT planillas with REAL quota
   schedules — rows grouped per loan become one loan with N installments
   and the loan type is derived from the data (audit finding 11). Every
   invalid row aborts the import with its line number; nothing is
   dropped silently.
2. **Loan Management**: Track installments and status. Interest rates
   are ALWAYS explicit: a loan carries ``annual_interest_rate`` with a
   citable ``rate_source`` or an explicit interest-free declaration —
   there is no implicit or fallback rate (audit finding 12). Verified
   reference rates ship as citable data records
   (``l10n_ec.loan.rate`` — Tarifario BIESS, vigencia noviembre 2026).
3. **Payslip Integration**: Automatically deducts due installments from
   the employee's payslip.
4. **Deduction Caps (audit findings 9-10)**: enforced at the
   loan/installment level before a loan becomes active, using the SAME
   function and ``ir.config_parameter`` values as the payslip engine
   (``check_deduction_caps`` — 40% general / 33.33% bienes y créditos;
   CT art. 91). A per-month ``deduction_cap_preview`` shows the
   resulting deduction against the caps. NOTE: these percentages are
   administrative parameters, NOT articles of the Código del Trabajo —
   the previously cited "art. 119 CT" (which regulates advances on
   wages) is wrong for the caps; see docs/legal_audit_2026.md.
    """,
    "author": "Somatech.dev",
    "depends": ["l10n_ec_hr_payroll", "mail"],
    "data": [
        "security/ir.model.access.csv",
        "data/l10n_ec_loan_rate_data.xml",
        "views/loan_views.xml",
    ],
    "installable": True,
    "application": False,
    "license": "LGPL-3",
}
