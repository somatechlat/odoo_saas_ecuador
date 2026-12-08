# -*- coding: utf-8 -*-
"""Standalone tests for the cacao post-harvest processing rules.

Runs WITHOUT Odoo:

    python3 l10n_ec_cacao/tests/test_cacao_processing_standalone.py

Locks the documented control parameters of the R5b chain (SomaFood
docs/29 §5 rows 12–15): pod breaking, fermentation (45–50 °C, pH ≈ 3.5 →
≈ 4.5, 5–8 days, turning schedule), drying (6–8 % moisture, ≤ 60 °C) and
the ISO 2451 cut test (300 beans, grades I/II).
"""
import os
import sys
import unittest
from datetime import date, datetime

_HERE = os.path.dirname(os.path.abspath(__file__))
_CACAO = os.path.dirname(_HERE)
_REPO = os.path.dirname(_CACAO)
for _p in (_CACAO, os.path.join(_REPO, "l10n_ec_crop_base")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import cacao_processing_rules as R  # noqa: E402
import stage_keys as S  # noqa: E402


class TestFrozenStageKeys(unittest.TestCase):
    def test_stage_key_constants_match_frozen_contract(self):
        self.assertEqual(R.STAGE_POD_BREAKING, "cac_pod_breaking")
        self.assertEqual(R.STAGE_FERMENTATION, "cac_fermentation")
        self.assertEqual(R.STAGE_DRYING, "cac_drying")
        self.assertEqual(R.STAGE_CUT_TEST, "cac_grading_cut_test")

    def test_stage_keys_in_peer_registry(self):
        for key in R.PROCESSING_STAGE_KEYS:
            self.assertIn(key, S.STAGE_KEYS["cacao"], key)

    def test_process_order(self):
        self.assertEqual(
            list(R.PROCESSING_STAGE_KEYS),
            ["cac_pod_breaking", "cac_fermentation", "cac_drying",
             "cac_grading_cut_test"])


class TestPodBreaking(unittest.TestCase):
    def test_within_documented_window(self):
        self.assertTrue(R.pod_storage_assessment(3.0)["conforms"])
        self.assertTrue(R.pod_storage_assessment(0.0)["conforms"])

    def test_beyond_four_days_flagged(self):
        result = R.pod_storage_assessment(5.0)
        self.assertFalse(result["conforms"])
        self.assertTrue(result["issues"])

    def test_not_assessable_without_harvest_dates(self):
        self.assertIsNone(R.pod_storage_assessment(None)["conforms"])


class TestFermentation(unittest.TestCase):
    def test_documented_run_conforms(self):
        result = R.fermentation_assessment(
            temp_peak_c=48.0, ph_start=3.5, ph_end=4.5, duration_days=6.0)
        self.assertTrue(result["conforms"])

    def test_peak_temperature_window(self):
        self.assertTrue(R.fermentation_assessment(temp_peak_c=45.0)["checks"]
                        ["temp_peak_45_50"])
        self.assertTrue(R.fermentation_assessment(temp_peak_c=50.0)["checks"]
                        ["temp_peak_45_50"])
        self.assertFalse(R.fermentation_assessment(temp_peak_c=52.0)["checks"]
                         ["temp_peak_45_50"])
        self.assertFalse(R.fermentation_assessment(temp_peak_c=43.0)["checks"]
                         ["temp_peak_45_50"])

    def test_ph_targets_and_trajectory(self):
        result = R.fermentation_assessment(
            ph_start=3.5, ph_end=4.5, duration_days=6.0)
        self.assertTrue(result["conforms"])
        bad = R.fermentation_assessment(
            ph_start=3.5, ph_end=3.9, duration_days=6.0)
        self.assertFalse(bad["checks"]["ph_end_target"])
        # The trajectory still rises (3.5 → 3.9) — only the endpoint
        # misses the documented ≈ 4.5 target.
        self.assertTrue(bad["checks"]["ph_trajectory"])
        self.assertFalse(bad["conforms"])
        flat = R.fermentation_assessment(
            ph_start=4.6, ph_end=4.0, duration_days=6.0)
        self.assertFalse(flat["checks"]["ph_trajectory"])
        self.assertFalse(flat["conforms"])

    def test_duration_window_5_8_days(self):
        self.assertTrue(R.fermentation_assessment(duration_days=5.0)["checks"]
                        ["duration_5_8_days"])
        self.assertTrue(R.fermentation_assessment(duration_days=8.0)["checks"]
                        ["duration_5_8_days"])
        self.assertFalse(R.fermentation_assessment(duration_days=4.0)["checks"]
                         ["duration_5_8_days"])
        self.assertFalse(R.fermentation_assessment(duration_days=9.0)["checks"]
                         ["duration_5_8_days"])

    def test_unassessable_without_measurements(self):
        self.assertIsNone(R.fermentation_assessment()["conforms"])

    def test_turn_schedule_documented_ok(self):
        ok, issues = R.turn_schedule_from_load(
            "2026-06-19T10:00:00",
            ["2026-06-21T10:00:00", "2026-06-23T10:00:00"])
        self.assertTrue(ok)
        self.assertEqual(issues, [])

    def test_turn_schedule_first_turn_too_early(self):
        ok, issues = R.turn_schedule_from_load(
            "2026-06-19T10:00:00", ["2026-06-19T16:00:00"])
        self.assertFalse(ok)
        self.assertTrue(any("24–48 h" in i for i in issues))

    def test_turn_schedule_gap_too_long(self):
        ok, issues = R.turn_schedule_from_load(
            "2026-06-19T10:00:00",
            ["2026-06-21T10:00:00", "2026-06-25T10:00:00"])
        self.assertFalse(ok)
        self.assertTrue(any("between turns" in i for i in issues))

    def test_turn_schedule_no_turns_recorded(self):
        ok, issues = R.turn_schedule_from_load("2026-06-19T10:00:00", [])
        self.assertFalse(ok)
        self.assertTrue(issues)

    def test_turns_not_recorded_stays_unknown(self):
        result = R.fermentation_assessment(duration_days=6.0)
        self.assertIsNone(result["checks"]["turn_schedule"])
        self.assertTrue(result["conforms"])


class TestDrying(unittest.TestCase):
    def test_sun_run_conforms(self):
        result = R.drying_assessment(
            method="sun", duration_days=7.0, final_moisture_pct=6.8)
        self.assertTrue(result["conforms"])

    def test_moisture_band_6_8(self):
        self.assertTrue(R.drying_assessment(final_moisture_pct=6.0)["checks"]
                        ["moisture_6_8"])
        self.assertTrue(R.drying_assessment(final_moisture_pct=8.0)["checks"]
                        ["moisture_6_8"])
        self.assertFalse(R.drying_assessment(final_moisture_pct=5.5)["checks"]
                         ["moisture_6_8"])
        self.assertFalse(R.drying_assessment(final_moisture_pct=8.5)["checks"]
                         ["moisture_6_8"])

    def test_iso2451_moisture_ceiling_reported_separately(self):
        result = R.drying_assessment(final_moisture_pct=7.8)
        self.assertTrue(result["checks"]["moisture_6_8"])
        self.assertFalse(result["checks"]["iso2451_moisture_max"])
        self.assertFalse(result["conforms"])

    def test_artificial_dryer_temperature_ceiling(self):
        self.assertTrue(
            R.drying_assessment(method="artificial", max_temp_c=60.0)["checks"]
            ["temp_max_60"])
        result = R.drying_assessment(method="artificial", max_temp_c=65.0)
        self.assertFalse(result["checks"]["temp_max_60"])
        self.assertFalse(result["conforms"])

    def test_artificial_without_temperature_not_assessable(self):
        self.assertIsNone(
            R.drying_assessment(method="artificial")["checks"]["temp_max_60"])

    def test_sun_duration_band(self):
        self.assertTrue(
            R.drying_assessment(method="sun", duration_days=5.0)["checks"]
            ["sun_duration_5_10"])
        self.assertFalse(
            R.drying_assessment(method="sun", duration_days=11.0)["checks"]
            ["sun_duration_5_10"])

    def test_unassessable_without_measurements(self):
        self.assertIsNone(R.drying_assessment()["conforms"])


class TestCutTest(unittest.TestCase):
    def test_grade1_inclusive_limits(self):
        # 300 beans: 3 % = 9 beans exactly — Grade I limits are inclusive.
        counts = {"mouldy": 9, "slaty": 9, "insect": 5, "germinated": 2,
                  "flat": 2}
        self.assertEqual(R.cut_test_grade(counts, 300), "grade1")

    def test_grade2_band(self):
        counts = {"mouldy": 10, "slaty": 20, "insect": 10, "germinated": 2,
                  "flat": 2}
        self.assertEqual(R.cut_test_grade(counts, 300), "grade2")

    def test_below_standard_reject(self):
        counts = {"mouldy": 13, "slaty": 25, "insect": 12, "germinated": 4,
                  "flat": 3}
        self.assertEqual(R.cut_test_grade(counts, 300), "reject")

    def test_combined_defects_counted_together(self):
        # insect + germinated + flat = 10/300 = 3.33 % > 3 % → not Grade I.
        counts = {"mouldy": 0, "slaty": 0, "insect": 5, "germinated": 3,
                  "flat": 2}
        self.assertEqual(R.cut_test_grade(counts, 300), "grade2")

    def test_broken_and_smoky_not_in_grade(self):
        counts = {"mouldy": 0, "slaty": 0, "insect": 0, "germinated": 0,
                  "flat": 0, "broken": 50, "smoky": 20}
        self.assertEqual(R.cut_test_grade(counts, 300), "grade1")

    def test_fda_100_beans_supported(self):
        counts = {"mouldy": 3, "slaty": 3, "insect": 3}
        self.assertEqual(R.cut_test_grade(counts, 100), "grade1")
        self.assertEqual(
            R.cut_test_grade({"mouldy": 4, "slaty": 3, "insect": 3}, 100),
            "grade2")

    def test_no_beans_no_grade(self):
        self.assertIsNone(R.cut_test_grade({"mouldy": 1}, 0))

    def test_assessment_moisture_ceiling(self):
        result = R.cut_test_assessment(
            {"mouldy": 0, "slaty": 0}, 300, moisture_pct=8.0)
        self.assertEqual(result["grade"], "grade1")
        self.assertFalse(result["checks"]["iso2451_moisture_max"])
        self.assertFalse(result["conforms"])

    def test_assessment_unassessable_without_cut(self):
        self.assertIsNone(R.cut_test_assessment({}, 0)["conforms"])

    def test_bean_size_classes(self):
        self.assertEqual(R.bean_size_class(100), "large")
        self.assertEqual(R.bean_size_class(101), "medium")
        self.assertEqual(R.bean_size_class(120), "medium")
        self.assertEqual(R.bean_size_class(121), "below_medium")
        self.assertIsNone(R.bean_size_class(None))
        self.assertIsNone(R.bean_size_class(0))


class TestDemoData(unittest.TestCase):
    """The shipped demo chain must satisfy the documented parameters."""

    DEMO_XML = os.path.join(_CACAO, "demo", "cacao_processing_demo_data.xml")

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        import xml.etree.ElementTree as ET
        cls.records = {}
        for rec in ET.parse(cls.DEMO_XML).getroot().iter("record"):
            fields = {}
            for f in rec.findall("field"):
                fields[f.get("name")] = (f.text or "").strip()
            cls.records[rec.get("id")] = fields
        cls.demo_run = cls.records["demo_processing_cacao_f1"]

    def test_demo_run_conforms_documented_chain(self):
        f = self.demo_run
        ferm = R.fermentation_assessment(
            temp_peak_c=float(f["temp_peak_c"]),
            ph_start=float(f["ph_start"]), ph_end=float(f["ph_end"]),
            duration_days=5.96, load_time=f["fermentation_start"],
            turns=[self.records["demo_turn_cacao_1"]["turn_datetime"],
                   self.records["demo_turn_cacao_2"]["turn_datetime"]])
        self.assertTrue(ferm["conforms"], ferm["issues"])
        dry = R.drying_assessment(
            method=f["drying_method"], duration_days=7.0,
            final_moisture_pct=float(f["final_moisture_pct"]),
            max_temp_c=float(f["max_bean_temp_c"]))
        self.assertTrue(dry["conforms"], dry["issues"])
        cut = R.cut_test_assessment(
            {k: int(f["def_" + k]) for k in
             ("mouldy", "slaty", "insect", "germinated", "flat", "broken",
              "smoky")},
            beans=int(f["cut_test_beans"]),
            moisture_pct=float(f["cut_moisture_pct"]))
        self.assertEqual(cut["grade"], "grade1", cut["issues"])
        self.assertTrue(cut["conforms"], cut["issues"])

    def test_demo_mass_balance_and_pod_chain(self):
        f = self.demo_run
        self.assertLess(float(f["dry_bean_kg"]), float(f["wet_bean_kg"]))
        podlots = [self.records["demo_harvest_cacao_podlot_a"],
                   self.records["demo_harvest_cacao_podlot_b"]]
        pods = sum(int(h["num_pods"]) for h in podlots)
        fresh = sum(float(h["fresh_weight_kg"]) for h in podlots)
        self.assertEqual(pods, int(f["pod_count"]))
        self.assertAlmostEqual(fresh, 2250.0, places=1)
        latest = max(h["date"] for h in podlots)
        storage = (date.fromisoformat(f["pod_breaking_date"])
                   - date.fromisoformat(latest)).days
        self.assertTrue(R.pod_storage_assessment(float(storage))["conforms"])
        size = R.bean_size_class(int(f["bean_count_100g"]))
        self.assertEqual(size, "medium")

    def test_demo_labelled_demo(self):
        for rec_id, f in self.records.items():
            self.assertIn("DEMO", f.get("notes", ""), rec_id)


class TestDocumentedConstants(unittest.TestCase):
    def test_fermentation_parameters(self):
        self.assertEqual(R.FERMENTATION_TEMP_PEAK_RANGE, (45.0, 50.0))
        self.assertEqual(R.FERMENTATION_PH_START_TARGET, 3.5)
        self.assertEqual(R.FERMENTATION_PH_END_TARGET, 4.5)
        self.assertEqual(R.FERMENTATION_DAYS_RANGE, (5.0, 8.0))

    def test_drying_parameters(self):
        self.assertEqual(R.DRYING_MOISTURE_RANGE, (6.0, 8.0))
        self.assertEqual(R.ISO2451_MOISTURE_MAX, 7.5)
        self.assertEqual(R.DRYING_TEMP_MAX, 60.0)

    def test_cut_test_parameters(self):
        self.assertEqual(R.CUT_TEST_BEANS_ISO, 300)
        self.assertEqual(R.CUT_TEST_BEANS_FDA, 100)
        self.assertEqual(R.GRADE_LIMITS["grade1"], (3.0, 3.0, 3.0))
        self.assertEqual(R.GRADE_LIMITS["grade2"], (4.0, 8.0, 6.0))

    def test_pod_storage_parameter(self):
        self.assertEqual(R.POD_STORAGE_DAYS_MAX, 4)


if __name__ == "__main__":
    unittest.main(verbosity=2)
