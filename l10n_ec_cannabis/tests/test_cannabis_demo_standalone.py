# -*- coding: utf-8 -*-
"""Standalone consistency tests for the CANNACHAIN S.A.S. demo dataset.

Runs WITHOUT Odoo — validates that the demo data respects the Ecuadorian
legal parameters encoded in ``cannabis_rules`` (THC < 1%, area limits,
demarcation CRS, seed-to-sale chain completeness) and that the real legal
identity matches the SRI/SCVS source documents.

    python3 l10n_ec_cannabis/tests/test_cannabis_demo_standalone.py
"""
import os
import sys
import unittest
import xml.etree.ElementTree as ET

_HERE = os.path.dirname(os.path.abspath(__file__))
_PKG = os.path.dirname(_HERE)
if _PKG not in sys.path:
    sys.path.insert(0, _PKG)

import cannabis_rules as R  # noqa: E402

DEMO_XML = os.path.join(_PKG, "demo", "cannabis_demo_data.xml")
DATA_XML = os.path.join(_PKG, "data", "cannabis_data.xml")


def _load_records(path):
    """Return {xml_id: {field_name: value_or_ref}} for all <record> nodes."""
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

    def test_data_xml_well_formed(self):
        ET.parse(DATA_XML)

    def test_all_module_xml_well_formed(self):
        for sub in ("data", "demo", "security"):
            d = os.path.join(_PKG, sub)
            if not os.path.isdir(d):
                continue
            for fn in os.listdir(d):
                if fn.endswith(".xml"):
                    ET.parse(os.path.join(d, fn))


class TestRealIdentity(unittest.TestCase):
    """The demo must carry the REAL legal identity (SRI/SCVS, dic-2026)."""

    @classmethod
    def setUpClass(cls):
        cls.demo = _load_records(DEMO_XML)

    def test_cannachain_ruc(self):
        self.assertEqual(
            self.demo["partner_cannachain"]["vat"], "1793125212001")

    def test_legal_representative_id(self):
        self.assertEqual(
            self.demo["partner_encalada"]["vat"], "1716341274")

    def test_cannachain_is_company(self):
        self.assertEqual(
            self.demo["partner_cannachain"]["company_type"], "company")

    def test_legal_rep_is_person_under_company(self):
        rep = self.demo["partner_encalada"]
        self.assertEqual(rep["company_type"], "person")
        self.assertEqual(rep["parent_id"]["ref"], "partner_cannachain")


class TestThcCertificates(unittest.TestCase):
    """Disposición General Tercera: THC < 1% en peso seco."""

    @classmethod
    def setUpClass(cls):
        cls.demo = _load_records(DEMO_XML)

    def test_all_certs_below_one_pct(self):
        certs = {k: v for k, v in self.demo.items()
                 if k.startswith("thc_cert")}
        self.assertTrue(certs, "demo must include THC certificates")
        for xml_id, f in certs.items():
            thc = float(f["thc_pct"])
            self.assertTrue(
                R.is_non_psychoactive(thc),
                "%s: THC %s must be < 1%% (demo = cáñamo no psicoactivo)"
                % (xml_id, thc),
            )
            self.assertEqual(f["state"], "validated")

    def test_sample_not_before_harvest(self):
        for xml_id, f in self.demo.items():
            if xml_id.startswith("thc_cert"):
                self.assertGreaterEqual(f["sample_date"], f["harvest_date"])


class TestLicenseConstraints(unittest.TestCase):
    """AM 003-2025: area limits + demarcation UTM WGS84 17S."""

    @classmethod
    def setUpClass(cls):
        cls.demo = _load_records(DEMO_XML)

    def test_authorized_area_within_plot(self):
        for xml_id, f in self.demo.items():
            if not xml_id.startswith("license_"):
                continue
            plot = self.demo[f["plot_id"]["ref"]]
            self.assertLessEqual(
                float(f["authorized_area_ha"]), float(plot["area_ha"]),
                "%s: authorized area exceeds plot area" % xml_id,
            )

    def test_demarcation_utm_17s(self):
        for xml_id, f in self.demo.items():
            if not xml_id.startswith("license_"):
                continue
            self.assertTrue(
                R.validate_demarcation_crs(
                    f["demarcation_zone"], f["demarcation_south"] == "True"),
                "%s: demarcation must be UTM WGS84 17S" % xml_id,
            )

    def test_dates_valid(self):
        for xml_id, f in self.demo.items():
            if not xml_id.startswith("license_"):
                continue
            self.assertGreater(f["date_expiry"], f["date_issue"], xml_id)

    def test_sworn_thc_declaration(self):
        for xml_id, f in self.demo.items():
            if not xml_id.startswith("license_"):
                continue
            self.assertEqual(f["sworn_thc_declaration"], "True", xml_id)

    def test_holder_is_company_never_natural_person(self):
        """Project rule: every license held by CANNACHAIN S.A.S. (persona
        jurídica) — no natural person operates the crop."""
        for xml_id, f in self.demo.items():
            if not xml_id.startswith("license_"):
                continue
            self.assertEqual(
                f["holder_id"]["ref"], "partner_cannachain", xml_id)
        holder = self.demo["partner_cannachain"]
        self.assertEqual(holder["company_type"], "company")

    def test_cultivation_minimum_areas(self):
        """FAQ MAG: Lic. 3 cielo abierto >= 1 ha; Lic. 4 cielo abierto >= 5 ha."""
        for xml_id, f in self.demo.items():
            if f.get("license_type") == "4":
                self.assertGreaterEqual(
                    float(f["authorized_area_ha"]), 5.0, xml_id)
            if f.get("license_type") == "3":
                self.assertGreaterEqual(
                    float(f["authorized_area_ha"]), 1.0, xml_id)


class TestSeedToSaleChain(unittest.TestCase):
    """AM 003-2025 art. 1 — the full chain must be present per lot."""

    @classmethod
    def setUpClass(cls):
        cls.demo = _load_records(DEMO_XML)

    def _lot_stages(self, lot):
        return {f["stage"] for f in self.demo.values()
                if "stage" in f and f.get("lot_code") == lot}

    def test_demo_lot_chain_complete(self):
        stages = self._lot_stages("CNCH-26-0001")
        self.assertTrue(
            R.traceability_complete(stages),
            "missing stages: %s" % R.missing_trace_stages(stages),
        )

    def test_lot_quantities_positive(self):
        for xml_id, f in self.demo.items():
            if "stage" in f:
                self.assertGreaterEqual(
                    float(f.get("quantity_kg") or 0), 0, xml_id)


class TestCannabisCatalogRows(unittest.TestCase):
    """Catalog rows for cannabis/cáñamo exist and are THC-safe by name."""

    @classmethod
    def setUpClass(cls):
        cls.data = _load_records(DATA_XML)

    def test_catalog_codes(self):
        codes = {f["code"] for f in self.data.values() if "code" in f}
        self.assertIn("canamo_industrial", codes)
        self.assertIn("cannabis_no_psicoactivo", codes)

    def test_catalog_unique_codes(self):
        codes = [f["code"] for f in self.data.values() if "code" in f]
        self.assertEqual(len(codes), len(set(codes)))


if __name__ == "__main__":
    unittest.main(verbosity=2)
