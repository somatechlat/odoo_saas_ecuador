# -*- coding: utf-8 -*-
"""Tests for structured bonus types (bonificaciones).

Legal base verified:
  * LSS Art. 11: remuneration = IESS contribution base (full)
  * CT Art. 95: remuneration includes variable pay
  * CT Art. 111: décimo tercero over perceived remuneration
  * CT Art. 71: vacation base
  * Acuerdos del Directorio del IESS: alimentación / transporte exempt caps
"""
from odoo.tests import TransactionCase
from odoo.exceptions import ValidationError


class TestBonusType(TransactionCase):

    def setUp(self):
        super().setUp()
        self.type_model = self.env["l10n_ec.bonus.type"]
        self.line_model = self.env["l10n_ec.bonus.line"]
        self.ICP = self.env["ir.config_parameter"].sudo()
        self.employee = self.env["hr.employee"].create({"name": "Emp Bonus"})

    def test_01_remunerative_in_iess(self):
        """Production bonus is remunerative → IESS/décimos/vacation base."""
        bt = self.type_model.create({
            "name": "Prod", "code": "T1",
            "category": "production",
            "classification": "remunerative",
        })
        self.assertTrue(bt.iess_base)
        self.assertTrue(bt.decimos_base)
        self.assertTrue(bt.vacation_base)
        self.assertEqual(bt.exempt_cap, 0.0)

    def test_02_non_remunerative_flags(self):
        """Food bonus non-remunerative → excluded from IESS base."""
        bt = self.type_model.create({
            "name": "Food", "code": "T2",
            "category": "food",
            "classification": "non_remunerative",
        })
        self.assertFalse(bt.iess_base)
        self.assertFalse(bt.decimos_base)
        self.assertFalse(bt.vacation_base)

    def test_03_production_cannot_be_exempt(self):
        """LSS Art. 11/CT Art. 95: production bonus can't be non-remunerative."""
        with self.assertRaises(ValidationError):
            self.type_model.create({
                "name": "Bad", "code": "T3",
                "category": "production",
                "classification": "non_remunerative",
            })

    def test_04_performance_cannot_be_exempt(self):
        with self.assertRaises(ValidationError):
            self.type_model.create({
                "name": "Bad2", "code": "T4",
                "category": "performance",
                "classification": "non_remunerative",
            })

    def test_05_split_within_cap(self):
        """Food $200 with $300 cap → all exempt, $0 taxable."""
        self.ICP.set_param("l10n_ec.bonus.alimentacion_exempt_cap", "300.0")
        bt = self.type_model.create({
            "name": "Food", "code": "T5",
            "category": "food",
            "classification": "non_remunerative",
        })
        line = self.line_model.create({
            "employee_id": self.employee.id,
            "bonus_type_id": bt.id,
            "amount": 200.0,
        })
        self.assertAlmostEqual(line.amount_exempt, 200.0, places=2)
        self.assertAlmostEqual(line.amount_taxable, 0.0, places=2)

    def test_06_split_over_cap(self):
        """Food $500 with $300 cap → $300 exempt + $200 taxable."""
        self.ICP.set_param("l10n_ec.bonus.alimentacion_exempt_cap", "300.0")
        bt = self.type_model.create({
            "name": "Food", "code": "T6",
            "category": "food",
            "classification": "non_remunerative",
        })
        line = self.line_model.create({
            "employee_id": self.employee.id,
            "bonus_type_id": bt.id,
            "amount": 500.0,
        })
        self.assertAlmostEqual(line.amount_exempt, 300.0, places=2)
        self.assertAlmostEqual(line.amount_taxable, 200.0, places=2)

    def test_07_remunerative_all_taxable(self):
        """Remunerative bonus → full amount taxable."""
        bt = self.type_model.create({
            "name": "Prod", "code": "T7",
            "category": "production",
            "classification": "remunerative",
        })
        line = self.line_model.create({
            "employee_id": self.employee.id,
            "bonus_type_id": bt.id,
            "amount": 400.0,
        })
        self.assertAlmostEqual(line.amount_exempt, 0.0, places=2)
        self.assertAlmostEqual(line.amount_taxable, 400.0, places=2)

    def test_08_negative_rejected(self):
        bt = self.type_model.create({
            "name": "Prod", "code": "T8",
            "category": "production",
            "classification": "remunerative",
        })
        with self.assertRaises(ValidationError):
            self.line_model.create({
                "employee_id": self.employee.id,
                "bonus_type_id": bt.id,
                "amount": -50.0,
            })

    def test_09_approve_flow(self):
        bt = self.type_model.create({
            "name": "Prod", "code": "T9",
            "category": "production",
            "classification": "remunerative",
        })
        line = self.line_model.create({
            "employee_id": self.employee.id,
            "bonus_type_id": bt.id,
            "amount": 100.0,
        })
        self.assertEqual(line.state, "draft")
        line.action_approve()
        self.assertEqual(line.state, "approved")

    def test_10_transport_cap(self):
        """Transport uses its own ICP cap key."""
        self.ICP.set_param("l10n_ec.bonus.transporte_exempt_cap", "150.0")
        bt = self.type_model.create({
            "name": "Trans", "code": "T10",
            "category": "transport",
            "classification": "non_remunerative",
        })
        line = self.line_model.create({
            "employee_id": self.employee.id,
            "bonus_type_id": bt.id,
            "amount": 200.0,
        })
        self.assertAlmostEqual(line.amount_exempt, 150.0, places=2)
        self.assertAlmostEqual(line.amount_taxable, 50.0, places=2)
