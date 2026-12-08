# -*- coding: utf-8 -*-
"""Standalone tests for the frozen crop stage contract (stage_keys).

Runs WITHOUT Odoo:

    python3 l10n_ec_crop_base/tests/test_stage_keys_standalone.py

The stage keys mirror SomaFood docs/29_CROP_PROCESS_PACKS.md §3–§5
one-to-one (freeze 2026-12-08) — these tests freeze the shared identity.
"""
import os
import sys
import unittest
import xml.etree.ElementTree as ET

_HERE = os.path.dirname(os.path.abspath(__file__))
_PKG = os.path.dirname(_HERE)
if _PKG not in sys.path:
    sys.path.insert(0, _PKG)

import stage_keys as S  # noqa: E402

STAGE_XML = os.path.join(_PKG, "data", "crop_stage_data.xml")


class TestFrozenKeys(unittest.TestCase):
    def test_counts_frozen(self):
        self.assertEqual(len(S.STAGE_KEYS["banana"]), 16)
        self.assertEqual(len(S.STAGE_KEYS["plantain"]), 16)
        self.assertEqual(len(S.STAGE_KEYS["cacao"]), 17)
        self.assertEqual(len(S.STAGE_KEYS["coffee"]), 21)

    def test_plantain_shares_banana_identity(self):
        self.assertEqual(S.STAGE_KEYS["plantain"], S.STAGE_KEYS["banana"])

    def test_prefix_per_family(self):
        for key in S.STAGE_KEYS["banana"]:
            self.assertTrue(key.startswith("ban_"), key)
        for key in S.STAGE_KEYS["cacao"]:
            self.assertTrue(key.startswith("cac_"), key)
        for key in S.STAGE_KEYS["coffee"]:
            self.assertTrue(key.startswith("cof_"), key)

    def test_cacao_spelling_frozen(self):
        """Crop is 'cacao' (cac_*), never 'cocoa' (coc_*)."""
        for key in S.STAGE_KEYS["cacao"]:
            self.assertFalse(key.startswith("coc_"), key)

    def test_keys_snake_case_ascii(self):
        for keys in S.STAGE_KEYS.values():
            for key in keys:
                self.assertRegex(key, r"^[a-z]{3}_[a-z0-9_]+$")

    def test_labels_and_classes_cover_all_keys(self):
        all_keys = {k for keys in S.STAGE_KEYS.values() for k in keys}
        self.assertEqual(set(S.STAGE_LABELS), all_keys)
        self.assertEqual(set(S.STAGE_CLASSES), all_keys)

    def test_cte_classes_valid(self):
        for key, cls in S.STAGE_CLASSES.items():
            self.assertIn(cls, S.CLASS_LABELS, key)

    def test_first_and_last_stage_per_crop(self):
        self.assertEqual(S.STAGE_KEYS["banana"][0], "ban_nursery_propagation")
        self.assertEqual(S.STAGE_KEYS["banana"][-1],
                         "ban_dispatch_distribution")
        self.assertEqual(S.STAGE_KEYS["cacao"][-1], "cac_export_shipping")
        self.assertEqual(S.STAGE_KEYS["coffee"][-1], "cof_export_shipping")

    def test_frozen_process_stages_present(self):
        for key in ("cac_pod_breaking", "cac_fermentation", "cac_drying",
                    "cac_grading_cut_test", "ban_bunch_bagging_tagging",
                    "ban_palletizing_cooling", "cof_pulping",
                    "cof_fermentation", "cof_drying", "cof_hulling"):
            self.assertIn(key, S.STAGE_LABELS)


class TestValidation(unittest.TestCase):
    def test_stage_key_valid(self):
        self.assertTrue(S.stage_key_valid("banana", "ban_propping"))
        self.assertTrue(S.stage_key_valid("plantain", "ban_propping"))
        self.assertTrue(S.stage_key_valid("cacao", "cac_fermentation"))
        self.assertTrue(S.stage_key_valid("coffee", "cof_drying"))

    def test_stage_key_cross_family_rejected(self):
        self.assertFalse(S.stage_key_valid("cacao", "ban_propping"))
        self.assertFalse(S.stage_key_valid("banana", "coc_fermentation"))
        self.assertFalse(S.stage_key_valid("banana", "cac_fermentation"))

    def test_unknown_never_guessed(self):
        self.assertFalse(S.stage_key_valid(None, "ban_propping"))
        self.assertFalse(S.stage_key_valid("cannabis", "ban_propping"))
        self.assertFalse(S.stage_key_valid("banana", "ban_new_stage"))
        self.assertFalse(S.stage_key_valid("banana", ""))

    def test_family_for_category(self):
        self.assertEqual(S.family_for_category("banana"), "ban_")
        self.assertEqual(S.family_for_category("cacao"), "cac_")
        self.assertEqual(S.family_for_category("coffee"), "cof_")
        self.assertIsNone(S.family_for_category("medicinal"))
        self.assertIsNone(S.family_for_category(None))


class TestStageDataXml(unittest.TestCase):
    """The shipped registry must mirror the frozen contract exactly."""

    @classmethod
    def setUpClass(cls):
        tree = ET.parse(STAGE_XML)
        cls.records = []
        for rec in tree.getroot().iter("record"):
            fields = {}
            for f in rec.findall("field"):
                fields[f.get("name")] = (f.text or "").strip()
            cls.records.append((rec.get("id"), fields))

    def test_fifty_four_records(self):
        self.assertEqual(len(self.records), 54)

    def test_records_match_frozen_keys(self):
        data_keys = {(f["crop_code"], f["stage_key"]) for _, f in self.records}
        expected = set()
        for crop in ("banana", "cacao", "coffee"):
            for key in S.STAGE_KEYS[crop]:
                expected.add((crop, key))
        self.assertEqual(data_keys, expected)

    def test_unique_per_crop(self):
        pairs = [(f["crop_code"], f["stage_key"]) for _, f in self.records]
        self.assertEqual(len(pairs), len(set(pairs)))

    def test_sequences_unique_per_crop(self):
        per_crop = {}
        for _, f in self.records:
            per_crop.setdefault(f["crop_code"], set()).add(int(f["sequence"]))
        for crop, seqs in per_crop.items():
            self.assertEqual(
                sorted(seqs), list(range(1, len(seqs) + 1)),
                "%s sequences must be 1..N in process order" % crop)

    def test_cte_class_valid(self):
        for xml_id, f in self.records:
            self.assertIn(f["cte_class"], S.CLASS_LABELS, xml_id)

    def test_stage_class_matches_contract(self):
        for xml_id, f in self.records:
            self.assertEqual(
                f["cte_class"], S.STAGE_CLASSES[f["stage_key"]], xml_id)

    def test_labels_match_contract(self):
        for xml_id, f in self.records:
            self.assertEqual(
                f["name"], S.STAGE_LABELS[f["stage_key"]], xml_id)


if __name__ == "__main__":
    unittest.main(verbosity=2)
