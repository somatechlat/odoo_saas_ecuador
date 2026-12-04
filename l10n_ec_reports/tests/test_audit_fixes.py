# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
#
# Copyright 2026 Somatech.dev
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).

"""Standalone tests for the audited report defects (P1-P5, P7).

Pure Python - no Odoo runtime required:

    python3 l10n_ec_reports/tests/test_audit_fixes.py

Covers:
* P1 - the section-based QWeb body must set ``data`` from the wizard
  (``o.get_form_data()``), otherwise 101/102/104/107 render blank.
* P2 - ``balance_general`` must fold the unclosed period result into
  Patrimonio so the statement balances.
* P3 - Form 103: IVA retentions (Form 104 casilleros 721-731, derived from
  the retention percentage per Res. NAC-DGERCGC20-00000061) and ISD get
  their own rows; ``rows``/``total_base``/``total_amount`` stay IR only.
* P4 - Forms 101/102 use the official SRI casilleros and one single,
  consistent base-imponible formula.
* P5 - ATS: supplier authorization (not our own access key), real
  ``formaPago`` or a clear validation error, and no non-schema ``tipoRet``.
* P7 - printable report actions exist for the Libro de Socios and Libro
  de Actas models.
"""

import os
import re
import sys
import unittest
import xml.etree.ElementTree as ET

# Odoo's test base class when the odoo runtime is importable (container /
# odoo shell); plain unittest.TestCase for standalone `python3` runs.  See
# the "Odoo --test-enable integration" block at the bottom.
try:
    from odoo.tests.common import BaseCase as _TestCaseBase
except ImportError:  # no odoo on sys.path (host / standalone runs)
    _TestCaseBase = unittest.TestCase

_TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
_MODULE_DIR = os.path.dirname(_TESTS_DIR)
_REPO_ROOT = os.path.dirname(_MODULE_DIR)
if _MODULE_DIR not in sys.path:
    sys.path.insert(0, _MODULE_DIR)

import report_lib as lib  # noqa: E402


FORM_TEMPLATES = os.path.join(_MODULE_DIR, "report", "form_templates.xml")
ATS_TEMPLATE = os.path.join(_MODULE_DIR, "data", "ats_template.xml")
REPORTS_XML = os.path.join(_MODULE_DIR, "report", "reports.xml")
REPORT_DIR = os.path.join(_MODULE_DIR, "report")
COMMON_PY = os.path.join(_MODULE_DIR, "models", "l10n_ec_report_common.py")
WIZARD_PY = os.path.join(_MODULE_DIR, "wizard", "form_wizard.py")


# ===========================================================================
# P1 - QWeb bodies must read the wizard data
# ===========================================================================
class TestFormTemplatesGetData(_TestCaseBase):
    def _template(self, template_id):
        tree = ET.parse(FORM_TEMPLATES)
        for tmpl in tree.iter("template"):
            if tmpl.get("id") == template_id:
                return tmpl
        self.fail("template %s not found" % template_id)

    def _sets_data(self, template_id):
        tmpl = self._template(template_id)
        for el in tmpl.iter("t"):
            if el.get("t-set") == "data" and "get_form_data()" in (
                el.get("t-value") or ""
            ):
                return True
        return False

    def test_sections_body_sets_data_from_wizard(self):
        # 101/102/104/107 - without this line every data.get(...) is None
        self.assertTrue(
            self._sets_data("report_form_sections_body"),
            "report_form_sections_body must t-set data = o.get_form_data()",
        )

    def test_rows_body_sets_data_from_wizard(self):
        # 103/108/GP - regression guard
        self.assertTrue(self._sets_data("report_form_rows_body"))


# ===========================================================================
# P2 - Balance General with unclosed results
# ===========================================================================
class TestBalanceGeneralResult(_TestCaseBase):
    def _unclosed_rows(self):
        return [
            {"code": "1010", "name": "Caja", "account_type": "asset_cash",
             "balance": 10000.0, "group": "1"},
            {"code": "2010", "name": "Proveedores",
             "account_type": "liability_payable", "balance": -6000.0,
             "group": "2"},
            {"code": "3010", "name": "Capital", "account_type": "equity",
             "balance": -3000.0, "group": "3"},
            {"code": "4100", "name": "Ventas", "account_type": "income",
             "balance": -1200.0, "group": "4"},
            {"code": "5100", "name": "Gasto operativo",
             "account_type": "expense", "balance": 200.0, "group": "5"},
        ]

    def _closed_rows(self):
        return [
            {"code": "1010", "name": "Caja", "account_type": "asset_cash",
             "balance": 10000.0, "group": "1"},
            {"code": "2010", "name": "Proveedores",
             "account_type": "liability_payable", "balance": -6000.0,
             "group": "2"},
            {"code": "3010", "name": "Capital", "account_type": "equity",
             "balance": -4000.0, "group": "3"},
        ]

    def _patrimonio_rows(self, result):
        for section in result["sections"]:
            if section["title"] == "PATRIMONIO":
                return section["rows"]
        self.fail("PATRIMONIO section missing")

    def test_unclosed_result_is_folded_into_patrimonio(self):
        result = lib.balance_general(self._unclosed_rows())
        # result = -(sum of group 4/5 debit-positive balances) = 1200 - 200
        self.assertAlmostEqual(result["resultado_ejercicio"], 1000.0, places=2)
        self.assertAlmostEqual(result["total_patrimonio"], 4000.0, places=2)
        self.assertAlmostEqual(result["total_pasivo_patrimonio"], 10000.0,
                               places=2)
        self.assertTrue(result["balanced"])
        self.assertAlmostEqual(result["difference"], 0.0, places=2)
        result_rows = [
            r for r in self._patrimonio_rows(result)
            if "RESULTADO" in r["name"].upper()
        ]
        self.assertEqual(len(result_rows), 1)
        self.assertAlmostEqual(result_rows[0]["amount"], 1000.0, places=2)

    def test_loss_result_reduces_patrimonio(self):
        rows = self._unclosed_rows()
        rows[2]["balance"] = -4300.0  # capital 4300 (trial stays balanced)
        rows[3]["balance"] = -100.0   # income 100
        rows[4]["balance"] = 400.0    # expense 400 -> loss 300
        result = lib.balance_general(rows)
        self.assertAlmostEqual(result["resultado_ejercicio"], -300.0, places=2)
        self.assertAlmostEqual(result["total_patrimonio"], 4000.0, places=2)
        self.assertTrue(result["balanced"])

    def test_closed_books_keep_legacy_totals(self):
        result = lib.balance_general(self._closed_rows())
        self.assertAlmostEqual(result["resultado_ejercicio"], 0.0, places=2)
        self.assertAlmostEqual(result["total_patrimonio"], 4000.0, places=2)
        self.assertTrue(result["balanced"])
        self.assertEqual(
            [r for r in self._patrimonio_rows(result)
             if "RESULTADO" in r["name"].upper()],
            [],
        )


# ===========================================================================
# P3 - Form 103: IVA (721-731) + ISD sections, IR rows untouched
# ===========================================================================
def _retention_rows():
    return [
        {"kind": "ir", "code": "312", "name": "Transferencia de bienes",
         "base": 1000.0, "percent": 1.75, "amount": 17.5},
        # raw code says 723 but 70% -> official casillero is 729
        {"kind": "iva", "code": "723", "name": "Retencion IVA 70%",
         "base": 1000.0, "percent": 70.0, "amount": 700.0},
        {"kind": "iva", "code": "721", "name": "Retencion IVA 10%",
         "base": 200.0, "percent": 10.0, "amount": 20.0},
        {"kind": "isd", "code": "322", "name": "Salida de divisas",
         "base": 5000.0, "percent": 5.0, "amount": 250.0},
    ]


class TestForm103IVAISD(_TestCaseBase):
    def test_rows_remain_ir_only(self):
        result = lib.form103_calculate(_retention_rows())
        self.assertEqual([r["code"] for r in result["rows"]], ["312"])
        self.assertAlmostEqual(result["total_base"], 1000.0, places=2)
        self.assertAlmostEqual(result["total_amount"], 17.5, places=2)

    def test_iva_casillero_map_matches_the_resolution(self):
        self.assertEqual(
            lib.FORM103_IVA_CASEILLEROS,
            {10.0: "721", 20.0: "723", 30.0: "725",
             50.0: "727", 70.0: "729", 100.0: "731"},
        )

    def test_iva_rows_use_casilleros_by_percent(self):
        result = lib.form103_calculate(_retention_rows())
        by_percent = {r["percent"]: r["code"] for r in result["iva_rows"]}
        self.assertEqual(by_percent[70.0], "729")
        self.assertEqual(by_percent[10.0], "721")
        self.assertAlmostEqual(result["total_iva"], 720.0, places=2)

    def test_isd_rows_are_split_out(self):
        result = lib.form103_calculate(_retention_rows())
        self.assertEqual(len(result["isd_rows"]), 1)
        self.assertAlmostEqual(result["total_isd"], 250.0, places=2)
        self.assertNotIn("322", [r["code"] for r in result["rows"]])


class TestLibroRetencionesTotals(_TestCaseBase):
    def test_amount_ir_excludes_isd(self):
        result = lib.libro_retenciones_rows(_retention_rows())
        totals = result["totals"]
        self.assertAlmostEqual(totals["amount_ir"], 17.5, places=2)
        self.assertAlmostEqual(totals["amount_iva"], 720.0, places=2)
        self.assertAlmostEqual(totals["amount_isd"], 250.0, places=2)
        self.assertAlmostEqual(totals["amount"], 987.5, places=2)

    def test_fmt_totals_labels_amount_isd(self):
        rows = lib.fmt_totals({"amount_isd": 250.0}, [])
        self.assertIn("Total ret. ISD", [r[0] for r in rows])


# ===========================================================================
# P4 - Forms 101/102: official casilleros + one consistent base
# ===========================================================================
FORM_DATA = {
    "ingresos_gravados": 100000.0,
    "ingresos_no_gravados": 5000.0,
    "ingresos_no_sujetos": 2000.0,
    "otros_ingresos": 0.0,
    "costos_ventas": 40000.0,
    "gastos_operacionales": 30000.0,
    "aportes_iess": 2000.0,
    "otros_gastos": 1000.0,
    "gastos_no_deducibles": 0.0,
    "gastos_no_deducibles_exterior": 0.0,
    "retenciones": 0.0,
    "pagos_previos": 0.0,
}


def _all_codes(result):
    codes = set()
    for section in result["sections"]:
        for line in section["lines"]:
            codes.add(line["code"])
    return codes


class TestForm101Casilleros(_TestCaseBase):
    def test_official_casilleros(self):
        result = lib.form101_calculate(dict(FORM_DATA))
        codes = _all_codes(result)
        # Instructivo Formulario 101 (Formulario Unico Sociedades)
        for expected in ("6999", "7991", "7992", "7999",
                         "801", "805", "806", "807",
                         "819", "849", "841", "842"):
            self.assertIn(expected, codes)
        for invented in ("103", "104", "106", "108", "201", "202", "203",
                         "204"):
            self.assertNotIn(invented, codes)

    def test_total_ingresos_and_base(self):
        result = lib.form101_calculate(dict(FORM_DATA))
        self.assertAlmostEqual(result["total_ingresos"], 107000.0, places=2)
        # grav + otros - costos - gastos - aportes - otros_gastos
        # = 100000 + 0 - 40000 - 30000 - 2000 - 1000 = 27000
        self.assertAlmostEqual(result["base_imponible"], 27000.0, places=2)

    def test_exentos_stay_out_of_the_base(self):
        without = dict(FORM_DATA, ingresos_no_gravados=0.0,
                       ingresos_no_sujetos=0.0)
        base_without = lib.form101_calculate(without)["base_imponible"]
        base_with = lib.form101_calculate(dict(FORM_DATA))["base_imponible"]
        self.assertAlmostEqual(base_without, base_with, places=2)

    def test_no_deducible_gastos_are_added_back(self):
        data = dict(FORM_DATA, gastos_no_deducibles=500.0)
        self.assertAlmostEqual(
            lib.form101_calculate(data)["base_imponible"], 27500.0, places=2)

    def test_impuesto_and_saldo(self):
        result = lib.form101_calculate(
            dict(FORM_DATA, retenciones=1000.0, pagos_previos=500.0),
            corporate_rate=0.25)
        self.assertAlmostEqual(result["impuesto"], 6750.0, places=2)
        self.assertAlmostEqual(result["saldo"], 5250.0, places=2)
        self.assertEqual(result["saldo_tipo"], "A PAGAR")


class TestForm102Casilleros(_TestCaseBase):
    def test_official_casilleros(self):
        result = lib.form102_calculate(dict(FORM_DATA))
        codes = _all_codes(result)
        # Instructivo Formulario 102 + Guia IR Naturales
        for expected in ("7991", "7992", "7999", "805", "806", "807", "832"):
            self.assertIn(expected, codes)

    def test_same_base_as_form101(self):
        r101 = lib.form101_calculate(dict(FORM_DATA))
        r102 = lib.form102_calculate(dict(FORM_DATA))
        self.assertAlmostEqual(r102["base_imponible"], 27000.0, places=2)
        self.assertAlmostEqual(r101["base_imponible"],
                               r102["base_imponible"], places=2)
        self.assertAlmostEqual(r102["total_ingresos"], 107000.0, places=2)

    def test_progressive_table_still_applies(self):
        data = {"ingresos_gravados": 20000.0, "costos_ventas": 3000.0,
                "gastos_operacionales": 2000.0}
        result = lib.form102_calculate(data)
        expected = lib.progressive_tax(15000.0, lib.DEFAULT_TAX_BRACKETS_2026)
        self.assertAlmostEqual(result["base_imponible"], 15000.0, places=2)
        self.assertAlmostEqual(result["impuesto"], expected, places=2)

    def test_trabajo_capital_detail_feeds_769_and_832(self):
        # casilleros 711-730: only rendered when data exists (signed cells)
        data = dict(FORM_DATA, rentas_trabajo_capital=[
            {"code": "711", "name": "Ejercicio profesional",
             "amount": 30000.0},
            {"code": "751", "name": "Aportes personales IESS",
             "amount": -2000.0},
        ])
        result = lib.form102_calculate(data)
        codes = _all_codes(result)
        self.assertIn("711", codes)
        self.assertIn("769", codes)
        self.assertAlmostEqual(result["subtotal_trabajo_capital"], 28000.0,
                               places=2)
        # 832 = base actividad empresarial (27000) + casillero 769 (28000)
        self.assertAlmostEqual(result["base_imponible"], 55000.0, places=2)
        # detail rows only when data exists; the 769 subtotal stays visible
        without = lib.form102_calculate(dict(FORM_DATA))
        self.assertNotIn("711", _all_codes(without))
        self.assertIn("769", _all_codes(without))
        self.assertAlmostEqual(without["subtotal_trabajo_capital"], 0.0,
                               places=2)


# ===========================================================================
# P5 - ATS: supplier authorization, forma de pago, schema-clean template
# ===========================================================================
class TestATSCompraFields(_TestCaseBase):
    def _compra(self, **overrides):
        row = {
            "sustento": "01",
            "tp_id": "02",
            "identificacion": "1793125212001",
            "razon_social": "PROVEEDOR S.A.",
            "doc_code": "01",
            "fecha": "2026-01-15",
            "fecha_registro": "2026-01-15",
            "estab": "001",
            "pto": "001",
            "secuencial": "000000101",
            "autorizacion": "",
            "clave_acceso": "1" * 49,
            "base_no_objeto": 0.0,
            "base_0": 0.0,
            "base_5": 0.0,
            "base_15": 1000.0,
            "base_exenta": 0.0,
            "ice": 0.0,
            "iva": 150.0,
            "is_import": False,
            "forma_pago": "20",
            "retentions": [],
        }
        row.update(overrides)
        return row

    def test_autorizacion_prefers_supplier_authorization(self):
        entry = lib.ats_compras(
            [self._compra(autorizacion="SUP-AUTH", clave_acceso="OUR-KEY")]
        )[0]
        self.assertEqual(entry["autorizacion"], "SUP-AUTH")

    def test_autorizacion_falls_back_to_the_supplier_document_key(self):
        # for purchases clave_acceso IS the supplier document's access key;
        # it is only used when no supplier authorization was recorded
        entry = lib.ats_compras(
            [self._compra(autorizacion="", clave_acceso="SUP-KEY")]
        )[0]
        self.assertEqual(entry["autorizacion"], "SUP-KEY")

    def test_autorizacion_last_resort_when_nothing_is_known(self):
        entry = lib.ats_compras(
            [self._compra(autorizacion="", clave_acceso="")]
        )[0]
        self.assertEqual(entry["autorizacion"], "9999999999")

    def test_forma_pago_uses_the_real_value(self):
        entry = lib.ats_compras([self._compra(forma_pago="15")])[0]
        self.assertEqual(entry["formasDePago"], [{"formaPago": "15"}])

    def test_missing_forma_pago_is_not_defaulted(self):
        entry = lib.ats_compras([self._compra(forma_pago="")])[0]
        self.assertEqual(entry["formasDePago"], [])

    def test_validate_flags_missing_forma_pago(self):
        errors = lib.ats_validate(
            [], [self._compra(forma_pago="")], [], [])
        self.assertTrue(any("forma de pago" in e for e in errors), errors)

    def test_validate_keeps_the_access_key_gate(self):
        errors = lib.ats_validate(
            [], [self._compra(autorizacion="", clave_acceso="")], [], [])
        self.assertTrue(any("clave de acceso" in e for e in errors), errors)

    def test_ok_compra_produces_no_errors(self):
        errors = lib.ats_validate([], [self._compra()], [], [])
        self.assertEqual(errors, [])


class TestATSTemplate(_TestCaseBase):
    def test_no_non_schema_tipo_ret(self):
        text = open(ATS_TEMPLATE, encoding="utf-8").read()
        self.assertNotIn("tipoRet", text)
        tree = ET.parse(ATS_TEMPLATE)
        for el in tree.iter("detalleRetenciones"):
            self.assertEqual(
                [child.tag for child in el],
                ["codRetAir", "fechaEmision", "identificacionRetenido",
                 "numComprobante", "porcentajeAir", "valRetAir"],
            )

    def test_formas_de_pago_has_no_fake_default(self):
        text = open(ATS_TEMPLATE, encoding="utf-8").read()
        self.assertNotIn("or '20'", text)
        self.assertNotIn('or "20"', text)

    def test_compras_autorizacion_has_no_fake_default(self):
        text = open(ATS_TEMPLATE, encoding="utf-8").read()
        self.assertNotIn("or '9999999999'", text)


# ===========================================================================
# P7 - printable reports for the mercantile registers
# ===========================================================================
class TestSociosActasReports(_TestCaseBase):
    def _report_records(self):
        tree = ET.parse(REPORTS_XML)
        records = []
        for record in tree.iter("record"):
            if record.get("model") != "ir.actions.report":
                continue
            fields = {}
            for field in record.findall("field"):
                fields[field.get("name")] = (field.text or "").strip()
            records.append(fields)
        return records

    def _assert_report(self, report_name, model):
        matches = [r for r in self._report_records()
                   if r.get("report_name") == report_name]
        self.assertEqual(len(matches), 1,
                         "expected one %s report action" % report_name)
        self.assertEqual(matches[0].get("model"), model)
        self.assertEqual(matches[0].get("report_type"), "qweb-pdf")

    def test_partner_share_report_action(self):
        self._assert_report("l10n_ec_reports.report_partner_share",
                            "l10n_ec.partner.share")

    def test_assembly_minute_report_action(self):
        self._assert_report("l10n_ec_reports.report_assembly_minute",
                            "l10n_ec.assembly.minute")

    def test_report_templates_declared(self):
        template_ids = set()
        for fname in sorted(os.listdir(REPORT_DIR)):
            if not fname.endswith(".xml"):
                continue
            tree = ET.parse(os.path.join(REPORT_DIR, fname))
            for tmpl in tree.iter("template"):
                template_ids.add(tmpl.get("id"))
        self.assertIn("report_partner_share", template_ids)
        self.assertIn("report_assembly_minute", template_ids)


# ===========================================================================
# Scope directive: Ecuadorian legal unit is the SBU (never the Colombian
# SMMLV) - with an honest migration for legacy ..._smmlv config params.
# ===========================================================================
class TestSbuUnitNaming(_TestCaseBase):
    def test_cap_param_uses_the_sbu_unit(self):
        for key, _label in lib.GASTOS_PERSONALES_CATEGORIES:
            self.assertEqual(
                lib.GASTOS_CAP_PARAM % key,
                "l10n_ec.gastos_personales.cap.%s_sbu" % key,
            )

    def test_rows_label_the_cap_in_sbu(self):
        result = lib.gastos_personales_calculate(
            {"vivienda": 100.0}, {"vivienda": 2.0}, 500.0)
        row = result["rows"][0]
        self.assertEqual(row["cap_sbu"], 2.0)     # veces SBU
        self.assertAlmostEqual(row["cap_usd"], 1000.0, places=2)

    def test_legacy_smmlv_param_is_kept_as_migration_fallback(self):
        self.assertEqual(
            lib.GASTOS_CAP_PARAM_LEGACY,
            "l10n_ec.gastos_personales.cap.%s_smmlv",
        )
        text = open(COMMON_PY, encoding="utf-8").read()
        # the ORM layer reads the old key as fallback and warns (once)
        self.assertIn("GASTOS_CAP_PARAM_LEGACY", text)
        self.assertIn("_warn_legacy_smmlv_param", text)


# ===========================================================================
# NEC account-group labeling (clase 6 = COSTOS DE VENTAS Y PRODUCCIÓN) and
# the formasDePago Many2one consumer (l10n_ec/l10n_ec_base squad findings).
# ===========================================================================
class TestNecClassSixLabel(_TestCaseBase):
    def test_group_labels_cover_class_six(self):
        # verified NEC convention (SUPERCIAS catalogo): clase 5 = costos y
        # gastos, clase 6 = costos de ventas y produccion.  Label only -
        # account codes are not renumbered (locked tests pin them).
        self.assertEqual(lib.GROUP_LABELS["5"], "COSTOS Y GASTOS")
        self.assertEqual(lib.GROUP_LABELS["6"],
                         "COSTOS DE VENTAS Y PRODUCCIÓN")

    def test_trial_balance_labels_the_repo_class_six_accounts(self):
        # the repo chart (l10n_ec_base template_ec) class-6 accounts
        trial = lib.trial_balance([
            {"code": "6.01.01.01", "name": "Costo de Ventas",
             "account_type": "expense_direct_cost",
             "debit": 400.0, "credit": 0.0},
            {"code": "6.01.01.02", "name": "Costo de Producción",
             "account_type": "expense_direct_cost",
             "debit": 100.0, "credit": 0.0},
        ])
        for row in trial["rows"]:
            self.assertEqual(row["group"], "6")
            self.assertEqual(row["group_label"],
                             "COSTOS DE VENTAS Y PRODUCCIÓN")

    def test_estado_resultados_keeps_class_six_in_the_pnl(self):
        # class 6 rows feed the P&L: direct costs as costos (utilidad
        # bruta), the rest as gastos (utilidad operacional)
        rows = lib.trial_balance([
            {"code": "4.01.01.01", "name": "Ventas", "account_type": "income",
             "debit": 0.0, "credit": 1000.0},
            {"code": "6.01.01.01", "name": "Costo de Ventas",
             "account_type": "expense_direct_cost",
             "debit": 400.0, "credit": 0.0},
            {"code": "5.01.01.01", "name": "Gastos administrativos",
             "account_type": "expense", "debit": 300.0, "credit": 0.0},
        ])["rows"]
        result = lib.estado_resultados(rows, tax_rate=0.0)
        self.assertAlmostEqual(result["total_ingresos"], 1000.0, places=2)
        self.assertAlmostEqual(result["total_costos"], 400.0, places=2)
        self.assertAlmostEqual(result["total_gastos"], 300.0, places=2)
        self.assertAlmostEqual(result["utilidad_bruta"], 600.0, places=2)
        self.assertAlmostEqual(result["utilidad_operacional"], 300.0,
                               places=2)

    def test_balance_general_resultado_includes_class_six(self):
        # P2 resultado must fold class 6 (cost of sales) with 4/5
        rows = [
            {"code": "1010", "name": "Caja", "account_type": "asset_cash",
             "balance": 1000.0, "group": "1"},
            {"code": "3010", "name": "Capital", "account_type": "equity",
             "balance": -400.0, "group": "3"},
            {"code": "4100", "name": "Ventas", "account_type": "income",
             "balance": -1000.0, "group": "4"},
            {"code": "6010", "name": "Costo de ventas",
             "account_type": "expense_direct_cost",
             "balance": 400.0, "group": "6"},
        ]  # debit-positive trial balances sum to zero
        result = lib.balance_general(rows)
        # result = -(sum of 4/5/6 balances) = -(-1000 + 400) = 600 utilidad
        self.assertAlmostEqual(result["resultado_ejercicio"], 600.0,
                               places=2)
        self.assertTrue(result["balanced"])
        self.assertAlmostEqual(result["total_activo"], 1000.0, places=2)
        self.assertAlmostEqual(result["total_patrimonio"], 1000.0, places=2)


class TestFormaPagoConsumerContract(_TestCaseBase):
    def test_default_follows_the_base_module_create_rule(self):
        # l10n_ec_base/models/account_move.py create(): efectivo (cash
        # journal) -> code 01, any other journal -> code 20
        self.assertEqual(lib.forma_pago_default("cash"), "01")
        self.assertEqual(lib.forma_pago_default("purchase"), "20")
        self.assertEqual(lib.forma_pago_default("sale"), "20")
        self.assertEqual(lib.forma_pago_default(""), "20")

    def test_code_extraction_reads_the_many2one_code(self):
        class Method:
            code = "15"

        self.assertEqual(lib.forma_pago_code(Method()), "15")
        self.assertEqual(lib.forma_pago_code(False), "")

    def test_orm_consumer_uses_code_plus_base_default(self):
        text = open(COMMON_PY, encoding="utf-8").read()
        # the consumer must never pass the record object itself
        self.assertIn("lib.forma_pago_code(", text)
        self.assertIn("lib.forma_pago_default(", text)
        self.assertNotIn(
            'getattr(inv, "l10n_ec_forma_pago", False) or "20"', text)

    def test_pure_pipeline_keeps_reporting_missing_forma_de_pago(self):
        # the ORM consumer mirrors the base default, but the pure pipeline
        # (fixtures / non-ORM data) must still report the gap: empty
        # formasDePago + a validation error (P5 unchanged)
        entry = lib.ats_compras([self._row()])[0]
        self.assertEqual(entry["formasDePago"], [])
        errors = lib.ats_validate([], [self._row()], [], [])
        self.assertTrue(any("forma de pago" in e for e in errors), errors)

    def _row(self):
        return {
            "sustento": "01",
            "tp_id": "02",
            "identificacion": "1793125212001",
            "razon_social": "PROVEEDOR S.A.",
            "doc_code": "01",
            "fecha": "2026-01-15",
            "fecha_registro": "2026-01-15",
            "estab": "001",
            "pto": "001",
            "secuencial": "000000101",
            "autorizacion": "1234567890",
            "clave_acceso": "1" * 49,
            "base_no_objeto": 0.0,
            "base_0": 100.0,
            "base_5": 0.0,
            "base_15": 0.0,
            "base_exenta": 0.0,
            "ice": 0.0,
            "iva": 0.0,
            "is_import": False,
            "forma_pago": "",
            "retentions": [],
        }


class TestWizardFieldLabels(_TestCaseBase):
    def test_wizard_field_labels_are_unique(self):
        # Odoo warns "Two fields (...) of l10n_ec.form.wizard() have the
        # same label" when two fields of one model share a label (export /
        # mail-template pickers rely on the label).  The 101/102
        # conciliation inputs must not collide with the pre-existing
        # Form 107 income inputs (both had "Otros ingresos").
        text = open(WIZARD_PY, encoding="utf-8").read()
        labels = re.findall(r'fields\.\w+\(\s*"([^"]+)"', text)
        duplicates = sorted({lb for lb in labels if labels.count(lb) > 1})
        self.assertEqual(
            duplicates, [],
            "duplicate labels in l10n_ec.form.wizard: %s" % duplicates,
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
    "l10n_ec_reports",
    TestFormTemplatesGetData,
    TestBalanceGeneralResult,
    TestForm103IVAISD,
    TestLibroRetencionesTotals,
    TestForm101Casilleros,
    TestForm102Casilleros,
    TestATSCompraFields,
    TestATSTemplate,
    TestSociosActasReports,
    TestSbuUnitNaming,
    TestNecClassSixLabel,
    TestFormaPagoConsumerContract,
    TestWizardFieldLabels,
)


if __name__ == "__main__":
    unittest.main(verbosity=2)
