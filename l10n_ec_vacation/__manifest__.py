# -*- coding: utf-8 -*-
{
    "name": "Ecuador - Vacation Ledger (Art. 69)",
    "version": "18.0.1.1.0",
    "category": "Human Resources",
    "summary": "Statutory Vacation Accrual (15 days + Seniority Bonus)",
    "description": """
Ecuador Vacation Ledger
=======================

Implements **Código del Trabajo Arts. 69, 71, 72, 73, 74 and 75**:
1. **Base Accrual**: 15 days per year (1.25 days per month).
2. **Seniority Bonus**: From year 6 onwards, +1 day per year (capped at +15).
3. **Ledger System**: Tracks Earned (Gozadas) vs Taken vs Paid (Liquidated),
   with idempotent monthly accruals (one per contract and month).
4. **Fraccionamiento / programación (arts. 72-73)**: vacation enjoyed in
   fractions, cash compensation only at termination (art. 72), and the
   3-month employer notice for the vacation period (art. 73) enforced on
   the contract.
5. **Aging (arts. 74-75)**: accumulation capped at 3 periods — further
   accrual is blocked (with warning) while un-enjoyed days older than 3
   years exist; aged days paid at termination carry the art. 74 100%
   surcharge (computed by the liquidación wizard).
6. **Pago anticipado (art. 69)**: the vacation remuneration may be
   advanced to the worker when the enjoyment fraction starts
   (``days_paid_advance``), settled when the fraction actually starts.

This module is distinct from standard Odoo Time Off to ensure strict compliance with the "1.25 rule" regardless of work schedule quirks.
    """,
    "author": "Somatech.dev",
    "depends": ["l10n_ec_hr_payroll"],
    "data": [
        "security/ir.model.access.csv",
        "views/hr_contract_views.xml",
        "views/vacation_ledger_views.xml",
    ],
    "installable": True,
    "application": False,
    "license": "LGPL-3",
}
