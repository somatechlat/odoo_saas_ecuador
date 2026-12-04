# -*- coding: utf-8 -*-
"""
Prueba de datos: grupos de impuestos — una sola fuente de verdad.

Auditoría (duplicación de grupos de impuestos): los grupos se definían DOS
veces — en ``template_ec._get_ec_account_tax_group`` (por empresa, llaves del
template) y en ``l10n_ec_sri/data/account.tax.group.csv`` (registros globales
con company_id, cuyos xmlids además eran borrados al cargar el chart).
Este test demuestra ESTÁTICAMENTE (sin runtime Odoo):

* el CSV de l10n_ec_sri quedó SIN filas (cero solapamiento posible);
* el template define todos los grupos, incluido ``tax_group_isd``;
* todo ``tax_group_id`` de impuesto es una llave del template SIN punto;
* existe un impuesto ISD (5%) que usa ``tax_group_isd``.
"""
import ast
import csv
import os
import unittest

_REPO = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)
_TEMPLATE_PATH = os.path.join(_REPO, "l10n_ec_base", "models", "template_ec.py")
_CSV_PATH = os.path.join(
    _REPO, "l10n_ec_sri", "data", "account.tax.group.csv"
)


def _template_methods():
    with open(_TEMPLATE_PATH, encoding="utf-8") as handle:
        tree = ast.parse(handle.read())
    klass = next(
        node for node in tree.body
        if isinstance(node, ast.ClassDef) and node.name == "AccountChartTemplate"
    )
    return {node.name: node for node in klass.body if isinstance(node, ast.FunctionDef)}


def _group_keys():
    method = _template_methods()["_get_ec_account_tax_group"]
    ret = next(node for node in ast.walk(method) if isinstance(node, ast.Return))
    return {ast.literal_eval(key) for key in ret.value.keys}


def _taxes():
    method = _template_methods()["_get_ec_account_tax"]
    assign = next(
        node for node in ast.walk(method)
        if isinstance(node, ast.Assign)
        and isinstance(node.targets[0], ast.Name)
        and node.targets[0].id == "taxes"
    )
    taxes = {}
    for key_node, value_node in zip(assign.value.keys, assign.value.values):
        tax = {}
        for fname_node, fvalue_node in zip(value_node.keys, value_node.values):
            fname = ast.literal_eval(fname_node)
            if fname == "repartition_line_ids":
                # llamadas repartition("...") / retention_repartition("...")
                tax[fname] = [
                    {"account_id": ast.literal_eval(fvalue_node.args[0])}
                ]
            else:
                tax[fname] = ast.literal_eval(fvalue_node)
        taxes[ast.literal_eval(key_node)] = tax
    return taxes


def _csv_rows():
    with open(_CSV_PATH, encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


# Odoo's test base class when the odoo runtime is importable (container /
# odoo shell); plain unittest.TestCase for standalone `python3` runs.  See
# the "Odoo --test-enable integration" block at the bottom.
try:
    from odoo.tests.common import BaseCase as _TestCaseBase
except ImportError:  # no odoo on sys.path (host / standalone runs)
    _TestCaseBase = unittest.TestCase


class TestTaxGroupsSingleSource(_TestCaseBase):

    def test_csv_has_no_rows(self):
        rows = _csv_rows()
        self.assertEqual(
            rows, [],
            "l10n_ec_sri/data/account.tax.group.csv volvió a tener filas: los "
            "grupos deben definirse SÓLO en template_ec._get_ec_account_tax_group "
            "(los grupos XML se borran al cargar el chart)",
        )

    def test_template_groups_cover_required(self):
        keys = _group_keys()
        for key in ("tax_group_iva", "tax_group_ice", "tax_group_isd"):
            self.assertIn(key, keys, f"Falta el grupo de impuestos {key}")

    def test_zero_overlap_with_csv_ids(self):
        csv_ids = {row["id"] for row in _csv_rows()}
        overlap = _group_keys() & csv_ids
        self.assertEqual(
            overlap, set(),
            f"Grupos definidos en AMBAS fuentes (duplicados): {sorted(overlap)}",
        )

    def test_tax_group_refs_resolve_in_template_and_are_plain_keys(self):
        keys = _group_keys()
        for xmlid, tax in _taxes().items():
            group = tax.get("tax_group_id")
            self.assertIn(group, keys,
                          f"Impuesto {xmlid}: grupo {group} no está en el template")
            self.assertNotIn(".", group,
                             f"Impuesto {xmlid}: grupo {group} debe ser llave sin punto")

    def test_isd_tax_exists_with_isd_group(self):
        isd = [
            (xmlid, tax) for xmlid, tax in _taxes().items()
            if tax.get("tax_group_id") == "tax_group_isd"
        ]
        self.assertTrue(isd, "Ningún impuesto usa tax_group_isd")
        for xmlid, tax in isd:
            self.assertEqual(tax.get("amount_type"), "percent", xmlid)
            self.assertEqual(tax.get("type_tax_use"), "purchase", xmlid)
            self.assertGreater(tax.get("amount", 0.0), 0.0, xmlid)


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
    "l10n_ec_base",
    TestTaxGroupsSingleSource,
)


if __name__ == "__main__":
    unittest.main()
