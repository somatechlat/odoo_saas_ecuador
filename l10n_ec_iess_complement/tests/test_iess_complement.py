# -*- coding: utf-8 -*-
"""
Tests para IESS Servicios Complementarios — LSS.
"""
import datetime
from odoo.tests.common import TransactionCase
from odoo.exceptions import ValidationError


class TestIessComplement(TransactionCase):
    """Tests para l10n_ec.iess.notice, campesino, montepio."""

    def setUp(self):
        super().setUp()
        self.Notice = self.env["l10n_ec.iess.notice"]
        self.Campesino = self.env["l10n_ec.iess.campesino"]
        self.Montepio = self.env["l10n_ec.iess.montepio"]
        self.Employee = self.env["hr.employee"]
        self.employee = self.Employee.create({"name": "Pedro Gómez"})

    # ==================================================================
    # Tests: avisos afiliatorios
    # ==================================================================
    def test_01_notice_created(self):
        """Aviso se crea correctamente."""
        notice = self.Notice.create({
            "employee_id": self.employee.id,
            "notice_type": "alta",
            "date": "2026-01-15",
            "contract_date": "2026-01-10",
        })
        self.assertTrue(notice.id)
        self.assertTrue(notice.is_within_deadline)

    def test_02_notice_within_deadline(self):
        """LSS: 15 días de plazo."""
        notice = self.Notice.create({
            "employee_id": self.employee.id,
            "notice_type": "alta",
            "date": "2026-01-20",
            "contract_date": "2026-01-10",
        })
        self.assertTrue(notice.is_within_deadline)

    def test_03_notice_outside_deadline(self):
        """LSS: aviso fuera de 15 días."""
        notice = self.Notice.create({
            "employee_id": self.employee.id,
            "notice_type": "baja",
            "date": "2026-03-01",
            "contract_date": "2026-01-10",
        })
        self.assertFalse(notice.is_within_deadline)

    def test_04_notice_over_30_days_rejected(self):
        """LSS: aviso >30 días rechazado."""
        with self.assertRaises(ValidationError):
            self.Notice.create({
                "employee_id": self.employee.id,
                "notice_type": "baja",
                "date": "2026-06-01",
                "contract_date": "2026-01-01",
            })

    def test_05_send_to_iess(self):
        """Envío al IESS."""
        notice = self.Notice.create({
            "employee_id": self.employee.id,
            "notice_type": "alta",
            "date": "2026-01-15",
            "contract_date": "2026-01-10",
        })
        notice._l10n_ec_send_to_iess()
        self.assertEqual(notice.state, "sent")

    # ==================================================================
    # Tests: Seguro Campesino (LSS Arts. 128-138)
    # ==================================================================
    def test_06_campesino_created(self):
        """Afiliación campesina."""
        camp = self.Campesino.create({
            "employee_id": self.employee.id,
            "aportation_percent": 2.0,
            "base_amount": 482.0,
        })
        self.assertTrue(camp.id)
        self.assertAlmostEqual(camp.monthly_contribution, 9.64)

    def test_07_campesino_aportation_range(self):
        """LSS: aportación 2-3%."""
        with self.assertRaises(ValidationError):
            self.Campesino.create({
                "employee_id": self.employee.id,
                "aportation_percent": 5.0,
                "base_amount": 482.0,
            })

    def test_08_campesino_max_3_percent(self):
        """LSS: máximo 3%."""
        camp = self.Campesino.create({
            "employee_id": self.employee.id,
            "aportation_percent": 3.0,
            "base_amount": 482.0,
        })
        self.assertAlmostEqual(camp.monthly_contribution, 14.46)

    def test_09_campesino_benefits(self):
        """Resumen de prestaciones."""
        camp = self.Campesino.create({
            "employee_id": self.employee.id,
            "aportation_percent": 2.0,
            "base_amount": 482.0,
        })
        benefits = camp._l10n_ec_get_benefits_summary()
        self.assertIn("Jubilación por vejez", benefits["benefits"])
        self.assertIn("Auxilio de funerales", benefits["benefits"])

    # ==================================================================
    # Tests: Montepío (LSS Art. 15)
    # ==================================================================
    def test_10_montepio_created(self):
        """Registro de montepío."""
        partner = self.env["res.partner"].create({"name": "Viuda Gómez"})
        mont = self.Montepio.create({
            "beneficiary_id": partner.id,
            "employee_id": self.employee.id,
            "benefit_type": "viudez",
            "contribution_percent": 2.0,
            "monthly_amount": 300.0,
        })
        self.assertTrue(mont.id)

    def test_11_montepio_contribution_range(self):
        """Aportación 0-10%."""
        partner = self.env["res.partner"].create({"name": "Beneficiario"})
        with self.assertRaises(ValidationError):
            self.Montepio.create({
                "beneficiary_id": partner.id,
                "benefit_type": "orfandad",
                "contribution_percent": 15.0,
            })

    def test_12_montepio_dates(self):
        """Fechas consistentes."""
        partner = self.env["res.partner"].create({"name": "Test"})
        with self.assertRaises(ValidationError):
            self.Montepio.create({
                "beneficiary_id": partner.id,
                "benefit_type": "viudez",
                "start_date": "2026-06-01",
                "end_date": "2026-01-01",
            })
