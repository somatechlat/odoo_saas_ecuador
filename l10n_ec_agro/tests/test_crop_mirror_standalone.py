#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Mirror lock: frozen crop codes <-> l10n_ec.agro.crop FK rows.

`l10n_ec.crop.catalog` (l10n_ec_crop_base/data/crop_catalog_data.xml) is the
FROZEN cross-system registry (SomaPDB ProductProfile.crop_type maps to its
`code`).  `stock.lot.l10n_ec_crop_type` is a Many2one to `l10n_ec.agro.crop`,
whose rows are seeded by l10n_ec_agro/data/crop_seed_data.xml.

This suite runs WITHOUT Odoo (parses the XML data + manifest) and locks the
mirror: the two lists may never drift, byte-for-byte.  If MiMo-SFT freezes a
new crop code, the seed must gain a row and this test fails until it does.
"""
import ast
import os
import sys
import unittest
import xml.etree.ElementTree as ET

AGRO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.dirname(AGRO)
CROP_BASE_XML = os.path.join(
    REPO, "l10n_ec_crop_base", "data", "crop_catalog_data.xml")
SEED_XML = os.path.join(AGRO, "data", "crop_seed_data.xml")
MANIFEST = os.path.join(AGRO, "__manifest__.py")

# The freeze itself (A2A contract with MiMo-SFT) — canonical code strings.
FROZEN_CODES = {"banana", "plantain", "cacao", "coffee"}


def records(model, path):
    """(id, {field: text}) for every <record> of `model` in an Odoo XML."""
    root = ET.parse(path).getroot()
    out = {}
    for rec in root.iter("record"):
        if rec.get("model") != model:
            continue
        fields = {}
        for fld in rec.iter("field"):
            fields[fld.get("name")] = (fld.text or "").strip()
        out[rec.get("id")] = fields
    return out


class TestCropMirror(unittest.TestCase):
    def test_frozen_codes_unchanged(self):
        """The freeze is a contract: the 4 codes never change silently."""
        codes = {f.get("code", "") for f in
                 records("l10n_ec.crop.catalog", CROP_BASE_XML).values()}
        self.assertEqual(codes, FROZEN_CODES)

    def test_every_frozen_code_has_fk_row(self):
        """stock.lot cannot carry a crop code without an FK row."""
        frozen = {f.get("code", "") for f in
                  records("l10n_ec.crop.catalog", CROP_BASE_XML).values()}
        seeded = {f.get("code", "") for f in
                  records("l10n_ec.agro.crop", SEED_XML).values()}
        missing = frozen - seeded
        self.assertFalse(
            missing,
            "códigos congelados sin fila FK en l10n_ec.agro.crop: %s"
            % sorted(missing))

    def test_mirror_is_byte_for_byte(self):
        """Codes mirror exactly (no upcasing, no renames)."""
        frozen = {f.get("code", ""): f.get("name", "") for f in
                  records("l10n_ec.crop.catalog", CROP_BASE_XML).values()}
        seeded = {f.get("code", ""): f.get("name", "") for f in
                  records("l10n_ec.agro.crop", SEED_XML).values()}
        for code, name in frozen.items():
            self.assertIn(code, seeded, "falta el espejo de %r" % code)
            self.assertEqual(
                seeded[code], name,
                "el nombre espejo de %r diverge del registro congelado" % code)

    def test_seed_is_not_demo(self):
        """The mirror must load on PRODUCTION databases (data/, not demo/)."""
        manifest = ast.literal_eval(open(MANIFEST).read())
        self.assertIn("data/crop_seed_data.xml", manifest.get("data", []),
                      "el espejo debe ir en 'data' (producción), no en 'demo'")
        self.assertNotIn("data/crop_seed_data.xml", manifest.get("demo", []))

    def test_seed_ids_unique_and_stable(self):
        """XML ids are the stable handle for noupdate data."""
        seed = records("l10n_ec.agro.crop", SEED_XML)
        self.assertEqual(len(seed), len(FROZEN_CODES))
        for rec_id in seed:
            self.assertTrue(rec_id.startswith("seed_crop_"), rec_id)

    def test_model_files_parse(self):
        """Every touched Python file is valid syntax."""
        for rel in ("models/l10n_ec_agro_crop.py",):
            path = os.path.join(AGRO, rel)
            ast.parse(open(path).read(), filename=path)


if __name__ == "__main__":
    unittest.main(verbosity=2)
