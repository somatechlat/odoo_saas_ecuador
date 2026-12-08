# -*- coding: utf-8 -*-
"""Amortización francesa (cuota fija) — cálculo puro, solo stdlib.

Compartido por ``l10n_ec_employee_loans/models/employee_loan.py`` y las
pruebas unitarias independientes (mismo patrón que
``l10n_ec_hr_payroll/models/l10n_ec_payroll_calc.py``).

Sistema francés: cuota = P × [r(1+r)^n] / [(1+r)^n - 1], con r la tasa
mensual (tasa anual / 12) y n el número de cuotas.  Con tasa cero la
cuota es P / n.

Redondeo (invariante contable): cada fila se registra a 2 decimales y el
saldo insoluto se arrastra YA redondeado, de modo que la suma de los
capitales sea exactamente el principal.  La última cuota absorbe el
residuo de redondeo: su capital es el saldo insoluto previo y el saldo
final queda en 0.00.
"""


def french_monthly_payment(principal, annual_rate_pct, term_months):
    """Cuota fija mensual del sistema francés (sin redondear)."""
    principal = float(principal)
    annual_rate_pct = float(annual_rate_pct)
    term_months = int(term_months)
    if principal <= 0:
        raise ValueError("El principal debe ser positivo: %r" % (principal,))
    if term_months <= 0:
        raise ValueError("El plazo debe ser positivo: %r" % (term_months,))
    if annual_rate_pct < 0:
        raise ValueError(
            "La tasa no puede ser negativa: %r" % (annual_rate_pct,)
        )
    r = annual_rate_pct / 100.0 / 12.0
    if r == 0:
        return principal / term_months
    factor = (1 + r) ** term_months
    return principal * (r * factor) / (factor - 1)


def amortization_rows(principal, annual_rate_pct, term_months):
    """Tabla de amortización: lista de dicts con claves

    ``sequence``, ``capital_amount``, ``interest_amount``,
    ``total_payment`` y ``remaining_balance`` (todas a 2 decimales).

    Invariantes:

    * ``sum(capital_amount) == round(principal, 2)`` exactamente.
    * la última fila absorbe el residuo: su capital es el saldo previo
      redondeado y ``remaining_balance == 0.0``.
    * cada fila cumple ``total_payment == capital_amount +
      interest_amount``.
    """
    principal = round(float(principal), 2)
    annual_rate_pct = float(annual_rate_pct)
    term_months = int(term_months)
    if principal <= 0:
        raise ValueError("El principal debe ser positivo: %r" % (principal,))
    if term_months <= 0:
        raise ValueError("El plazo debe ser positivo: %r" % (term_months,))
    if annual_rate_pct < 0:
        raise ValueError(
            "La tasa no puede ser negativa: %r" % (annual_rate_pct,)
        )
    payment = french_monthly_payment(principal, annual_rate_pct, term_months)
    r = annual_rate_pct / 100.0 / 12.0
    balance = principal
    rows = []
    for sequence in range(1, term_months + 1):
        interest = round(balance * r, 2)
        if sequence == term_months:
            # Última cuota: absorbe el residuo de redondeo.
            capital = round(balance, 2)
            remaining = 0.0
        else:
            capital = round(payment - interest, 2)
            if capital > balance:
                capital = round(balance, 2)
            remaining = round(balance - capital, 2)
        rows.append({
            "sequence": sequence,
            "capital_amount": capital,
            "interest_amount": interest,
            "total_payment": round(capital + interest, 2),
            "remaining_balance": remaining,
        })
        balance = remaining
    return rows
