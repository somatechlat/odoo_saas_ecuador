# -*- coding: utf-8 -*-
"""
Unit Tests: codDoc 03 (Liquidación de Compra) + codDoc 04/05 rendering
======================================================================

Requires the Odoo test runtime (TransactionCase), e.g.:
    docker compose run --rm odoo odoo -d test \\
        --test-tags /l10n_ec_edi --stop-after-init

Covers Sprint 1 P0 #3 (missing codDoc 03 implementation):
* detection: vendors NOT obligated to keep accounting get codDoc 03,
  obligated contributors keep codDoc 01
* XML rendering of LiquidacionCompra 1.1.0 (PROVEEDOR fields, codDoc 03)
* XML rendering of NotaCredito 1.1.0 with the modified-document block:
  NO fabricated fallbacks -- an NC without a linked origin document or
  without motivo blocks with a UserError, and numDocModificado is derived
  from the origin invoice's real access key (segments 24:27/27:30/30:39)
* nota de débito template availability (SRI schema is 1.0.0, not 1.1.0)
"""
from datetime import date
import sys

from lxml import etree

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
            "    PYTHONPATH=/opt/odoo python3 tests/unit/"
            "test_liquidacion_compra.py [dbname]" % _odoo_import_error
        )
        sys.exit(0)
    raise

# Vats validated against l10n_ec_base's _validate_ec_document:
CEDULA = "1710888882"  # natural person (cédula) -> NOT obligated
RUC_NATURAL = "1710888882001"  # natural-person RUC (3rd digit 1) -> NOT obligated
RUC_COMPANY = "1792088887001"  # private-company RUC (3rd digit 9) -> obligated
COMPANY_RUC = "1792088887001"


@tagged("post_install", "-at_install", "l10n_ec")
class TestLiquidacionDeCompra(TransactionCase):
    """Document-type detection + XML rendering for codDoc 03/04/05."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.ec = cls.env.ref("base.ec")
        # Use the environment company (repo idiom for TransactionCase): a bare
        # res.company schedules account.chart.template.try_loading on
        # cr.precommit and its flush-time record unlink breaks the pending
        # recomputes of the test moves (MissingError).
        cls.company = cls.env.company
        cls.company.write(
            {
                "country_id": cls.ec.id,
                # account.tax.country_id derives from the FISCAL country.
                "account_fiscal_country_id": cls.ec.id,
                "vat": COMPANY_RUC,
                # dirMatriz is mandatory in every SRI schema.
                "street": "Av. Siempre Viva 742",
            }
        )
        cls.account_expense = cls.env["account.account"].create(
            {
                "name": "Test Expense EC",
                "code": "TEXPEC",
                "account_type": "expense",
                "company_ids": [(6, 0, [cls.company.id])],
            }
        )
        cls.account_income = cls.env["account.account"].create(
            {
                "name": "Test Income EC",
                "code": "TINEC2",
                "account_type": "income",
                "company_ids": [(6, 0, [cls.company.id])],
            }
        )
        # A bare company has no receivable/payable accounts: invoice moves
        # need both (payment-term line account_id is required).
        cls.account_receivable = cls.env["account.account"].create(
            {
                "name": "Test Receivable EC",
                "code": "TRECEC",
                "account_type": "asset_receivable",
                "company_ids": [(6, 0, [cls.company.id])],
            }
        )
        cls.account_payable = cls.env["account.account"].create(
            {
                "name": "Test Payable EC",
                "code": "TPAYEC",
                "account_type": "liability_payable",
                "company_ids": [(6, 0, [cls.company.id])],
            }
        )
        cls.journal_purchase = cls.env["account.journal"].create(
            {
                "name": "Test Purchases EC",
                "code": "TPUEC",
                "type": "purchase",
                "company_id": cls.company.id,
                # Legal invoicing journals (the CoA setup enables it via
                # _localization_use_documents; set explicitly here).
                "l10n_latam_use_documents": True,
            }
        )
        cls.journal_sale = cls.env["account.journal"].create(
            {
                "name": "Test Sales EC",
                "code": "TSUEC",
                "type": "sale",
                "company_id": cls.company.id,
                "l10n_latam_use_documents": True,
            }
        )
        cls.tax_group = cls.env["account.tax.group"].create(
            {
                "name": "IVA Test LC",
                "company_id": cls.company.id,
                "country_id": cls.ec.id,
            }
        )
        cls.tax_iva_15 = cls.env["account.tax"].create(
            {
                "name": "IVA 15%",
                "amount": 15.0,
                "amount_type": "percent",
                "type_tax_use": "sale",
                "company_id": cls.company.id,
                "tax_group_id": cls.tax_group.id,
            }
        )

        def _partner(name, vat, id_type):
            partner = cls.env["res.partner"].create(
                {
                    "name": name,
                    "vat": vat,
                    "country_id": cls.ec.id,
                    "l10n_ec_identifier_type": id_type,
                }
            )
            # Company-dependent receivable/payable accounts (the bare test
            # company has no chart): required by the invoice payment-term
            # line (account_move_line_check_accountable_required_fields).
            partner.with_company(cls.company).write(
                {
                    "property_account_receivable_id": cls.account_receivable.id,
                    "property_account_payable_id": cls.account_payable.id,
                }
            )
            return partner

        cls.partner_person = _partner("Persona Cédula", CEDULA, "cedula")
        cls.partner_natural_ruc = _partner("Persona RUC", RUC_NATURAL, "ruc")
        cls.partner_company = _partner("Empresa RUC", RUC_COMPANY, "ruc")

    # ------------------------------------------------------------------
    # Detection helpers
    # ------------------------------------------------------------------

    def test_forced_accounting_detection(self):
        self.assertFalse(self.partner_person._l10n_ec_is_forced_to_keep_accounting())
        self.assertFalse(
            self.partner_natural_ruc._l10n_ec_is_forced_to_keep_accounting()
        )
        self.assertTrue(self.partner_company._l10n_ec_is_forced_to_keep_accounting())

    def test_special_taxpayer_is_always_forced(self):
        self.partner_person.l10n_ec_taxpayer_type = "special"
        self.assertTrue(self.partner_person._l10n_ec_is_forced_to_keep_accounting())

    # ------------------------------------------------------------------
    # Document type selection
    # ------------------------------------------------------------------

    def _bill(self, partner):
        return (
            self.env["account.move"]
            .with_company(self.company)
            .create(
                {
                    "move_type": "in_invoice",
                    "partner_id": partner.id,
                    "invoice_date": date(2026, 10, 15),
                    "journal_id": self.journal_purchase.id,
                    "invoice_line_ids": [
                        (
                            0,
                            0,
                            {
                                "name": "Servicio de prueba",
                                "quantity": 1,
                                "price_unit": 50.0,
                                "account_id": self.account_expense.id,
                            },
                        )
                    ],
                }
            )
        )

    def test_bill_for_person_selects_coddoc_03(self):
        bill = self._bill(self.partner_person)
        self.assertEqual(bill.l10n_latam_document_type_id.code, "03")

    def test_bill_for_natural_person_ruc_selects_coddoc_03(self):
        bill = self._bill(self.partner_natural_ruc)
        self.assertEqual(bill.l10n_latam_document_type_id.code, "03")

    def test_bill_for_company_selects_coddoc_01(self):
        bill = self._bill(self.partner_company)
        self.assertEqual(bill.l10n_latam_document_type_id.code, "01")

    def test_bill_for_special_taxpayer_selects_coddoc_01(self):
        self.partner_person.l10n_ec_taxpayer_type = "special"
        bill = self._bill(self.partner_person)
        self.assertEqual(bill.l10n_latam_document_type_id.code, "01")

    # ------------------------------------------------------------------
    # XML rendering
    # ------------------------------------------------------------------

    def _render(self, move):
        move._generate_access_key()
        xml_str = self.env["account.edi.format"]._export_l10n_ec_edi(move)
        return etree.fromstring(xml_str.encode("utf-8"))

    def test_liquidacion_compra_xml_structure(self):
        bill = self._bill(self.partner_person)
        self.assertEqual(bill.l10n_latam_document_type_id.code, "03")

        root = self._render(bill)
        self.assertEqual(root.tag, "liquidacionCompra")
        self.assertEqual(root.get("version"), "1.1.0")
        self.assertEqual(root.findtext("infoTributaria/codDoc"), "03")
        self.assertEqual(len(root.findtext("infoTributaria/claveAcceso")), 49)

        info = root.find("infoLiquidacionCompra")
        self.assertIsNotNone(info, "infoLiquidacionCompra missing")
        # LC declares PROVEEDOR (vendor) fields, not COMPRADOR
        self.assertIsNone(info.find("tipoIdentificacionComprador"))
        self.assertEqual(
            info.findtext("identificacionProveedor"), self.partner_person.vat
        )
        self.assertEqual(
            info.findtext("tipoIdentificacionProveedor"), "05"  # cédula
        )
        # totalDescuento is required in LC 1.1.0
        self.assertIsNotNone(info.find("totalDescuento"))
        self.assertIsNotNone(info.find("importeTotal"))

        # >= 1 totalImpuesto and >= 1 impuesto per detalle (XSD minOccurs=1)
        self.assertTrue(info.findall("totalConImpuestos/totalImpuesto"))
        detalle = root.find("detalles/detalle")
        self.assertIsNotNone(detalle)
        impuestos = detalle.findall("impuestos/impuesto")
        self.assertTrue(impuestos)
        for impuesto in impuestos:
            self.assertEqual(impuesto.findtext("codigo"), "2")

    def test_factura_xml_uses_sri_codigo_porcentaje(self):
        invoice = (
            self.env["account.move"]
            .with_company(self.company)
            .create(
                {
                    "move_type": "out_invoice",
                    "partner_id": self.partner_company.id,
                    "invoice_date": date(2026, 10, 15),
                    "journal_id": self.journal_sale.id,
                    "invoice_line_ids": [
                        (
                            0,
                            0,
                            {
                                "name": "Producto",
                                "quantity": 1,
                                "price_unit": 100.0,
                                "account_id": self.account_income.id,
                                "tax_ids": [(6, 0, [self.tax_iva_15.id])],
                            },
                        )
                    ],
                }
            )
        )
        root = self._render(invoice)
        self.assertEqual(root.tag, "factura")
        self.assertEqual(root.findtext("infoTributaria/codDoc"), "01")

        total = root.find("infoFactura/totalConImpuestos/totalImpuesto")
        self.assertEqual(total.findtext("codigo"), "2")
        self.assertEqual(
            total.findtext("codigoPorcentaje"), "4"  # IVA 15% -> SRI code "4"
        )

        detalle_impuesto = root.find("detalles/detalle/impuestos/impuesto")
        self.assertEqual(detalle_impuesto.findtext("codigo"), "2")
        self.assertEqual(detalle_impuesto.findtext("codigoPorcentaje"), "4")

    # ------------------------------------------------------------------
    # Nota de crédito (codDoc 04): NO fabricated modified-document data.
    # An NC without a linked origin document (or without motivo) blocks
    # with a clear UserError; with a real reversed invoice the values are
    # derived from its real access key (segments 24:27 / 27:30 / 30:39).
    # ------------------------------------------------------------------

    # A real 49-digit access key (verified mod-11 check digit): estab "001" /
    # ptoEmi "001" / secuencial "000000001" live at positions 24:27 /
    # 27:30 / 30:39.
    ORIGIN_ACCESS_KEY = "2101202501179208888700120010010000000011234567813"

    def _customer_invoice(self, access_key=None):
        invoice = (
            self.env["account.move"]
            .with_company(self.company)
            .create(
                {
                    "move_type": "out_invoice",
                    "partner_id": self.partner_company.id,
                    "invoice_date": date(2026, 10, 15),
                    "journal_id": self.journal_sale.id,
                    "invoice_line_ids": [
                        (
                            0,
                            0,
                            {
                                "name": "Producto",
                                "quantity": 1,
                                "price_unit": 30.0,
                                "account_id": self.account_income.id,
                            },
                        )
                    ],
                }
            )
        )
        if access_key:
            invoice.l10n_ec_sri_access_key = access_key
        return invoice

    def _refund(self, origin=None, motivo=""):
        vals = {
            "move_type": "out_refund",
            "partner_id": self.partner_company.id,
            "invoice_date": date(2026, 10, 15),
            "journal_id": self.journal_sale.id,
            "invoice_line_ids": [
                (
                    0,
                    0,
                    {
                        "name": "Producto devuelto",
                        "quantity": 1,
                        "price_unit": 30.0,
                        "account_id": self.account_income.id,
                    },
                )
            ],
        }
        if origin is not None:
            vals["reversed_entry_id"] = origin.id
        refund = self.env["account.move"].with_company(self.company).create(vals)
        # narration is a computed Html field (Odoo may auto-fill it with the
        # invoice terms): set or clear it explicitly so the motivo cases are
        # deterministic.
        refund.narration = motivo or False
        return refund

    def test_nota_credito_without_origin_document_raises(self):
        # The old fabricated fallbacks (codDocModificado "01" /
        # numDocModificado "001-001-000000000") are gone: an NC without a
        # reversed invoice blocks with a clear UserError.
        refund = self._refund(motivo="Devolución de mercancía defectuosa")
        self.assertEqual(refund.l10n_latam_document_type_id.code, "04")
        with self.assertRaises(UserError) as cm:
            self._render(refund)
        self.assertIn("documento de origen", str(cm.exception))

    def test_nota_credito_without_motivo_raises(self):
        # motivo is mandatory in the SRI NotaCredito schema: no empty
        # placeholder is invented.
        origin = self._customer_invoice(access_key=self.ORIGIN_ACCESS_KEY)
        refund = self._refund(origin=origin)
        with self.assertRaises(UserError) as cm:
            self._render(refund)
        self.assertIn("motivo", str(cm.exception))

    def test_nota_credito_derives_num_doc_modificado_from_access_key(self):
        origin = self._customer_invoice(access_key=self.ORIGIN_ACCESS_KEY)
        refund = self._refund(
            origin=origin, motivo="Devolución de mercancía defectuosa"
        )
        self.assertEqual(refund.l10n_latam_document_type_id.code, "04")

        root = self._render(refund)
        self.assertEqual(root.tag, "notaCredito")
        self.assertEqual(root.get("version"), "1.1.0")
        self.assertEqual(root.findtext("infoTributaria/codDoc"), "04")

        info = root.find("infoNotaCredito")
        self.assertIsNotNone(info)
        self.assertEqual(info.findtext("codDocModificado"), "01")
        # Derived from the real access-key segments (24:27 / 27:30 / 30:39):
        # estab 001 / ptoEmi 001 / secuencial 000000001 -> XXX-XXX-XXXXXXXXX.
        self.assertEqual(info.findtext("numDocModificado"), "001-001-000000001")
        self.assertEqual(info.findtext("fechaEmisionDocSustento"), "15/10/2026")
        self.assertEqual(
            info.findtext("motivo"), "Devolución de mercancía defectuosa"
        )
        self.assertTrue(root.find("detalles/detalle"))

    def test_nota_debito_template_available(self):
        # ND is version 1.0.0 (the only schema published by the SRI).
        template = self.env.ref("l10n_ec_edi.l10n_ec_edi_nota_debito")
        self.assertTrue(template)


if __name__ == "__main__":
    # Direct-script entry point (the top-level import guard already ensured
    # the Odoo runtime is importable).  Parse the Odoo configuration so the
    # TransactionCase registry targets the requested database, then run the
    # suite:  PYTHONPATH=/opt/odoo python3 tests/unit/test_liquidacion_compra.py [db]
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
