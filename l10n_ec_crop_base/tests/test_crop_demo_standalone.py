# -*- coding: utf-8 -*-
"""Standalone consistency tests for the CADENA PEÑA ADRIAN RAFAEL demo farm.

Runs WITHOUT Odoo — validates the demo dataset's internal consistency and
that the real legal identity matches the SRI source document.

    python3 l10n_ec_crop_base/tests/test_crop_demo_standalone.py
"""
import os
import unittest
import xml.etree.ElementTree as ET

_HERE = os.path.dirname(os.path.abspath(__file__))
_PKG = os.path.dirname(_HERE)

DEMO_XML = os.path.join(_PKG, "demo", "crop_demo_data.xml")
CATALOG_XML = os.path.join(_PKG, "data", "crop_catalog_data.xml")


def _load_records(path):
    tree = ET.parse(path)
    records = {}
    for rec in tree.getroot().iter("record"):
        fields = {}
        for f in rec.findall("field"):
            if "ref" in f.attrib:
                fields[f.get("name")] = {"ref": f.get("ref")}
            else:
                fields[f.get("name")] = (f.text or "").strip()
        records[rec.get("id")] = fields
    return records


class TestDemoFilesLoadable(unittest.TestCase):
    def test_demo_xml_well_formed(self):
        ET.parse(DEMO_XML)

    def test_catalog_xml_well_formed(self):
        ET.parse(CATALOG_XML)


class TestRealIdentity(unittest.TestCase):
    """REAL identity: SRI en Línea, RUC 1713488185001 (dic-2026)."""

    @classmethod
    def setUpClass(cls):
        cls.demo = _load_records(DEMO_XML)

    def test_cadena_pena_ruc(self):
        self.assertEqual(
            self.demo["partner_cadena_pena"]["vat"], "1713488185001")

    def test_cadena_pena_is_person(self):
        self.assertEqual(
            self.demo["partner_cadena_pena"]["company_type"], "person")


class TestPlots(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.demo = _load_records(DEMO_XML)
        cls.catalog = _load_records(CATALOG_XML)

    def test_plots_reference_known_crops(self):
        known = {r.get("ref") for r in
                 (f["crop_id"] for f in self.demo.values() if "crop_id" in f)}
        catalog_ids = set(self.catalog) | {
            k for k in self.demo if k.startswith("demo_crop_")}
        self.assertTrue(known.issubset(catalog_ids),
                        "plot crop_id must exist: %s" % (known - catalog_ids))

    def test_plot_areas_positive(self):
        for xml_id, f in self.demo.items():
            if xml_id.startswith("demo_plot_"):
                self.assertGreater(float(f["area_ha"]), 0, xml_id)

    def test_gps_within_ecuador_bounds(self):
        for xml_id, f in self.demo.items():
            if xml_id.startswith("demo_plot_"):
                lat, lon = float(f["latitude"]), float(f["longitude"])
                self.assertTrue(-5.0 <= lat <= 2.0, xml_id)
                self.assertTrue(-82.0 <= lon <= -75.0, xml_id)

    def test_demo_catalog_code_unique(self):
        codes = [f["code"] for f in self.demo.values() if "code" in f]
        self.assertEqual(len(codes), len(set(codes)))


class TestHarvests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.demo = _load_records(DEMO_XML)

    def test_harvests_positive(self):
        found = 0
        for xml_id, f in self.demo.items():
            if xml_id.startswith("demo_harvest_"):
                found += 1
                self.assertGreater(float(f["quantity"]), 0, xml_id)
                self.assertGreater(float(f["weight_kg"]), 0, xml_id)
                self.assertTrue(f.get("batch_code"), xml_id)
        self.assertEqual(found, 4)

    def test_one_harvest_per_crop(self):
        plots = {f["plot_id"]["ref"] for f in self.demo.values()
                 if f.get("plot_id")}
        harvest_plots = {f["plot_id"]["ref"] for k, f in self.demo.items()
                         if k.startswith("demo_harvest_")}
        self.assertEqual(plots, harvest_plots)


if __name__ == "__main__":
    unittest.main(verbosity=2)
