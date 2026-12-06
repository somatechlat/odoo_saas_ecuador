# -*- coding: utf-8 -*-
"""
Tests for Electronic Accounting XML generators (P2.2).
SRI requires CAT, Libro Diario, Libro Mayor, Balance de Comprobación
in specific XML formats per Res. NAC-DGERCGC25-00000017.
"""
import unittest
from xml.etree.ElementTree import fromstring

import sys
import os
import importlib.util

# Load electronic_accounting directly to avoid triggering l10n_ec_reports
# __init__.py which imports Odoo.
_EA_PATH = os.path.join(
    os.path.dirname(__file__), "..", "..",
    "l10n_ec_reports", "electronic_accounting.py",
)
_spec = importlib.util.spec_from_file_location("electronic_accounting", _EA_PATH)
_ea = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_ea)

cat_xml = _ea.cat_xml
libro_diario_xml = _ea.libro_diario_xml
libro_mayor_xml = _ea.libro_mayor_xml
balance_comprobacion_xml = _ea.balance_comprobacion_xml


class TestCATXML(unittest.TestCase):
    """Catálogo de Cuentas XML generation."""

    def _company(self):
        return {
            "ruc": "1792088887001",
            "razon_social": "ECUATECH DEMO S.A.S.",
            "direccion": "Av. Amazonas 123",
        }

    def _period(self):
        return {"anio": 2026, "mes": 1}

    def test_cat_basic_structure(self):
        accounts = [
            {"code": "1", "name": "ACTIVOS", "level": 1, "nature": "D"},
            {"code": "1.1", "name": "ACTIVO CORRIENTE", "parent_code": "1", "level": 2, "nature": "D"},
        ]
        xml_str = cat_xml(accounts, self._company(), self._period())
        root = fromstring(xml_str)
        self.assertEqual(root.tag, "catalogoCuentas")
        self.assertEqual(root.get("version"), "1.0.0")

    def test_cat_info_tributaria(self):
        xml_str = cat_xml([], self._company(), self._period())
        root = fromstring(xml_str)
        info = root.find("infoTributaria")
        self.assertIsNotNone(info)
        self.assertEqual(info.find("ruc").text, "1792088887001")
        self.assertEqual(info.find("razonSocial").text, "ECUATECH DEMO S.A.S.")

    def test_cat_period(self):
        xml_str = cat_xml([], self._company(), self._period())
        root = fromstring(xml_str)
        per = root.find("periodo")
        self.assertEqual(per.find("anio").text, "2026")
        self.assertEqual(per.find("mes").text, "01")

    def test_cat_accounts_sorted_by_code(self):
        accounts = [
            {"code": "2", "name": "PASIVOS", "level": 1, "nature": "C"},
            {"code": "1", "name": "ACTIVOS", "level": 1, "nature": "D"},
        ]
        xml_str = cat_xml(accounts, self._company(), self._period())
        root = fromstring(xml_str)
        codes = [d.find("codigoCuenta").text for d in root.find("detalleCuentas")]
        self.assertEqual(codes, ["1", "2"])

    def test_cat_parent_code_present(self):
        accounts = [
            {"code": "1.1", "name": "CORRIENTE", "parent_code": "1", "level": 2, "nature": "D"},
        ]
        xml_str = cat_xml(accounts, self._company(), self._period())
        root = fromstring(xml_str)
        det = root.find("detalleCuentas").find("detalleCuenta")
        self.assertEqual(det.find("codigoCuentaPadre").text, "1")


class TestLibroDiarioXML(unittest.TestCase):
    """Libro Diario XML generation."""

    def _company(self):
        return {"ruc": "1792088887001", "razon_social": "ECUATECH DEMO S.A.S."}

    def _period(self):
        return {"anio": 2026, "mes": 1}

    def test_diario_structure(self):
        entries = [
            {
                "date": "2026-01-15",
                "account_code": "1.1.1",
                "account_name": "CAJA",
                "reference": "FAC-001",
                "description": "Venta",
                "debit": 100.0,
                "credit": 0.0,
            },
        ]
        xml_str = libro_diario_xml(entries, self._company(), self._period())
        root = fromstring(xml_str)
        self.assertEqual(root.tag, "libroDiario")
        self.assertEqual(root.get("version"), "1.0.0")

    def test_diario_entry_fields(self):
        entries = [
            {
                "date": "2026-01-15",
                "account_code": "1.1.1",
                "account_name": "CAJA",
                "reference": "FAC-001",
                "description": "Venta de mercadería",
                "debit": 100.0,
                "credit": 0.0,
            },
        ]
        xml_str = libro_diario_xml(entries, self._company(), self._period())
        root = fromstring(xml_str)
        asiento = root.find("detalleDiario").find("asiento")
        self.assertEqual(asiento.find("fecha").text, "2026-01-15")
        self.assertEqual(asiento.find("codigoCuenta").text, "1.1.1")
        self.assertEqual(asiento.find("debe").text, "100.00")
        self.assertEqual(asiento.find("haber").text, "0.00")

    def test_diario_partner_info(self):
        entries = [
            {
                "date": "2026-01-15",
                "account_code": "2.1.1",
                "account_name": "PROVEEDORES",
                "debit": 0.0,
                "credit": 500.0,
                "partner_id": "1792088887001",
                "partner_name": "PROVEEDOR DEMO",
            },
        ]
        xml_str = libro_diario_xml(entries, self._company(), self._period())
        root = fromstring(xml_str)
        asiento = root.find("detalleDiario").find("asiento")
        self.assertEqual(asiento.find("identificacion").text, "1792088887001")
        self.assertEqual(asiento.find("nombreProveedor").text, "PROVEEDOR DEMO")

    def test_diario_empty_entries(self):
        xml_str = libro_diario_xml([], self._company(), self._period())
        root = fromstring(xml_str)
        self.assertIsNotNone(root.find("detalleDiario"))


class TestLibroMayorXML(unittest.TestCase):
    """Libro Mayor XML generation."""

    def _company(self):
        return {"ruc": "1792088887001", "razon_social": "ECUATECH DEMO S.A.S."}

    def _period(self):
        return {"anio": 2026, "mes": 1}

    def test_mayor_structure(self):
        movements = [
            {
                "account_code": "1.1.1",
                "account_name": "CAJA",
                "initial_balance": 0.0,
                "total_debit": 1000.0,
                "total_credit": 500.0,
                "final_balance": 500.0,
            },
        ]
        xml_str = libro_mayor_xml(movements, self._company(), self._period())
        root = fromstring(xml_str)
        self.assertEqual(root.tag, "libroMayor")
        self.assertEqual(root.get("version"), "1.0.0")

    def test_mayor_movement_fields(self):
        movements = [
            {
                "account_code": "1.1.1",
                "account_name": "CAJA",
                "initial_balance": 100.0,
                "total_debit": 200.0,
                "total_credit": 50.0,
                "final_balance": 250.0,
            },
        ]
        xml_str = libro_mayor_xml(movements, self._company(), self._period())
        root = fromstring(xml_str)
        cuenta = root.find("detalleMayor").find("cuenta")
        self.assertEqual(cuenta.find("saldoInicial").text, "100.00")
        self.assertEqual(cuenta.find("totalDebe").text, "200.00")
        self.assertEqual(cuenta.find("totalHaber").text, "50.00")
        self.assertEqual(cuenta.find("saldoFinal").text, "250.00")


class TestBalanceComprobacionXML(unittest.TestCase):
    """Balance de Comprobación XML generation."""

    def _company(self):
        return {"ruc": "1792088887001", "razon_social": "ECUATECH DEMO S.A.S."}

    def _period(self):
        return {"anio": 2026, "mes": 1}

    def test_balance_structure(self):
        rows = [
            {
                "account_code": "1.1.1",
                "account_name": "CAJA",
                "initial_debit": 0.0,
                "initial_credit": 0.0,
                "period_debit": 100.0,
                "period_credit": 0.0,
                "final_debit": 100.0,
                "final_credit": 0.0,
            },
        ]
        xml_str = balance_comprobacion_xml(rows, self._company(), self._period())
        root = fromstring(xml_str)
        self.assertEqual(root.tag, "balanceComprobacion")
        self.assertEqual(root.get("version"), "1.0.0")

    def test_balance_totals(self):
        rows = [
            {
                "account_code": "1.1.1",
                "account_name": "CAJA",
                "initial_debit": 100.0,
                "initial_credit": 0.0,
                "period_debit": 200.0,
                "period_credit": 50.0,
                "final_debit": 250.0,
                "final_credit": 0.0,
            },
            {
                "account_code": "2.1.1",
                "account_name": "PROVEEDORES",
                "initial_debit": 0.0,
                "initial_credit": 100.0,
                "period_debit": 0.0,
                "period_credit": 150.0,
                "final_debit": 0.0,
                "final_credit": 250.0,
            },
        ]
        xml_str = balance_comprobacion_xml(rows, self._company(), self._period())
        root = fromstring(xml_str)
        tot = root.find("totales")
        # 100+0 + 0+100 = 200 initial
        self.assertEqual(tot.find("totalSaldosIniciales").text, "200.00")
        # 250+0 + 0+250 = 500 final
        self.assertEqual(tot.find("totalSaldosFinales").text, "500.00")


class TestAmountFormatting(unittest.TestCase):
    """Amount and date formatting contracts."""

    def test_amount_two_decimals(self):
        self.assertEqual(_ea._fmt_amount(100), "100.00")
        self.assertEqual(_ea._fmt_amount(0), "0.00")
        self.assertEqual(_ea._fmt_amount(1234.5), "1234.50")
        self.assertEqual(_ea._fmt_amount(None), "0.00")

    def test_date_formatting(self):
        import datetime
        self.assertEqual(_ea._fmt_date(datetime.date(2026, 1, 15)), "2026-01-15")
        self.assertEqual(_ea._fmt_date("2026-01-15"), "2026-01-15")
        self.assertEqual(_ea._fmt_date(None), "")

    def test_month_zero_padded(self):
        xml_str = cat_xml(
            [], {"ruc": "1", "razon_social": "T"}, {"anio": 2026, "mes": 3}
        )
        root = fromstring(xml_str)
        self.assertEqual(root.find("periodo").find("mes").text, "03")


if __name__ == "__main__":
    unittest.main()
