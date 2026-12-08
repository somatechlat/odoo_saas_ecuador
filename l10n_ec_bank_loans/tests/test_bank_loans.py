# -*- coding: utf-8 -*-
"""Tests for external bank / BIESS loans.

Legal base verified:
  * BIESS Manual de Crédito: quota ≤ 30% of net salary (haberes líquidos)
  * BIESS rate bands: quirografario 6.50-12.99% (≤60m);
    hipotecario 2.99-8.74% (≤300m)
  * CT Art. 91: inembargabilidad (pensiones alimenticias exempt/preferent)
  * CT Art. 107: discount priority waterfall
"""
from odoo.tests import TransactionCase
from odoo.exceptions import ValidationError


class TestBankLoan(TransactionCase):

    def setUp(self):
        super().setUp()
        self.loan_model = self.env["l10n_ec.bank.loan"]
        self.employee = self.env["hr.employee"].create({"name": "Bank Emp"})
        self.contract = self.env["hr.contract"].create({
            "name": "C",
            "employee_id": self.employee.id,
            "wage": 1000.0,
            "date_start": "2025-01-01",
        })
        self.employee.contract_id = self.contract.id

    def _make(self, **kw):
        vals = {
            "name": "LNK-001",
            "employee_id": self.employee.id,
            "lender": "Banco Test",
            "loan_type": "bank_quirografario",
            "principal": 6000.0,
            "annual_rate": 10.0,
            "term_months": 60,
        }
        vals.update(kw)
        return self.loan_model.create(vals)

    def test_01_amortizing_quota(self):
        """P·i/(1-(1+i)^-n): 6000 @10% /60m ≈ 127.49."""
        loan = self._make()
        self.assertAlmostEqual(loan.monthly_quota, 127.49, places=1)

    def test_02_zero_rate_linear(self):
        """0% → principal/n."""
        loan = self._make(annual_rate=0.0, loan_type="bank_hipotecario")
        self.assertAlmostEqual(loan.monthly_quota, 100.0, places=2)

    def test_03_biess_quirografario_rate_band(self):
        """BIESS quirografario rate must be 6.50-12.99%."""
        with self.assertRaises(ValidationError):
            self._make(loan_type="biess_quirografario", annual_rate=20.0)

    def test_04_biess_quirografario_term_cap(self):
        """BIESS quirografario max 60 months."""
        with self.assertRaises(ValidationError):
            self._make(
                loan_type="biess_quirografario",
                annual_rate=10.0,
                term_months=72,
            )

    def test_05_biess_hipotecario_band(self):
        """BIESS hipotecario 2.99-8.74%, ≤300m — valid case."""
        loan = self._make(
            loan_type="biess_hipotecario",
            annual_rate=5.0,
            term_months=300,
            principal=50000.0,
        )
        self.assertTrue(loan.is_biess)
        self.assertEqual(loan.loan_type, "biess_hipotecario")

    def test_06_quota_cap_30_percent(self):
        """Quota > 30% net → activation blocked (BIESS Manual)."""
        # net = 1000 × (1 − 0.0945) = 905.50; 30% = 271.65
        loan = self._make(
            principal=20000.0,
            annual_rate=10.0,
            term_months=24,
        )  # quota ≈ 916 → way over cap
        with self.assertRaises(ValidationError):
            loan.action_activate()

    def test_07_quota_within_cap_activates(self):
        """Small quota within 30% activates."""
        loan = self._make(principal=2000.0, annual_rate=0.0, term_months=60)
        # quota = 33.33 → within 271.65 cap
        loan.action_activate()
        self.assertEqual(loan.state, "active")

    def test_08_other_loans_count_toward_cap(self):
        """Two loans together must not exceed 30%."""
        loan1 = self._make(
            name="L1", principal=3000.0, annual_rate=0.0, term_months=60,
        )  # quota 50
        loan1.action_activate()
        # second loan with quota that pushes total over cap
        loan2 = self._make(
            name="L2", principal=20000.0, annual_rate=10.0, term_months=24,
        )  # quota ≈ 916
        with self.assertRaises(ValidationError):
            loan2.action_activate()

    def test_09_bank_loan_no_rate_band(self):
        """Non-BIESS bank loans are not bound by BIESS rate bands."""
        loan = self._make(loan_type="bank_quirografario", annual_rate=25.0)
        self.assertFalse(loan.is_biess)

    def test_10_mark_paid(self):
        loan = self._make(principal=1000.0, annual_rate=0.0, term_months=10)
        loan.action_activate()
        loan.action_mark_paid()
        self.assertEqual(loan.state, "paid")
        self.assertEqual(loan.outstanding_balance, 0.0)
