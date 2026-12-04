# -*- coding: utf-8 -*-
"""
Standalone tests: ICE category data (``data/l10n_ec.ice.category.csv``)
=======================================================================

PURE PYTHON (stdlib ``unittest`` only) — no Odoo runtime required.

Run directly:
    python3 l10n_ec_ice/tests/test_ice_csv_standalone.py

Audited defects covered (docs/legal_audit_2026.md, findings 1-3):
* Finding 1: the vehicle ad-valorem band table of LRTI art. 82 GRUPO II.1
  must be complete — the USD 20.000-30.000 = 10% band was missing.
* Finding 2: missing ICE categories must ship only with a *verified*
  rate. "Joyas y pieles finas" is NOT in art. 82 vigente (post-2019
  reform) — it must NOT appear with a fabricated rate.
* Finding 3: every CSV row must be stamped with the resolution/legal
  source and the year it applies to.

Legal sources verified 2026-12-04:
* LRTI art. 82 GRUPO II.1 (vehicles) — texto vigente (RO S-111, 31-dic-2019).
* LRTI art. 82 GRUPO II.3 / GRUPO I (tarifas restauradas tras la
  derogatoria del Decreto Ejecutivo 645): Oficio SRI-NAC-DNJ-2024-0042-OF
  / Boletín Aduanero SENAE 88-2024, vigentes desde 21-may-2024.
* Resolución NAC-DGERCGC25-00000040 (RO 2do. Supl. 194, 30-dic-2025,
  período fiscal 2026) — annex of specific rates.
* Resolución NAC-DGERCGC25-00000042 — valor de referencia USD 4,72/L de
  bebida para la tarifa ad valorem de bebidas alcohólicas/cerveza.
"""
import csv
import os
import unittest

_CSV_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "data",
    "l10n_ec.ice.category.csv",
)

# Annex of Resolución NAC-DGERCGC25-00000040 (periodo fiscal 2026).
RES_40 = {
    "Cigarrillos": 0.16,  # USD por unidad
    "Alcohol": 10.41,  # USD por litro de alcohol puro
    "Cerveza Artesanal": 1.56,  # USD por litro de alcohol puro
    "Cerveza Industrial": 13.62,  # USD por litro de alcohol puro
    "Bebidas Azucaradas": 0.18,  # USD por 100 g de azúcar añadida
    "Fundas": 0.08,  # USD por funda
}

# LRTI art. 82 GRUPO II.1 — vehicle bands (PVP, USD, ad valorem %).
# (lower bound exclusive, upper bound inclusive) — except the first band.
VEHICLE_BANDS = [
    (0.0, 20000.0, 5.0),
    (20000.0, 30000.0, 10.0),
    (30000.0, 40000.0, 15.0),
    (40000.0, 50000.0, 20.0),
    (50000.0, 60000.0, 25.0),
    (60000.0, 70000.0, 30.0),
    (70000.0, None, 35.0),
]

RESOLUTION_MARKERS = ("LRTI", "Res.", "Resolución", "Decreto", "Ley")


def load_rows():
    with open(_CSV_PATH, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


# Odoo's test base class when the odoo runtime is importable (container /
# odoo shell); plain unittest.TestCase for standalone `python3` runs.  See
# the "Odoo --test-enable integration" block at the bottom.
try:
    from odoo.tests.common import BaseCase as _TestCaseBase
except ImportError:  # no odoo on sys.path (host / standalone runs)
    _TestCaseBase = unittest.TestCase


class TestIceCsvIntegrity(_TestCaseBase):
    """Findings 1-3: bands, verified categories, resolution/year stamps."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.rows = load_rows()
        cls.by_name = {r["name"]: r for r in cls.rows}

    def test_every_row_is_stamped_with_resolution_and_year(self):
        """Finding 3: no row may ship without a citable source + year."""
        for row in self.rows:
            self.assertTrue(
                row["resolution"].strip(),
                "row %s has no resolution/legal citation" % row["id"],
            )
            self.assertTrue(
                any(marker in row["resolution"] for marker in RESOLUTION_MARKERS),
                "row %s: %r is not a recognizable legal citation"
                % (row["id"], row["resolution"]),
            )
            self.assertTrue(row["year"].strip().isdigit(), "row %s has no year" % row["id"])

    def test_specific_rates_match_res_25_00000040_annex(self):
        """Finding 3: the specific rates must equal the 2026 annex."""
        self.assertEqual(RES_40["Cigarrillos"], 0.16)
        matched = set()
        for row in self.rows:
            rate = float(row["specific_rate"] or 0.0)
            if rate <= 0.0:
                continue
            hit = [
                key
                for key, value in RES_40.items()
                if key.lower().split()[0] in row["name"].lower() and abs(value - rate) < 1e-9
            ]
            self.assertTrue(
                hit,
                "specific rate %s of row %s matches no annex value of "
                "Res. NAC-DGERCGC25-00000040" % (rate, row["id"]),
            )
            matched.update(hit)
        # Every annex line that this module models must be present.
        self.assertEqual(
            matched,
            set(RES_40),
            "annex values of Res. NAC-DGERCGC25-00000040 missing from the CSV",
        )

    def test_specific_rates_cite_resolution_40(self):
        for row in self.rows:
            if float(row["specific_rate"] or 0.0) > 0.0:
                self.assertIn(
                    "NAC-DGERCGC25-00000040",
                    row["resolution"],
                    "row %s carries a specific rate without citing Res. 40" % row["id"],
                )

    def test_vehicle_band_table_is_complete(self):
        """Finding 1: the 20k-30k = 10% band must exist (and every band)."""
        vehicle_rows = [
            r for r in self.rows if r["ice_group"].startswith("GRUPO II.1")
        ]
        rates = sorted(float(r["ad_valorem_rate"]) for r in vehicle_rows)
        # 8 rows: 5% general, 5% camionetas/rescate, 10/15/20/25/30/35%.
        self.assertEqual(
            rates,
            [5.0, 5.0, 10.0, 15.0, 20.0, 25.0, 30.0, 35.0],
            "vehicle band table of LRTI art. 82 GRUPO II.1 is not complete",
        )
        for _, _, rate in VEHICLE_BANDS:
            self.assertIn(rate, rates)
        # The previously missing band must reference the exact law range.
        band_10 = [r for r in vehicle_rows if float(r["ad_valorem_rate"]) == 10.0]
        self.assertEqual(len(band_10), 1)
        self.assertIn("20.000", band_10[0]["name"])
        self.assertIn("30.000", band_10[0]["name"])
        self.assertIn("GRUPO II.1", band_10[0]["resolution"])

    def test_no_fabricated_joyas_o_pieles_finas_rate(self):
        """Finding 2: joyas/pieles finas is NOT in art. 82 vigente.

        Shipping a made-up rate would be a legal fabrication, so the
        category must be absent (documented in the audit report).
        """
        for row in self.rows:
            self.assertNotIn("joya", row["name"].lower())
            self.assertNotIn("pieles finas", row["name"].lower())

    def test_sean_and_tabaco_categories_present_with_restored_rate(self):
        """Finding 2: e-cigarettes/SEAN (GRUPO I) at the restored 150%."""
        sean = [
            r
            for r in self.rows
            if "nicotina" in r["name"].lower() or "SEAN" in r["name"]
        ]
        self.assertTrue(sean, "SEAN category missing")
        for row in sean:
            self.assertEqual(float(row["ad_valorem_rate"]), 150.0)
            self.assertIn("GRUPO I", row["ice_group"])
            self.assertIn("88-2024", row["resolution"])

    def test_mixed_rows_carry_both_components_and_reference_value(self):
        """GRUPO IV mixta: specific + 75% ad valorem over the reference."""
        for name in (
            "Alcohol",
            "Cerveza Industrial",
            "Cerveza Artesanal",
        ):
            row = next(r for r in self.rows if r["name"].startswith(name))
            self.assertEqual(row["type"], "mixed_content")
            self.assertEqual(float(row["ad_valorem_rate"]), 75.0)
            self.assertGreater(float(row["price_threshold"]), 0.0)
            self.assertIn("NAC-DGERCGC25-00000042", row["resolution"])

    def test_codes_are_unique(self):
        codes = [r["code"] for r in self.rows]
        self.assertEqual(len(codes), len(set(codes)))
        ids = [r["id"] for r in self.rows]
        self.assertEqual(len(ids), len(set(ids)))


# ---------------------------------------------------------------------------
# Odoo --test-enable integration
# ---------------------------------------------------------------------------
# Odoo's test loader (odoo/tests/loader.make_suite) collects this module
# through tests/__init__.py, but odoo/tests/tag_selector.py silently SKIPS
# any TestCase without test_tags ("no test_tag found"), make_suite() sorts
# by test_sequence and odoo/tests/suite.py reads __unittest_skip__ on EVERY
# test class.  The classes above run on odoo.tests.common.BaseCase when the
# odoo runtime is importable (MetaCase then supplies that contract); the
# explicit registration below fills it for plain `python3` runs and for
# imports under a non-`odoo.addons.*` module name (where MetaCase's
# odoo.addons guard does not fire), so the suite is COLLECTED AND EXECUTED
# by `--test-enable` instead of silently skipped.
def _register_with_odoo_runner(module_name, *classes):
    for cls in classes:
        cls.test_tags = {"standard", "at_install"}
        cls.test_module = module_name
        cls.test_class = cls.__name__
        cls.test_sequence = 0
        cls.__unittest_skip__ = False
        cls.__unittest_skip_why__ = ""


_register_with_odoo_runner(
    "l10n_ec_ice",
    TestIceCsvIntegrity,
)


if __name__ == "__main__":
    unittest.main()
