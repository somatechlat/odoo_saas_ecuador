#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tests del gateway MCP (stdlib unittest, sin Odoo ni pytest).

  python3 mcp_server/test_server.py

Cubre:
  1. Handshake MCP real por stdio (subprocess): initialize, initialized,
     tools/list, ping, resources/*, tools/call con Odoo caído -> error
     estructurado, y la ausencia de ruido no-JSON en stdout.
  2. Dispatch JSON-RPC directo (parse error, método inexistente).
  3. Motor de reglas ecuatoriano: mod-10/mod-11, tipo de persona, clave de
     49 dígitos, límite CF $50, anulación día 7, feriados + 5 días hábiles,
     tablas de retención, liquidación y campos faltantes.
  4. Normalización de errores de tools sin Odoo.
"""
import datetime
import json
import os
import pathlib
import random
import shutil
import subprocess
import sys
import tempfile
import unittest

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

import rules            # noqa: E402
import tools            # noqa: E402
import server           # noqa: E402
import odoo_client      # noqa: E402
import sri_client       # noqa: E402

# Contrato LAB congelado — tools.py ya inserta l10n_ec_agro/ en sys.path.
import lab_codes        # noqa: E402


# Identificadores REALES — únicos aceptados (nada inventado):
#   cédula 1710888882      -> persona natural (stdnum.ec.ci OK)
#   RUC    1792088887001   -> persona jurídica (SRI: ECUATECH DEMO S.A.S.)
# RUC natural derivado de la cédula real (cédula + "001"); el SRI lo confirma
# como 1710888882001 (EJEMPLO PEREZ JUAN CARLOS). RUC_BAD muta el dígito
# verificador jurídico (índice 9) del RUC real para casos negativos.
CEDULA_OK = "1710888882"
RUC_OK = "1792088887001"
RUC_JURIDICA = RUC_OK                 # alias: persona jurídica real
RUC_NATURAL = CEDULA_OK + "001"       # 1710888882001 (natural)
RUC_BAD = RUC_OK[:9] + "9" + RUC_OK[10:]   # check digit jurídico inválido


class TestVatRules(unittest.TestCase):
    def test_cedula_mod10_ok(self):
        v = rules.validate_vat(CEDULA_OK)
        self.assertEqual(v["id_type"], "cedula")
        self.assertTrue(v["valid"])

    def test_cedula_mod10_bad(self):
        # cédula real con el dígito verificador corrompido
        v = rules.validate_vat(CEDULA_OK[:-1] + "4")
        self.assertFalse(v["valid"])

    def test_ruc_mod11_natural(self):
        v = rules.validate_vat(RUC_NATURAL)
        self.assertEqual(v["id_type"], "ruc")
        self.assertTrue(v["valid"])
        self.assertEqual(rules.classify_ruc(RUC_NATURAL)["person_type"],
                         "natural")

    def test_ruc_mod11_juridica(self):
        v = rules.validate_vat(RUC_JURIDICA)
        self.assertTrue(v["valid"])
        self.assertEqual(rules.classify_ruc(RUC_JURIDICA)["person_type"],
                         "juridica")

    def test_ruc_bad_province(self):
        # RUC real con provincia inválida (99)
        v = rules.validate_vat("99" + RUC_OK[2:])
        self.assertFalse(v["valid"])

    def test_ruc_bad_checksum(self):
        # dígito verificador jurídico (índice 9) corrompido
        v = rules.validate_vat(RUC_BAD)
        self.assertFalse(v["valid"])

    def test_ruc_bad_establishment_zero(self):
        # establecimiento 000 nunca es válido (stdnum lo rechaza)
        v = rules.validate_vat(RUC_OK[:-3] + "000")
        self.assertFalse(v["valid"])

    def test_ruc_third_digit_78_invalid(self):
        # 3er dígito 7/8 no existe en la fórmula SRI
        self.assertFalse(rules.ruc_check_digit_ok("177" + RUC_OK[3:]))
        self.assertFalse(rules.ruc_check_digit_ok("178" + RUC_OK[3:]))

    def test_short_vat_rejected(self):
        self.assertFalse(rules.validate_vat("12345")["valid"])

    def test_pasaporte_accepted(self):
        v = rules.validate_vat("AB123456")
        self.assertEqual(v["id_type"], "pasaporte")
        self.assertTrue(v["valid"])


class TestAccessKey(unittest.TestCase):
    def _key(self):
        return rules.generate_access_key(
            datetime.date(2026, 10, 15), "01", RUC_JURIDICA, "test",
            "001", "001", "1", numeric_code="12345678")

    def test_generate_and_validate(self):
        key = self._key()
        self.assertEqual(len(key), 49)
        res = rules.validate_access_key(key)
        self.assertTrue(res["valid"], res["errors"])
        self.assertEqual(res["doc_type"], "01")
        self.assertEqual(res["ruc_emisor"], RUC_JURIDICA)

    def test_tampered_key_fails(self):
        key = self._key()
        bad = key[:48] + ("0" if key[48] != "0" else "1")
        self.assertFalse(rules.validate_access_key(bad)["valid"])

    def test_wrong_length_fails(self):
        self.assertFalse(rules.validate_access_key("123")["valid"])


class TestCfAndAnnulment(unittest.TestCase):
    def test_consumidor_final_detection(self):
        self.assertTrue(rules.is_consumidor_final("9999999999999"))
        self.assertFalse(rules.is_consumidor_final(RUC_JURIDICA))

    def test_cf_limit(self):
        self.assertTrue(rules.cf_limit_check(50.0)["ok"])
        self.assertFalse(rules.cf_limit_check(50.01)["ok"])

    def test_annulment_deadline_day7(self):
        d = rules.annulment_deadline(datetime.date(2026, 1, 31))
        self.assertEqual(d, datetime.date(2026, 2, 7))

    def test_annulment_december_rolls_to_january(self):
        d = rules.annulment_deadline(datetime.date(2026, 12, 31))
        self.assertEqual(d, datetime.date(2027, 1, 7))

    def test_annulment_allowed_within_window(self):
        res = rules.annulment_ok("invoice", datetime.date(2026, 10, 1),
                                 today=datetime.date(2026, 10, 5))
        self.assertTrue(res["allowed"])

    def test_annulment_expired(self):
        res = rules.annulment_ok("invoice", datetime.date(2026, 8, 1),
                                 today=datetime.date(2026, 10, 5))
        self.assertFalse(res["allowed"])

    def test_cf_never_annulable(self):
        res = rules.annulment_ok("consumidor_final",
                                 datetime.date(2026, 10, 1),
                                 today=datetime.date(2026, 10, 2))
        self.assertFalse(res["allowed"])


class TestBusinessDays(unittest.TestCase):
    def test_easter_2026(self):
        self.assertEqual(rules.easter_sunday(2026), datetime.date(2026, 4, 5))

    def test_holidays_2026(self):
        hol = rules.ec_holidays(2026)
        self.assertIn(datetime.date(2026, 1, 1), hol)     # Año Nuevo
        self.assertIn(datetime.date(2026, 2, 16), hol)    # Carnaval lunes
        self.assertIn(datetime.date(2026, 2, 17), hol)    # Carnaval martes
        self.assertIn(datetime.date(2026, 4, 3), hol)     # Viernes Santo
        self.assertIn(datetime.date(2026, 5, 1), hol)     # Trabajo
        self.assertIn(datetime.date(2026, 12, 25), hol)   # Navidad

    def test_five_business_days_skips_weekend_and_holiday(self):
        # lunes 2026-10-05 + 5 días hábiles: mar 6, mié 7, jue 8,
        # vie 9 = Independencia de Guayaquil (feriado), lun 12, mar 13
        res = rules.add_business_days(datetime.date(2026, 10, 5), 5)
        self.assertEqual(res, datetime.date(2026, 10, 13))

    def test_retention_deadline_not_overdue(self):
        res = rules.retention_deadline(datetime.date(2026, 10, 5),
                                       today=datetime.date(2026, 10, 13))
        self.assertFalse(res["overdue"])
        self.assertEqual(res["due_date"], "2026-10-13")

    def test_retention_deadline_overdue_warns(self):
        res = rules.retention_deadline(datetime.date(2026, 10, 5),
                                       today=datetime.date(2026, 10, 14))
        self.assertTrue(res["overdue"])
        self.assertIn("fuera de plazo", res["warning"])

    def test_retention_deadline_from_receipt_date(self):
        # LRTI Art. 50: los 5 días hábiles corren desde la RECEPCIÓN del
        # comprobante de venta (mié 2026-03-04), no desde la emisión
        # (lun 2026-03-02).
        res = rules.retention_deadline(datetime.date(2026, 3, 2),
                                       today=datetime.date(2026, 3, 5),
                                       receipt_date=datetime.date(2026, 3, 4))
        self.assertEqual(res["due_date"], "2026-03-11")
        self.assertFalse(res["overdue"])

    def test_retention_deadline_defaults_to_invoice_date(self):
        # Recepción desconocida -> se usa la fecha de emisión como
        # aproximación conservadora (documentado en rules.retention_deadline).
        res = rules.retention_deadline(datetime.date(2026, 3, 2),
                                       today=datetime.date(2026, 3, 5))
        self.assertEqual(res["due_date"], "2026-03-09")


class TestWithholdingMath(unittest.TestCase):
    def test_ir_default_servicios(self):
        # Res. NAC-DGERCGC26-00000009: honorarios (cod. 303) = 10%.
        self.assertEqual(
            rules.ir_retention_pct(1000, "servicios")["percentage"], 10.0)

    def test_ir_override_valid(self):
        # 2.75% fue ELIMINADO por Res. NAC-DGERCGC26-00000009; usamos un
        # porcentaje vigente (2.0%) que sí está en la Tabla 19.
        res = rules.ir_retention_pct(1000, "servicios", override=2.0)
        self.assertTrue(res["valid"])

    def test_ir_override_eliminated_rate(self):
        # La tarifa 2.75% ya no es válida (eliminada en 2026).
        res = rules.ir_retention_pct(1000, "servicios", override=2.75)
        self.assertFalse(res["valid"])

    def test_ir_override_invalid(self):
        res = rules.ir_retention_pct(1000, "servicios", override=3.3)
        self.assertFalse(res["valid"])

    def test_iva_full_to_sri_no_iess_split(self):
        # Res. NAC-DGERCGC20-00000061: la retención de IVA se entrega
        # ÍNTEGRAMENTE al SRI (casillero 104). NO existe split IESS/SECE.
        res = rules.iva_retention_amount(100.0)
        self.assertEqual(res["retained"], 30.0)
        self.assertEqual(res["sri_share"], 30.0)
        self.assertEqual(res["iess_share"], 0.0)

    def test_iva_amount_rejects_illegal_rate(self):
        # 25% no es tasa legal (F104 721-731: 10/20/30/50/70/100): jamás se
        # convierte en silencio a 30%.
        with self.assertRaises(ValueError):
            rules.iva_retention_amount(100.0, 25.0)

    def test_iva_bucket_dual_scale(self):
        # Escala doble Res. 61: especial->especial bienes = 10% (721);
        # general bienes = 30% (725); servicios general = 70% (729).
        self.assertEqual(
            rules.iva_retention_bucket(
                "bienes", agent_especial=True,
                counterparty_especial=True)["casillero"], "721")
        self.assertEqual(
            rules.iva_retention_bucket("bienes")["casillero"], "725")
        self.assertEqual(
            rules.iva_retention_bucket("servicios")["casillero"], "729")
        self.assertEqual(
            rules.iva_retention_bucket("honorarios")["casillero"], "731")


class TestPayrollMath(unittest.TestCase):
    def test_progressive_tax(self):
        rows = [{"basic_fraction": 0, "excess_until": 11310,
                 "basic_tax": 0, "marginal_rate": 0},
                {"basic_fraction": 11310, "excess_until": 14410,
                 "basic_tax": 200, "marginal_rate": 5}]
        self.assertEqual(rules.progressive_tax(12000, rows), 234.5)
        self.assertEqual(rules.progressive_tax(5000, rows), 0.0)

    def test_liquidation_core(self):
        # Fondos de reserva: 8.33% (CT arts. 195/196) — NO 1/12 (8,3333%).
        # Solo generan derecho desde el mes 13 de servicio y solo son saldo
        # de liquidación cuando el empleador ACUMULA (retenido); el modo
        # mensualizado ya deposita/entrega cada mes (KB_IESS_2026 §3.2,
        # l10n_ec_liquidacion_wizard._compute_fondos_reserva).
        liq = rules.calculate_liquidation(
            482.0, days_worked=30, sbu=482.0,
            months_of_service=24, reserve_mode="acumulado")
        self.assertEqual(liq["decimo_tercero"], 40.17)   # 1/12 (CT art. 111)
        self.assertEqual(liq["decimo_cuarto"], 40.17)    # SBU/360*30
        self.assertEqual(liq["fondos_reserva"], 40.15)   # 482*8.33%
        self.assertEqual(liq["iess_personal"], 45.55)

    def test_fondos_reserva_rate_is_833_not_one_twelfth(self):
        # Regresión P0-1: 1/12 = 8,3333% producía 40.17; la tasa legal
        # art. 196 es 8,33% → 482*0.0833 = 40.1506 → 40.15.
        liq = rules.calculate_liquidation(
            482.0, months_of_service=13, reserve_mode="acumulado")
        self.assertEqual(liq["fondos_reserva"], 40.15)

    def test_fondos_reserva_eligibility_month_13(self):
        # CT art. 196/197: el derecho nace después del primer año de
        # servicios continuos — sin 13 meses no hay provisión.
        liq = rules.calculate_liquidation(
            482.0, months_of_service=12, reserve_mode="acumulado")
        self.assertEqual(liq["fondos_reserva"], 0.0)

    def test_fondos_reserva_mensualizado_no_es_saldo_de_liquidacion(self):
        # Modo mensualizado: la provisión ya se depositó/entregó cada mes;
        # no forma parte del saldo al terminar el contrato.
        liq = rules.calculate_liquidation(
            482.0, months_of_service=24, reserve_mode="mensualizado")
        self.assertEqual(liq["fondos_reserva"], 0.0)

    def test_fondos_reserva_sin_meses_de_servicio_no_se_paga_y_avisa(self):
        liq = rules.calculate_liquidation(482.0)
        self.assertEqual(liq["fondos_reserva"], 0.0)
        self.assertTrue(
            any("13" in w for w in liq["warnings"]),
            "sin meses de servicio el resultado debe advertir que los "
            "fondos de reserva requieren >=13 meses (CT art. 196)")

    def test_iess_sin_tope_relacion_dependencia(self):
        # LSS art. 11: la materia de aportación es el ingreso TOTAL del
        # afiliado. Para relación de dependencia NO existe techo de
        # aportación: el "25×SBU" no se localizó en norma ecuatoriana alguna
        # (docs/legal_audit_2026.md §9.3: "Resolución CD 655" NO_VERIFICADO;
        # los únicos topes en SBU son de afiliación voluntaria 300-600% SBU y
        # umbrales de mora — ninguna base máxima de cotización).
        res = rules.iess_amounts(20000.0)
        self.assertEqual(res["base"], 20000.0)
        self.assertEqual(res["personal"], 1890.0)   # 9.45%
        self.assertEqual(res["patronal"], 2230.0)   # 11.15%
        self.assertEqual(res["warnings"], [])
        self.assertFalse(hasattr(rules, "IESS_BASE_MULTIPLIER_CAP"))


class TestMissingData(unittest.TestCase):
    COMPANY = {"vat": RUC_OK, "ambiente": "test",
               "establishment": "001", "emission_point": "001",
               "certificate_active": True}

    def test_complete_partner_no_blockers(self):
        partner = {"vat": RUC_JURIDICA, "id_type": "ruc",
                   "valid_checksum": True, "name": "ACME SA",
                   "street": "Av. Amazonas 100"}
        missing = rules.missing_invoice_data(partner, self.COMPANY)
        self.assertFalse([m for m in missing if m["severity"] == "blocker"])

    def test_ruc_without_street_is_blocker(self):
        partner = {"vat": RUC_JURIDICA, "id_type": "ruc",
                   "valid_checksum": True, "name": "ACME SA"}
        missing = rules.missing_invoice_data(partner, self.COMPANY)
        fields = [m["field"] for m in missing if m["severity"] == "blocker"]
        self.assertIn("street", fields)

    def test_bad_ruc_is_blocker(self):
        partner = {"vat": RUC_BAD, "id_type": "ruc",
                   "valid_checksum": False, "name": "X", "street": "Y"}
        missing = rules.missing_invoice_data(partner, self.COMPANY)
        self.assertTrue(any(m["field"] == "vat" for m in missing))

    def test_no_partner_short_circuits(self):
        missing = rules.missing_invoice_data(None, self.COMPANY)
        self.assertEqual(missing[0]["field"], "partner")

    def test_question_is_built(self):
        q = rules.build_question([{"severity": "blocker", "question": "¿RUC?"}])
        self.assertEqual(q, "¿RUC?")


class TestToolNormalizationNoOdoo(unittest.TestCase):
    def test_unknown_tool(self):
        res = tools.call_tool(None, "no_existe", {})
        self.assertEqual(res["status"], "error")

    def test_create_invoice_without_partner_asks(self):
        res = tools.call_tool(None, "create_invoice", {})
        self.assertEqual(res["status"], "needs_data")
        self.assertTrue(res["question"])

    def test_create_invoice_cf_over_limit(self):
        res = tools.call_tool(None, "create_invoice",
                              {"vat": "9999999999999",
                               "lines": [{"description": "x", "unit_price": 60}]})
        # La regla CF ≤ $50 se aplica incluso sin Odoo y sin traceback.
        self.assertEqual(res["status"], "error")
        self.assertEqual(res.get("rule"), "cf_limit_50")

    def test_create_invoice_cf_under_limit_passes_cf_gate(self):
        res = tools.call_tool(None, "create_invoice",
                              {"vat": "9999999999999",
                               "lines": [{"description": "x", "unit_price": 10}]})
        # La regla CF NO bloquea; sin Odoo se devuelve error estructurado
        # (no traceback) al intentar resolver el partner.
        self.assertEqual(res["status"], "error")
        self.assertNotIn("rule", res)

    def test_detect_taxpayer_offline_degrades(self):
        # client=None -> la consulta SRI degrada y la detección local sigue
        # funcionando (reglas puras), jamás un traceback.
        res = tools.call_tool(None, "detect_taxpayer", {"vat": RUC_JURIDICA})
        self.assertEqual(res["status"], "ok")
        self.assertFalse(res["sri"]["available"])
        self.assertEqual(res["profile"]["person_type"], "juridica")
        self.assertNotIn("Traceback", json.dumps(res))

    def test_all_handlers_return_dicts(self):
        for tool in tools.TOOLS:
            self.assertIn("name", tool)
            self.assertIn("inputSchema", tool)
            self.assertIn("handler", tool)


class TestAgroTraceabilityTools(unittest.TestCase):
    """register_production_lot / record_lab_analysis / register_trace_event.

    Without Odoo (client=None) every call must return a structured error
    (never a traceback) or needs_data when required fields are missing.
    """

    @staticmethod
    def _missing_fields(res):
        """Extract field names from _needs_data dicts."""
        return [m["field"] if isinstance(m, dict) else m
                for m in res.get("missing", [])]

    # -- register_production_lot ------------------------------------
    def test_register_lot_missing_lot_name(self):
        res = tools.call_tool(None, "register_production_lot",
                              {"product_id": 1, "crop_code": "ORTIGA"})
        self.assertEqual(res["status"], "needs_data")
        self.assertIn("lot_name", self._missing_fields(res))

    def test_register_lot_missing_product(self):
        res = tools.call_tool(None, "register_production_lot",
                              {"lot_name": "L1", "crop_code": "ORTIGA"})
        self.assertEqual(res["status"], "needs_data")
        self.assertIn("product_id", self._missing_fields(res))

    def test_register_lot_missing_crop(self):
        res = tools.call_tool(None, "register_production_lot",
                              {"lot_name": "L1", "product_id": 1})
        self.assertEqual(res["status"], "needs_data")
        self.assertIn("crop_code", self._missing_fields(res))

    def test_register_lot_without_odoo_structured_error(self):
        res = tools.call_tool(None, "register_production_lot",
                              {"lot_name": "L1", "product_id": 1,
                               "crop_code": "ORTIGA"})
        self.assertEqual(res["status"], "error")
        self.assertNotIn("Traceback", json.dumps(res))

    # -- record_lab_analysis ----------------------------------------
    def test_lab_analysis_missing_lot(self):
        res = tools.call_tool(None, "record_lab_analysis",
                              {"analyte": "Humedad", "value": 12.5,
                               "analysis_date": "2026-06-20"})
        self.assertEqual(res["status"], "needs_data")
        self.assertIn("lot_id", self._missing_fields(res))

    def test_lab_analysis_missing_analyte(self):
        res = tools.call_tool(None, "record_lab_analysis",
                              {"lot_id": 1, "value": 12.5,
                               "analysis_date": "2026-06-20"})
        self.assertEqual(res["status"], "needs_data")
        self.assertIn("analyte", self._missing_fields(res))

    def test_lab_analysis_missing_value(self):
        res = tools.call_tool(None, "record_lab_analysis",
                              {"lot_id": 1, "analyte": "Humedad",
                               "analysis_date": "2026-06-20"})
        self.assertEqual(res["status"], "needs_data")
        self.assertIn("value", self._missing_fields(res))

    def test_lab_analysis_missing_date(self):
        res = tools.call_tool(None, "record_lab_analysis",
                              {"lot_id": 1, "analyte": "Humedad", "value": 12.5})
        self.assertEqual(res["status"], "needs_data")
        self.assertIn("analysis_date", self._missing_fields(res))

    # -- record_lab_analysis: contrato LAB congelado ------------------
    def test_lab_analysis_unknown_analyte_structured_error(self):
        """Nunca se inventa un código: analito desconocido -> error con la
        lista congelada, sin tocar Odoo, jamás un traceback."""
        res = tools.call_tool(None, "record_lab_analysis",
                              {"lot_id": 1, "analyte": "plaguicidas",
                               "value": 12.5, "analysis_date": "2026-06-20"})
        self.assertEqual(res["status"], "error")
        self.assertIn("contrato LAB", res.get("hint", ""))
        self.assertEqual(res.get("codes"),
                         sorted(lab_codes.ANALYTE_CODES))
        self.assertNotIn("Traceback", json.dumps(res))

    def test_lab_analysis_analyte_normalization(self):
        """'Humedad'/'THC' normalizan a los códigos congelados (validación
        del código ocurre antes del contacto con Odoo)."""
        for raw in ("Humedad", "humedad", "  HUMEDAD "):
            res = tools.call_tool(None, "record_lab_analysis",
                                  {"lot_id": 1, "analyte": raw,
                                   "value": 12.5,
                                   "analysis_date": "2026-06-20"})
            # Pasa la validación de código y falla en la conexión a Odoo
            # (client=None) — es decir, error ESTRUCTURADO, no de código.
            self.assertEqual(res["status"], "error")
            self.assertNotIn("analyte desconocido", res.get("error", ""))

    def test_lab_analysis_thc_exact_limit_rejected(self):
        """Frontera estricta (DG Tercera): THC = 1% exacto NO es cáñamo."""
        res = tools.call_tool(None, "record_lab_analysis",
                              {"lot_id": 1, "analyte": "thc", "value": 1.0,
                               "limit": 1.0, "analysis_date": "2026-06-20"})
        self.assertEqual(res["status"], "error")
        self.assertIn("INFERIOR", res["error"])

    def test_lab_analysis_thc_below_limit_passes_legal_gate(self):
        res = tools.call_tool(None, "record_lab_analysis",
                              {"lot_id": 1, "analyte": "thc", "value": 0.42,
                               "limit": 1.0, "analysis_date": "2026-06-20"})
        # Supera la frontera legal; falla recién en la conexión a Odoo.
        self.assertEqual(res["status"], "error")
        self.assertNotIn("INFERIOR", res.get("error", ""))

    def test_lab_analysis_unknown_panel_rejected(self):
        res = tools.call_tool(None, "record_lab_analysis",
                              {"lot_id": 1, "analyte": "humedad", "value": 12.5,
                               "panel": "biologia_marina",
                               "analysis_date": "2026-06-20"})
        self.assertEqual(res["status"], "error")
        self.assertIn("panel desconocido", res["error"])

    def test_lab_analysis_negative_loq_rejected(self):
        res = tools.call_tool(None, "record_lab_analysis",
                              {"lot_id": 1, "analyte": "humedad", "value": 12.5,
                               "loq": -0.1, "analysis_date": "2026-06-20"})
        self.assertEqual(res["status"], "error")
        self.assertIn("loq", res["error"])

    def test_lab_analysis_schema_frozen_contract(self):
        tool = next(t for t in tools.TOOLS
                    if t["name"] == "record_lab_analysis")
        props = tool["inputSchema"]["properties"]
        for field in ("panel", "loq", "lab_accreditation", "coa_ref",
                      "lab_name", "limit", "unit"):
            self.assertIn(field, props)
        self.assertEqual(props["analyte"]["enum"],
                         sorted(lab_codes.ANALYTE_CODES))
        self.assertEqual(props["panel"]["enum"],
                         sorted(lab_codes.PANELS))
        self.assertEqual(tool["inputSchema"]["required"],
                         ["lot_id", "analyte", "value", "analysis_date"])

    def test_lab_analysis_future_date_rejected(self):
        future = (datetime.date.today()
                  + datetime.timedelta(days=30)).isoformat()
        res = tools.call_tool(None, "record_lab_analysis",
                              {"lot_id": 1, "analyte": "Humedad", "value": 12.5,
                               "analysis_date": future})
        self.assertEqual(res["status"], "error")
        self.assertIn("futuro", res.get("error", ""))

    def test_lab_analysis_without_odoo_structured_error(self):
        res = tools.call_tool(None, "record_lab_analysis",
                              {"lot_id": 1, "analyte": "Humedad", "value": 12.5,
                               "analysis_date": "2026-06-20"})
        self.assertEqual(res["status"], "error")
        self.assertNotIn("Traceback", json.dumps(res))

    # -- register_trace_event ---------------------------------------
    def test_trace_event_missing_lot(self):
        res = tools.call_tool(None, "register_trace_event",
                              {"stage": "harvest", "event_date": "2026-06-15"})
        self.assertEqual(res["status"], "needs_data")
        self.assertIn("lot_id", self._missing_fields(res))

    def test_trace_event_invalid_stage(self):
        res = tools.call_tool(None, "register_trace_event",
                              {"lot_id": 1, "stage": "invalid_stage",
                               "event_date": "2026-06-15"})
        self.assertEqual(res["status"], "error")
        self.assertIn("stage", res.get("error", ""))

    def test_trace_event_missing_date(self):
        res = tools.call_tool(None, "register_trace_event",
                              {"lot_id": 1, "stage": "harvest"})
        self.assertEqual(res["status"], "needs_data")
        self.assertIn("event_date", self._missing_fields(res))

    def test_trace_event_future_date_rejected(self):
        future = (datetime.date.today()
                  + datetime.timedelta(days=30)).isoformat()
        res = tools.call_tool(None, "register_trace_event",
                              {"lot_id": 1, "stage": "harvest",
                               "event_date": future})
        self.assertEqual(res["status"], "error")
        self.assertIn("futuro", res.get("error", ""))

    def test_trace_event_valid_stage_accepted_without_odoo(self):
        # Valid stage + date: passes validation, then structured error
        # because no Odoo client (never a traceback).
        res = tools.call_tool(None, "register_trace_event",
                              {"lot_id": 1, "stage": "harvest",
                               "event_date": "2026-06-15"})
        self.assertEqual(res["status"], "error")
        self.assertNotIn("Traceback", json.dumps(res))

    def test_trace_event_all_valid_stages(self):
        stages = ["inputs", "cultivation", "harvest", "processing",
                  "analysis", "storage", "sale", "delivery", "recall"]
        for stage in stages:
            res = tools.call_tool(None, "register_trace_event",
                                  {"lot_id": 1, "stage": stage,
                                   "event_date": "2026-06-15"})
            # Should NOT be an invalid-stage error.
            self.assertNotIn("stage inválido", res.get("error", ""),
                             msg="stage %s should be valid" % stage)

    # -- Registry completeness --------------------------------------
    def test_new_tools_have_schema(self):
        names = {t["name"] for t in tools.TOOLS}
        for name in ("register_production_lot", "record_lab_analysis",
                     "register_trace_event"):
            self.assertIn(name, names)

    def test_new_tools_input_schemas(self):
        by_name = {t["name"]: t for t in tools.TOOLS}
        lot = by_name["register_production_lot"]["inputSchema"]
        self.assertIn("product_id", lot["properties"])
        self.assertIn("lot_name", lot["properties"])
        self.assertIn("crop_code", lot["properties"])
        self.assertEqual(lot["required"],
                         ["product_id", "lot_name", "crop_code"])
        lab = by_name["record_lab_analysis"]["inputSchema"]
        self.assertEqual(lab["required"],
                         ["lot_id", "analyte", "value", "analysis_date"])
        trace = by_name["register_trace_event"]["inputSchema"]
        self.assertEqual(trace["required"], ["lot_id", "stage", "event_date"])
        self.assertIn("harvest", trace["properties"]["stage"]["enum"])


class TestJsonRpcDispatch(unittest.TestCase):
    def test_initialize_shape(self):
        resp = server.handle_request({
            "jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": {"protocolVersion": "2024-11-05"}})
        self.assertEqual(resp["result"]["serverInfo"]["name"], "odoo-ecuador-mcp")
        self.assertIn("tools", resp["result"]["capabilities"])

    def test_notification_returns_none(self):
        self.assertIsNone(server.handle_request(
            {"jsonrpc": "2.0", "method": "notifications/initialized"}))

    def test_tools_list_shape(self):
        resp = server.handle_request({"jsonrpc": "2.0", "id": 2,
                                      "method": "tools/list"})
        names = [t["name"] for t in resp["result"]["tools"]]
        for expected in ("detect_taxpayer", "create_invoice", "post_invoice",
                         "create_credit_note", "create_withholding",
                         "calculate_withholding", "validate_ruc",
                         "generate_payslips", "generate_iess_planilla",
                         "calculate_liquidation", "generate_ats",
                         "get_sales_summary", "get_ar_aging", "record_payment",
                         "send_ride", "get_stock_level", "get_client_data",
                         "create_partner",
                         "register_production_lot", "record_lab_analysis",
                         "register_trace_event"):
            self.assertIn(expected, names)

    def test_unknown_method(self):
        resp = server.handle_request({"jsonrpc": "2.0", "id": 3,
                                      "method": "bogus/method"})
        self.assertEqual(resp["error"]["code"], -32601)

    def test_ping(self):
        resp = server.handle_request({"jsonrpc": "2.0", "id": 4, "method": "ping"})
        self.assertEqual(resp["result"], {})


class TestStdioHandshake(unittest.TestCase):
    """End-to-end: spawn server.py and speak real MCP over stdio."""

    def test_full_handshake_with_odoo_down(self):
        env = dict(os.environ)
        env.update({
            "ODOO_URL": "http://127.0.0.1:9",   # puerto cerrado a propósito
            "ODOO_DB": "odooec",
            "ODOO_USER": "admin",
            "ODOO_PASSWORD": "admin",
            "ODOO_TIMEOUT": "2",
        })
        lines = [
            json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                        "params": {"protocolVersion": "2024-11-05",
                                   "capabilities": {}}}),
            json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
            json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}),
            json.dumps({"jsonrpc": "2.0", "id": 3, "method": "ping"}),
            json.dumps({"jsonrpc": "2.0", "id": 4, "method": "resources/list"}),
            json.dumps({"jsonrpc": "2.0", "id": 5, "method": "resources/read",
                        "params": {"uri": "ec://holidays"}}),
            json.dumps({"jsonrpc": "2.0", "id": 6, "method": "tools/call",
                        "params": {"name": "detect_taxpayer",
                                   "arguments": {"vat": RUC_JURIDICA}}}),
            "{corrupt json",
        ]
        proc = subprocess.run(
            [sys.executable, os.path.join(BASE, "server.py")],
            input="\n".join(lines) + "\n",
            capture_output=True, text=True, timeout=60, env=env,
            cwd=os.path.dirname(BASE))
        out_lines = [l for l in proc.stdout.splitlines() if l.strip()]
        # stdout puro: cada línea debe ser JSON válido (el log va a stderr)
        responses = [json.loads(l) for l in out_lines]
        by_id = {r.get("id"): r for r in responses}

        self.assertEqual(by_id[1]["result"]["serverInfo"]["name"],
                         "odoo-ecuador-mcp")
        self.assertEqual(len(by_id[2]["result"]["tools"]), len(tools.TOOLS))
        self.assertEqual(by_id[3]["result"], {})
        self.assertGreaterEqual(len(by_id[4]["result"]["resources"]), 3)
        holidays = json.loads(by_id[5]["result"]["contents"][0]["text"])
        self.assertIn("2026-01-01", holidays["holidays"])
        # tools/call con Odoo caído -> degradación controlada (detección local
        # por reglas + meta SRI no disponible), nunca un traceback.
        call = by_id[6]["result"]
        payload = json.loads(call["content"][0]["text"])
        self.assertEqual(payload["status"], "ok")
        self.assertFalse(payload["sri"]["available"])
        self.assertIn("error", payload["sri"])
        # el parse error genera respuesta -32700 con id null
        self.assertTrue(any(r.get("error", {}).get("code") == -32700
                            for r in responses))
        self.assertNotIn("Traceback (most recent call last)", proc.stderr)


# ---------------------------------------------------------------------------
# Doble de OdooClient para tests de tools (sin red, sin Odoo real)
# ---------------------------------------------------------------------------
class FakeOdooRpc:
    """Implementa la interfaz de odoo_client.OdooClient usada por tools.py
    (search_read / create / execute) sobre registros en memoria."""

    def __init__(self, records=None):
        self.records = {m: [dict(r) for r in rows]
                        for m, rows in (records or {}).items()}
        self.created = []
        self.executed = []

    @staticmethod
    def _match(row, domain):
        for term in domain or []:
            if not isinstance(term, (list, tuple)) or len(term) != 3:
                continue        # operadores lógicos & | ! -> se ignoran
            field, op, value = term
            if op == "=" and row.get(field) != value:
                return False
        return True

    def search_read(self, model, domain=None, fields=None, limit=None,
                    order=None):
        rows = [r for r in self.records.get(model, [])
                if self._match(r, domain)]
        if fields:
            out = [{f: r.get(f) for f in fields} for r in rows]
        else:
            out = [dict(r) for r in rows]
        return out[:limit] if limit else out

    def create(self, model, vals):
        self.created.append((model, vals))
        rid = 500 + len(self.created)
        self.records.setdefault(model, []).append(dict(vals, id=rid))
        return rid

    def execute(self, model, method, args=None, kwargs=None):
        self.executed.append((model, method, args))
        if method == "read":
            ids = (args or [[], []])[0]
            fields = (args or [None, None])[1]
            rows = [r for r in self.records.get(model, [])
                    if r.get("id") in ids]
            return [{f: r.get(f) for f in (fields or r.keys())}
                    for r in rows]
        return True


class TestIvaWithholdingTool(unittest.TestCase):
    """Defecto 1a (auditoría 2026-12-04): la retención de IVA jamás se fija
    a mano al 30%. Sin porcentaje explícito se deriva del casillero legal
    (Res. NAC-DGERCGC20-00000061, escala doble) y el porcentaje explícito se
    valida contra las tasas legales 10/20/30/50/70/100 (F.104 721-731)."""

    COMPANY = {"id": 1, "name": "ECUATECH DEMO S.A.S.", "vat": RUC_OK,
               "l10n_ec_withhold_agent": True,
               "l10n_ec_special_resolution": "NAC-DGERCGC20-00000123",
               "l10n_ec_taxpayer_type": "special"}

    def _fake(self, taxpayer_type="general"):
        return FakeOdooRpc({
            "res.company": [dict(self.COMPANY)],
            "res.partner": [{"id": 2, "name": "Proveedor", "vat": RUC_JURIDICA,
                             "l10n_ec_taxpayer_type": taxpayer_type}],
            "account.move": [{
                "id": 7, "name": "FAC-0007", "state": "draft",
                "move_type": "in_invoice", "partner_id": [2, "Proveedor"],
                "invoice_date": "2026-12-01", "company_id": [1, "C"],
                "amount_untaxed": 1000.0, "amount_tax": 100.0,
                "amount_total": 1100.0,
                "l10n_ec_sri_access_key": False,
                "l10n_ec_sri_status": False,
                "l10n_ec_sri_response": False}],
        })

    def test_no_percentage_derives_bucket_not_hardcoded_30(self):
        res = tools.call_tool(self._fake(), "calculate_withholding",
                              {"invoice_id": 7, "tax_type": "iva",
                               "category": "servicios"})
        self.assertEqual(res["status"], "ok")
        # escala general servicios = 70% (casillero 729), no el 30% fijo
        self.assertEqual(res["percentage"], 70.0)
        self.assertEqual(res["amount"], 70.0)
        self.assertTrue(any("Res. 61 Art. 3.b" in w for w in res["warnings"]))

    def test_especial_scale_bienes_10(self):
        res = tools.call_tool(self._fake("special"), "calculate_withholding",
                              {"invoice_id": 7, "tax_type": "iva",
                               "category": "bienes"})
        self.assertEqual(res["percentage"], 10.0)   # 721: especial->especial
        self.assertEqual(res["amount"], 10.0)
        self.assertTrue(any("Res. 61 Art. 5.a" in w for w in res["warnings"]))

    def test_explicit_legal_percentage_wins(self):
        res = tools.call_tool(self._fake(), "calculate_withholding",
                              {"invoice_id": 7, "tax_type": "iva",
                               "percentage": 50})
        self.assertEqual(res["status"], "ok")
        self.assertEqual(res["percentage"], 50.0)
        self.assertEqual(res["amount"], 50.0)

    def test_explicit_illegal_percentage_rejected_not_coerced(self):
        res = tools.call_tool(self._fake(), "calculate_withholding",
                              {"invoice_id": 7, "tax_type": "iva",
                               "percentage": 25})
        self.assertEqual(res["status"], "error")
        self.assertIn("inválido", res["error"])
        for legal in (10, 20, 30, 50, 70, 100):
            self.assertIn(str(legal), res.get("hint", ""))

    def test_receipt_date_drives_deadline(self):
        res = tools.call_tool(self._fake(), "calculate_withholding",
                              {"invoice_id": 7, "tax_type": "iva",
                               "category": "bienes",
                               "receipt_date": "2026-12-03"})
        self.assertEqual(res["due_date"], "2026-12-10")
        res2 = tools.call_tool(self._fake(), "calculate_withholding",
                               {"invoice_id": 7, "tax_type": "iva",
                                "category": "bienes"})
        self.assertEqual(res2["due_date"], "2026-12-08")  # fallback: emisión

    def test_receipt_date_in_schema(self):
        for name in ("calculate_withholding", "create_withholding"):
            schema = [t["inputSchema"] for t in tools.TOOLS
                      if t["name"] == name][0]
            self.assertIn("receipt_date", schema["properties"])


class TestPostInvoiceTransmission(unittest.TestCase):
    """Defecto 1b: Res. NAC-DGERCGC25-00000017 — la transmisión al SRI es en
    el mismo momento de la generación. post_invoice se NIEGA a
    confirmar/transmitir un comprobante cuya fecha de emisión ya pasó."""

    def _fake(self, invoice_date, state="draft"):
        return FakeOdooRpc({"account.move": [{
            "id": 7, "name": "FAC-0007", "state": state,
            "move_type": "out_invoice", "partner_id": [2, "Cliente"],
            "invoice_date": invoice_date, "company_id": [1, "C"],
            "l10n_ec_sri_access_key": False, "l10n_ec_sri_status": False,
            "l10n_ec_sri_response": False}]})

    def test_refuses_when_transmission_late(self):
        late = str(datetime.date.today() - datetime.timedelta(days=3))
        fake = self._fake(late)
        res = tools.call_tool(fake, "post_invoice",
                              {"invoice_id": 7, "send_to_sri": False})
        self.assertEqual(res["status"], "error")
        self.assertEqual(res.get("rule"), "transmission_late")
        self.assertIn("NAC-DGERCGC25-00000017", res["error"])
        self.assertEqual(fake.executed, [])   # no confirmó ni transmitió

    def test_allows_when_dated_today(self):
        fake = self._fake(str(datetime.date.today()))
        res = tools.call_tool(fake, "post_invoice",
                              {"invoice_id": 7, "send_to_sri": False})
        self.assertEqual(res["status"], "ok")
        self.assertTrue(res["posted"])
        self.assertIn(("account.move", "action_post", [[7]]), fake.executed)


class TestCreditNoteLegalGate(unittest.TestCase):
    """F9: create_credit_note valida la causal legal con rules.credit_note_ok
    (las 3 causales del RCV Art. 15) ANTES de crear comprobante alguno.
    rules.annulment_ok (día 7) SOLO aplica a la causal 'annulment'."""

    def _fake(self, invoice_date, partner_vat=RUC_JURIDICA):
        return FakeOdooRpc({
            "res.partner": [{"id": 2, "name": "Cliente", "vat": partner_vat,
                             "l10n_ec_taxpayer_type": "general"}],
            "account.move": [{
                "id": 8, "name": "FAC-0008", "state": "posted",
                "move_type": "out_invoice", "partner_id": [2, "Cliente"],
                "invoice_date": invoice_date, "company_id": [1, "C"],
                "l10n_ec_sri_status": "autorizado"}]})

    def test_cf_invoice_never_gets_nc(self):
        """Res. ...25-00000017: CF facturas NO admiten nota de crédito."""
        fake = self._fake(str(datetime.date.today()), "9999999999999")
        res = tools.call_tool(fake, "create_credit_note",
                              {"invoice_id": 8, "reason": "devolución",
                               "nc_reason": "return"})
        self.assertEqual(res["status"], "error")
        self.assertEqual(res.get("rule"), "cf_no_nc")
        self.assertIn("consumidor final", res["error"].lower())
        self.assertIn("NAC-DGERCGC25-00000017", res["error"])
        self.assertEqual(fake.created, [])   # nada se creó

    def test_missing_nc_reason_asks_for_data(self):
        fake = self._fake(str(datetime.date.today()))
        res = tools.call_tool(fake, "create_credit_note",
                              {"invoice_id": 8, "reason": "devolución"})
        self.assertEqual(res["status"], "needs_data")
        self.assertEqual(res["missing"][0]["field"], "nc_reason")
        self.assertEqual(fake.created, [])

    def test_illegal_nc_reason_rejected(self):
        """'exchange'/'other' NO son causales legales (RCV Art. 15)."""
        for bad in ("exchange", "other", "cambio"):
            fake = self._fake(str(datetime.date.today()))
            res = tools.call_tool(fake, "create_credit_note",
                                  {"invoice_id": 8, "reason": "cambio",
                                   "nc_reason": bad})
            self.assertEqual(res["status"], "needs_data", bad)
            self.assertEqual(fake.created, [], bad)

    def test_annulment_window_day7_enforced(self):
        """La causal 'annulment' mantiene el día 7 del mes siguiente."""
        old = str(datetime.date.today() - datetime.timedelta(days=40))
        fake = self._fake(old)
        res = tools.call_tool(fake, "create_credit_note",
                              {"invoice_id": 8, "reason": "anulación",
                               "nc_reason": "annulment"})
        self.assertEqual(res["status"], "error")
        self.assertEqual(res.get("rule"), "anulacion_dia_7")
        self.assertIn("7", res["error"])
        self.assertEqual(fake.created, [])

    def test_return_has_no_day7_limit(self):
        """Devoluciones/descuentos NO pasan por annulment_ok (el plazo de 12
        meses fue ELIMINADO, ago-2025): proceden aunque la factura supere el
        día 7 del mes siguiente."""
        old = str(datetime.date.today() - datetime.timedelta(days=40))
        fake = self._fake(old)
        seen = []
        original = rules.annulment_ok

        def spy(*a, **kw):
            seen.append(a)
            return original(*a, **kw)

        rules.annulment_ok = spy
        try:
            res = tools.call_tool(fake, "create_credit_note",
                                  {"invoice_id": 8, "reason": "devolución",
                                   "nc_reason": "return"})
        finally:
            rules.annulment_ok = original
        self.assertEqual(res["status"], "ok")
        self.assertTrue(res.get("credit_note_id"))
        self.assertEqual(res.get("nc_reason"), "return")
        self.assertEqual(res.get("nc_legal_reason"),
                         rules.NC_LEGAL_REASONS["return"])
        self.assertEqual(seen, [])          # jamás consultó la anulación

    def test_annulment_goes_through_annulment_ok(self):
        fake = self._fake(str(datetime.date.today()))
        seen = []
        original = rules.annulment_ok

        def spy(doc_type, issued_date, today=None):
            seen.append((doc_type, issued_date))
            return original(doc_type, issued_date, today)

        rules.annulment_ok = spy
        try:
            res = tools.call_tool(fake, "create_credit_note",
                                  {"invoice_id": 8, "reason": "anulación",
                                   "nc_reason": "annulment"})
        finally:
            rules.annulment_ok = original
        self.assertEqual(res["status"], "ok")
        self.assertTrue(res.get("credit_note_id"))
        self.assertTrue(fake.created)
        self.assertTrue(seen)                  # la anulación pasó por la regla
        self.assertEqual(seen[0][0], "invoice")
        self.assertIn("annulment_deadline", res)

    def test_goes_through_credit_note_ok(self):
        """La ruta de acción pasa por rules.credit_note_ok (F9)."""
        fake = self._fake(str(datetime.date.today()))
        seen = []
        original = rules.credit_note_ok

        def spy(*a, **kw):
            seen.append((a, kw))
            return original(*a, **kw)

        rules.credit_note_ok = spy
        try:
            res = tools.call_tool(fake, "create_credit_note",
                                  {"invoice_id": 8, "reason": "descuento",
                                   "nc_reason": "discount"})
        finally:
            rules.credit_note_ok = original
        self.assertEqual(res["status"], "ok")
        self.assertTrue(seen)
        self.assertEqual(seen[0][1].get("nc_reason"), "discount")

    def test_negotiated_and_tax_refund_blocked(self):
        """Comercial negociable negociada y sustento de devolución de
        impuestos: NO NC (RCV Art. 15 + Res. ...25-00000014)."""
        for flag in ("is_negotiated", "sustains_tax_refund"):
            fake = self._fake(str(datetime.date.today()))
            res = tools.call_tool(fake, "create_credit_note",
                                  {"invoice_id": 8, "reason": "devolución",
                                   "nc_reason": "return", flag: True})
            self.assertEqual(res["status"], "error", flag)
            self.assertEqual(res.get("rule"), "nc_no_permitida", flag)
            self.assertEqual(fake.created, [], flag)

    def test_nc_reason_aliases_normalize(self):
        """Las etiquetas en español se normalizan a la clave legal."""
        self.assertEqual(tools._nc_reason_key("anulación"), "annulment")
        self.assertEqual(tools._nc_reason_key("Devolución"), "return")
        self.assertEqual(tools._nc_reason_key("descuento o bonificación"),
                         "discount")
        self.assertIsNone(tools._nc_reason_key("exchange"))
        self.assertIsNone(tools._nc_reason_key(None))


class TestOdooClientConfig(unittest.TestCase):
    """Defecto 2: sin credenciales el cliente Odoo falla AL CONSTRUIRSE
    (OdooConfigError), en lugar de adivinar admin/admin."""

    ENV_KEYS = ("ODOO_URL", "ODOO_DB", "ODOO_USER", "ODOO_PASSWORD",
                "ODOO_TIMEOUT")

    def setUp(self):
        self._saved = {k: os.environ.get(k) for k in self.ENV_KEYS}
        for k in self.ENV_KEYS:
            os.environ.pop(k, None)

    def tearDown(self):
        for k, v in self._saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def test_missing_credentials_fail_fast(self):
        with self.assertRaises(odoo_client.OdooConfigError) as ctx:
            odoo_client.OdooClient()
        msg = str(ctx.exception)
        for var in ("ODOO_URL", "ODOO_USER", "ODOO_PASSWORD"):
            self.assertIn(var, msg)

    def test_config_error_is_connection_error(self):
        # El handler de tools normaliza OdooConnectionError -> error
        # estructurado; la config ausente debe caer en esa red.
        self.assertTrue(issubclass(odoo_client.OdooConfigError,
                                   odoo_client.OdooConnectionError))

    def test_env_credentials_used_and_db_default_kept(self):
        os.environ["ODOO_URL"] = "http://127.0.0.1:9"
        os.environ["ODOO_USER"] = "admin"
        os.environ["ODOO_PASSWORD"] = "admin"
        c = odoo_client.OdooClient()
        self.assertEqual(c.url, "http://127.0.0.1:9")
        self.assertEqual(c.db, "odooec")
        self.assertEqual(c.user, "admin")

    def test_explicit_args_need_no_env(self):
        c = odoo_client.OdooClient(url="http://127.0.0.1:9", db="x",
                                   user="u", password="p")
        self.assertEqual(c.user, "u")
        self.assertEqual(c.db, "x")


class TestSriDirectConsult(unittest.TestCase):
    """AGT-04: la consulta directa al SRI del gateway pasa por sri_client
    (caché, control de tasa y kill-switch). HTTP falso en memoria: la suite
    jamás habla con el SRI real."""

    SRI_PAYLOAD = [{
        "numeroRuc": RUC_OK,
        "razonSocial": "ECUATECH DEMO S.A.S.",
        "estadoContribuyenteRuc": "ACTIVO",
        "obligadoLlevarContabilidad": "SI",
        "contribuyenteEspecial": "RESOLUCION 2026-0001",
        "agenteRetencion": "NO",
    }]

    def setUp(self):
        self._saved = {n: getattr(sri_client, n) for n in
                       ("CACHE_DIR", "LIMITER", "DISABLED", "_http_get")}
        self._tmp = tempfile.mkdtemp()
        sri_client.CACHE_DIR = pathlib.Path(self._tmp)
        sri_client.LIMITER = sri_client.RateLimiter(0, 1000)
        sri_client.DISABLED = False
        self.http_calls = []
        payload = list(self.SRI_PAYLOAD)

        def fake_http_get(url):
            self.http_calls.append(url)
            return 200, json.dumps(payload)

        sri_client._http_get = fake_http_get

    def tearDown(self):
        for name, val in self._saved.items():
            setattr(sri_client, name, val)
        shutil.rmtree(self._tmp, ignore_errors=True)

    def test_validate_ruc_via_sri_uses_sri_client(self):
        res = tools.call_tool(None, "validate_ruc",
                              {"vat": RUC_OK, "consult_sri": True,
                               "via": "sri"})
        self.assertEqual(res["status"], "ok")
        self.assertTrue(res["sri"]["available"])
        self.assertEqual(res["sri"].get("via"), "sri")
        self.assertEqual(res["sri_data"]["razon_social"], "ECUATECH DEMO S.A.S.")
        self.assertTrue(self.http_calls)
        self.assertIn(RUC_OK, self.http_calls[0])

    def test_cache_prevents_second_sri_call(self):
        args = {"vat": RUC_OK, "consult_sri": True, "via": "sri"}
        tools.call_tool(None, "validate_ruc", args)
        tools.call_tool(None, "validate_ruc", args)
        self.assertEqual(len(self.http_calls), 1)

    def test_kill_switch_blocks_direct_sri(self):
        sri_client.DISABLED = True
        res = tools.call_tool(None, "validate_ruc",
                              {"vat": RUC_OK, "consult_sri": True,
                               "via": "sri"})
        self.assertFalse(res["sri"]["available"])
        self.assertIn("deshabilitadas", res["sri"]["error"])
        self.assertEqual(self.http_calls, [])

    def test_via_sri_threaded_on_consult_tools(self):
        res = tools.call_tool(None, "detect_taxpayer",
                              {"vat": RUC_JURIDICA, "via": "sri"})
        self.assertEqual(res["sri"].get("via"), "sri")

    def test_consult_tools_document_via(self):
        for name in ("detect_taxpayer", "validate_ruc", "get_client_data",
                     "create_partner"):
            schema = [t["inputSchema"] for t in tools.TOOLS
                      if t["name"] == name][0]
            self.assertIn("via", schema["properties"])


try:  # stdnum solo existe dentro del contenedor Odoo (dependencia oficial)
    from stdnum.ec import ci as _std_ci
    from stdnum.ec import ruc as _std_ruc
    HAVE_STDNUM = True
except ImportError:  # pragma: no cover
    _std_ci = _std_ruc = None
    HAVE_STDNUM = False


@unittest.skipUnless(HAVE_STDNUM,
                     "stdnum no instalado en este host "
                     "(ejecutar dentro del contenedor Odoo)")
class TestStdnumEquivalence(unittest.TestCase):
    """CHG-2026-005: rules.py == stdnum.ec.ci / stdnum.ec.ruc.

    stdnum es la fuente oficial (regla de oro ISO-04). Esta suite reproduce
    de forma permanente el cross-check que dio 20.195 casos / 0 diferencias
    (evidencia ISO-EC-11 §3.1): IDs aprobados + todas sus mutaciones de un
    dígito + barrido sistemático determinista (seed fija) de provincias
    (01-24, 30, 50, 00, 99) × 3er dígito 0-9 × cuerpos aleatorios, en
    longitudes 10 y 13.

    Nota: los números sintéticos del barrido son SOLO material de prueba del
    dígito verificador; nunca se usan como datos de contribuyentes (D-04).
    """

    PROVINCIAS = ["%02d" % p for p in range(1, 25)] + ["30", "50", "00", "99"]

    @classmethod
    def _corpus(cls):
        # 1) IDs aprobados + todas sus mutaciones de UN dígito
        for base in (CEDULA_OK, RUC_NATURAL, RUC_OK):
            yield base
            for pos in range(len(base)):
                for digit in "0123456789":
                    if digit != base[pos]:
                        yield base[:pos] + digit + base[pos + 1:]
        # 2) Barrido sistemático determinista
        rnd = random.Random(20261016)
        for length in (10, 13):
            for prov in cls.PROVINCIAS:
                for third in "0123456789":
                    for _ in range(40):
                        body = "".join(
                            rnd.choice("0123456789")
                            for _ in range(length - 3))
                        yield prov + third + body

    @staticmethod
    def _ours(number):
        if len(number) == 10:
            return rules.cedula_check_digit_ok(number)
        if len(number) == 13:
            return rules.ruc_check_digit_ok(number)
        return False

    @staticmethod
    def _stdnum(number):
        if len(number) == 10:
            return _std_ci.is_valid(number)
        if len(number) == 13:
            return _std_ruc.is_valid(number)
        return False

    def test_approved_ids_valid_in_both(self):
        for number in (CEDULA_OK, RUC_NATURAL, RUC_OK):
            self.assertTrue(self._ours(number), number)
            self.assertTrue(self._stdnum(number), number)

    def test_corpus_matches_stdnum(self):
        checked = 0
        diffs = []
        for number in self._corpus():
            ours, theirs = self._ours(number), self._stdnum(number)
            if ours != theirs:
                diffs.append("%s rules=%s stdnum=%s" % (number, ours, theirs))
            checked += 1
        self.assertGreaterEqual(checked, 20000,
                                "corpus demasiado pequeño")
        self.assertEqual(diffs, [], "diferencias vs stdnum: %s"
                         % diffs[:10])

    def test_validate_vat_agrees_on_corpus_sample(self):
        # validate_vat es la fachada usada por las tools: misma respuesta.
        for i, number in enumerate(self._corpus()):
            if i % 97:            # muestra determinista (~1%)
                continue
            result = rules.validate_vat(number)
            self.assertEqual(bool(result["checksum_ok"]),
                             self._stdnum(number), number)


if __name__ == "__main__":
    unittest.main(verbosity=2)
