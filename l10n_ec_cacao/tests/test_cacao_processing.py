# -*- coding: utf-8 -*-
"""Tests for cacao post-harvest processing (R5b: fermentación + secado).

Chains pod lots → fermentation → drying → ISO 2451 cut test and locks
the documented-parameter assessments, the lot traceability rules and
the frozen shared stage keys (cac_pod_breaking → cac_fermentation →
cac_drying → cac_grading_cut_test).
"""
from datetime import date, datetime, timedelta

from odoo.tests import TransactionCase
from odoo.exceptions import ValidationError


class TestCacaoProcessing(TransactionCase):

    def setUp(self):
        super().setUp()
        self.Crop = self.env["l10n_ec.crop.catalog"]
        self.Plot = self.env["l10n_ec.crop.plot"]
        self.Harvest = self.env["l10n_ec.cacao.harvest"]
        self.Processing = self.env["l10n_ec.cacao.processing"]
        self.Turn = self.env["l10n_ec.cacao.fermentation.turn"]

        self.crop = self.Crop.create({
            "name": "Cacao Proc Test",
            "code": "cacao_proc_test",
            "category": "cacao",
            "harvest_unit": "pod",
        })
        self.plot = self.Plot.create({
            "name": "CP-TEST",
            "crop_id": self.crop.id,
            "area_ha": 2.0,
        })

    def _harvest(self, day, pods=100, fresh=50.0):
        return self.Harvest.create({
            "plot_id": self.plot.id,
            "date": day,
            "num_pods": pods,
            "fresh_weight_kg": fresh,
        })

    def _processing(self, **kw):
        values = {
            "name": "CP-LOT-001",
            "plot_id": self.plot.id,
            "pod_breaking_date": date(2026, 6, 10),
            "harvest_ids": [(6, 0, [self._harvest(date(2026, 6, 8)).id])],
        }
        values.update(kw)
        return self.Processing.create(values)

    # --- Frozen stage keys ---------------------------------------------
    def test_01_stage_ids_frozen_chain(self):
        proc = self._processing()
        self.assertEqual(
            set(proc.stage_ids.mapped("stage_key")),
            {"cac_pod_breaking", "cac_fermentation", "cac_drying",
             "cac_grading_cut_test"})

    # --- Lot identity ---------------------------------------------------
    def test_02_lot_code_unique(self):
        self._processing()
        with self.assertRaises(Exception):
            self._processing(name="CP-LOT-001")

    # --- cac_pod_breaking ----------------------------------------------
    def test_03_pod_storage_days(self):
        proc = self._processing()
        self.assertEqual(proc.pod_storage_days, 2.0)
        self.assertTrue(proc.pod_breaking_ok)

    def test_04_pod_storage_over_four_days_flagged(self):
        proc = self._processing(pod_breaking_date=date(2026, 6, 14))
        self.assertEqual(proc.pod_storage_days, 6.0)
        self.assertFalse(proc.pod_breaking_ok)

    # --- Traceability ---------------------------------------------------
    def test_05_harvest_from_other_plot_rejected(self):
        other_plot = self.Plot.create({
            "name": "CP-OTHER", "crop_id": self.crop.id, "area_ha": 1.0})
        foreign = self.Harvest.create({
            "plot_id": other_plot.id, "date": date(2026, 6, 8),
            "num_pods": 10})
        with self.assertRaises(ValidationError):
            self._processing(harvest_ids=[(6, 0, [foreign.id])])

    # --- Mass balance ---------------------------------------------------
    def test_06_dry_cannot_exceed_wet(self):
        with self.assertRaises(ValidationError):
            self._processing(wet_bean_kg=100.0, dry_bean_kg=120.0)

    # --- cac_fermentation ----------------------------------------------
    def test_07_fermentation_conforms(self):
        proc = self._processing(
            fermentation_start=datetime(2026, 6, 10, 10, 0),
            fermentation_end=datetime(2026, 6, 16, 10, 0),
            ph_start=3.5, ph_end=4.5, temp_peak_c=48.0)
        self.assertAlmostEqual(proc.fermentation_days, 6.0, places=2)
        self.assertTrue(proc.fermentation_conforms)
        self.assertFalse(proc.fermentation_issues)

    def test_08_fermentation_out_of_range_flagged(self):
        proc = self._processing(
            fermentation_start=datetime(2026, 6, 10, 10, 0),
            fermentation_end=datetime(2026, 6, 13, 10, 0),
            ph_start=3.5, ph_end=3.9, temp_peak_c=52.0)
        self.assertFalse(proc.fermentation_conforms)
        self.assertIn("peak temperature", proc.fermentation_issues)
        self.assertIn("pH end", proc.fermentation_issues)

    def test_09_turn_hours_after_load(self):
        proc = self._processing(
            fermentation_start=datetime(2026, 6, 10, 10, 0))
        turn = self.Turn.create({
            "processing_id": proc.id,
            "turn_datetime": datetime(2026, 6, 12, 10, 0),
            "temp_c": 46.5, "ph": 4.0,
        })
        self.assertAlmostEqual(turn.hours_after_load, 48.0, places=2)

    def test_10_turn_ph_range_rejected(self):
        proc = self._processing()
        with self.assertRaises(ValidationError):
            self.Turn.create({
                "processing_id": proc.id,
                "turn_datetime": datetime(2026, 6, 12, 10, 0),
                "ph": 15.0,
            })

    # --- cac_drying -----------------------------------------------------
    def test_11_drying_conforms_sun(self):
        proc = self._processing(
            drying_method="sun", drying_start=date(2026, 6, 16),
            drying_end=date(2026, 6, 23), final_moisture_pct=6.8)
        self.assertEqual(proc.drying_days, 7.0)
        self.assertTrue(proc.drying_conforms)

    def test_12_artificial_overheat_flagged(self):
        proc = self._processing(
            drying_method="artificial", drying_start=date(2026, 6, 16),
            drying_end=date(2026, 6, 18), final_moisture_pct=6.8,
            max_bean_temp_c=65.0)
        self.assertFalse(proc.drying_conforms)
        self.assertIn("ceiling", proc.drying_issues)

    # --- cac_grading_cut_test ------------------------------------------
    def test_13_cut_test_grade1(self):
        proc = self._processing(
            cut_test_beans=300, def_mouldy=4, def_slaty=6, def_insect=3,
            def_germinated=1, def_flat=2, cut_moisture_pct=6.8,
            bean_count_100g=108)
        self.assertEqual(proc.grade, "grade1")
        self.assertEqual(proc.bean_size_class, "medium")

    def test_14_cut_test_reject(self):
        proc = self._processing(
            cut_test_beans=300, def_mouldy=13, def_slaty=25, def_insect=12,
            def_germinated=4, def_flat=3)
        self.assertEqual(proc.grade, "reject")

    def test_15_defect_marks_cannot_exceed_beans(self):
        with self.assertRaises(ValidationError):
            self._processing(
                cut_test_beans=100, def_mouldy=60, def_slaty=50)

    def test_16_negative_measurements_rejected(self):
        with self.assertRaises(ValidationError):
            self._processing(wet_bean_kg=-5.0)
