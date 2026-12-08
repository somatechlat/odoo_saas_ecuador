# -*- coding: utf-8 -*-
"""
Standalone tests: French amortization (loan repayment schedule) — Ecuador.

PURE PYTHON (stdlib ``unittest`` only) — no Odoo runtime required,
because ``l10n_ec_employee_loans/models/loan_amortization.py`` is
deliberately importable standalone.  The tests exercise the REAL
schedule math used by ``l10n_ec.employee.loan``.

Run directly:
    python3 tests/unit/test_loan_amortization.py
or via pytest from the repo root:
    python3 -m pytest tests/unit/test_loan_amortization.py -q

Covered (sistema francés + invariante contable de redondeo):
* cuota = P × [r(1+r)^n] / [(1+r)^n - 1]; sin interés: P / n
* la suma de los capitales es EXACTAMENTE el principal
* la última cuota absorbe el residuo de redondeo (capital = saldo
  insoluto previo, saldo final = 0.00) — el bug de redondeo que dejaba
  saldos residuales no puede volver
* cada fila: total_payment == capital_amount + interest_amount
"""
import os
import sys
import unittest

_REPO_ROOT = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)
_MODELS_DIR = os.path.join(_REPO_ROOT, "l10n_ec_employee_loans", "models")
if _MODELS_DIR not in sys.path:
    sys.path.insert(0, _MODELS_DIR)

import loan_amortization as amort  # noqa: E402


class TestFrenchPayment(unittest.TestCase):
    """Cuota fija mensual (sistema francés)."""

    def test_known_schedule(self):
        # P=10000, tasa anual 12%, 12 meses -> cuota ≈ 888.49
        self.assertAlmostEqual(
            amort.french_monthly_payment(10000.0, 12.0, 12), 888.49, places=1
        )

    def test_zero_interest(self):
        self.assertAlmostEqual(
            amort.french_monthly_payment(12000.0, 0.0, 12), 1000.0
        )

    def test_rejects_bad_input(self):
        with self.assertRaises(ValueError):
            amort.french_monthly_payment(-1.0, 10.0, 12)
        with self.assertRaises(ValueError):
            amort.french_monthly_payment(1000.0, 10.0, 0)
        with self.assertRaises(ValueError):
            amort.french_monthly_payment(1000.0, -1.0, 12)


class TestAmortizationRows(unittest.TestCase):
    """Tabla de amortización con absorción del residuo en la última cuota."""

    def _assert_invariants(self, rows, principal):
        # Suma de capitales = principal EXACTO (a centavos).
        total_capital = round(sum(r["capital_amount"] for r in rows), 2)
        self.assertEqual(total_capital, round(principal, 2))
        # La última cuota absorbe el residuo: saldo final 0.00.
        self.assertEqual(rows[-1]["remaining_balance"], 0.0)
        # Cada fila es internamente consistente.
        for row in rows:
            self.assertEqual(
                row["total_payment"],
                round(row["capital_amount"] + row["interest_amount"], 2),
            )
        # El saldo es no creciente.
        balances = [r["remaining_balance"] for r in rows]
        for previous, current in zip(balances, balances[1:]):
            self.assertLessEqual(current, previous)

    def test_zero_interest(self):
        rows = amort.amortization_rows(12000.0, 0.0, 12)
        self.assertEqual(len(rows), 12)
        self._assert_invariants(rows, 12000.0)
        self.assertAlmostEqual(rows[0]["total_payment"], 1000.0)

    def test_standard_schedule(self):
        rows = amort.amortization_rows(10000.0, 12.0, 12)
        self._assert_invariants(rows, 10000.0)
        self.assertAlmostEqual(rows[0]["total_payment"], 888.49, places=1)

    def test_residual_absorbed_by_last_installment(self):
        """Cuotas redondeadas a centavos: la última absorbe el residuo.

        Con tasas no triviales la suma de cuotas redondeadas difiere
        centavos del valor exacto; el residuo DEBE caer en la última
        cuota, no dejar un saldo fantasma.
        """
        rows = amort.amortization_rows(50000.0, 12.99, 60)
        self._assert_invariants(rows, 50000.0)
        previous_balance = rows[-2]["remaining_balance"]
        self.assertEqual(
            rows[-1]["capital_amount"], round(previous_balance, 2)
        )

    def test_single_installment(self):
        rows = amort.amortization_rows(1000.0, 10.0, 1)
        self._assert_invariants(rows, 1000.0)
        self.assertEqual(rows[0]["capital_amount"], 1000.0)
        self.assertEqual(rows[0]["remaining_balance"], 0.0)

    def test_long_hipotecario_schedule(self):
        rows = amort.amortization_rows(80000.0, 8.74, 300)
        self._assert_invariants(rows, 80000.0)

    def test_rejects_bad_input(self):
        with self.assertRaises(ValueError):
            amort.amortization_rows(0.0, 10.0, 12)
        with self.assertRaises(ValueError):
            amort.amortization_rows(1000.0, 10.0, -3)
        with self.assertRaises(ValueError):
            amort.amortization_rows(1000.0, -5.0, 12)


if __name__ == "__main__":
    unittest.main()
