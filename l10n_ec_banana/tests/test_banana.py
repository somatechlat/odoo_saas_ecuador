# -*- coding: utf-8 -*-
"""Tests for the banana module.

Locks the agronomic formulas and the ARCSA safety-interval constraint
(the core legal behaviour: never harvest inside the safety window).
"""
from odoo.tests import TransactionCase
from odoo.exceptions import ValidationError
from datetime import date


class TestBanana(TransactionCase):

    def setUp(self):
        super().setUp()
        self.Crop = self.env["l10n_ec.crop.catalog"]
        self.Plot = self.env["l10n_ec.crop.plot"]
        self.Stage = self.env["l10n_ec.banana.growth.stage"]
        self.Treatment = self.env["l10n_ec.banana.treatment"]
        self.Harvest = self.env["l10n_ec.banana.harvest"]
        self.Pest = self.env["l10n_ec.banana.pest"]

        self.crop = self.Catalog = self.Crop.create({
            "name": "Banano Test",
            "code": "banana_test",
            "category": "banana",
            "harvest_unit": "bunch",
        })
        self.plot = self.Plot.create({
            "name": "B-TEST",
            "crop_id": self.crop.id,
            "area_ha": 5.0,
        })

    def test_01_stages_seeded(self):
        for code in ("planting", "vegetative", "flowering", "filling", "harvest"):
            self.assertTrue(
                self.Stage.search([("code", "=", code)], limit=1),
                "growth stage %s must be seeded" % code,
            )

    def test_02_total_weight(self):
        h = self.Harvest.create({
            "plot_id": self.plot.id,
            "date": "2026-06-01",
            "num_bunches": 100,
            "avg_bunch_weight_kg": 18.5,
        })
        self.assertAlmostEqual(h.total_weight_kg, 1850.0, places=2)

    def test_03_negative_bunches_rejected(self):
        with self.assertRaises(ValidationError):
            self.Harvest.create({
                "plot_id": self.plot.id,
                "date": "2026-06-01",
                "num_bunches": -1,
            })

    def test_04_earliest_harvest_date(self):
        t = self.Treatment.create({
            "plot_id": self.plot.id,
            "date": "2026-06-01",
            "product_name": "Fungicida X",
            "safety_interval_days": 10,
        })
        self.assertEqual(t.earliest_harvest_date(), date(2026, 6, 11))

    def test_05_harvest_within_safety_interval_rejected(self):
        self.Treatment.create({
            "plot_id": self.plot.id,
            "date": "2026-06-01",
            "product_name": "Fungicida X",
            "safety_interval_days": 10,
        })
        with self.assertRaises(ValidationError):
            self.Harvest.create({
                "plot_id": self.plot.id,
                "date": "2026-06-05",
                "num_bunches": 10,
            })

    def test_06_harvest_after_safety_interval_allowed(self):
        self.Treatment.create({
            "plot_id": self.plot.id,
            "date": "2026-06-01",
            "product_name": "Fungicida X",
            "safety_interval_days": 10,
        })
        h = self.Harvest.create({
            "plot_id": self.plot.id,
            "date": "2026-06-15",
            "num_bunches": 10,
        })
        self.assertTrue(h.id)

    def test_07_pest_area_within_plot(self):
        with self.assertRaises(ValidationError):
            self.Pest.create({
                "plot_id": self.plot.id,
                "date": "2026-06-01",
                "pest_type": "sigatoka",
                "affected_area_ha": 99.0,
            })

    def test_08_pest_area_ok(self):
        p = self.Pest.create({
            "plot_id": self.plot.id,
            "date": "2026-06-01",
            "pest_type": "moko",
            "affected_area_ha": 2.0,
        })
        self.assertTrue(p.id)

    def test_09_stage_code_unique(self):
        self.Stage.create({"name": "T1", "code": "t1"})
        with self.assertRaises(Exception):
            self.Stage.create({"name": "T2", "code": "t1"})

    def test_10_negative_safety_interval_rejected(self):
        with self.assertRaises(ValidationError):
            self.Treatment.create({
                "plot_id": self.plot.id,
                "date": "2026-06-01",
                "product_name": "X",
                "safety_interval_days": -1,
            })

    def test_11_harvest_reject_negative_weight(self):
        with self.assertRaises(ValidationError):
            self.Harvest.create({
                "plot_id": self.plot.id,
                "date": "2026-06-01",
                "num_bunches": 5,
                "avg_bunch_weight_kg": -2.0,
            })

    def test_12_treatment_types(self):
        t = self.Treatment.create({
            "plot_id": self.plot.id,
            "date": "2026-06-01",
            "product_name": "Fert",
            "treatment_type": "fertilizer",
            "safety_interval_days": 0,
        })
        self.assertEqual(t.treatment_type, "fertilizer")
