# -*- coding: utf-8 -*-
"""Tests for the cacao module.

Locks the variety seeding, fresh→dry conversion and the productive-age
logic (2 years graft, 3 years seed).
"""
from odoo.tests import TransactionCase
from odoo.exceptions import ValidationError
from datetime import date, timedelta


class TestCacao(TransactionCase):

    def setUp(self):
        super().setUp()
        self.Crop = self.env["l10n_ec.crop.catalog"]
        self.Plot = self.env["l10n_ec.crop.plot"]
        self.Variety = self.env["l10n_ec.cacao.variety"]
        self.Tree = self.env["l10n_ec.cacao.tree"]
        self.Harvest = self.env["l10n_ec.cacao.harvest"]
        self.Health = self.env["l10n_ec.cacao.health"]

        self.crop = self.Crop.create({
            "name": "Cacao Test",
            "code": "cacao_test",
            "category": "cacao",
            "harvest_unit": "pod",
        })
        self.plot = self.Plot.create({
            "name": "C-TEST",
            "crop_id": self.crop.id,
            "area_ha": 3.0,
        })

    def test_01_varieties_seeded(self):
        for code in ("ccn51", "nacional", "trinitario"):
            self.assertTrue(
                self.Variety.search([("code", "=", code)], limit=1),
                "variety %s must be seeded" % code,
            )

    def test_02_qr_unique(self):
        self.Tree.create({"qr_code": "Q1", "plot_id": self.plot.id})
        with self.assertRaises(Exception):
            self.Tree.create({"qr_code": "Q1", "plot_id": self.plot.id})

    def test_03_dry_estimate_default_ratio(self):
        h = self.Harvest.create({
            "plot_id": self.plot.id,
            "date": "2026-06-01",
            "fresh_weight_kg": 60.0,
        })
        self.assertAlmostEqual(h.estimate_dry_from_fresh(), 10.0, places=3)

    def test_04_dry_estimate_config_ratio(self):
        self.env["ir.config_parameter"].sudo().set_param(
            "l10n_ec.cacao.fresh_to_dry_ratio", "5.0"
        )
        h = self.Harvest.create({
            "plot_id": self.plot.id,
            "date": "2026-06-01",
            "fresh_weight_kg": 50.0,
        })
        self.assertAlmostEqual(h.estimate_dry_from_fresh(), 10.0, places=3)

    def test_05_negative_pods_rejected(self):
        with self.assertRaises(ValidationError):
            self.Harvest.create({
                "plot_id": self.plot.id,
                "date": "2026-06-01",
                "num_pods": -1,
            })

    def test_06_productive_graft_two_years(self):
        variety = self.Variety.search([("code", "=", "ccn51")], limit=1)
        old_date = date.today() - timedelta(days=3 * 365)
        tree = self.Tree.create({
            "qr_code": "QG",
            "plot_id": self.plot.id,
            "variety_id": variety.id,
            "planting_date": old_date,
            "state": "productive",
        })
        self.assertTrue(tree.is_productive)

    def test_07_not_productive_too_young(self):
        variety = self.Variety.search([("code", "=", "nacional")], limit=1)
        recent = date.today() - timedelta(days=100)
        tree = self.Tree.create({
            "qr_code": "QY",
            "plot_id": self.plot.id,
            "variety_id": variety.id,
            "planting_date": recent,
            "state": "productive",
        })
        self.assertFalse(tree.is_productive)

    def test_08_future_planting_rejected(self):
        with self.assertRaises(ValidationError):
            self.Tree.create({
                "qr_code": "QF",
                "plot_id": self.plot.id,
                "planting_date": date.today() + timedelta(days=10),
            })

    def test_09_negative_affected_trees(self):
        with self.assertRaises(ValidationError):
            self.Health.create({
                "plot_id": self.plot.id,
                "date": "2026-06-01",
                "disease": "moniliasis",
                "affected_trees": -5,
            })

    def test_10_health_record(self):
        h = self.Health.create({
            "plot_id": self.plot.id,
            "date": "2026-06-01",
            "disease": "witches_broom",
            "severity": "medium",
            "affected_trees": 12,
        })
        self.assertEqual(h.disease, "witches_broom")

    def test_11_variety_code_unique(self):
        self.Variety.create({"name": "V1", "code": "v1"})
        with self.assertRaises(Exception):
            self.Variety.create({"name": "V2", "code": "v1"})

    def test_12_negative_dry_rejected(self):
        with self.assertRaises(ValidationError):
            self.Harvest.create({
                "plot_id": self.plot.id,
                "date": "2026-06-01",
                "dry_weight_kg": -1.0,
            })
