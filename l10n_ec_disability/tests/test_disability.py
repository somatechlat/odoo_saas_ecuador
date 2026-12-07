# -*- coding: utf-8 -*-
"""
Tests para Cuota Laboral de Discapacidad — Ley Org. Personas con Discapacidad.
"""
import datetime
from odoo.tests.common import TransactionCase
from odoo.exceptions import ValidationError


class TestDisabilityQuota(TransactionCase):
    """Tests para l10n_ec.disability.quota y hr.employee."""

    def setUp(self):
        super().setUp()
        self.Quota = self.env["l10n_ec.disability.quota"]
        self.Employee = self.env["hr.employee"]
        self.company = self.env.company

    def _make_quota(self, year=2026, month=6, **kw):
        vals = {
            "company_id": self.company.id,
            "period_year": year,
            "period_month": month,
        }
        vals.update(kw)
        return self.Quota.create(vals)

    # ==================================================================
    # Tests: cuota básica (Art. 52 Ley Discapacidades)
    # ==================================================================
    def test_01_quota_created(self):
        """Cuota se crea correctamente."""
        quota = self._make_quota()
        self.assertTrue(quota.id)
        self.assertEqual(quota.required_quota_percent, 4.0)

    def test_02_quota_only_applies_25_employees(self):
        """Art. 52: cuota solo aplica con ≥25 trabajadores."""
        # Con menos de 25 empleados
        quota = self._make_quota()
        self.assertFalse(quota.applies_quota)
        self.assertTrue(quota.is_compliant)  # Cumple porque no aplica

    def test_03_quota_percent_must_be_4(self):
        """Art. 52: cuota es exactamente 4%."""
        with self.assertRaises(ValidationError):
            self._make_quota(required_quota_percent=5.0)

    def test_04_month_validation(self):
        """Mes debe estar entre 1 y 12."""
        with self.assertRaises(ValidationError):
            self._make_quota(month=13)

    # ==================================================================
    # Tests: empleados con discapacidad (Art. 52)
    # ==================================================================
    def test_05_employee_disability_fields(self):
        """Campos de discapacidad en empleado."""
        emp = self.Employee.create({
            "name": "Empleado Con Discapacidad",
            "l10n_ec_has_disability": True,
            "l10n_ec_disability_percent": 45.0,
            "l10n_ec_disability_card": "CONADIS-2026-001",
        })
        self.assertTrue(emp.l10n_ec_has_disability)
        self.assertEqual(emp.l10n_ec_disability_percent, 45.0)

    def test_06_disability_requires_30_percent(self):
        """Art. 52: discapacidad requiere ≥30%."""
        with self.assertRaises(ValidationError):
            self.Employee.create({
                "name": "Empleado Invalido",
                "l10n_ec_has_disability": True,
                "l10n_ec_disability_percent": 25.0,
                "l10n_ec_disability_card": "CONADIS-2026-002",
            })

    def test_07_disability_requires_card(self):
        """Debe tener carnet CONADIS."""
        with self.assertRaises(ValidationError):
            self.Employee.create({
                "name": "Sin Carnet",
                "l10n_ec_has_disability": True,
                "l10n_ec_disability_percent": 45.0,
            })

    def test_08_substitute_cannot_be_disabled(self):
        """Art. 53: sustituto no puede ser persona con discapacidad."""
        with self.assertRaises(ValidationError):
            self.Employee.create({
                "name": "Invalido",
                "l10n_ec_has_disability": True,
                "l10n_ec_disability_percent": 45.0,
                "l10n_ec_disability_card": "CONADIS-2026-003",
                "l10n_ec_is_disability_substitute": True,
            })

    # ==================================================================
    # Tests: reporte
    # ==================================================================
    def test_09_quota_report(self):
        """Reporte de cuota genera datos correctos."""
        quota = self._make_quota()
        report = quota._l10n_ec_get_quota_report()
        self.assertEqual(report["period"], "2026/06")
        self.assertIn("is_compliant", report)
        self.assertIn("quota_deficit", report)

    def test_10_no_employees_compliant(self):
        """Sin empleados = cumple (no aplica cuota)."""
        quota = self._make_quota()
        self.assertTrue(quota.is_compliant)
        self.assertEqual(quota.quota_deficit, 0)

    def test_11_sbu_refund_params(self):
        """Art. 82: reintegro IVA ≤2 SBU."""
        quota = self._make_quota(iva_refund=True)
        self.assertTrue(quota.iva_refund)

    def test_12_property_tax_exemption(self):
        """Art. 83: exención predial 50%."""
        quota = self._make_quota(property_tax_exemption=True)
        self.assertTrue(quota.property_tax_exemption)
