# -*- coding: utf-8 -*-
"""Tests for sales commission plans and lines.

Legal base verified:
  * LSS Art. 11: commissions are part of IESS contribution base
  * CT Art. 95: remuneration includes variable pay
  * CT Art. 111: décimo tercero includes all perceived income
  * CT Art. 71: vacation base includes commissions
"""
from odoo.tests import TransactionCase
from odoo.exceptions import ValidationError


class TestCommissionPlan(TransactionCase):

    def setUp(self):
        super().setUp()
        self.plan_model = self.env["l10n_ec.commission.plan"]
        self.tier_model = self.env["l10n_ec.commission.tier"]
        self.line_model = self.env["l10n_ec.commission.line"]

    def test_01_percentage_commission(self):
        """3% of $1000 = $30."""
        plan = self.plan_model.create({
            "name": "Test 3%",
            "commission_type": "percentage",
            "default_percent": 3.0,
        })
        result = plan.compute_commission(1000.0)
        self.assertEqual(result["amount"], 30.0)

    def test_02_fixed_per_unit(self):
        """$5 per unit × 100 units = $500."""
        plan = self.plan_model.create({
            "name": "Test Fixed",
            "commission_type": "fixed_per_unit",
            "default_percent": 5.0,
        })
        result = plan.compute_commission(0.0, product_units=100.0)
        self.assertEqual(result["amount"], 500.0)

    def test_03_margin_commission(self):
        """15% of $200 margin = $30."""
        plan = self.plan_model.create({
            "name": "Test Margin",
            "commission_type": "margin",
            "default_percent": 15.0,
        })
        result = plan.compute_commission(1000.0, margin=200.0)
        self.assertEqual(result["amount"], 30.0)

    def test_04_tiered_commission(self):
        """Tiered: $12K sale hits $10K+ tier at 3.5% = $420."""
        plan = self.plan_model.create({
            "name": "Test Tiered",
            "commission_type": "tiered",
            "default_percent": 2.0,
        })
        self.tier_model.create({
            "plan_id": plan.id,
            "name": "Base",
            "threshold": 0.0,
            "percent": 2.0,
        })
        self.tier_model.create({
            "plan_id": plan.id,
            "name": "Meta",
            "threshold": 10000.0,
            "percent": 3.5,
        })
        result = plan.compute_commission(12000.0)
        self.assertEqual(result["amount"], 420.0)
        self.assertEqual(result["tier_applied"], "Meta")

    def test_05_tiered_low_amount(self):
        """$5K sale stays in base tier at 2% = $100."""
        plan = self.plan_model.create({
            "name": "Test Tiered Low",
            "commission_type": "tiered",
            "default_percent": 2.0,
        })
        self.tier_model.create({
            "plan_id": plan.id,
            "name": "Base",
            "threshold": 0.0,
            "percent": 2.0,
        })
        result = plan.compute_commission(5000.0)
        self.assertEqual(result["amount"], 100.0)
        self.assertEqual(result["tier_applied"], "Base")

    def test_06_iess_always_included(self):
        """LSS Art. 11: commissions always in IESS base — readonly True."""
        plan = self.plan_model.create({
            "name": "Test IESS",
            "commission_type": "percentage",
        })
        self.assertTrue(plan.iess_included)
        self.assertTrue(plan.decimos_included)
        self.assertTrue(plan.vacation_included)

    def test_07_tier_percent_bound(self):
        """Commission % must be 0-100."""
        plan = self.plan_model.create({
            "name": "Test Bounds",
            "commission_type": "tiered",
        })
        with self.assertRaises(ValidationError):
            self.tier_model.create({
                "plan_id": plan.id,
                "name": "Bad",
                "threshold": 0.0,
                "percent": 150.0,
            })

    def test_08_negative_commission_rejected(self):
        """Commission amount cannot be negative."""
        plan = self.plan_model.create({
            "name": "Test Neg",
            "commission_type": "percentage",
        })
        employee = self.env["hr.employee"].create({"name": "Test Emp"})
        order = self.env["sale.order"].create({
            "partner_id": self.env["res.partner"].create({
                "name": "Test Customer"
            }).id,
        })
        with self.assertRaises(ValidationError):
            self.line_model.create({
                "sale_order_id": order.id,
                "employee_id": employee.id,
                "plan_id": plan.id,
                "base_amount": 1000.0,
                "commission_amount": -10.0,
            })

    def test_09_clawback(self):
        """Clawback can deduct up to commission amount."""
        plan = self.plan_model.create({
            "name": "Test Clawback",
            "commission_type": "percentage",
        })
        employee = self.env["hr.employee"].create({"name": "Test Emp CB"})
        order = self.env["sale.order"].create({
            "partner_id": self.env["res.partner"].create({
                "name": "Test Customer CB"
            }).id,
        })
        line = self.line_model.create({
            "sale_order_id": order.id,
            "employee_id": employee.id,
            "plan_id": plan.id,
            "base_amount": 1000.0,
            "commission_amount": 50.0,
        })
        line.action_approve()
        self.assertEqual(line.state, "approved")

        line.action_clawback(30.0)
        self.assertEqual(line.clawback_amount, 30.0)
        self.assertEqual(line.state, "approved")

    def test_10_clawback_full_marks_clawed_back(self):
        """Full clawback → state = clawed_back."""
        plan = self.plan_model.create({
            "name": "Test Full CB",
            "commission_type": "percentage",
        })
        employee = self.env["hr.employee"].create({"name": "Emp CB2"})
        order = self.env["sale.order"].create({
            "partner_id": self.env["res.partner"].create({
                "name": "Customer CB2"
            }).id,
        })
        line = self.line_model.create({
            "sale_order_id": order.id,
            "employee_id": employee.id,
            "plan_id": plan.id,
            "base_amount": 1000.0,
            "commission_amount": 50.0,
        })
        line.action_clawback(50.0)
        self.assertEqual(line.state, "clawed_back")
