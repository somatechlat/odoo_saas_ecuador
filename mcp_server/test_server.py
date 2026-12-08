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
  5. Capa de escala: idempotencia client_ref (happy path, duplicado congelado,
     patrón estricto, legacy sin clave), lotes (record_trace_events /
     record_lab_analyses / enqueue_txns, límite BATCH_MAX_ITEMS, aislamiento
     de errores por ítem) y cola de transacciones (get_txn_status honesto).
  6. Lookup de crop_code de register_production_lot: match en Python sobre el
     catálogo (exacto gana, fallback sin mayúsculas, ambiguo/error honesto,
     sin ilike con comodines del caller).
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

    def test_lab_analysis_thc_above_limit_rejected(self):
        """Frontera estricta (DG Tercera): THC > 1% tampoco pasa — regresión
        del bug que solo rechazaba value == limit (reportado por el conector
        SomaFood, que exige value < limit)."""
        res = tools.call_tool(None, "record_lab_analysis",
                              {"lot_id": 1, "analyte": "thc", "value": 1.2,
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
                         "register_trace_event",
                         "record_trace_events", "record_lab_analyses",
                         "enqueue_txns", "get_txn_status"):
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
    (search_read / create / execute) sobre registros en memoria.

    Extendido para la capa de escala (idempotencia + lotes + outbox):
      * create acepta un dict (una fila) o una lista de dicts (lote -> lista
        de ids, UNA sola llamada como en Odoo real);
      * execute soporta además "create" y "fields_get" (sonda de campos por
        model_fields);
      * reject(model, vals) puede rechazar filas con OdooRPCError (como la
        validación de un modelo); el create masivo es ATÓMICO (o se crean
        todas las filas o ninguna) y el create por ítem solo rechaza el ítem;
      * los valores enteros de campos *_id / *_type se guardan como pares
        many2one [id, "id"] (forma en que Odoo los devuelve al leer);
      * create_date / write_date se auto-sellan como en Odoo real;
      * self.calls registra cada RPC ("search_read"|"create"|"read"|
        "fields_get"|"execute", model) para los tests de roundtrips.
    """

    def __init__(self, records=None, model_fields=None, reject=None):
        self.records = {m: [dict(r) for r in rows]
                        for m, rows in (records or {}).items()}
        self.model_fields = {m: set(f) for m, f in (model_fields or {}).items()}
        self.reject = reject
        self.uid = 2
        self.created = []
        self.executed = []
        # Contador/registro de RPCs: cada entrada a la interfaz agrega una
        # tupla ("search_read"|"create"|"execute", model[, method]).
        self.calls = []

    def count_calls(self, kind, model=None):
        """Número de RPCs registradas de un tipo (y modelo) dado."""
        return sum(1 for c in self.calls
                   if c[0] == kind and (model is None or c[1] == model))

    @staticmethod
    def _match(row, domain):
        for term in domain or []:
            if not isinstance(term, (list, tuple)) or len(term) != 3:
                continue        # operadores lógicos & | ! -> se ignoran
            field, op, value = term
            row_val = row.get(field)
            if (isinstance(row_val, (list, tuple)) and len(row_val) == 2
                    and isinstance(row_val[0], int)
                    and not isinstance(row_val[0], bool)):
                row_val = row_val[0]   # many2one guardado como par [id, name]
            if op == "=" and row_val != value:
                return False
            if op == "in" and row_val not in value:
                return False
            if op == "not in" and row_val in value:
                return False
        return True

    @staticmethod
    def _store(vals):
        """Copia de vals como la guardaría Odoo: pares m2o + timestamps."""
        now = datetime.datetime.now(datetime.timezone.utc).strftime(
            "%Y-%m-%d %H:%M:%S")
        out = {}
        for k, v in vals.items():
            if (isinstance(v, int) and not isinstance(v, bool)
                    and (k.endswith("_id") or k.endswith("_type"))):
                out[k] = [v, str(v)]     # many2one: [id, "nombre"]
            else:
                out[k] = v
        out.setdefault("create_date", now)
        out.setdefault("write_date", now)
        return out

    def search_read(self, model, domain=None, fields=None, limit=None,
                    order=None):
        self.calls.append(("search_read", model))
        rows = [r for r in self.records.get(model, [])
                if self._match(r, domain)]
        if fields:
            out = [{f: r.get(f) for f in fields} for r in rows]
        else:
            out = [dict(r) for r in rows]
        return out[:limit] if limit else out

    def create(self, model, vals):
        self.calls.append(("create", model))
        return self._create(model, vals)

    def _create(self, model, vals):
        # Sin registro de RPC aquí: create() y execute("create") ya contaron.
        if isinstance(vals, list):
            # create masivo: ATÓMICO como Odoo — si alguna fila se rechaza,
            # NINGUNA se crea.
            for v in vals:
                if self.reject and self.reject(model, v):
                    raise odoo_client.OdooRPCError(
                        "ValidationError al crear %s (lote atómico)" % model)
            return [self._create(model, v) for v in vals]
        if self.reject and self.reject(model, vals):
            raise odoo_client.OdooRPCError(
                "ValidationError al crear %s: fila rechazada" % model)
        self.created.append((model, vals))
        rid = 500 + len(self.created)
        self.records.setdefault(model, []).append(
            dict(self._store(vals), id=rid))
        return rid

    def execute(self, model, method, args=None, kwargs=None):
        self.executed.append((model, method, args))
        self.calls.append(
            (method if method in ("read", "create", "fields_get") else "execute",
             model))
        if method == "read":
            ids = (args or [[], []])[0]
            fields = (args or [None, None])[1]
            rows = [r for r in self.records.get(model, [])
                    if r.get("id") in ids]
            return [{f: r.get(f) for f in (fields or r.keys())}
                    for r in rows]
        if method == "create":
            return self._create(model, (args or [None])[0])
        if method == "fields_get":
            return {f: {"string": f}
                    for f in self.model_fields.get(model, set())}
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


# ---------------------------------------------------------------------------
# Capa de escala: idempotencia (client_ref), lotes de escritura y outbox
# ---------------------------------------------------------------------------
class TestClientRefIdempotency(unittest.TestCase):
    """client_ref: happy path created:true, reintento -> respuesta congelada
    de duplicado (jamás un segundo registro), patrón estricto sin recortes,
    y legacy sin client_ref idéntico a siempre."""

    def _lot_fake(self):
        return FakeOdooRpc({"stock.lot": [{"id": 1, "name": "LOTE-001"}]})

    def _event_args(self, ref=None):
        args = {"lot_id": 1, "stage": "harvest", "event_date": "2026-06-15"}
        if ref is not None:
            args["client_ref"] = ref
        return args

    def test_trace_event_created_then_frozen_duplicate(self):
        fake = self._lot_fake()
        first = tools.call_tool(fake, "register_trace_event",
                                self._event_args("EVT-0001"))
        self.assertEqual(first["status"], "ok")
        self.assertIs(first["created"], True)
        self.assertIn("event_id", first)
        rows = fake.records["l10n_ec.agro.trace_event"]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["client_ref"], "EVT-0001")
        second = tools.call_tool(fake, "register_trace_event",
                                 self._event_args("EVT-0001"))
        self.assertEqual(second, {
            "status": "ok", "created": False, "id": rows[0]["id"],
            "note": "duplicado — client_ref ya registrado"})
        self.assertEqual(len(fake.records["l10n_ec.agro.trace_event"]), 1)

    def test_create_partner_maps_ref_and_duplicates(self):
        fake = FakeOdooRpc()
        args = {"name": "Agro Test", "vat": RUC_JURIDICA,
                "client_ref": "CLI-0001"}
        first = tools.call_tool(fake, "create_partner", dict(args))
        self.assertEqual(first["status"], "ok")
        self.assertIs(first["created"], True)
        self.assertEqual(fake.records["res.partner"][0]["ref"], "CLI-0001")
        second = tools.call_tool(fake, "create_partner", dict(args))
        self.assertEqual(second, {
            "status": "ok", "created": False,
            "id": fake.records["res.partner"][0]["id"],
            "note": "duplicado — client_ref ya registrado"})
        self.assertEqual(len(fake.records["res.partner"]), 1)

    def test_client_ref_pattern_rejected_strictly(self):
        fake = self._lot_fake()
        for bad in ("con espacio", "raro%comodin", "ñandú", "tab\t",
                    "x" * 129, ""):
            res = tools.call_tool(fake, "register_trace_event",
                                  self._event_args(bad))
            self.assertEqual(res["status"], "error", repr(bad))
            self.assertIn("client_ref", res.get("error", ""))
            self.assertIn("^[A-Za-z0-9._:-]{1,128}$", res.get("hint", ""))
        self.assertEqual(fake.created, [])    # nada se creó jamás

    def test_client_ref_boundary_length_accepted(self):
        fake = self._lot_fake()
        res = tools.call_tool(fake, "register_trace_event",
                              self._event_args("x" * 128))
        self.assertEqual(res["status"], "ok")
        self.assertIs(res["created"], True)

    def test_omitted_client_ref_is_legacy_unchanged(self):
        fake = self._lot_fake()
        res = tools.call_tool(fake, "register_trace_event", self._event_args())
        self.assertEqual(res["status"], "ok")
        self.assertNotIn("created", res)      # sin clave: sin marca created
        rows = fake.records["l10n_ec.agro.trace_event"]
        self.assertEqual(len(rows), 1)
        self.assertIsNone(rows[0].get("client_ref"))


class TestBatchWriteTools(unittest.TestCase):
    """record_trace_events / record_lab_analyses: dedup por ítem, alta
    unitaria de los nuevos en UNA llamada a Odoo, y un ítem con error jamás
    bloquea a los demás."""

    def _lot_fake(self, **kw):
        return FakeOdooRpc({"stock.lot": [{"id": 1, "name": "LOTE-001"}]},
                           **kw)

    def test_batch_one_duplicate_one_bad(self):
        fake = FakeOdooRpc({
            "stock.lot": [{"id": 1, "name": "LOTE-001"}],
            "l10n_ec.agro.trace_event": [
                {"id": 42, "client_ref": "EVT-0002", "stage": "harvest",
                 "lot_id": 1, "event_date": "2026-06-01"}],
        })
        res = tools.call_tool(fake, "record_trace_events", {"events": [
            {"lot_id": 1, "stage": "harvest", "event_date": "2026-06-15",
             "client_ref": "EVT-0001"},
            {"lot_id": 1, "stage": "storage", "event_date": "2026-06-16",
             "client_ref": "EVT-0002"},          # ya existe -> duplicate
            {"lot_id": 1, "stage": "bogus", "event_date": "2026-06-17",
             "client_ref": "EVT-0003"},          # stage inválido -> error
        ]})
        self.assertEqual(res["status"], "ok_with_errors")
        self.assertEqual(
            [(r["client_ref"], r["status"]) for r in res["results"]],
            [("EVT-0001", "created"), ("EVT-0002", "duplicate"),
             ("EVT-0003", "error")])
        self.assertEqual(res["summary"],
                         {"total": 3, "created": 1, "duplicate": 1,
                          "error": 1})
        self.assertEqual(res["results"][1]["id"], 42)
        self.assertIn("stage inválido", res["results"][2]["error"])
        self.assertEqual(len(fake.records["l10n_ec.agro.trace_event"]), 2)
        # UNA sola llamada create para los ítems nuevos.
        creates = [e for e in fake.executed
                   if e[0] == "l10n_ec.agro.trace_event" and e[1] == "create"]
        self.assertEqual(len(creates), 1)

    def test_batch_over_limit_rejected_whole(self):
        fake = self._lot_fake()
        events = [{"lot_id": 1, "stage": "harvest", "event_date": "2026-06-15",
                   "client_ref": "E-%03d" % i}
                  for i in range(tools.BATCH_MAX_ITEMS + 1)]
        res = tools.call_tool(fake, "record_trace_events", {"events": events})
        self.assertEqual(res["status"], "error")
        self.assertEqual(res.get("code"), "INVALID_PARAMS")
        self.assertIn("demasiado grande", res["error"])
        self.assertIn("BATCH_MAX_ITEMS=200", res["hint"])
        self.assertEqual(fake.created, [])
        self.assertEqual(fake.executed, [])    # ni siquiera consultas

    def test_batch_at_limit_accepted(self):
        fake = self._lot_fake()
        events = [{"lot_id": 1, "stage": "harvest", "event_date": "2026-06-15",
                   "client_ref": "E-%03d" % i}
                  for i in range(tools.BATCH_MAX_ITEMS)]
        res = tools.call_tool(fake, "record_trace_events", {"events": events})
        self.assertEqual(res["status"], "ok")
        self.assertEqual(res["summary"]["created"], tools.BATCH_MAX_ITEMS)

    def test_in_batch_duplicate_ref_shares_first_id(self):
        fake = self._lot_fake()
        res = tools.call_tool(fake, "record_trace_events", {"events": [
            {"lot_id": 1, "stage": "harvest", "event_date": "2026-06-15",
             "client_ref": "EVT-SAME"},
            {"lot_id": 1, "stage": "storage", "event_date": "2026-06-16",
             "client_ref": "EVT-SAME"},          # repetido dentro del lote
        ]})
        self.assertEqual(
            [(r["client_ref"], r["status"]) for r in res["results"]],
            [("EVT-SAME", "created"), ("EVT-SAME", "duplicate")])
        self.assertEqual(res["results"][1]["id"], res["results"][0]["id"])
        self.assertEqual(len(fake.records["l10n_ec.agro.trace_event"]), 1)

    def test_client_ref_prefix_derives_keys(self):
        fake = self._lot_fake()
        res = tools.call_tool(fake, "record_trace_events", {
            "client_ref_prefix": "LOTE",
            "events": [
                {"lot_id": 1, "stage": "harvest", "event_date": "2026-06-15"},
                {"lot_id": 1, "stage": "storage", "event_date": "2026-06-16",
                 "client_ref": "MIO-9"},
            ]})
        self.assertEqual(res["status"], "ok")
        self.assertEqual([r["client_ref"] for r in res["results"]],
                         ["LOTE-0", "MIO-9"])
        rows = fake.records["l10n_ec.agro.trace_event"]
        self.assertEqual({r["client_ref"] for r in rows}, {"LOTE-0", "MIO-9"})

    def test_item_error_never_blocks_others_model_validation(self):
        # El modelo rechaza el ítem "recall" (ValidationError de Odoo): el
        # create masivo es atómico y falla; el reintento por ítem deja el
        # error SOLO en el ítem culpable.
        fake = self._lot_fake(
            reject=lambda model, vals: vals.get("stage") == "recall")
        res = tools.call_tool(fake, "record_trace_events", {"events": [
            {"lot_id": 1, "stage": "harvest", "event_date": "2026-06-15",
             "client_ref": "EVT-A"},
            {"lot_id": 1, "stage": "recall", "event_date": "2026-06-16",
             "client_ref": "EVT-B"},           # el modelo lo rechaza
            {"lot_id": 1, "stage": "sale", "event_date": "2026-06-17",
             "client_ref": "EVT-C"},
        ]})
        self.assertEqual(res["status"], "ok_with_errors")
        self.assertEqual(
            [(r["client_ref"], r["status"]) for r in res["results"]],
            [("EVT-A", "created"), ("EVT-B", "error"), ("EVT-C", "created")])
        self.assertIn("Odoo rechazó la operación", res["results"][1]["error"])
        self.assertEqual(res["summary"],
                         {"total": 3, "created": 2, "duplicate": 0,
                          "error": 1})
        self.assertEqual(len(fake.records["l10n_ec.agro.trace_event"]), 2)

    def test_lab_analyses_batch_statuses(self):
        fake = FakeOdooRpc({
            "stock.lot": [{"id": 1, "name": "LOTE-001"}],
            "l10n_ec.agro.analysis": [
                {"id": 77, "client_ref": "LAB-2", "analyte": "humedad"}],
        })
        res = tools.call_tool(fake, "record_lab_analyses", {"analyses": [
            {"lot_id": 1, "analyte": "humedad", "value": 11.5,
             "analysis_date": "2026-06-15", "client_ref": "LAB-1"},
            {"lot_id": 1, "analyte": "humedad", "value": 12.0,
             "analysis_date": "2026-06-15", "client_ref": "LAB-2"},
            {"lot_id": 1, "analyte": "no_existe", "value": 1.0,
             "analysis_date": "2026-06-15", "client_ref": "LAB-3"},
        ]})
        self.assertEqual(res["status"], "ok_with_errors")
        self.assertEqual(
            [(r["client_ref"], r["status"]) for r in res["results"]],
            [("LAB-1", "created"), ("LAB-2", "duplicate"), ("LAB-3", "error")])
        self.assertEqual(res["results"][1]["id"], 77)
        self.assertIn("analyte desconocido", res["results"][2]["error"])
        self.assertEqual(res["summary"],
                         {"total": 3, "created": 1, "duplicate": 1,
                          "error": 1})
        creates = [e for e in fake.executed
                   if e[0] == "l10n_ec.agro.analysis" and e[1] == "create"]
        self.assertEqual(len(creates), 1)
        self.assertEqual(len(fake.records["l10n_ec.agro.analysis"]), 2)


class TestTxnOutbox(unittest.TestCase):
    """enqueue_txns / get_txn_status: cola l10n_ec.txn.outbox."""

    def _fake(self, **kw):
        return FakeOdooRpc({
            "res.users": [{"id": 2, "company_id": [1, "AgroDemo"]}],
            "res.company": [{"id": 1, "name": "AgroDemo", "vat": RUC_OK}],
            "l10n_ec.txn.outbox": [],
        }, **kw)

    def test_enqueue_duplicate_idem_key_returns_created_false(self):
        fake = self._fake()
        txn = {"txn_type": "register_trace_event", "idem_key": "K-001",
               "payload": {"stage": "harvest", "event_date": "2026-06-15",
                           "lot_id": 1}}
        first = tools.call_tool(fake, "enqueue_txns", {"txns": [dict(txn)]})
        self.assertEqual(first["status"], "ok")
        self.assertEqual(first["results"], [
            {"idem_key": "K-001", "status": "created",
             "id": first["results"][0]["id"], "created": True}])
        second = tools.call_tool(fake, "enqueue_txns", {"txns": [dict(txn)]})
        self.assertEqual(second["results"][0]["status"], "duplicate")
        self.assertIs(second["results"][0]["created"], False)
        self.assertEqual(second["results"][0]["id"], first["results"][0]["id"])
        self.assertEqual(second["summary"],
                         {"total": 1, "created": 0, "duplicate": 1,
                          "error": 0})
        self.assertEqual(len(fake.records["l10n_ec.txn.outbox"]), 1)
        row = fake.records["l10n_ec.txn.outbox"][0]
        self.assertEqual(row["state"], "pending")
        self.assertEqual(row["attempts"], 0)
        self.assertEqual(row["idem_key"], "K-001")
        self.assertEqual(json.loads(row["payload"]),
                         {"stage": "harvest", "event_date": "2026-06-15",
                          "lot_id": 1})

    def test_unknown_txn_type_is_item_error(self):
        fake = self._fake()
        res = tools.call_tool(fake, "enqueue_txns", {"txns": [
            {"txn_type": "register_trace_event", "idem_key": "K-OK",
             "payload": {"stage": "harvest", "event_date": "2026-06-15"}},
            {"txn_type": "algo_inventado", "idem_key": "K-BAD",
             "payload": {}},
        ]})
        self.assertEqual(res["status"], "ok_with_errors")
        self.assertEqual(res["results"][0]["status"], "created")
        self.assertEqual(res["results"][1]["status"], "error")
        self.assertEqual(res["results"][1]["idem_key"], "K-BAD")
        self.assertIn("txn_type desconocido", res["results"][1]["error"])
        self.assertEqual(res["summary"],
                         {"total": 2, "created": 1, "duplicate": 0,
                          "error": 1})
        self.assertEqual(len(fake.records["l10n_ec.txn.outbox"]), 1)

    def test_get_txn_status_unknown_key_honest_error(self):
        fake = self._fake()
        res = tools.call_tool(fake, "get_txn_status", {"idem_key": "NO-EXISTE"})
        self.assertEqual(res, {"status": "error",
                               "hint": "idem_key no registrado"})

    def test_get_txn_status_pending_shape(self):
        fake = self._fake()
        tools.call_tool(fake, "enqueue_txns", {"txns": [
            {"txn_type": "record_lab_analysis", "idem_key": "K-1",
             "payload": {"analyte": "humedad", "value": 10.0,
                         "analysis_date": "2026-06-15"}}]})
        res = tools.call_tool(fake, "get_txn_status", {"idem_key": "K-1"})
        self.assertEqual(set(res), {"state", "attempts", "received_at"})
        self.assertEqual(res["state"], "pending")
        self.assertEqual(res["attempts"], 0)
        self.assertTrue(res["received_at"])

    def test_get_txn_status_done_and_dead_shape(self):
        fake = self._fake()
        tools.call_tool(fake, "enqueue_txns", {"txns": [
            {"txn_type": "record_lab_analyses", "idem_key": "K-2",
             "payload": [{"analyte": "humedad", "value": 1.0,
                          "analysis_date": "2026-06-20"}]}]})
        row = fake.records["l10n_ec.txn.outbox"][0]
        row.update(state="done", result_ref="l10n_ec.agro.analysis,17",
                   write_date="2026-06-20 10:00:00")
        done = tools.call_tool(fake, "get_txn_status", {"idem_key": "K-2"})
        self.assertEqual(done["state"], "done")
        self.assertEqual(done["result_ref"], "l10n_ec.agro.analysis,17")
        self.assertEqual(done["processed_at"], "2026-06-20 10:00:00")
        row.update(state="dead", error="boom")
        dead = tools.call_tool(fake, "get_txn_status", {"idem_key": "K-2"})
        self.assertEqual(dead["state"], "dead")
        self.assertEqual(dead["error"], "boom")

    def test_get_txn_status_uses_received_at_when_model_has_field(self):
        fake = self._fake(model_fields={
            "l10n_ec.txn.outbox": {"received_at", "processed_at"}})
        tools.call_tool(fake, "enqueue_txns", {"txns": [
            {"txn_type": "register_production_lot", "idem_key": "K-3",
             "payload": {"name": "LOTE-3"}}]})
        row = fake.records["l10n_ec.txn.outbox"][0]
        row.update(received_at="2026-06-01 08:00:00",
                   processed_at="2026-06-02 09:00:00")
        res = tools.call_tool(fake, "get_txn_status", {"idem_key": "K-3"})
        self.assertEqual(res["received_at"], "2026-06-01 08:00:00")
        self.assertEqual(res["processed_at"], "2026-06-02 09:00:00")


class TestScaleLayerSchemasAndParams(unittest.TestCase):
    """(i) validación de argumentos requeridos -> INVALID_PARAMS; esquemas de
    las 4 tools nuevas y del parámetro client_ref en las de escritura."""

    def test_missing_required_key_invalid_params(self):
        fake = FakeOdooRpc({"stock.lot": [{"id": 1, "name": "LOTE-001"}]})
        for name, args in (("record_trace_events", {}),
                           ("record_lab_analyses", {}),
                           ("enqueue_txns", {}),
                           ("get_txn_status", {})):
            res = tools.call_tool(fake, name, args)
            self.assertEqual(res["status"], "error", name)
            self.assertEqual(res.get("code"), "INVALID_PARAMS", name)
            self.assertIn("requerido", res["error"], name)
        self.assertEqual(fake.created, [])
        self.assertEqual(fake.executed, [])

    def test_batch_wrong_type_and_empty_list_invalid_params(self):
        fake = FakeOdooRpc({"stock.lot": [{"id": 1, "name": "LOTE-001"}]})
        for bad in ("no-lista", []):
            res = tools.call_tool(fake, "record_trace_events",
                                  {"events": bad})
            self.assertEqual(res["status"], "error", repr(bad))
            self.assertEqual(res.get("code"), "INVALID_PARAMS", repr(bad))
        # Ítems que no son objetos: error POR ÍTEM, jamás truena el lote.
        res = tools.call_tool(fake, "record_trace_events", {"events": [1, 2]})
        self.assertEqual(res["status"], "ok_with_errors")
        self.assertEqual([r["status"] for r in res["results"]],
                         ["error", "error"])
        self.assertEqual(fake.created, [])

    def test_invalid_params_via_jsonrpc_tools_call(self):
        saved = getattr(server._client_singleton, "_inst", None)
        server._client_singleton._inst = FakeOdooRpc()
        try:
            resp = server.handle_request({
                "jsonrpc": "2.0", "id": 9, "method": "tools/call",
                "params": {"name": "record_trace_events",
                           "arguments": {"events": "no-lista"}}})
        finally:
            if saved is None:
                del server._client_singleton._inst
            else:
                server._client_singleton._inst = saved
        self.assertTrue(resp["result"]["isError"])
        payload = json.loads(resp["result"]["content"][0]["text"])
        self.assertEqual(payload["status"], "error")
        self.assertEqual(payload.get("code"), "INVALID_PARAMS")

    def test_scale_tools_schema_shapes(self):
        self.assertEqual(tools.BATCH_MAX_ITEMS, 200)
        by_name = {t["name"]: t for t in tools.TOOLS}
        for name in ("record_trace_events", "record_lab_analyses",
                     "enqueue_txns", "get_txn_status"):
            self.assertIn(name, by_name)
        ev = by_name["record_trace_events"]["inputSchema"]
        self.assertEqual(ev["required"], ["events"])
        self.assertEqual(ev["properties"]["events"]["type"], "array")
        self.assertEqual(ev["properties"]["events"]["maxItems"],
                         tools.BATCH_MAX_ITEMS)
        item = ev["properties"]["events"]["items"]
        self.assertEqual(item["type"], "object")
        self.assertEqual(item["required"], ["lot_id", "stage", "event_date"])
        self.assertIn("client_ref", item["properties"])
        self.assertIn("client_ref_prefix", ev["properties"])
        an = by_name["record_lab_analyses"]["inputSchema"]
        self.assertEqual(an["required"], ["analyses"])
        self.assertEqual(an["properties"]["analyses"]["items"]["required"],
                         ["lot_id", "analyte", "value", "analysis_date"])
        tx = by_name["enqueue_txns"]["inputSchema"]
        self.assertEqual(tx["required"], ["txns"])
        txn_item = tx["properties"]["txns"]["items"]
        self.assertEqual(txn_item["type"], "object")
        self.assertEqual(txn_item["required"],
                         ["txn_type", "idem_key", "payload"])
        self.assertEqual(txn_item["properties"]["txn_type"]["enum"],
                         list(tools.TXN_TYPES))
        gs = by_name["get_txn_status"]["inputSchema"]
        self.assertEqual(gs["required"], ["idem_key"])

    def test_write_tools_expose_client_ref(self):
        by_name = {t["name"]: t for t in tools.TOOLS}
        for name in ("create_partner", "create_invoice", "create_credit_note",
                     "record_lab_analysis", "register_trace_event",
                     "register_production_lot"):
            prop = by_name[name]["inputSchema"]["properties"]["client_ref"]
            self.assertEqual(prop["pattern"], tools.CLIENT_REF_PATTERN, name)
        # Sin client_ref en v1, documentado en README:
        for name in ("create_withholding", "record_payment"):
            self.assertNotIn(
                "client_ref", by_name[name]["inputSchema"]["properties"], name)


class TestLotClientRefOptionality(unittest.TestCase):
    """register_production_lot: client_ref se guarda SOLO si stock.lot expone
    el campo; si no, la clave de idempotencia sigue siendo lot_name."""

    def _base(self):
        return {
            "product.product": [{"id": 10, "name": "Café", "tracking": "lot"}],
            "l10n_ec.agro.crop": [{"id": 100, "code": "cacao",
                                   "name": "Cacao"}],
        }

    def _args(self):
        return {"product_id": 10, "lot_name": "LOTE-CR-1",
                "crop_code": "cacao", "client_ref": "LOT-REF-1",
                "harvest_date": "2026-06-15"}

    def test_client_ref_stored_when_model_has_field(self):
        fake = FakeOdooRpc(self._base(),
                           model_fields={"stock.lot": {"client_ref"}})
        res = tools.call_tool(fake, "register_production_lot", self._args())
        self.assertEqual(res["status"], "ok")
        self.assertIs(res["created"], True)
        self.assertEqual(fake.created[-1][1]["client_ref"], "LOT-REF-1")
        self.assertNotIn("warnings", res)
        again = tools.call_tool(fake, "register_production_lot", self._args())
        self.assertEqual(again, {
            "status": "ok", "created": False,
            "id": fake.records["stock.lot"][0]["id"],
            "note": "duplicado — client_ref ya registrado"})
        self.assertEqual(len(fake.records["stock.lot"]), 1)

    def test_client_ref_not_stored_when_model_lacks_field(self):
        fake = FakeOdooRpc(self._base())       # stock.lot SIN client_ref
        res = tools.call_tool(fake, "register_production_lot", self._args())
        self.assertEqual(res["status"], "ok")
        self.assertIs(res["created"], True)
        self.assertNotIn("client_ref", fake.created[-1][1])
        self.assertTrue(any("lot_name" in w for w in res["warnings"]))
        again = tools.call_tool(fake, "register_production_lot", self._args())
        self.assertIs(again["created"], False)
        self.assertIn("idempotente", again["note"])
        self.assertEqual(len(fake.records["stock.lot"]), 1)


class TestProductionLotCropLookup(unittest.TestCase):
    """Defecto (load-test 2026-12-08): el lookup de crop_code upcaseaba el
    input y por eso nunca igualaba los códigos congelados (minúsculas byte a
    byte: banana, plantain, cacao, coffee).  Regla: matching en Python sobre
    los code del catálogo — la coincidencia EXACTA gana; si no la hay, la
    coincidencia sin distinguir mayúsculas (compat. legacy); 0 coincidencias
    -> error honesto de inexistencia; >1 -> error honesto de ambigüedad.
    NUNCA ilike/like con input del caller (comodines % o _) y nunca
    auto-crear filas."""

    def _fake(self, crop_codes):
        return FakeOdooRpc({
            "product.product": [{"id": 10, "name": "Cacao en grano",
                                 "tracking": "lot"}],
            "l10n_ec.agro.crop": [{"id": 100 + i, "code": code,
                                   "name": code.upper()}
                                  for i, code in enumerate(crop_codes)],
        })

    def _call(self, fake, crop_code):
        return tools.call_tool(fake, "register_production_lot", {
            "product_id": 10, "lot_name": "LOTE-CROP-1",
            "crop_code": crop_code, "harvest_date": "2026-06-15"})

    def test_lowercase_frozen_code_resolves(self):
        fake = self._fake(["cacao"])
        res = self._call(fake, "cacao")
        self.assertEqual(res["status"], "ok")
        self.assertIs(res["created"], True)
        self.assertEqual(fake.created[-1][1]["l10n_ec_crop_type"],
                         fake.records["l10n_ec.agro.crop"][0]["id"])

    def test_legacy_uppercase_resolves_case_insensitive(self):
        fake = self._fake(["cacao"])
        res = self._call(fake, "CACAO")
        self.assertEqual(res["status"], "ok")
        self.assertEqual(fake.created[-1][1]["l10n_ec_crop_type"],
                         fake.records["l10n_ec.agro.crop"][0]["id"])

    def test_unknown_code_honest_error_no_create(self):
        fake = self._fake(["cacao"])
        res = self._call(fake, "naranja")
        self.assertEqual(res["status"], "error")
        self.assertIn("cultivo 'naranja' no existe en el catálogo "
                      "l10n_ec.agro.crop", res["error"])
        self.assertIn("catálogo", res.get("hint", ""))
        self.assertEqual(fake.created, [])

    def test_ambiguous_codes_error_no_create(self):
        fake = self._fake(["CACAO", "cacao"])
        # Sin coincidencia exacta -> ambiguo entre las dos del catálogo.
        res = self._call(fake, "Cacao")
        self.assertEqual(res["status"], "error")
        self.assertIn("código de cultivo ambiguo: Cacao", res["error"])
        self.assertIn("CACAO", res["hint"])
        self.assertIn("cacao", res["hint"])
        self.assertEqual(fake.created, [])

    def test_exact_match_wins_over_case_insensitive_noise(self):
        fake = self._fake(["CACAO", "cacao"])
        res = self._call(fake, "cacao")
        self.assertEqual(res["status"], "ok")
        self.assertEqual(fake.created[-1][1]["l10n_ec_crop_type"], 101)

    def test_wildcard_input_never_matches(self):
        fake = self._fake(["cacao"])
        for wild in ("%", "_", "cac_o", "ca%ao"):
            res = self._call(fake, wild)
            self.assertEqual(res["status"], "error", wild)
            self.assertIn("no existe en el catálogo", res["error"], wild)
        self.assertEqual(fake.created, [])    # jamás un create silencioso


class TestBatchRpcRoundtrips(unittest.TestCase):
    """Rendimiento del lote a máquina (load-test 2026-12-08): el dedup del
    lote completo cuesta UNA consulta y la resolución de lotes se memoiza por
    invocación.  Conteo de RPCs documentado para un lote de N ítems sobre L
    lotes distintos:

        1 search_read de dedup  (0 si ningún ítem lleva client_ref)
      + L search_read de stock.lot (memoizadas por invocación)
      + 1 create masivo
      = 2 + L RPCs  (3 con un solo lote), independientemente de N."""

    def _fake(self, extra=None):
        records = {"stock.lot": [{"id": 1, "name": "LOTE-001"}]}
        records.update(extra or {})
        return FakeOdooRpc(records)

    @staticmethod
    def _event(ref):
        return {"lot_id": 1, "stage": "harvest", "event_date": "2026-06-15",
                "client_ref": ref}

    def test_200_new_refs_cost_three_rpcs(self):
        fake = self._fake()
        res = tools.call_tool(fake, "record_trace_events", {"events": [
            self._event("E-%03d" % i) for i in range(200)]})
        self.assertEqual(res["status"], "ok")
        self.assertEqual(res["summary"],
                         {"total": 200, "created": 200, "duplicate": 0,
                          "error": 0})
        self.assertEqual(len(fake.calls), 3, fake.calls)
        self.assertEqual(
            fake.count_calls("search_read", "l10n_ec.agro.trace_event"), 1)
        self.assertEqual(fake.count_calls("search_read", "stock.lot"), 1)
        self.assertEqual(
            fake.count_calls("create", "l10n_ec.agro.trace_event"), 1)

    def test_no_refs_skips_dedup_query(self):
        fake = self._fake()
        res = tools.call_tool(fake, "record_trace_events", {"events": [
            {"lot_id": 1, "stage": "harvest", "event_date": "2026-06-15"}
            for _ in range(3)]})
        self.assertEqual(res["summary"]["created"], 3)
        self.assertEqual(
            fake.count_calls("search_read", "l10n_ec.agro.trace_event"), 0)
        self.assertEqual(len(fake.calls), 2, fake.calls)   # lote + create

    def test_100_of_200_existing_one_dedup_query(self):
        existing = [{"id": 1000 + k, "client_ref": "OLD-%03d" % k,
                     "stage": "harvest", "lot_id": 1,
                     "event_date": "2026-06-01"} for k in range(100)]
        fake = self._fake({"l10n_ec.agro.trace_event": existing})
        events = ([self._event("OLD-%03d" % k) for k in range(100)]
                  + [self._event("NEW-%03d" % k) for k in range(100)])
        res = tools.call_tool(fake, "record_trace_events", {"events": events})
        self.assertEqual(res["status"], "ok")
        self.assertEqual(res["summary"],
                         {"total": 200, "created": 100, "duplicate": 100,
                          "error": 0})
        # UNA sola consulta de dedup para los 200 ítems.
        self.assertEqual(
            fake.count_calls("search_read", "l10n_ec.agro.trace_event"), 1)
        self.assertEqual(len(fake.calls), 3, fake.calls)
        for k in range(100):
            self.assertEqual(res["results"][k]["status"], "duplicate")
            self.assertEqual(res["results"][k]["id"], 1000 + k)  # id heredada
        for k in range(100, 200):
            self.assertEqual(res["results"][k]["status"], "created")

    def test_200_with_in_batch_duplicates_three_rpcs(self):
        fake = self._fake()
        events = ([self._event("E-%03d" % k) for k in range(100)]
                  + [self._event("E-%03d" % k) for k in range(100)])
        res = tools.call_tool(fake, "record_trace_events", {"events": events})
        self.assertEqual(res["status"], "ok")
        self.assertEqual(res["summary"],
                         {"total": 200, "created": 100, "duplicate": 100,
                          "error": 0})
        for k in range(100):
            created = res["results"][k]
            dup = res["results"][100 + k]
            self.assertEqual(created["status"], "created")
            self.assertEqual(dup["status"], "duplicate")
            self.assertEqual(dup["id"], created["id"])   # herencia exacta
        self.assertEqual(
            fake.count_calls("search_read", "l10n_ec.agro.trace_event"), 1)
        self.assertEqual(len(fake.calls), 3, fake.calls)

    def test_lab_analyses_same_roundtrips(self):
        fake = self._fake()
        res = tools.call_tool(fake, "record_lab_analyses", {"analyses": [
            {"lot_id": 1, "analyte": "humedad", "value": 10.0 + (i % 5) * 0.1,
             "analysis_date": "2026-06-15", "client_ref": "L-%03d" % i}
            for i in range(200)]})
        self.assertEqual(res["status"], "ok")
        self.assertEqual(res["summary"],
                         {"total": 200, "created": 200, "duplicate": 0,
                          "error": 0})
        self.assertEqual(
            fake.count_calls("search_read", "l10n_ec.agro.analysis"), 1)
        self.assertEqual(fake.count_calls("search_read", "stock.lot"), 1)
        self.assertEqual(
            fake.count_calls("create", "l10n_ec.agro.analysis"), 1)
        self.assertEqual(len(fake.calls), 3, fake.calls)

    def test_lot_lookups_scale_with_distinct_lots(self):
        # L lotes distintos -> 2 + L RPCs (documentado), con N >> L.
        fake = FakeOdooRpc({"stock.lot": [
            {"id": 2, "name": "LOTE-A"}, {"id": 3, "name": "LOTE-B"}]})
        res = tools.call_tool(fake, "record_trace_events", {"events": [
            {"lot_id": 2 + (i % 2), "stage": "harvest",
             "event_date": "2026-06-15", "client_ref": "M-%03d" % i}
            for i in range(50)]})
        self.assertEqual(res["summary"]["created"], 50)
        self.assertEqual(fake.count_calls("search_read", "stock.lot"), 2)
        self.assertEqual(len(fake.calls), 4, fake.calls)


class TestEnqueueTxnsScale(unittest.TestCase):
    """tool_enqueue_txns a máquina (load-test 2026-12-08): UNA consulta de
    dedup + UN create masivo para todo el lote, con la validación del
    contrato outbox congelado por ítem (fail-closed si el contrato no carga).

    Conteo de RPCs documentado para un lote de N ítems sobre este fake:

        _company_info (1 vez por invocación): res.users read + res.company
        read + sonda fields_get de campos opcionales  = 3 RPCs
      + 1 search_read de dedup (idem_key in [...])
      + 1 create masivo (lista de dicts)
      = 5 RPCs totales, independientemente de N.
    """

    def _fake(self, extra=None):
        records = {
            "res.users": [{"id": 2, "company_id": [1, "AgroDemo"]}],
            "res.company": [{"id": 1, "name": "AgroDemo", "vat": RUC_OK}],
            "l10n_ec.txn.outbox": [],
        }
        records.update(extra or {})
        return FakeOdooRpc(records)

    @staticmethod
    def _txn(key):
        return {"txn_type": "register_trace_event", "idem_key": key,
                "payload": {"stage": "harvest", "event_date": "2026-06-15"}}

    def test_contract_module_is_single_source_of_truth(self):
        mod = tools._load_outbox_contract()
        self.assertEqual(list(mod.TXN_TYPES), list(tools.TXN_TYPES))  # deriva
        self.assertIs(mod, tools._load_outbox_contract())   # memo por proceso
        with self.assertRaises(ValueError):
            mod.validate_idem_key("bad key")

    def test_200_new_txns_five_rpcs(self):
        fake = self._fake()
        res = tools.call_tool(fake, "enqueue_txns", {"txns": [
            self._txn("K-%03d" % i) for i in range(200)]})
        self.assertEqual(res["status"], "ok")
        self.assertEqual(res["summary"],
                         {"total": 200, "created": 200, "duplicate": 0,
                          "error": 0})
        # 3 de la sonda única de _company_info + 1 dedup + 1 create masivo.
        self.assertEqual(len(fake.calls), 5, fake.calls)
        self.assertEqual(fake.count_calls("read", "res.users"), 1)
        self.assertEqual(fake.count_calls("read", "res.company"), 1)
        self.assertEqual(fake.count_calls("fields_get", "res.company"), 1)
        self.assertEqual(
            fake.count_calls("search_read", "l10n_ec.txn.outbox"), 1)
        self.assertEqual(fake.count_calls("create", "l10n_ec.txn.outbox"), 1)

    def test_100_of_200_existing_one_dedup_query(self):
        existing = [{"id": 2000 + k, "idem_key": "OLD-%03d" % k,
                     "company_id": 1, "state": "pending", "attempts": 0,
                     "payload": "{}"} for k in range(100)]
        fake = self._fake({"l10n_ec.txn.outbox": existing})
        txns = ([self._txn("OLD-%03d" % k) for k in range(100)]
                + [self._txn("NEW-%03d" % k) for k in range(100)])
        res = tools.call_tool(fake, "enqueue_txns", {"txns": txns})
        self.assertEqual(res["status"], "ok")
        self.assertEqual(res["summary"],
                         {"total": 200, "created": 100, "duplicate": 100,
                          "error": 0})
        # UNA sola consulta de dedup para los 200 ítems + 1 create masivo.
        self.assertEqual(
            fake.count_calls("search_read", "l10n_ec.txn.outbox"), 1)
        self.assertEqual(fake.count_calls("create", "l10n_ec.txn.outbox"), 1)
        self.assertEqual(len(fake.calls), 5, fake.calls)
        for k in range(100):
            self.assertEqual(res["results"][k]["status"], "duplicate")
            self.assertIs(res["results"][k]["created"], False)
            self.assertEqual(res["results"][k]["id"], 2000 + k)  # id real
        for k in range(100, 200):
            self.assertEqual(res["results"][k]["status"], "created")
            self.assertIs(res["results"][k]["created"], True)

    def test_in_batch_duplicate_idem_key_inherits_id(self):
        fake = self._fake()
        res = tools.call_tool(fake, "enqueue_txns", {"txns": [
            self._txn("K-SAME"), self._txn("K-SAME"), self._txn("K-OTHER")]})
        self.assertEqual(
            [(r["idem_key"], r["status"]) for r in res["results"]],
            [("K-SAME", "created"), ("K-SAME", "duplicate"),
             ("K-OTHER", "created")])
        self.assertEqual(res["results"][1]["id"], res["results"][0]["id"])
        self.assertEqual(len(fake.records["l10n_ec.txn.outbox"]), 2)

    def test_invalid_idem_key_per_item_error_no_row(self):
        fake = self._fake()
        res = tools.call_tool(fake, "enqueue_txns", {"txns": [
            self._txn("bad key!"),        # espacio y símbolo
            self._txn("x" * 129),         # >128
            self._txn("K-OK"),
        ]})
        self.assertEqual(res["status"], "ok_with_errors")
        self.assertEqual(res["results"][0]["status"], "error")
        self.assertIn("idem_key inválida", res["results"][0]["error"])
        self.assertIn("solo se permiten letras", res["results"][0]["error"])
        self.assertEqual(res["results"][1]["status"], "error")
        self.assertIn("idem_key inválida", res["results"][1]["error"])
        self.assertIn("128", res["results"][1]["error"])
        self.assertEqual(res["results"][2]["status"], "created")
        # Ni una fila para las claves inválidas.
        self.assertEqual(len(fake.records["l10n_ec.txn.outbox"]), 1)
        self.assertEqual(
            fake.records["l10n_ec.txn.outbox"][0]["idem_key"], "K-OK")

    def test_payload_contract_errors_per_item_others_created(self):
        fake = self._fake()
        res = tools.call_tool(fake, "enqueue_txns", {"txns": [
            {"txn_type": "register_trace_event", "idem_key": "K-1",
             "payload": {"lot_id": 1}},          # faltan stage, event_date
            {"txn_type": "register_trace_event", "idem_key": "K-2",
             "payload": {"stage": "harvest", "event_date": "2026-06-15",
                         "inventada": 1}},       # clave desconocida
            self._txn("K-3"),
        ]})
        self.assertEqual(res["status"], "ok_with_errors")
        self.assertEqual(res["results"][0]["status"], "error")
        self.assertIn("faltan claves requeridas", res["results"][0]["error"])
        self.assertIn("stage", res["results"][0]["error"])
        self.assertEqual(res["results"][1]["status"], "error")
        self.assertIn("claves desconocidas", res["results"][1]["error"])
        self.assertEqual(res["results"][2]["status"], "created")
        self.assertEqual(res["summary"],
                         {"total": 3, "created": 1, "duplicate": 0,
                          "error": 2})
        self.assertEqual(len(fake.records["l10n_ec.txn.outbox"]), 1)

    def test_bulk_create_conflict_falls_back_to_duplicate(self):
        class ConflictFake(FakeOdooRpc):
            """Escritor concurrente que gana la carrera: el create masivo
            inserta las filas (del otro proceso) y devuelve error de
            restricción única — la condición de conflicto exacta."""

            def execute(self, model, method, args=None, kwargs=None):
                if (method == "create" and model == "l10n_ec.txn.outbox"
                        and isinstance((args or [None])[0], list)):
                    self.executed.append((model, method, args))
                    self.calls.append(("create", model))
                    for v in args[0]:
                        FakeOdooRpc._create(self, model, v)
                    raise odoo_client.OdooRPCError(
                        "duplicate key value violates unique constraint "
                        "\"txn_outbox_company_idem_key_uniq\"")
                return super().execute(model, method, args, kwargs)

        fake = ConflictFake({
            "res.users": [{"id": 2, "company_id": [1, "AgroDemo"]}],
            "res.company": [{"id": 1, "name": "AgroDemo", "vat": RUC_OK}],
            "l10n_ec.txn.outbox": [],
        })
        res = tools.call_tool(fake, "enqueue_txns", {"txns": [
            self._txn("K-1"), self._txn("K-2")]})
        self.assertEqual(res["status"], "ok")
        self.assertEqual(res["summary"],
                         {"total": 2, "created": 0, "duplicate": 2,
                          "error": 0})
        by_key = {r["idem_key"]: r for r in res["results"]}
        row_ids = {r["idem_key"]: r["id"]
                   for r in fake.records["l10n_ec.txn.outbox"]}
        for key in ("K-1", "K-2"):
            item = by_key[key]
            self.assertEqual(item["status"], "duplicate")
            self.assertIs(item["created"], False)
            self.assertEqual(item["id"], row_ids[key])   # sin pérdida de datos

    def test_contract_loader_fail_closed(self):
        # El cargador falla honesto ante un camino inexistente.
        with self.assertRaises(tools.ToolError) as ctx:
            tools._load_outbox_contract("/no/existe/outbox_contract.py")
        self.assertIn("contrato outbox no disponible", str(ctx.exception))
        # Y la tool FALLA CERRADO: error de llamado completa, cero RPCs a
        # Odoo, cero filas — jamás omite la validación en silencio.
        fake = self._fake()
        saved = tools._OUTBOX_CONTRACT_PATH
        tools._OUTBOX_CONTRACT_PATH = "/no/existe/outbox_contract.py"
        try:
            res = tools.call_tool(fake, "enqueue_txns",
                                  {"txns": [self._txn("K-1")]})
        finally:
            tools._OUTBOX_CONTRACT_PATH = saved
        self.assertEqual(res["status"], "error")
        self.assertIn("contrato outbox no disponible", res["error"])
        self.assertEqual(fake.calls, [])
        self.assertEqual(fake.created, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
