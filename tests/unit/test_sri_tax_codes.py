# -*- coding: utf-8 -*-
"""
Unit Tests: SRI tax code resolution (codigo / codigoPorcentaje)
===============================================================

Requires the Odoo test runtime (TransactionCase), e.g.:
    docker compose run --rm odoo odoo -d test \\
        --test-tags /l10n_ec_edi --stop-after-init

Regression for Sprint 1 P0 #1: codigoPorcentaje must come from the SRI
catalogs (Table 16/17) and NOT from the Odoo tax amount. IVA 15% is
codigoPorcentaje "4", IVA 5% is "5", No Objeto is "6", Exento is "7".

ICE/ISD/IRBPNR codes are per-product/per-regime: they resolve ONLY through
the l10n_ec.tax.code catalog link (or the l10n_ec_ice category for ICE).
When nothing resolves, a UserError blocks the export: SRI codes are never
invented (the old hardcoded ICE ("3", "3023") was a fabrication).
"""
import sys

try:
    from odoo.exceptions import UserError
    from odoo.tests import tagged, TransactionCase
except ImportError as _odoo_import_error:
    # This suite needs the Odoo runtime (TransactionCase).  Under import
    # (pytest / tests/run_odoo_tests.py) the ImportError propagates so the
    # collector can skip the module (tests/conftest.py).  As a direct script
    # on a host without Odoo, report the skip and exit 0 -- the real run is
    # inside the odoo container (see the __main__ block at the bottom).
    if __name__ == "__main__":
        print(
            "SKIPPED: odoo is not importable (%s). Run this TransactionCase "
            "suite inside the odoo container:\n"
            "    PYTHONPATH=/opt/odoo python3 tests/unit/test_sri_tax_codes.py "
            "[dbname]" % _odoo_import_error
        )
        sys.exit(0)
    raise


@tagged("post_install", "-at_install", "l10n_ec")
class TestSriTaxCodes(TransactionCase):
    """_get_sri_tax_codes / _compute_tax_aggregates mapping tests."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.edi_format = cls.env["account.edi.format"]

        def _tax(name, amount):
            return cls.env["account.tax"].create(
                {
                    "name": name,
                    "amount": amount,
                    "amount_type": "percent",
                    "type_tax_use": "sale",
                }
            )

        cls.tax_iva_15 = _tax("IVA 15%", 15.0)
        cls.tax_iva_5 = _tax("IVA 5% Construcción", 5.0)
        cls.tax_iva_0 = _tax("IVA 0%", 0.0)
        cls.tax_no_objeto = _tax("IVA No Objeto", 0.0)
        cls.tax_exento = _tax("IVA Exento", 0.0)
        cls.tax_ice = _tax("ICE Cigarrillos", 10.0)
        cls.tax_iva_12 = _tax("IVA 12%", 12.0)
        cls.tax_weird = _tax("IVA Raro 33%", 33.0)

    def test_iva_15_maps_to_codigo_porcentaje_4(self):
        """IVA 15% must be codigoPorcentaje '4', never '15'."""
        self.assertEqual(
            self.edi_format._get_sri_tax_codes(self.tax_iva_15), ("2", "4")
        )

    def test_iva_5_maps_to_codigo_porcentaje_5(self):
        self.assertEqual(
            self.edi_format._get_sri_tax_codes(self.tax_iva_5), ("2", "5")
        )

    def test_iva_0_maps_to_codigo_porcentaje_0(self):
        self.assertEqual(
            self.edi_format._get_sri_tax_codes(self.tax_iva_0), ("2", "0")
        )

    def test_no_objeto_maps_to_codigo_porcentaje_6(self):
        self.assertEqual(
            self.edi_format._get_sri_tax_codes(self.tax_no_objeto), ("2", "6")
        )

    def test_exento_maps_to_codigo_porcentaje_7(self):
        self.assertEqual(
            self.edi_format._get_sri_tax_codes(self.tax_exento), ("2", "7")
        )

    # ------------------------------------------------------------------
    # ICE / ISD / IRBPNR: the SRI code NEVER comes from a hardcode.  It
    # resolves from the l10n_ec.tax.code catalog link (or the l10n_ec_ice
    # category for ICE) and blocks with a UserError otherwise.
    # ------------------------------------------------------------------

    def _new_tax(self, name, amount):
        return self.env["account.tax"].create(
            {
                "name": name,
                "amount": amount,
                "amount_type": "percent",
                "type_tax_use": "sale",
            }
        )

    def _link_catalog_code(self, code, tax_type, tax):
        """Explicit account.tax -> l10n_ec.tax.code link (manual mapping)."""
        return self.env["l10n_ec.tax.code"].create(
            {
                "code": code,
                "name": "Test catalog code %s" % code,
                "rate": tax.amount,
                "tax_type": tax_type,
                "tax_id": tax.id,
            }
        )

    def test_ice_resolves_from_explicit_catalog_link(self):
        # ("3", "3023") is only valid because the *catalog* says so: the ICE
        # codigoPorcentaje is per-regime (3011/3023/...) and comes from the
        # linked l10n_ec.tax.code record, not from any hardcoded literal.
        self._link_catalog_code("3023", "ice", self.tax_ice)
        self.assertEqual(
            self.edi_format._get_sri_tax_codes(self.tax_ice), ("3", "3023")
        )

    def test_ice_resolves_from_ice_category(self):
        # l10n_ec_ice's category code is the ICE codigoPorcentaje.
        if "l10n_ec.ice.category" not in self.env:
            self.skipTest("l10n_ec_ice is not installed")
        category = self.env["l10n_ec.ice.category"].create(
            {"code": "3023", "name": "Cigarrillos (test)", "type": "ad_valorem",
             "year": 2026, "resolution": "Res. NAC-DGERCGC-TEST"}
        )
        # Unique name: "ICE Cigarrillos" is taken by the shipped
        # l10n_ec.tax_ice_cigarrillos (tax names are unique per company).
        tax = self._new_tax("ICE Cigarrillos (test cat)", 10.0)
        tax.l10n_ec_ice_category_id = category
        self.assertEqual(self.edi_format._get_sri_tax_codes(tax), ("3", "3023"))

    def test_ice_without_catalog_link_blocks(self):
        # No link and no category -> no invented "3023": block the export.
        tax = self._new_tax("ICE Sin Catálogo", 23.5)
        with self.assertRaises(UserError):
            self.edi_format._get_sri_tax_codes(tax)

    def test_isd_resolves_from_explicit_catalog_link(self):
        tax = self._new_tax("ISD Salida de Divisas", 5.0)
        catalog = self._link_catalog_code("601", "isd", tax)
        codigo, codigo_porcentaje = self.edi_format._get_sri_tax_codes(tax)
        self.assertEqual(codigo, "6")
        # The catalog record supplies the codigoPorcentaje.
        self.assertEqual(codigo_porcentaje, catalog.code)

    def test_isd_without_catalog_link_blocks(self):
        tax = self._new_tax("ISD Sin Catálogo", 7.5)
        with self.assertRaises(UserError):
            self.edi_format._get_sri_tax_codes(tax)

    def test_irbpnr_resolves_from_explicit_catalog_link(self):
        # The tax family (from the tax nature) determines codigo "5"; the
        # linked catalog record supplies the codigoPorcentaje.  NOTE the
        # l10n_ec.tax.code model offers no 'irbpnr' tax_type (iva/ice/isd
        # only), so the link is what carries the code here.
        tax = self._new_tax("IRBPNR Consumo Especial", 20.0)
        catalog = self._link_catalog_code("501", "iva", tax)
        codigo, codigo_porcentaje = self.edi_format._get_sri_tax_codes(tax)
        self.assertEqual(codigo, "5")
        self.assertEqual(codigo_porcentaje, catalog.code)

    def test_irbpnr_without_catalog_link_blocks(self):
        tax = self._new_tax("IRBPNR Sin Catálogo", 20.0)
        with self.assertRaises(UserError):
            self.edi_format._get_sri_tax_codes(tax)

    def test_iva_12_uses_rate_fallback(self):
        # No 12% record in the seeded catalog: the rate fallback must
        # return the SRI code "2" (not "12").
        self.assertEqual(
            self.edi_format._get_sri_tax_codes(self.tax_iva_12), ("2", "2")
        )

    def test_unknown_rate_falls_back_to_zero(self):
        # 33% is not an SRI rate: fail safe to 0% instead of emitting 33.
        self.assertEqual(
            self.edi_format._get_sri_tax_codes(self.tax_weird), ("2", "0")
        )

    def test_explicit_catalog_link_wins(self):
        # A manual tax -> l10n_ec.tax.code link takes priority.
        catalog = self.env["l10n_ec.tax.code"].search(
            [("code", "=", "4"), ("tax_type", "=", "iva")], limit=1
        )
        if not catalog:
            self.skipTest("l10n_ec.tax.code catalog not loaded")
        catalog.tax_id = self.tax_iva_12
        self.assertEqual(
            self.edi_format._get_sri_tax_codes(self.tax_iva_12), ("2", "4")
        )


@tagged("post_install", "-at_install", "l10n_ec")
class TestSriTaxAggregates(TransactionCase):
    """Aggregation + untaxed fallbacks used by the totalImpuesto blocks."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.company.write(
            {
                "country_id": cls.env.ref("base.ec").id,
                "vat": "1793125212001",
            }
        )
        cls.partner = cls.env["res.partner"].create(
            {
                "name": "Cliente Aggregates",
                "vat": "1713488185",
                "country_id": cls.env.ref("base.ec").id,
                "l10n_ec_identifier_type": "cedula",
            }
        )
        cls.tax_iva_15 = cls.env["account.tax"].create(
            {
                "name": "IVA 15%",
                "amount": 15.0,
                "amount_type": "percent",
                "type_tax_use": "sale",
            }
        )
        cls.account_income = cls.env["account.account"].search(
            [
                ("company_ids", "in", [cls.company.id]),
                ("account_type", "=", "income"),
            ],
            limit=1,
        )
        if not cls.account_income:
            cls.account_income = cls.env["account.account"].create(
                {
                    "name": "Test Income Agg",
                    "code": "TINCAGG",
                    "account_type": "income",
                    "company_ids": [(6, 0, [cls.company.id])],
                }
            )
        cls.journal = cls.env["account.journal"].search(
            [
                ("type", "=", "sale"),
                ("company_id", "=", cls.company.id),
            ],
            limit=1,
        )
        if not cls.journal:
            cls.journal = cls.env["account.journal"].create(
                {
                    "name": "Test Sales Agg",
                    "code": "TAGG",
                    "type": "sale",
                    "company_id": cls.company.id,
                }
            )

    def _invoice(self, taxed):
        taxes = [(6, 0, [self.tax_iva_15.id])] if taxed else []
        return (
            self.env["account.move"]
            .with_company(self.company)
            .create(
                {
                    "move_type": "out_invoice",
                    "partner_id": self.partner.id,
                    "invoice_date": "2026-10-15",
                    "journal_id": self.journal.id,
                    "invoice_line_ids": [
                        (
                            0,
                            0,
                            {
                                "name": "Producto",
                                "quantity": 1,
                                "price_unit": 100.0,
                                "account_id": self.account_income.id,
                                "tax_ids": taxes,
                            },
                        )
                    ],
                }
            )
        )

    def test_taxed_invoice_aggregates_codigo_porcentaje_4(self):
        invoice = self._invoice(taxed=True)
        aggregates = self.env["account.edi.format"]._compute_tax_aggregates(invoice)
        self.assertEqual(len(aggregates), 1)
        self.assertEqual(aggregates[0]["codigo"], "2")
        self.assertEqual(aggregates[0]["codigo_porcentaje"], "4")
        self.assertAlmostEqual(aggregates[0]["base"], 100.0, places=2)
        self.assertAlmostEqual(aggregates[0]["amount"], 15.0, places=2)

    def test_untaxed_invoice_gets_zero_rated_fallback(self):
        # SRI XSDs require >= 1 <totalImpuesto>: untaxed documents must
        # declare IVA 0% over the full untaxed base.
        invoice = self._invoice(taxed=False)
        aggregates = self.env["account.edi.format"]._compute_tax_aggregates(invoice)
        self.assertEqual(len(aggregates), 1)
        self.assertEqual(aggregates[0]["codigo"], "2")
        self.assertEqual(aggregates[0]["codigo_porcentaje"], "0")
        self.assertAlmostEqual(aggregates[0]["base"], 100.0, places=2)
        self.assertAlmostEqual(aggregates[0]["amount"], 0.0, places=2)

    def test_untaxed_line_gets_detail_level_fallback(self):
        invoice = self._invoice(taxed=False)
        line_taxes = self.env["account.edi.format"]._get_l10n_ec_line_taxes(invoice)
        line = invoice.invoice_line_ids.filtered(lambda l: l.display_type == "product")
        self.assertEqual(len(line_taxes[line.id]), 1)
        self.assertEqual(line_taxes[line.id][0]["codigo_porcentaje"], "0")

    def test_tax_map_populated_with_sri_codes(self):
        invoice = self._invoice(taxed=True)
        values = self.env["account.edi.format"]._get_l10n_ec_edi_values(invoice)
        self.assertEqual(
            values["tax_map"].get(self.tax_iva_15.id), "4"
        )  # was always '' before the fix


if __name__ == "__main__":
    # Direct-script entry point (the top-level import guard already ensured
    # the Odoo runtime is importable).  Parse the Odoo configuration so the
    # TransactionCase registry targets the requested database, then run the
    # suite:  PYTHONPATH=/opt/odoo python3 tests/unit/test_sri_tax_codes.py [db]
    import os
    import unittest

    from odoo.tools import config as odoo_config

    db = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("ODOO_TEST_DB")
    if not db:
        sys.stderr.write("ERROR: pass a database name or set ODOO_TEST_DB\n")
        sys.exit(2)
    rc = os.environ.get("ODOO_RC", "/var/lib/odoo/odoo.conf")
    args = ["-c", rc, "-d", db] if os.path.exists(rc) else ["-d", db]
    odoo_config.parse_config(args)
    unittest.main(argv=[sys.argv[0]], verbosity=2)
