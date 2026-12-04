# -*- coding: utf-8 -*-
"""Deduction-cap classification regression tests (CT art. 91 / BIESS).

The administrative caps (40% ``l10n_ec.tope_descuento_porcentaje`` and
33.33% ``l10n_ec.tope_descuento_decreto``) govern embargos and credit
installments (BIESS "cuota máxima de haberes líquidos"). Statutory
withholdings at source — IESS personal and income tax — are legal
obligations, NOT "descuentos": counting them against the caps made every
payslip above roughly $9k/month impossible to create (confirmed runtime
defect, 2026-12). These tests pin the corrected classification.
"""
from odoo.exceptions import ValidationError
from odoo.tests.common import TransactionCase


class TestDeductionCaps(TransactionCase):

    def setUp(self):
        super().setUp()
        self.employee = self.env["hr.employee"].create({"name": "Cap Worker"})
        self.contract = self.env["hr.contract"].create(
            {
                "name": "Cap Contract",
                "employee_id": self.employee.id,
                "wage": 800.0,
                "date_start": "2025-01-01",
                "state": "open",
            }
        )

    def _payslip(self, **vals):
        values = {
            "employee_id": self.employee.id,
            "contract_id": self.contract.id,
            "date_start": "2026-01-01",
            "date_end": "2026-01-31",
        }
        values.update(vals)
        return self.env["l10n_ec.payslip"].create(values)

    def test_statutory_withholdings_do_not_consume_caps(self):
        """High earners must be payable: IESS + renta are obligations at
        source, not capped 'descuentos'."""
        self.contract.wage = 20000.0
        payslip = self._payslip()
        # Combined statutory withholdings exceed 28.57% of gross here —
        # under the old classification this create() raised ValidationError.
        self.assertTrue(payslip.iess_personal > 0.0)
        self.assertTrue(payslip.income_tax > 0.0)
        self.assertAlmostEqual(
            payslip.iess_personal, payslip.iess_contribution_base * 0.0945,
            places=2,
        )

    def test_credit_deductions_still_capped(self):
        """The caps still reject excessive loans/advances (40% param)."""
        with self.assertRaises(ValidationError) as ctx:
            self._payslip(advances=500.0)  # liquid ≈ $724 → caps trip
        message = str(ctx.exception)
        self.assertIn("40.00%", message)
        self.assertIn("33.33%", message)

    def test_pensiones_alimenticias_exempt(self):
        """Pensiones have preferent right: exempt from the caps."""
        payslip = self._payslip(pension_alimenticia=600.0, advances=100.0)
        self.assertTrue(payslip.pension_alimenticia == 600.0)
