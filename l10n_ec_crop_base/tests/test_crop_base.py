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

    # --- Shared sync seam (SomaFood ProductProfile) --------------------
    def test_11_product_crop_type_shared_code(self):
        """l10n_ec_crop_type accepts catalogued shared codes (sync seam)."""
        product = self.env["product.product"].create({
            "name": "Cacao en grano",
            "l10n_ec_crop_type": "cacao",
            "l10n_ec_variety": "Nacional / Arriba",
        })
        self.assertEqual(product.l10n_ec_crop_type, "cacao")
        self.assertEqual(product.l10n_ec_variety, "Nacional / Arriba")

    def test_12_product_crop_type_unknown_code_rejected(self):
        """Unknown crop codes are never accepted (shared-code freeze)."""
        with self.assertRaises(ValidationError):
            self.env["product.product"].create({
                "name": "Producto X",
                "l10n_ec_crop_type": "maiz_transgenico",
            })

    # --- Frozen stage registry + protocol tasks ------------------------
    def test_13_stage_registry_seeded_frozen(self):
        """54 frozen stages seeded (ban_* 16, cof_* 21, cac_* 17)."""
        stage = self.env["l10n_ec.crop.stage"]
        for crop, count in (("banana", 16), ("cacao", 17), ("coffee", 21)):
            n = stage.search_count([("crop_code", "=", crop)])
            self.assertEqual(n, count, "frozen stage count for %s" % crop)

    def test_14_stage_key_frozen_enforced(self):
        """A stage outside the frozen family is rejected."""
        with self.assertRaises(ValidationError):
            self.env["l10n_ec.crop.stage"].create({
                "name": "Etapa inventada",
                "stage_key": "ban_invented_stage",
                "crop_code": "banana",
            })

    def test_15_protocol_task_carries_stage_key(self):
        """A day-after-sowing task carries the frozen stage_key."""
        plot = self.plot_model.create({
            "name": "LOTE-CACAO-T",
            "crop_id": self.catalog.search([("code", "=", "cacao")], limit=1).id,
            "area_ha": 1.0,
        })
        stage = self.env["l10n_ec.crop.stage"].search(
            [("stage_key", "=", "cac_fermentation")], limit=1)
        task = self.env["l10n_ec.crop.protocol.task"].create({
            "name": "Fermentación lote 1",
            "plot_id": plot.id,
            "stage_id": stage.id,
            "das": 0,
            "state": "planned",
        })
        self.assertEqual(task.stage_key, "cac_fermentation")
        self.assertEqual(task.cte_class, "processing")

    def test_16_protocol_task_family_mismatch_rejected(self):
        """A banana stage cannot be scheduled on a cacao plot."""
        plot = self.plot_model.create({
            "name": "LOTE-CACAO-U",
            "crop_id": self.catalog.search([("code", "=", "cacao")], limit=1).id,
            "area_ha": 1.0,
        })
        stage = self.env["l10n_ec.crop.stage"].search(
            [("stage_key", "=", "ban_propping")], limit=1)
        with self.assertRaises(ValidationError):
            self.env["l10n_ec.crop.protocol.task"].create({
                "name": "Mal emparejada",
                "plot_id": plot.id,
                "stage_id": stage.id,
            })

    def test_17_protocol_task_das_non_negative(self):
        plot = self.plot_model.create({
            "name": "LOTE-BAN-T",
            "crop_id": self.catalog.search([("code", "=", "banana")], limit=1).id,
            "area_ha": 1.0,
        })
        stage = self.env["l10n_ec.crop.stage"].search(
            [("stage_key", "=", "ban_desuckering")], limit=1)
        with self.assertRaises(ValidationError):
            self.env["l10n_ec.crop.protocol.task"].create({
                "name": "DAS negativo",
                "plot_id": plot.id,
                "stage_id": stage.id,
                "das": -5,
            })
