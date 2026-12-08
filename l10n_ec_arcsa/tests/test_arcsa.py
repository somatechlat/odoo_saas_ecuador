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
        self.Activity = self.env["mail.activity"].sudo()
        self.ICP = self.env["ir.config_parameter"].sudo()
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

    def _activities(self, record):
        model = self.env["ir.model"]._get(record._name)
        return self.Activity.search([
            ("res_model_id", "=", model.id),
            ("res_id", "=", record.id),
        ])

    # ==================================================================
    # Tests: registro sanitario
    # ==================================================================
    def test_01_registry_created(self):
        """Registro se crea en borrador; activarlo lo pone activo."""
        reg = self._make_registry()
        self.assertTrue(reg.id)
        self.assertEqual(reg.state, "draft")
        reg._l10n_ec_activate()
        self.assertEqual(reg.state, "active")

    def test_02_expiry_alert(self):
        """Alerta de vencimiento (campo no almacenado)."""
        reg = self._make_registry(
            expiry_date=datetime.date.today() + datetime.timedelta(days=20)
        )
        self.assertTrue(reg.is_expiring_soon)
        self.assertFalse(reg._fields["is_expiring_soon"].store)
        self.assertFalse(reg._fields["days_until_expiry"].store)

    def test_03_expired_registry(self):
        """Registro vencido: estado de vigencia y cron diario."""
        reg = self._make_registry(
            issue_date="2024-01-01", expiry_date="2025-01-01")
        self.assertEqual(reg.expiry_status, "expired")
        reg._l10n_ec_activate()
        reg._l10n_ec_check_expirations()
        self.assertEqual(reg.state, "expired")
        self.assertTrue(self._activities(reg))

    def test_04_dates_validated(self):
        """Vencimiento debe ser posterior a emisión."""
        with self.assertRaises(ValidationError):
            self._make_registry(
                issue_date="2026-06-01",
                expiry_date="2026-01-01",
            )

    def test_05_renew(self):
        """Renovación del registro vuelve a activo."""
        reg = self._make_registry()
        reg._l10n_ec_activate()
        reg._l10n_ec_renew(datetime.date(2028, 1, 1))
        self.assertEqual(reg.expiry_date, datetime.date(2028, 1, 1))
        self.assertTrue(reg.renewal_date)
        self.assertEqual(reg.state, "active")

    def test_05b_renew_default_uses_renewal_months_param(self):
        """Sin fecha, la renovación usa l10n_ec.arcsa_renewal_months."""
        self.ICP.set_param("l10n_ec.arcsa_renewal_months", "6")
        reg = self._make_registry()
        reg._l10n_ec_activate()
        reg._l10n_ec_renew()
        expected = datetime.date.today() + datetime.timedelta(days=182)
        self.assertGreater(reg.expiry_date, datetime.date.today())
        self.assertLess(abs((reg.expiry_date - expected).days), 5)

    def test_06_expiring_search(self):
        """Buscar registros próximos a vencer."""
        reg = self._make_registry(
            expiry_date=datetime.date.today() + datetime.timedelta(days=30)
        )
        reg._l10n_ec_activate()
        expiring = self.Registry._l10n_ec_get_expiring_registries(days=90)
        self.assertIn(reg, expiring)

    def test_06b_manual_state_is_not_lost(self):
        """F-02: escrituras manuales de state no se pierden."""
        reg = self._make_registry()
        reg.write({"state": "renewing"})
        reg.invalidate_recordset()
        self.assertEqual(reg.state, "renewing")

    def test_06c_check_expirations_no_duplicate_activities(self):
        """El cron no duplica actividades ya programadas."""
        reg = self._make_registry(
            issue_date="2024-01-01", expiry_date="2025-01-01")
        reg._l10n_ec_activate()
        reg._l10n_ec_check_expirations()
        reg._l10n_ec_check_expirations()
        self.assertEqual(len(self._activities(reg)), 1)

    def test_06d_alert_months_param_used(self):
        """F-03: l10n_ec.arcsa_alert_months alimenta la alerta por defecto."""
        self.ICP.set_param("l10n_ec.arcsa_alert_months", "5")
        reg = self._make_registry()
        self.assertEqual(reg.months_before_expiry_alert, 5)

    def test_06e_renewal_window_activity(self):
        """Dentro de la ventana de renovación se programa la alerta."""
        self.ICP.set_param("l10n_ec.arcsa_renewal_months", "6")
        reg = self._make_registry(
            expiry_date=datetime.date.today() + datetime.timedelta(days=30)
        )
        reg._l10n_ec_activate()
        reg._l10n_ec_check_expirations()
        self.assertTrue(self._activities(reg))

    # ==================================================================
    # Tests: licencia de funcionamiento
    # ==================================================================
    def test_07_license_created(self):
        """Licencia se crea en borrador; activarla la pone activa."""
        lic = self.License.create({
            "name": "Almacén Central",
            "establishment_type": "warehouse",
            "license_number": "LIC-2026-001",
            "issue_date": "2026-01-01",
            "expiry_date": "2027-01-01",
        })
        self.assertTrue(lic.id)
        self.assertEqual(lic.state, "draft")
        lic._l10n_ec_activate()
        self.assertEqual(lic.state, "active")

    def test_08_license_expired(self):
        """Licencia vencida la marca el cron diario."""
        lic = self.License.create({
            "name": "Almacén",
            "establishment_type": "warehouse",
            "expiry_date": "2025-01-01",
        })
        self.assertEqual(lic.expiry_status, "expired")
        lic._l10n_ec_activate()
        lic._l10n_ec_check_expirations()
        self.assertEqual(lic.state, "expired")
        self.assertTrue(self._activities(lic))

    def test_09_license_dates(self):
        """Fechas de licencia validadas."""
        with self.assertRaises(ValidationError):
            self.License.create({
                "name": "Almacén",
                "establishment_type": "warehouse",
                "issue_date": "2026-06-01",
                "expiry_date": "2026-01-01",
            })
