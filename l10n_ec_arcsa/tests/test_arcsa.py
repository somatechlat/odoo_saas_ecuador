# -*- coding: utf-8 -*-
"""
Tests para ARCSA — Registro Sanitario.
"""
import datetime
from odoo.tests.common import TransactionCase
from odoo.exceptions import ValidationError


class TestArcsa(TransactionCase):
    """Tests para l10n_ec.sanitary.registry y l10n_ec.establishment.license."""

    def setUp(self):
        super().setUp()
        self.Registry = self.env["l10n_ec.sanitary.registry"]
        self.License = self.env["l10n_ec.establishment.license"]
        self.Product = self.env["product.template"]
        self.product = self.Product.create({"name": "Producto Regulado"})

    def _make_registry(self, **kw):
        vals = {
            "product_id": self.product.id,
            "registry_number": "REG-2026-001",
            "holder_name": "CADENA PEÑA ADRIAN RAFAEL",
            "holder_ruc": "1713488185001",
            "issue_date": "2026-01-01",
            "expiry_date": "2027-01-01",
        }
        vals.update(kw)
        return self.Registry.create(vals)

    # ==================================================================
    # Tests: registro sanitario
    # ==================================================================
    def test_01_registry_created(self):
        """Registro se crea correctamente."""
        reg = self._make_registry()
        self.assertTrue(reg.id)
        self.assertEqual(reg.state, "active")

    def test_02_expiry_alert(self):
        """Alerta de vencimiento."""
        reg = self._make_registry(
            expiry_date=datetime.date.today() + datetime.timedelta(days=20)
        )
        self.assertTrue(reg.is_expiring_soon)

    def test_03_expired_registry(self):
        """Registro vencido."""
        reg = self._make_registry(expiry_date="2025-01-01")
        self.assertEqual(reg.state, "expired")

    def test_04_dates_validated(self):
        """Vencimiento debe ser posterior a emisión."""
        with self.assertRaises(ValidationError):
            self._make_registry(
                issue_date="2026-06-01",
                expiry_date="2026-01-01",
            )

    def test_05_renew(self):
        """Renovación del registro."""
        reg = self._make_registry()
        reg._l10n_ec_renew(datetime.date(2028, 1, 1))
        self.assertEqual(reg.expiry_date, datetime.date(2028, 1, 1))
        self.assertTrue(reg.renewal_date)

    def test_06_expiring_search(self):
        """Buscar registros próximos a vencer."""
        self._make_registry(
            expiry_date=datetime.date.today() + datetime.timedelta(days=30)
        )
        expiring = self.Registry._l10n_ec_get_expiring_registries(days=90)
        self.assertTrue(len(expiring) > 0)

    # ==================================================================
    # Tests: licencia de funcionamiento
    # ==================================================================
    def test_07_license_created(self):
        """Licencia se crea correctamente."""
        lic = self.License.create({
            "name": "Almacén Central",
            "establishment_type": "warehouse",
            "license_number": "LIC-2026-001",
            "issue_date": "2026-01-01",
            "expiry_date": "2027-01-01",
        })
        self.assertTrue(lic.id)
        self.assertEqual(lic.state, "active")

    def test_08_license_expired(self):
        """Licencia vencida."""
        lic = self.License.create({
            "name": "Almacén",
            "establishment_type": "warehouse",
            "expiry_date": "2025-01-01",
        })
        self.assertEqual(lic.state, "expired")

    def test_09_license_dates(self):
        """Fechas de licencia validadas."""
        with self.assertRaises(ValidationError):
            self.License.create({
                "name": "Almacén",
                "establishment_type": "warehouse",
                "issue_date": "2026-06-01",
                "expiry_date": "2026-01-01",
            })
