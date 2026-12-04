# -*- coding: utf-8 -*-
{
    "name": "Ecuador - SUT Reports (MDT)",
    "version": "18.0.1.0.0",
    "category": "Human Resources/Legal",
    "summary": "Generate TXT/XML for Ministry of Labor (Salarios en Línea)",
    "description": """
Ecuador SUT Reports
===================

Generates compliance files for the **Sistema Único de Trabajo (SUT)**:

1. **Décimo Tercero (13th) Report**: CSV/TXT extract with proportional
   value per payslip (earnings ÷ 12 — KB_LABOR_SBU_DECIMOS §2.1).
2. **Décimo Cuarto (14th) Report**: CSV/TXT extract with the legal
   payment region (Costa/Galápagos = 15 marzo; Sierra/Amazonía =
   15 agosto — KB_LABOR_SBU_DECIMOS §3.1) and the deadline date.
3. **Utilidades (arts. 97-106 CT)**: 15% of the fiscal-year net profit
   AFTER the income-tax provision (CT arts. 97 + 104, Acuerdo
   MDT-2023-140) split 10% proportional to days worked + 5% by cargas
   familiares (redistributed among all workers proportionally to time
   worked when nobody has family loads — art. 97 CT). Individual share
   capped at 24 SBU (art. 97.1 CT); the excess is routed to the IESS
   régimen de prestaciones solidarias as an output line. Deadline
   guards: liquidación ≤ 31-mar, pago ≤ +15 días (art. 105 CT),
   depósito de no cobradas ≤ +30 días (art. 106 CT), registro en
   Salarios en Línea ≤ 15-abr.

Scope note: this module produces *reporting extracts* only. The legal
math lives in ``wizard/sut_utilidades_calc`` (pure python, unit-tested
standalone). It does **not** file to the MDT SUT web portal (no
electronic signature/transport here) — the generated file is uploaded
manually. IMPORTANT: the Ministerio del Trabajo publishes NO official
column layout for these extracts, so every file is labelled
"EXTRACTO INTERNO — SIN FORMATO OFICIAL MDT VIGENTE" and every row is
validated (cédula mod-10 / RUC mod-11); invalid rows abort the
generation instead of being silently dropped.
    """,
    "author": "Somatech.dev",
    "depends": ["l10n_ec_hr_payroll"],
    "data": [
        "security/ir.model.access.csv",
        "wizard/sut_report_wizard_view.xml",
    ],
    "installable": True,
    "application": False,
    "license": "LGPL-3",
}
