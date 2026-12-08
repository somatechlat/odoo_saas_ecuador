# -*- coding: utf-8 -*-
"""Tests for crop base (catalog, plot, harvest).

The crop code list is the shared identifier set between Odoo and SomaFood.
These tests lock the defaults and the agronomic formulas.
"""
from odoo.tests import TransactionCase
from odoo.exceptions import ValidationError


class TestCropBase(TransactionCase):

    def setUp(self):
        super().setUp()
        self.catalog = self.env["l10n_ec.crop.catalog"]
        self.plot_model = self.env["l10n_ec.crop.plot"]
        self.harvest_model = self.env["l10n_ec.crop.harvest"]

    def test_01_default_crops_seeded(self):
        """banana, cacao, coffee are seeded as shared codes."""
        for code in ("banana", "cacao", "coffee"):
            rec = self.catalog.search([("code", "=", code)], limit=1)
            self.assertTrue(rec, "crop code %s must be seeded" % code)

    def test_02_code_unique(self):
        """Crop code is unique (shared key)."""
        self.catalog.create({"name": "Test", "code": "X1", "category": "other"})
        with self.assertRaises(Exception):
            self.catalog.create({"name": "Dup", "code": "X1", "category": "other"})

    def test_03_plant_count(self):
        """plant_count = area_ha × density_per_ha."""
        crop = self.catalog.search([("code", "=", "banana")], limit=1)
        plot = self.plot_model.create({
            "name": "P1",
            "crop_id": crop.id,
            "area_ha": 5.0,
            "density_per_ha": 2000.0,
        })
        self.assertEqual(plot.plant_count, 10000.0)

    def test_04_density_defaults_from_catalog(self):
        """Density defaults from the crop catalog when not set."""
        crop = self.catalog.search([("code", "=", "cacao")], limit=1)
        plot = self.plot_model.create({
            "name": "P2",
            "crop_id": crop.id,
            "area_ha": 2.0,
        })
        self.assertEqual(plot.density_per_ha, crop.default_density_per_ha)

    def test_05_area_must_be_positive(self):
        crop = self.catalog.search([("code", "=", "coffee")], limit=1)
        with self.assertRaises(ValidationError):
            self.plot_model.create({
                "name": "P3",
                "crop_id": crop.id,
                "area_ha": -1.0,
            })

    def test_06_yield_per_ha(self):
        """yield_kg_per_ha = total_harvest_kg ÷ area_ha."""
        crop = self.catalog.search([("code", "=", "coffee")], limit=1)
        plot = self.plot_model.create({
            "name": "P4",
            "crop_id": crop.id,
            "area_ha": 4.0,
        })
        self.harvest_model.create({
            "plot_id": plot.id,
            "date": "2026-06-01",
            "quantity": 100.0,
            "weight_kg": 500.0,
        })
        self.harvest_model.create({
            "plot_id": plot.id,
            "date": "2026-07-01",
            "quantity": 80.0,
            "weight_kg": 300.0,
        })
        self.assertEqual(plot.total_harvest_kg, 800.0)
        self.assertAlmostEqual(plot.yield_kg_per_ha(), 200.0, places=2)

    def test_07_harvest_negative_rejected(self):
        crop = self.catalog.search([("code", "=", "banana")], limit=1)
        plot = self.plot_model.create({
            "name": "P5", "crop_id": crop.id, "area_ha": 1.0,
        })
        with self.assertRaises(ValidationError):
            self.harvest_model.create({
                "plot_id": plot.id,
                "date": "2026-06-01",
                "quantity": -5.0,
            })

    def test_08_banana_harvest_unit(self):
        """Banana harvest unit is bunches (racimos)."""
        crop = self.catalog.search([("code", "=", "banana")], limit=1)
        self.assertEqual(crop.harvest_unit, "bunch")

    def test_09_cacao_harvest_unit(self):
        """Cacao harvest unit is pods (mazorcas)."""
        crop = self.catalog.search([("code", "=", "cacao")], limit=1)
        self.assertEqual(crop.harvest_unit, "pod")

    def test_10_extensible_crop(self):
        """New crops can be added (extensible catalog)."""
        rec = self.catalog.create({
            "name": "Caña",
            "code": "sugarcane",
            "category": "grain",
            "harvest_unit": "kg",
        })
        self.assertTrue(rec.id)
        self.assertEqual(rec.code, "sugarcane")
