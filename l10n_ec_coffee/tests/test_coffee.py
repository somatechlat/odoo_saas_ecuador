# -*- coding: utf-8 -*-
"""Tests for the coffee module.

Locks the roasting shrinkage formula, specialty threshold and the
mock-recall traceability chain.
"""
from odoo.tests import TransactionCase
from odoo.exceptions import ValidationError


class TestCoffee(TransactionCase):

    def setUp(self):
        super().setUp()
        self.Crop = self.env["l10n_ec.crop.catalog"]
        self.Plot = self.env["l10n_ec.crop.plot"]
        self.Lot = self.env["l10n_ec.coffee.lot"]
        self.Quality = self.env["l10n_ec.coffee.quality"]
        self.Roasting = self.env["l10n_ec.coffee.roasting"]
        self.Trace = self.env["l10n_ec.coffee.traceability"]

        self.crop = self.Crop.create({
            "name": "Café Test",
            "code": "coffee_test",
            "category": "coffee",
            "harvest_unit": "kg",
        })
        self.plot = self.Plot.create({
            "name": "CF-TEST",
            "crop_id": self.crop.id,
            "area_ha": 4.0,
        })
        self.lot = self.Lot.create({
            "name": "LOT-CF-1",
            "plot_id": self.plot.id,
            "process": "washed",
            "weight_kg": 500.0,
        })

    def test_01_lot_code_unique(self):
        with self.assertRaises(Exception):
            self.Lot.create({"name": "LOT-CF-1", "weight_kg": 1.0})

    def test_02_shrinkage(self):
        r = self.Roasting.create({
            "lot_id": self.lot.id,
            "date": "2026-06-01",
            "green_kg": 100.0,
            "roasted_kg": 85.0,
        })
        self.assertAlmostEqual(r.shrinkage_pct, 15.0, places=3)

    def test_03_roasted_exceeds_green_rejected(self):
        with self.assertRaises(ValidationError):
            self.Roasting.create({
                "lot_id": self.lot.id,
                "date": "2026-06-01",
                "green_kg": 50.0,
                "roasted_kg": 60.0,
            })

    def test_04_specialty_threshold(self):
        q = self.Quality.create({
            "lot_id": self.lot.id,
            "date": "2026-06-01",
            "sca_score": 82.0,
        })
        self.assertTrue(q.is_specialty)

    def test_05_not_specialty(self):
        q = self.Quality.create({
            "lot_id": self.lot.id,
            "date": "2026-06-01",
            "sca_score": 78.0,
        })
        self.assertFalse(q.is_specialty)

    def test_06_sca_out_of_range(self):
        with self.assertRaises(ValidationError):
            self.Quality.create({
                "lot_id": self.lot.id,
                "date": "2026-06-01",
                "sca_score": 130.0,
            })

    def test_07_moisture_out_of_band(self):
        lot = self.Lot.create({
            "name": "LOT-CF-2", "weight_kg": 10.0, "moisture_pct": 15.0,
        })
        self.assertTrue(lot.moisture_out_of_band)

    def test_08_moisture_in_band(self):
        lot = self.Lot.create({
            "name": "LOT-CF-3", "weight_kg": 10.0, "moisture_pct": 11.0,
        })
        self.assertFalse(lot.moisture_out_of_band)

    def test_09_moisture_range_rejected(self):
        with self.assertRaises(ValidationError):
            self.Lot.create({
                "name": "LOT-CF-4", "weight_kg": 10.0, "moisture_pct": 150.0,
            })

    def test_10_mock_recall_chain(self):
        for stage, ref in (("farm", "finca"), ("roasting", "tostado"),
                           ("client", "factura")):
            self.Trace.create({
                "lot_id": self.lot.id,
                "plot_id": self.plot.id,
                "stage": stage,
                "date": "2026-06-01",
                "quantity_kg": 100.0,
                "reference": ref,
            })
        node = self.Trace.search([("lot_id", "=", self.lot.id)], limit=1)
        chain = node.mock_recall()
        self.assertEqual(len(chain), 3)
        stages = [c["stage"] for c in chain]
        self.assertEqual(stages, ["farm", "roasting", "client"])

    def test_11_negative_weight(self):
        with self.assertRaises(ValidationError):
            self.Lot.create({"name": "LOT-CF-5", "weight_kg": -1.0})

    def test_12_negative_trace_qty(self):
        with self.assertRaises(ValidationError):
            self.Trace.create({
                "lot_id": self.lot.id,
                "date": "2026-06-01",
                "quantity_kg": -5.0,
            })
