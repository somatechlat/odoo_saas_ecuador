# -*- coding: utf-8 -*-
"""Pure-python loan deduction cap checks (std. lib only).

Shared by ``l10n_ec_loans/models/loan.py`` and the standalone unit tests.
It delegates ALL cap math to
``l10n_ec_hr_payroll.models.l10n_ec_payroll_calc.check_deduction_caps`` so
the loan-level check and the payslip-level check
(``l10n_ec_hr_payroll/models/l10n_ec_payslip.py::_deduction_limit_error``)
use literally the same function and the same ``ir.config_parameter``
values (``l10n_ec.tope_descuento_porcentaje`` / ``l10n_ec.tope_descuento_decreto``).
No cap constant is duplicated here.

Legal basis (verified 2026-12-04 — see docs/legal_audit_2026.md, row
"Topes de descuento"):

* **CT art. 91** — la remuneración es inembargable, excepto pensiones
  alimenticias (derecho preferente: se descuentan primero y no consumen
  el tope). This is the real, verifiable norm behind the caps.
* **40% general** — administrative parameter
  ``l10n_ec.tope_descuento_porcentaje`` (default 40). Its origin is the
  payroll-discount policy (BIESS/IESS credit practice: "cuota máxima de
  haberes líquidos" / capacidad de endeudamiento), NOT an article of the
  Código del Trabajo. Do not cite a statute for it.
* **33.33% bienes/créditos** — administrative parameter
  ``l10n_ec.tope_descuento_decreto`` (default 33.33). The decree that
  fixes this figure was NOT located in the 2026 legal review. It is kept
  as a configurable limit and must not be attributed to any article.
* **"art. 119 CT" is a WRONG citation** that older notes used for these
  caps: art. 119 CT regulates advances on wages, not deduction caps.
  Never cite it for the 40% / 33.33% limits.
"""
try:  # Odoo runtime
    from odoo.addons.l10n_ec_hr_payroll.models import (
        l10n_ec_payroll_calc as calc,
    )
except ImportError:  # standalone (tests / tooling): same pattern as
    # tests/unit/test_payroll_calc_standalone.py
    import l10n_ec_payroll_calc as calc


# The only authoritative source of the cap percentages is the
# ir.config_parameter set loaded by l10n_ec_hr_payroll (read-only for this
# module). Callers must pass the parameter values explicitly.
CAP_PARAM_GENERAL = "l10n_ec.tope_descuento_porcentaje"
CAP_PARAM_CREDIT = "l10n_ec.tope_descuento_decreto"


def monthly_installment_profile(installments):
    """Group installment amounts by (year, month).

    ``installments``: iterable of ``(date_due, amount)`` tuples.
    Returns ``{(year, month): total_amount}`` sorted by month.
    """
    profile = {}
    for date_due, amount in installments:
        key = (int(date_due.year), int(date_due.month))
        profile[key] = profile.get(key, 0.0) + float(amount)
    return dict(sorted(profile.items()))


def check_cap_scenarios(scenarios, cap_pct, decreto_pct):
    """Run ``check_deduction_caps`` for every month scenario.

    ``scenarios``: iterable of dicts with keys::

        label                human month label, e.g. "03/2027"
        liquid_salary        salario liquido = income - IESS personal - IR
        non_credit_deductions IESS personal + income tax of the month
        credit_deductions    loan/advance installments due that month
        priority_deductions  pensiones alimenticias (exempt, paid first)

    Returns the list of violations (empty = compliant). The formula is
    identical to ``l10n_ec_payslip._deduction_limit_error``:
    ``total_deductions = non_credit_deductions + credit_deductions``.
    """
    violations = []
    for scenario in scenarios:
        credit = float(scenario.get("credit_deductions") or 0.0)
        total = float(scenario.get("non_credit_deductions") or 0.0) + credit
        month_violations = calc.check_deduction_caps(
            float(scenario.get("liquid_salary") or 0.0),
            total,
            credit,
            cap_pct=cap_pct,
            decreto_pct=decreto_pct,
            priority_deductions=float(scenario.get("priority_deductions") or 0.0),
        )
        label = scenario.get("label") or ""
        violations.extend("%s — %s" % (label, v) for v in month_violations)
    return violations
