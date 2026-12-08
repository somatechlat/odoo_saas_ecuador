# -*- coding: utf-8 -*-
"""
Tests para MAGAP — Registro Agrícola, Fitosanitarios, BPA.
"""
import datetime
from odoo.tests.common import TransactionCase
from odoo.exceptions import ValidationError


class TestMagap(TransactionCase):
    """Tests para productores, certificados fitosanitarios y BPA."""

    def setUp(self):
        super().setUp()
        self.Producer = self.env["l10n_ec.agricultural.producer"]
        self.Crop = self.env["l10n_ec.magap.crop"]
        self.PhysCert = self.env["l10n_ec.phytosanitary.certificate"]
        self.BPA = self.env["l10n_ec.good.agricultural.practices"]
        self.Product = self.env["product.template"]
        self.Activity = self.env["mail.activity"].sudo()
        self.ICP = self.env["ir.config_parameter"].sudo()
        self.product = self.Product.create({"name": "Planta Medicinal"})

    def _activities(self, record):
        model = self.env["ir.model"]._get(record._name)
        return self.Activity.search([
            ("res_model_id", "=", model.id),
            ("res_id", "=", record.id),
        ])

    def _make_producer(self, **kw):
        vals = {
            "name": "CADENA PEÑA ADRIAN RAFAEL",
            "ruc": "1713488185001",
            "activity_type": "cultivo",
            "province": "Pichincha",
            "total_hectares": 50.0,
        }
        vals.update(kw)
        return self.Producer.create(vals)

    # ==================================================================
    # Tests: productor agrícola
    # ==================================================================
    def test_01_producer_created(self):
        """Productor se crea correctamente."""
        prod = self._make_producer()
        self.assertTrue(prod.id)
        self.assertEqual(prod.state, "draft")

    def test_02_producer_register(self):
        """Registro ante MAGAP."""
        prod = self._make_producer()
        prod._l10n_ec_register()
        self.assertEqual(prod.state, "registered")

    def test_03_producer_ruc_validated(self):
        """RUC debe ser numérico."""
        with self.assertRaises(ValidationError):
            self._make_producer(ruc="ABC123")

    def test_04_crop_created(self):
        """Cultivo declarado."""
        prod = self._make_producer()
        crop = self.Crop.create({
            "producer_id": prod.id,
            "crop_name": "Cúrcuma",
            "variety": "Longa",
            "hectares": 10.0,
        })
        self.assertTrue(crop.id)

    # ==================================================================
    # Tests: certificado fitosanitario
    # ==================================================================
    def test_05_phytosanitary_created(self):
        """Certificado se crea correctamente."""
        prod = self._make_producer()
        cert = self.PhysCert.create({
            "producer_id": prod.id,
            "product_id": self.product.id,
            "destination_country": "Alemania",
            "issue_date": "2026-01-01",
            "expiry_date": "2026-12-31",
        })
        self.assertTrue(cert.id)

    def test_06_phytosanitary_dates(self):
        """Fechas validadas."""
        prod = self._make_producer()
        with self.assertRaises(ValidationError):
            self.PhysCert.create({
                "producer_id": prod.id,
                "product_id": self.product.id,
                "destination_country": "USA",
                "issue_date": "2026-06-01",
                "expiry_date": "2026-01-01",
            })

    def test_07_phytosanitary_inspection(self):
        """Registro de inspección."""
        prod = self._make_producer()
        cert = self.PhysCert.create({
            "producer_id": prod.id,
            "product_id": self.product.id,
            "destination_country": "Japón",
            "issue_date": "2026-01-01",
            "expiry_date": "2026-12-31",
        })
        cert._l10n_ec_register_inspection("approved", "Ing. Pérez")
        self.assertEqual(cert.inspection_result, "approved")
        self.assertEqual(cert.state, "inspected")

    def test_07b_phytosanitary_workflow_states_persist(self):
        """F-02: los estados de flujo no se pierden."""
        prod = self._make_producer()
        cert = self.PhysCert.create({
            "producer_id": prod.id,
            "product_id": self.product.id,
            "destination_country": "Japón",
            "issue_date": "2026-01-01",
            "expiry_date": "2026-12-31",
        })
        self.assertEqual(cert.state, "draft")
        cert._l10n_ec_request()
        cert.invalidate_recordset()
        self.assertEqual(cert.state, "requested")
        cert._l10n_ec_issue("CF-2026-001")
        cert.invalidate_recordset()
        self.assertEqual(cert.state, "issued")
        self.assertEqual(cert.certificate_number, "CF-2026-001")

    def test_07c_phytosanitary_default_validity_from_param(self):
        """F-03: la vigencia por defecto usa magap_certificate_validity_months."""
        self.ICP.set_param("l10n_ec.magap_certificate_validity_months", "12")
        prod = self._make_producer()
        cert = self.PhysCert.create({
            "producer_id": prod.id,
            "product_id": self.product.id,
            "destination_country": "Japón",
            "issue_date": datetime.date.today(),
        })
        expected = datetime.date.today() + datetime.timedelta(days=365)
        self.assertLess(abs((cert.expiry_date - expected).days), 5)

    def test_07d_phytosanitary_expired_cron(self):
        """El cron marca vencidos y alerta al responsable."""
        prod = self._make_producer()
        cert = self.PhysCert.create({
            "producer_id": prod.id,
            "product_id": self.product.id,
            "destination_country": "Japón",
            "issue_date": "2024-01-01",
            "expiry_date": "2025-01-01",
        })
        cert._l10n_ec_issue("CF-2024-001")
        cert._l10n_ec_check_expirations()
        self.assertEqual(cert.state, "expired")
        self.assertTrue(self._activities(cert))

    # ==================================================================
    # Tests: BPA
    # ==================================================================
    def test_08_bpa_created(self):
        """Certificación BPA."""
        prod = self._make_producer()
        bpa = self.BPA.create({
            "producer_id": prod.id,
            "certification_date": "2026-01-01",
            "expiry_date": "2027-01-01",
            "certifying_entity": "SGS",
        })
        self.assertTrue(bpa.id)

    def test_09_bpa_audit_score_validated(self):
        """BPA: ≥80% para aprobar."""
        prod = self._make_producer()
        with self.assertRaises(ValidationError):
            self.BPA.create({
                "producer_id": prod.id,
                "certification_date": "2026-01-01",
                "expiry_date": "2027-01-01",
                "audit_score": 75.0,
                "audit_result": "approved",
            })

    def test_10_bpa_audit_pass(self):
        """BPA: auditoría aprobada con 85% certifica."""
        prod = self._make_producer()
        bpa = self.BPA.create({
            "producer_id": prod.id,
            "certification_date": "2026-01-01",
            "expiry_date": "2027-01-01",
            "audit_score": 85.0,
            "audit_result": "approved",
        })
        self.assertEqual(bpa.state, "draft")
        bpa._l10n_ec_register_audit(85.0, "approved")
        self.assertEqual(bpa.state, "certified")

    def test_10b_bpa_min_score_param(self):
        """F-03: el mínimo BPA se lee de l10n_ec.bpa_min_score."""
        self.ICP.set_param("l10n_ec.bpa_min_score", "90.0")
        prod = self._make_producer()
        bpa = self.BPA.create({
            "producer_id": prod.id,
            "certification_date": "2026-01-01",
            "expiry_date": "2027-01-01",
            "audit_score": 85.0,
        })
        with self.assertRaises(ValidationError):
            bpa._l10n_ec_register_audit(85.0, "approved")

    def test_10c_bpa_workflow_states_persist(self):
        """F-02: los estados de flujo no se pierden."""
        prod = self._make_producer()
        bpa = self.BPA.create({
            "producer_id": prod.id,
            "certification_date": "2026-01-01",
            "expiry_date": "2027-01-01",
        })
        bpa._l10n_ec_start_implementation()
        bpa.invalidate_recordset()
        self.assertEqual(bpa.state, "in_progress")

    def test_10d_bpa_expired_cron(self):
        """El cron marca vencidos y alerta al responsable."""
        prod = self._make_producer()
        bpa = self.BPA.create({
            "producer_id": prod.id,
            "certification_date": "2024-01-01",
            "expiry_date": "2025-01-01",
        })
        bpa._l10n_ec_register_audit(92.0, "approved", "Auditor X")
        bpa._l10n_ec_check_expirations()
        self.assertEqual(bpa.state, "expired")
        self.assertTrue(self._activities(bpa))

    def test_10e_bpa_default_validity_from_param(self):
        """F-03: la vigencia por defecto usa magap_certificate_validity_months."""
        self.ICP.set_param("l10n_ec.magap_certificate_validity_months", "12")
        prod = self._make_producer()
        bpa = self.BPA.create({
            "producer_id": prod.id,
            "certification_date": datetime.date.today(),
        })
        expected = datetime.date.today() + datetime.timedelta(days=365)
        self.assertLess(abs((bpa.expiry_date - expected).days), 5)

    def test_11_bpa_dates(self):
        """Fechas BPA validadas."""
        prod = self._make_producer()
        with self.assertRaises(ValidationError):
            self.BPA.create({
                "producer_id": prod.id,
                "certification_date": "2026-06-01",
                "expiry_date": "2026-01-01",
            })

    def test_12_bpa_register_audit(self):
        """Registro de auditoría BPA."""
        prod = self._make_producer()
        bpa = self.BPA.create({
            "producer_id": prod.id,
            "certification_date": "2026-01-01",
            "expiry_date": "2027-01-01",
        })
        bpa._l10n_ec_register_audit(92.0, "approved", "Auditor X")
        self.assertEqual(bpa.audit_score, 92.0)
        self.assertEqual(bpa.state, "certified")
