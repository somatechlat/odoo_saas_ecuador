# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
#
# Copyright 2026 Somatech.dev
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).

{
    "name": "Ecuador - Payroll (IESS, Décimos, Utilidades)",
    "version": "18.0.1.0.0",
    "category": "Human Resources/Payroll",
    "summary": "Ecuadorian payroll: IESS, Décimos, Utilidades, overtime and "
    "income tax (CT 2026 / SRI 2026)",
    "description": """
Ecuadorian Payroll Localization
===============================

Payroll management for Ecuador (SBU 2026: $482):

* IESS Contributions
  - Personal: 9.45%
  - Patronal: 11.15% (base IESS) + SECAP 0.5% + IECE 0.5% = 12.15% total
* Décimo Tercero (13th Salary) - Due December 24
* Décimo Cuarto (14th Salary)
  - Costa/Galápagos: March 15
  - Sierra/Amazonía: August 15
* Fondos de Reserva (8.33%, CT arts. 196/197)
* Utilidades (15% profit sharing - April 15)
* Overtime from attendance (CT art. 55: +50% suplementaria,
  +100% extraordinaria on Sundays/holidays, +25% nocturna;
  caps 4h/day and 12h/week)
* Income Tax (Impuesto a la Renta) with cumulative YTD withholding
* Rol de pago (QWeb PDF) and Form 107 / RDEP annual report
* IESS planilla electrónica export — EXTRACTO INTERNO (PHASE D: the
  official IESS file layout is pending verification; no official-format
  claim): validated rows (cédula mod-10), full-remuneration basis
  (LSS art. 11, no ceiling) and CSV totals block

**Regulatory Compliance**: Código del Trabajo 2026, Ley de Seguridad
Social, SRI Res. NAC-DGERCGC25-00000043
    """,
    "author": "Somatech.dev, Odoo Community Association (OCA)",
    "website": "https://github.com/somatechlat/odoo_saas_ecuador",
    "license": "LGPL-3",
    # l10n_ec_base is required: it is the canonical owner of the shared
    # ir.config_parameter values this module reads (l10n_ec.sbu,
    # l10n_ec.iess_aporte_personal, l10n_ec.iess_aporte_patronal).
    # l10n_ec_income_tax owns l10n_ec.tax.table / l10n_ec.family.basket,
    # used by the cumulative income-tax withholding (M8) — without it the
    # payslip compute crashed with KeyError: 'l10n_ec.tax.table' (B1).
    # hr_attendance feeds the overtime-from-attendance engine (M7).
    "depends": ["hr", "hr_contract", "account", "l10n_ec_base",
                "l10n_ec_income_tax", "hr_attendance"],
    "data": [
        "security/ir.model.access.csv",
        "data/l10n_ec_payroll_data.xml",
        "data/l10n_ec_holiday_data.xml",
        "report/payslip_report_templates.xml",
        "report/form_107_template.xml",
        "views/hr_contract_views.xml",
        "views/l10n_ec_payslip_views.xml",
        "wizard/l10n_ec_liquidacion_wizard_views.xml",
        "wizard/l10n_ec_planilla_wizard_views.xml",
    ],
    "images": ["static/description/banner.png"],
    "installable": True,
    "application": False,
}
