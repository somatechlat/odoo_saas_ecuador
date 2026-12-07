# -*- coding: utf-8 -*-
"""
Tests para MAATE — Registro Ambiental, Agua, Huella de Carbono.
"""
import datetime
from odoo.tests.common import TransactionCase
from odoo.exceptions import ValidationError


class TestEnvironmental(TransactionCase):
    """Tests para registro ambiental, uso de agua y huella de carbono."""

    def setUp(self):
        super().setUp()
        self.Registration = self.env["l10n_ec.environmental.registration"]
        self.WasteManifest = self.env["l10n_ec.waste.manifest"]
        self.WaterUsage = self.env["l10n_ec.water.usage"]
        self.CarbonFootprint = self.env["l10n_ec.carbon.footprint"]
        self.company = self.env.company

    # ==================================================================
    # Tests: registro ambiental
    # ==================================================================
    def test_01_registration_created(self):
        """Registro se crea correctamente."""
        reg = self.Registration.create({
            "activity_name": "Cultivo de plantas medicinales",
            "activity_classification": "ii",
            "province": "Pichincha",
        })
        self.assertTrue(reg.id)

    def test_02_registration_approve(self):
        """Aprobación del registro."""
        reg = self.Registration.create({
            "activity_name": "Procesamiento",
            "activity_classification": "i",
        })
        reg._l10n_ec_approve("REG-2026-001")
        self.assertEqual(reg.state, "approved")
        self.assertEqual(reg.registration_number, "REG-2026-001")

    def test_03_registration_dates(self):
        """Fechas validadas."""
        with self.assertRaises(ValidationError):
            self.Registration.create({
                "activity_name": "Test",
                "activity_classification": "i",
                "registration_date": "2026-06-01",
                "expiry_date": "2026-01-01",
            })

    # ==================================================================
    # Tests: residuos peligrosos
    # ==================================================================
    def test_04_waste_manifest_created(self):
        """Manifiesto de residuos."""
        manifest = self.WasteManifest.create({
            "waste_type": "biologico",
            "waste_description": "Residuos de laboratorio",
            "quantity_kg": 25.0,
            "manifest_date": "2026-01-15",
        })
        self.assertTrue(manifest.id)
        self.assertEqual(manifest.state, "draft")

    def test_05_waste_disposed(self):
        """Disposición final."""
        manifest = self.WasteManifest.create({
            "waste_type": "quimico",
            "quantity_kg": 10.0,
        })
        manifest._l10n_ec_mark_disposed()
        self.assertEqual(manifest.state, "disposed")

    # ==================================================================
    # Tests: uso de agua
    # ==================================================================
    def test_06_water_usage_created(self):
        """Registro mensual de uso de agua."""
        usage = self.WaterUsage.create({
            "company_id": self.company.id,
            "period_year": 2026,
            "period_month": 6,
            "water_source": "surface",
            "water_volume_m3": 500.0,
        })
        self.assertTrue(usage.id)
        self.assertIn("Junio", usage.name)

    def test_07_water_usage_month_validated(self):
        """Mes entre 1 y 12."""
        with self.assertRaises(ValidationError):
            self.WaterUsage.create({
                "company_id": self.company.id,
                "period_year": 2026,
                "period_month": 13,
                "water_source": "surface",
            })

    def test_08_water_usage_negative_rejected(self):
        """Volumen no puede ser negativo."""
        with self.assertRaises(ValidationError):
            self.WaterUsage.create({
                "company_id": self.company.id,
                "period_year": 2026,
                "period_month": 6,
                "water_source": "surface",
                "water_volume_m3": -100.0,
            })

    def test_09_water_report_to_anha(self):
        """Reporte a ANHA."""
        usage = self.WaterUsage.create({
            "company_id": self.company.id,
            "period_year": 2026,
            "period_month": 6,
            "water_source": "groundwater",
            "water_volume_m3": 200.0,
        })
        usage._l10n_ec_report_to_anha()
        self.assertEqual(usage.state, "reported")
        self.assertTrue(usage.anha_report_date)

    # ==================================================================
    # Tests: huella de carbono
    # ==================================================================
    def test_10_carbon_footprint_total(self):
        """Total = suma de alcances."""
        cf = self.CarbonFootprint.create({
            "company_id": self.company.id,
            "period_year": 2025,
            "scope1_fuel_co2e": 10.0,
            "scope2_electricity_co2e": 5.0,
            "scope3_transport_co2e": 3.0,
        })
        self.assertAlmostEqual(cf.total_co2e, 18.0)

    def test_11_carbon_footprint_scope_summary(self):
        """Resumen por alcance."""
        cf = self.CarbonFootprint.create({
            "company_id": self.company.id,
            "period_year": 2025,
            "scope1_fuel_co2e": 10.0,
            "scope1_fleet_co2e": 5.0,
            "scope2_electricity_co2e": 8.0,
            "scope3_transport_co2e": 2.0,
            "scope3_waste_co2e": 1.0,
        })
        summary = cf._l10n_ec_get_scope_summary()
        self.assertAlmostEqual(summary["scope1"], 15.0)
        self.assertAlmostEqual(summary["scope2"], 8.0)
        self.assertAlmostEqual(summary["scope3"], 3.0)
        self.assertAlmostEqual(summary["total"], 26.0)

    def test_12_carbon_footprint_negative_rejected(self):
        """Emisiones no negativas."""
        with self.assertRaises(ValidationError):
            self.CarbonFootprint.create({
                "company_id": self.company.id,
                "period_year": 2025,
                "scope1_fuel_co2e": -5.0,
            })

    def test_13_carbon_footprint_report(self):
        """Reporte de huella."""
        cf = self.CarbonFootprint.create({
            "company_id": self.company.id,
            "period_year": 2025,
        })
        cf._l10n_ec_report()
        self.assertEqual(cf.state, "reported")
        self.assertTrue(cf.report_date)
