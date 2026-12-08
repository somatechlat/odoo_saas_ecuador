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
                "cause_type": "disease",
                "cause_code": "moniliasis",
                "affected_trees": -5,
            })

    def test_10_health_record(self):
        h = self.Health.create({
            "plot_id": self.plot.id,
            "date": "2026-06-01",
            "cause_type": "disease",
            "cause_code": "witches_broom",
            "severity": "medium",
            "affected_trees": 12,
        })
        self.assertEqual(h.cause_code, "witches_broom")
        self.assertEqual(h.cause_type, "disease")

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

    def test_13_cause_code_type_coherence(self):
        # A pest code under the disease type breaks the catalog groups.
        with self.assertRaises(ValidationError):
            self.Health.create({
                "plot_id": self.plot.id,
                "date": "2026-06-01",
                "cause_type": "disease",
                "cause_code": "monalonion",
            })
        # A nutrient-deficiency code under the pest type is equally invalid.
        with self.assertRaises(ValidationError):
            self.Health.create({
                "plot_id": self.plot.id,
                "date": "2026-06-01",
                "cause_type": "pest",
                "cause_code": "def_n",
            })
        # Coherent pairs (one per group) are accepted.
        for cause_type, cause_code in (
            ("disease", "black_pod"),
            ("pest", "carmenta"),
            ("nutrient_deficiency", "def_b"),
            ("other", "other"),
        ):
            h = self.Health.create({
                "plot_id": self.plot.id,
                "date": "2026-06-01",
                "cause_type": cause_type,
                "cause_code": cause_code,
            })
            self.assertEqual(h.cause_type, cause_type)
            self.assertEqual(h.cause_code, cause_code)

    def test_14_ai_confidence_bounds(self):
        base = {
            "plot_id": self.plot.id,
            "date": "2026-06-01",
            "cause_type": "disease",
            "cause_code": "moniliasis",
        }
        with self.assertRaises(ValidationError):
            self.Health.create(dict(base, ai_confidence=1.5))
        with self.assertRaises(ValidationError):
            self.Health.create(dict(base, ai_confidence=-0.1))
        h = self.Health.create(dict(base, ai_confidence=0.87))
        self.assertAlmostEqual(h.ai_confidence, 0.87)

    def test_15_record_ai_result_known_code(self):
        h = self.Health.create({
            "plot_id": self.plot.id,
            "date": "2026-06-01",
            "cause_type": "other",
            "cause_code": "other",
        })
        h.action_record_ai_result({
            "cause_code": "moniliasis",
            "cause_label": "Moniliasis / Mazorca Helada (Moniliophthora roreri)",
            "confidence": 0.91,
            "recommendation": "Eliminar mazorcas enfermas y aplicar fungicida cuproso.",
            "agent_ref": "sft-plant-diag-0001",
            "raw": '{"cause_code": "moniliasis", "confidence": 0.91}',
        })
        self.assertEqual(h.cause_code, "moniliasis")
        self.assertEqual(h.cause_type, "disease")
        self.assertEqual(h.diagnosis_source, "mixed")
        self.assertEqual(
            h.ai_diagnosis,
            "Moniliasis / Mazorca Helada (Moniliophthora roreri)",
        )
        self.assertAlmostEqual(h.ai_confidence, 0.91)
        self.assertTrue(h.ai_recommendation)
        self.assertEqual(h.ai_agent_ref, "sft-plant-diag-0001")
        self.assertIn("moniliasis", h.ai_raw)

    def test_16_record_ai_result_unknown_code(self):
        h = self.Health.create({
            "plot_id": self.plot.id,
            "date": "2026-06-01",
            "cause_type": "pest",
            "cause_code": "monalonion",
        })
        h.action_record_ai_result({
            "cause_code": "not_a_catalog_code",
            "cause_label": "Plaga desconocida",
            "confidence": 0.4,
            "recommendation": "Observación manual recomendada.",
            "agent_ref": "sft-plant-diag-0002",
            "raw": '{"cause_code": "not_a_catalog_code"}',
        })
        # Unknown code: the manual catalog fields are never guessed.
        self.assertEqual(h.cause_code, "monalonion")
        self.assertEqual(h.cause_type, "pest")
        self.assertEqual(h.diagnosis_source, "mixed")
        self.assertEqual(h.ai_diagnosis, "Plaga desconocida")
        self.assertIn("not_a_catalog_code", h.ai_raw)

    def test_17_ai_payload(self):
        partner = self.env["res.partner"].create({
            "name": "Finca Test",
            "city": "Guayaquil",
        })
        self.plot.partner_id = partner
        self.plot.altitude_m = 620.0
        h = self.Health.create({
            "plot_id": self.plot.id,
            "date": "2026-06-01",
            "cause_type": "disease",
            "cause_code": "moniliasis",
            "symptoms_text": "Manchas grasientas en mazorcas.",
        })
        payload = h.action_ai_payload()[0]
        self.assertFalse(payload["image"])
        self.assertEqual(payload["symptoms_text"], "Manchas grasientas en mazorcas.")
        self.assertEqual(payload["crop_type"], "cacao_test")
        self.assertEqual(payload["plot_ref"], self.plot.id)
        self.assertIsNone(payload["tree_id"])
        self.assertEqual(payload["region"], "Guayaquil")
        self.assertAlmostEqual(payload["altitude"], 620.0)
        # Optional tree scope comes from the context.
        scoped = h.with_context(tree_id=42).action_ai_payload()[0]
        self.assertEqual(scoped["tree_id"], 42)
