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


#: Expected CTE class per stage, frozen from SomaFood docs/29
#: §3 lifecycle table (where §3 names the stage/range) or the first
#: code of the stage's §4/§5 class-note column.  This table is the
#: regression oracle for the "everything was 'other'" extraction bug.
EXPECTED_STAGE_CLASSES = {
    # Banana (16)
    "ban_nursery_propagation": "agronomic_activity",
    "ban_planting_establishment": "agronomic_activity",
    "ban_desuckering": "agronomic_activity",
    "ban_deleafing": "agronomic_activity",
    "ban_flowering_bunch_development": "agronomic_activity",
    "ban_bunch_bagging_tagging": "agronomic_activity",
    "ban_propping": "agronomic_activity",
    "ban_harvest_bunch_cutting": "harvest",
    "ban_dehandling": "initial_packing",
    "ban_washing_delatexing": "quality",
    "ban_crown_treatment": "quality",
    "ban_grading_cluster_packing": "initial_packing",
    "ban_palletizing_cooling": "cooling",
    "ban_export_transport": "shipping",
    "ban_ripening": "processing",
    "ban_dispatch_distribution": "shipping",
    # Coffee (21)
    "cof_nursery_propagation": "agronomic_activity",
    "cof_shade_establishment": "agronomic_activity",
    "cof_field_planting": "agronomic_activity",
    "cof_field_establishment": "agronomic_activity",
    "cof_fertilization": "agronomic_activity",
    "cof_pruning_desuckering": "agronomic_activity",
    "cof_shade_management": "agronomic_activity",
    "cof_flowering_fruit_development": "agronomic_activity",
    "cof_pest_disease_management": "agronomic_activity",
    "cof_harvest_picking": "harvest",
    "cof_cherry_reception_sorting": "quality",
    "cof_pulping": "processing",
    "cof_fermentation": "processing",
    "cof_washing_grading": "processing",
    "cof_drying": "processing",
    "cof_resting_conditioning": "processing",
    "cof_hulling": "processing",
    "cof_cleaning_grading_sorting": "initial_packing",
    "cof_quality_classification": "quality",
    "cof_storage": "quality",
    "cof_export_shipping": "shipping",
    # Cacao (17)
    "cac_nursery_seedling": "agronomic_activity",
    "cac_grafting_clone_production": "agronomic_activity",
    "cac_hardening_off": "agronomic_activity",
    "cac_field_planting": "agronomic_activity",
    "cac_shade_management": "agronomic_activity",
    "cac_weeding_slashing": "agronomic_activity",
    "cac_formative_pruning": "agronomic_activity",
    "cac_sanitary_pruning": "agronomic_activity",
    "cac_phytosanitary_management": "agronomic_activity",
    "cac_flowering_pollination": "agronomic_activity",
    "cac_harvest_pod_picking": "harvest",
    "cac_pod_breaking": "processing",
    "cac_fermentation": "processing",
    "cac_drying": "processing",
    "cac_grading_cut_test": "initial_packing",
    "cac_bagging_storage": "initial_packing",
    "cac_export_shipping": "shipping",
}

#: Spot-check stages (subset of the frozen table) asserted one by one so a
#: table-wide drift is readable in the failure output.
SPOT_CHECKED_CLASSES = {
    "ban_harvest_bunch_cutting": "harvest",
    "ban_grading_cluster_packing": "initial_packing",
    "ban_palletizing_cooling": "cooling",
    "ban_ripening": "processing",
    "ban_export_transport": "shipping",
    "ban_dispatch_distribution": "shipping",
    "ban_dehandling": "initial_packing",
    "ban_washing_delatexing": "quality",
    "cof_harvest_picking": "harvest",
    "cof_pulping": "processing",
    "cof_fermentation": "processing",
    "cof_drying": "processing",
    "cof_hulling": "processing",
    "cof_cleaning_grading_sorting": "initial_packing",
    "cof_quality_classification": "quality",
    "cof_export_shipping": "shipping",
    "cac_harvest_pod_picking": "harvest",
    "cac_pod_breaking": "processing",
    "cac_fermentation": "processing",
    "cac_drying": "processing",
    "cac_grading_cut_test": "initial_packing",
    "cac_bagging_storage": "initial_packing",
    "cac_export_shipping": "shipping",
}

#: Frozen class histogram over the 54 stages (docs/29 derivation).
EXPECTED_CLASS_COUNTS = {
    "agronomic_activity": 26,
    "harvest": 3,
    "cooling": 1,
    "initial_packing": 5,
    "processing": 10,
    "shipping": 4,
    "quality": 5,
}


class TestStageClassesRegression(unittest.TestCase):
    """Regression tests for the STAGE_CLASSES extraction bug (2026-12-08).

    The bug left every stage with class ``other``; these tests pin the
    derived classes so the failure cannot recur silently.
    """

    def test_no_stage_classified_other(self):
        for key, cls in S.STAGE_CLASSES.items():
            self.assertNotEqual(
                cls, "other",
                "%s must have a real CTE class, not 'other'" % key)

    def test_expected_class_table(self):
        self.assertEqual(S.STAGE_CLASSES, EXPECTED_STAGE_CLASSES)

    def test_spot_checked_stages(self):
        for key, expected in SPOT_CHECKED_CLASSES.items():
            self.assertEqual(
                S.STAGE_CLASSES[key], expected,
                "%s must be %r" % (key, expected))

    def test_class_counts(self):
        counts = {}
        for cls in S.STAGE_CLASSES.values():
            counts[cls] = counts.get(cls, 0) + 1
        self.assertEqual(counts, EXPECTED_CLASS_COUNTS)
        self.assertEqual(sum(counts.values()), 54)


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
