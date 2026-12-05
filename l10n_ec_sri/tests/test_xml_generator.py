# -*- coding: utf-8 -*-
"""
Standalone tests: SRI catalog / format helpers and access key
==============================================================

These tests load the REAL implementation modules (not copies):

* ``l10n_ec_edi/models/access_key.py``  (49-digit clave de acceso)
* ``l10n_ec_edi/models/sri_catalog.py`` (catalog/format/response helpers)

via importlib, exactly as ``tests/unit/test_access_key.py`` does, so they
run OUTSIDE Odoo::

    python3 l10n_ec_sri/tests/test_xml_generator.py

Every assertion pins an EXACT expected string (ground truth: SRI Ficha
Técnica and the official XSDs).
"""
import importlib.util
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _load(name, *parts):
    path = ROOT.joinpath(*parts)
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


access_key_mod = _load("l10n_ec_access_key", "l10n_ec_edi", "models", "access_key.py")
catalog = _load("l10n_ec_sri_catalog", "l10n_ec_edi", "models", "sri_catalog.py")

AccessKey = access_key_mod.AccessKey


def _oracle_mod11(base_key):
    """Independent re-implementation of the SRI mod-11 check digit."""
    total, factor = 0, 2
    for digit in reversed(base_key):
        total += int(digit) * factor
        factor = 2 if factor == 7 else factor + 1
    remainder = total % 11
    digit = 11 - remainder
    return 0 if digit == 11 else (1 if digit == 10 else digit)


# Odoo's test base class when the odoo runtime is importable (container /
# odoo shell); plain unittest.TestCase for standalone `python3` runs.  See
# the "Odoo --test-enable integration" block at the bottom.
try:
    from odoo.tests.common import BaseCase as _TestCaseBase
except ImportError:  # no odoo on sys.path (host / standalone runs)
    _TestCaseBase = unittest.TestCase


class TestAccessKey(_TestCaseBase):
    """49-digit access keys: exact strings with asserted check digits."""

    # base-48 literal -> expected full 49-digit key (check digit verified
    # with the independent oracle below).
    BASE_FACTURA = "210120250117920888870012001001000000001123456781"
    KEY_FACTURA = "2101202501179208888700120010010000000011234567813"

    BASE_RETENCION = "150120260709925067180011002003000000042876543211"
    KEY_RETENCION = "1501202607099250671800110020030000000428765432112"

    BASE_NC = "010320260417921048420011001001000000007000000011"
    KEY_NC = "0103202604179210484200110010010000000070000000111"

    def test_01_key_factura_exact_string(self):
        key = AccessKey.generate(
            invoice_date=date(2025, 1, 21),
            doc_type="01",
            ruc="1792088887001",
            environment="2",
            establishment="001",
            emission_point="001",
            sequential="000000001",
            numeric_code="12345678",
        )
        self.assertEqual(key, self.KEY_FACTURA)
        self.assertEqual(len(key), 49)
        self.assertTrue(key.isdigit())

    def test_02_key_retencion_coddoc_07_exact_string(self):
        """Retención (codDoc 07) uses its own sequential slot."""
        key = AccessKey.generate(
            invoice_date=date(2026, 1, 15),
            doc_type="07",
            ruc="0992506718001",
            environment="1",
            establishment="002",
            emission_point="003",
            sequential="000000042",
            numeric_code="87654321",
        )
        self.assertEqual(key, self.KEY_RETENCION)

    def test_03_nota_credito_exact_string(self):
        key = AccessKey.generate(
            invoice_date=date(2026, 3, 1),
            doc_type="04",
            ruc="1792104842001",
            environment="1",
            establishment="001",
            emission_point="001",
            sequential="000000007",
            numeric_code="00000001",
        )
        self.assertEqual(key, self.KEY_NC)

    def test_04_check_digits_match_oracle(self):
        for base, expected in (
            (self.BASE_FACTURA, self.KEY_FACTURA[-1]),
            (self.BASE_RETENCION, self.KEY_RETENCION[-1]),
            (self.BASE_NC, self.KEY_NC[-1]),
        ):
            self.assertEqual(str(_oracle_mod11(base)), expected)
            self.assertEqual(AccessKey.compute_check_digit(base), expected)

    def test_05_key_segments_encode_estab_pto_sequential(self):
        self.assertEqual(self.KEY_FACTURA[24:27], "001")  # estab
        self.assertEqual(self.KEY_FACTURA[27:30], "001")  # ptoEmi
        self.assertEqual(self.KEY_FACTURA[30:39], "000000001")  # secuencial
        self.assertEqual(self.KEY_RETENCION[24:27], "002")
        self.assertEqual(self.KEY_RETENCION[27:30], "003")
        self.assertEqual(self.KEY_RETENCION[30:39], "000000042")

    def test_06_ambiente_digit(self):
        """Ambiente digit: 'test'/'1' -> 1 (pruebas); 'production'/'2' -> 2."""
        self.assertEqual(catalog.environment_digit("test"), "1")
        self.assertEqual(catalog.environment_digit("1"), "1")
        self.assertEqual(catalog.environment_digit(""), "1")
        self.assertEqual(catalog.environment_digit("production"), "2")
        self.assertEqual(catalog.environment_digit("prod"), "2")
        self.assertEqual(catalog.environment_digit("2"), "2")

    def test_07_environment_digit_in_key(self):
        # KEY_FACTURA was generated with environment "2": position 23 is 2.
        self.assertEqual(self.KEY_FACTURA[23], "2")
        self.assertEqual(self.KEY_RETENCION[23], "1")


class TestSriCatalog(_TestCaseBase):
    """Catalog/format helpers: exact strings per the official XSDs."""

    # -- RUC / identificación -------------------------------------
    def test_10_normalize_ruc(self):
        self.assertEqual(catalog.normalize_ruc("1792088887001"), "1792088887001")
        self.assertEqual(catalog.normalize_ruc("179312521-2001"), "1792088887001")
        with self.assertRaises(catalog.CatalogError):
            catalog.normalize_ruc("1792088887")  # too short
        with self.assertRaises(catalog.CatalogError):
            catalog.normalize_ruc(None)

    def test_11_identifier_code(self):
        self.assertEqual(catalog.identifier_code("1792088887001", "ruc"), "04")
        self.assertEqual(catalog.identifier_code("1712345678", "cedula"), "05")
        self.assertEqual(catalog.identifier_code("A01234567", "pasaporte"), "06")
        # Consumidor final (default CF RUC 9999999999999)
        self.assertEqual(catalog.identifier_code("9999999999999", "ruc"), "07")
        # Without explicit type: 13 digits -> RUC, 10 -> cédula, else exterior
        self.assertEqual(catalog.identifier_code("1792088887001", None), "04")
        self.assertEqual(catalog.identifier_code("1712345678", None), "05")
        self.assertEqual(catalog.identifier_code("A01234567", None), "08")

    # -- Números de documento ------------------------------------
    def test_20_format_doc_number(self):
        # numDocModificado pattern: [0-9]{3}-[0-9]{3}-[0-9]{9}
        self.assertEqual(
            catalog.format_doc_number("001", "001", "000000001"),
            "001-001-000000001",
        )
        self.assertEqual(
            catalog.format_doc_number("1", "2", "3"), "001-002-000000003"
        )

    def test_21_parse_doc_number(self):
        # From a 49-digit access key: positions 24:27 / 27:30 / 30:39.
        self.assertEqual(
            catalog.parse_doc_number(TestAccessKey.KEY_FACTURA),
            ("001", "001", "000000001"),
        )
        self.assertEqual(
            catalog.parse_doc_number("001-001-000000001"),
            ("001", "001", "000000001"),
        )
        self.assertIsNone(catalog.parse_doc_number("INV/2026/00001"))

    def test_22_num_doc_sustento_is_15_digits_without_separators(self):
        """
        ComprobanteRetencion 2.0.0 XSD: numDocSustento pattern [0-9]{15}
        (NO dashes -- the dashed XXX-XXX-XXXXXXXXX pattern belongs to
        numDocModificado in NotaCredito/NotaDebito).
        """
        self.assertEqual(
            catalog.num_doc_sustento(TestAccessKey.KEY_FACTURA),
            "001001000000001",
        )
        self.assertEqual(
            catalog.num_doc_sustento("001-001-000000001"), "001001000000001"
        )
        self.assertEqual(len(catalog.num_doc_sustento("001-001-000000001")), 15)
        self.assertTrue(catalog.num_doc_sustento("001-001-000000001").isdigit())
        with self.assertRaises(catalog.CatalogError):
            catalog.num_doc_sustento("INV/2026/00001")

    def test_23_num_doc_modificado_dashed(self):
        """numDocModificado (NC/ND) keeps the dashed XXX-XXX-XXXXXXXXX."""
        num = catalog.format_doc_number(*catalog.parse_doc_number(TestAccessKey.KEY_NC))
        self.assertEqual(num, "001-001-000000007")
        self.assertRegex(num, r"^[0-9]{3}-[0-9]{3}-[0-9]{9}$")

    def test_24_cod_doc_sustento(self):
        self.assertEqual(catalog.cod_doc_sustento("01"), "01")
        self.assertEqual(catalog.cod_doc_sustento("03"), "03")
        with self.assertRaises(catalog.CatalogError):
            catalog.cod_doc_sustento("07")  # retenciones are not sustento

    # -- Código / codigoRetención (ComprobanteRetencion 2.0.0) ----
    def test_30_retention_code_explicit_link_wins(self):
        candidates = [
            {"code": "303", "type": "ir", "rate": 10.0},
            {"code": "304", "type": "ir", "rate": 2.0, "linked": True},
        ]
        resolved = catalog.resolve_retention_code(candidates, expected_rate=10.0)
        self.assertEqual(resolved["codigo"], "1")  # ir -> 1 (XSD [126])
        self.assertEqual(resolved["codigo_retencion"], "304")
        self.assertEqual(resolved["porcentaje_retener"], 2.0)

    def test_31_retention_code_by_unique_rate(self):
        candidates = [
            {"code": "303", "type": "ir", "rate": 10.0},
            {"code": "304", "type": "ir", "rate": 2.0},
        ]
        resolved = catalog.resolve_retention_code(candidates, expected_rate=2.0)
        self.assertEqual(resolved["codigo"], "1")
        self.assertEqual(resolved["codigo_retencion"], "304")
        self.assertEqual(resolved["porcentaje_retener"], 2.0)

    def test_32_retention_code_by_type_mapping(self):
        """codigo: ir -> '1', iva -> '2', isd -> '6' (XSD pattern [126])."""
        for tipo, codigo in (("ir", "1"), ("iva", "2"), ("isd", "6")):
            resolved = catalog.resolve_retention_code(
                [{"code": "999", "type": tipo, "rate": 1.0}], expected_rate=1.0
            )
            self.assertEqual(resolved["codigo"], codigo)

    def test_33_retention_code_ambiguous_blocks(self):
        candidates = [
            {"code": "310", "type": "ir", "rate": 10.0},
            {"code": "320", "type": "ir", "rate": 10.0},
        ]
        with self.assertRaises(catalog.CatalogError):
            catalog.resolve_retention_code(candidates, expected_rate=10.0)

    def test_34_retention_code_missing_blocks(self):
        with self.assertRaises(catalog.CatalogError):
            catalog.resolve_retention_code([], expected_rate=10.0)
        with self.assertRaises(catalog.CatalogError):
            catalog.resolve_retention_code(
                [{"code": "303", "type": "ir", "rate": 10.0}], expected_rate=8.0
            )

    def test_35_retention_code_length_limit(self):
        # codigoRetencion maxLength=5 in the XSD.
        with self.assertRaises(catalog.CatalogError):
            catalog.resolve_retention_code(
                [{"code": "123456", "type": "ir", "rate": 1.0}], expected_rate=1.0
            )

    # -- Importes / tasas ----------------------------------------
    def test_40_format_amount(self):
        self.assertEqual(catalog.format_amount(1234.5), "1234.50")
        self.assertEqual(catalog.format_amount(-99.999), "-100.00")
        self.assertEqual(catalog.format_amount(0), "0.00")

    def test_41_format_rate_total_digits_3(self):
        """
        porcentajeRetener / tarifa: totalDigits=3 (XSD). The Ficha
        example shows <porcentajeRetener>30</porcentajeRetener>.
        """
        self.assertEqual(catalog.format_rate(30.0), "30")
        self.assertEqual(catalog.format_rate(1.75), "1.75")
        self.assertEqual(catalog.format_rate(100.0), "100")
        self.assertEqual(catalog.format_rate(0.0), "0")
        with self.assertRaises(catalog.CatalogError):
            catalog.format_rate(1234.0)  # does not fit totalDigits=3

    # -- formaPago (Tablas 22/24) --------------------------------
    def test_50_payment_info_cash_is_01(self):
        info = catalog.payment_info(date(2026, 1, 10), date(2026, 1, 10), 150.0)
        self.assertEqual(info["code"], "01")
        self.assertEqual(info["amount"], 150.0)

    def test_51_payment_info_credit_is_20_with_plazo(self):
        info = catalog.payment_info(date(2026, 1, 10), date(2026, 2, 9), 150.0)
        self.assertEqual(info["code"], "20")
        self.assertEqual(info["plazo"], "30")
        self.assertEqual(info["unidad_tiempo"], "dias")
        self.assertEqual(info["amount"], 150.0)

    # -- Respuesta del WS Recepción ------------------------------
    def test_60_classify_reception(self):
        self.assertEqual(
            catalog.classify_reception("RECIBIDA", [])["state"], "recibida"
        )
        self.assertEqual(
            catalog.classify_reception("DEVUELTA", ["35: ERROR EN LA FIRMA"])["state"],
            "devuelta",
        )
        self.assertEqual(catalog.classify_reception("ERROR", [])["state"], "error")

    def test_61_error_43_is_registered(self):
        """Error 43: the access key is already registered -> poll auth."""
        msgs = ["43: CLAVE DE ACCESO REGISTRADA - ..."]
        self.assertTrue(catalog.is_clave_acceso_registrada(msgs))
        self.assertEqual(
            catalog.classify_reception("DEVUELTA", msgs)["state"], "registered"
        )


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
    "l10n_ec_sri",
    TestAccessKey,
    TestSriCatalog,
)


if __name__ == "__main__":
    unittest.main(verbosity=2)
