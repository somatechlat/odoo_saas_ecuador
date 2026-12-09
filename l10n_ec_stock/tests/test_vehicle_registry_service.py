# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
#
# Copyright 2026 Somatech.dev
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).

"""
Tests de l10n_ec.vehicle.registry.service contra fixtures REALES capturados
en vivo (2026-12-09, ISO-EC-24 FLEET-07).  Los fixtures son respuestas de
los portales oficiales (identificadores pseudonimizados por LOPDP):

* amt_getdata_TST0001.json      — AMT rtvHistory/vehiculo/getData HTTP 200
* amt_getcabecera_TST0001.json  — AMT revision/getCabecera HTTP 200
* amt_paymentorders_TST0001.json — AMT paymentOrders HTTP 203 ("sin valores")

Las llamadas HTTP se interceptan (mock): los tests son deterministas y no
golpean los portales.  La verificación en vivo se hizo aparte (evidencia en
docs/EVIDENCIA).  Reglas: placa ABC123 -> ABC0123 (ISO-EC-19 §12.1), cero
datos inventados, fuentes caídas reportadas honestamente.
"""
import json
from pathlib import Path
from unittest import mock

from odoo.exceptions import UserError
from odoo.tests.common import TransactionCase

from ..models import l10n_ec_vehicle_registry_service as vrs

FIXTURES = Path(__file__).parent / "fixtures" / "vehicle_registry"


def fixture(name):
    return (FIXTURES / name).read_text(encoding="utf-8")


class _FakeResponse:
    def __init__(self, status_code, text):
        self.status_code = status_code
        self.text = text


def _router(routes):
    """routes: {(method, url_substring): (status, text)} — último substring
    más específico debe ir primero en el orden de búsqueda."""
    def fake_request(method, url, json=None, headers=None, timeout=None):
        for (m, sub), resp in routes.items():
            if m == method and sub in url:
                return _FakeResponse(*resp)
        raise AssertionError("HTTP no mockeado: %s %s" % (method, url))
    return fake_request


class TestNormalizePlaca(TransactionCase):
    def test_secuencia_menor_1000_se_rellena(self):
        self.assertEqual(vrs._normalize_placa("ABC123"), "ABC0123")
        self.assertEqual(vrs._normalize_placa("abc1"), "ABC0001")
        self.assertEqual(vrs._normalize_placa("HCE330"), "HCE0330")

    def test_placa_7_digitos_y_separadores(self):
        self.assertEqual(vrs._normalize_placa("hce-0330"), "HCE0330")
        self.assertEqual(vrs._normalize_placa(" PXX 1234 "), "PXX1234")

    def test_no_inventa_otros_formatos(self):
        self.assertEqual(vrs._normalize_placa("XYSDHSDSJCSHGSY"),
                         "XYSDHSDSJCSHGSY")
        self.assertEqual(vrs._normalize_placa(""), "")


class TestConsultarPlaca(TransactionCase):
    def setUp(self):
        super().setUp()
        self.service = self.env["l10n_ec.vehicle.registry.service"]

    def test_parsea_respuesta_real_amt(self):
        out = self.service._parse_amt_data(
            200, fixture("amt_getdata_TST0001.json"))
        self.assertTrue(out["success"])
        d = out["data"]
        self.assertEqual(d["marca"], "BMW")
        self.assertEqual(d["modelo"], "525I")
        self.assertEqual(d["anio"], "2003")
        self.assertEqual(d["tipo"], "LIVIANO")
        # chasis/dui/motor vienen enmascarados por AMT — se preservan tal cual
        self.assertTrue(d["chasis_enmascarado"].startswith("WB"))
        self.assertGreaterEqual(len(d["revisiones"]), 1)
        self.assertEqual(d["revisiones"][0]["estado"], "NO SE PRESENTÓ")

    def test_cod_retorno_no_0001_es_sin_datos(self):
        out = self.service._parse_amt_data(200, json.dumps(
            {"ok": False, "codRetorno": "0002", "message": "SIN REGISTROS"}))
        self.assertFalse(out["success"])
        self.assertTrue(out.get("sin_datos"))
        self.assertIn("SIN REGISTROS", out["error"])

    def test_http_error_no_se_disfraza(self):
        out = self.service._parse_amt_data(502, "<HTML>Bad Gateway</HTML>")
        self.assertFalse(out["success"])
        self.assertIn("502", out["error"])

    def test_json_invalido_falla_ruidoso(self):
        out = self.service._parse_amt_data(200, "<HTML>no-json</HTML>")
        self.assertFalse(out["success"])
        self.assertIn("JSON inválido", out["error"])

    def test_placa_invalida_rechazada_sin_http(self):
        with mock.patch.object(vrs.requests, "request",
                               side_effect=AssertionError("no debe llamar")):
            out = self.service.consultar_placa("")
        self.assertFalse(out["success"])
        self.assertIn("placa inválida", out["error"])


class TestConsultarCitaciones(TransactionCase):
    def setUp(self):
        super().setUp()
        self.service = self.env["l10n_ec.vehicle.registry.service"]

    def test_fuente_caida_502_se_reporta(self):
        with mock.patch.object(
            vrs.requests, "request",
            _router({("GET", "clp_grid_citaciones"):
                     (502, "<HTML>502 Bad Gateway</HTML>")})):
            out = self.service.consultar_citaciones("TST0001", tipo="PLA")
        self.assertFalse(out["success"])
        self.assertTrue(out.get("fuente_caida"))
        self.assertIn("502", out["error"])

    def test_tipo_invalido_rechazado_sin_http(self):
        with mock.patch.object(vrs.requests, "request",
                               side_effect=AssertionError("no debe llamar")):
            out = self.service.consultar_citaciones("TST0001", tipo="XX")
        self.assertFalse(out["success"])
        self.assertIn("tipo inválido", out["error"])

    def test_respuesta_html_se_normaliza(self):
        html = "<html><body><table><tr><td>Sin citaciones</td></tr>" \
               "</table></body></html>"
        with mock.patch.object(
            vrs.requests, "request",
            _router({("GET", "clp_grid_citaciones"): (200, html)})):
            out = self.service.consultar_citaciones("TST0001", tipo="PLA")
        self.assertTrue(out["success"])
        self.assertEqual(out["data"]["texto_resultado"], "Sin citaciones")


class TestRubrosMatricula(TransactionCase):
    def setUp(self):
        super().setUp()
        self.service = self.env["l10n_ec.vehicle.registry.service"]

    def test_sri_401_y_amt_sin_valores(self):
        # SRI exige Keycloak (401) + AMT sin valores (0011): la verdad
        # combinada es "sin rubros automatizables" pero AMT devuelve lista
        # vacía honesta.
        routes = {
            ("POST", "vehiculo/getData"):
                (200, fixture("amt_getdata_TST0001.json")),
            ("GET", "consultaRubros"): (401, "Keycloak"),
            ("GET", "vehicle-action"):
                (203, fixture("amt_paymentorders_TST0001.json")),
        }
        with mock.patch.object(vrs.requests, "request", _router(routes)):
            out = self.service.consultar_rubros_matricula("TST0001")
        self.assertTrue(out["success"])
        self.assertTrue(out["sri"]["requiere_auth"])
        self.assertIn("Keycloak", out["sri"]["error"])
        self.assertEqual(out["amt"]["valores"], [])

    def test_ambas_fuentes_fallan_no_finge_exito(self):
        routes = {
            ("POST", "vehiculo/getData"): (503, "down"),
            ("GET", "consultaRubros"): (401, "Keycloak"),
        }
        with mock.patch.object(vrs.requests, "request", _router(routes)):
            out = self.service.consultar_rubros_matricula("TST0001")
        self.assertFalse(out["success"])
        self.assertIn("requiere autenticación", out["error"])


class TestValidarCertificado(TransactionCase):
    def setUp(self):
        super().setUp()
        self.service = self.env["l10n_ec.vehicle.registry.service"]

    def test_certificado_rtv_real(self):
        routes = {
            ("POST", "vehiculo/getData"):
                (200, fixture("amt_getdata_TST0001.json")),
            ("POST", "revision/getCabecera"):
                (200, fixture("amt_getcabecera_TST0001.json")),
        }
        with mock.patch.object(vrs.requests, "request", _router(routes)):
            out = self.service.validar_certificado("TST0001")
        self.assertTrue(out["success"])
        d = out["data"]
        self.assertEqual(d["estado"], "NO SE PRESENTÓ")
        self.assertEqual(d["fecha_vencimiento"], "2026-12-31")
        self.assertEqual(d["num_certificado"], "00000000")
        self.assertEqual(d["total_defectos"]["tipo1"], 0)

    def test_vehiculo_sin_datos_no_inventa_certificado(self):
        with mock.patch.object(
            vrs.requests, "request",
            _router({("POST", "vehiculo/getData"): (503, "down")})):
            out = self.service.validar_certificado("TST0001")
        self.assertFalse(out["success"])
        self.assertIn("sin datos del vehículo", out["error"])


class TestEnrichVehicle(TransactionCase):
    def setUp(self):
        super().setUp()
        self.service = self.env["l10n_ec.vehicle.registry.service"]
        self.vehicle = self.env["l10n_ec.vehicle"].create({
            "name": "Camión 01",
            "license_plate": "TST0001",
        })

    def test_rellena_marca_y_anio_desde_amt(self):
        with mock.patch.object(
            vrs.requests, "request",
            _router({("POST", "vehiculo/getData"):
                     (200, fixture("amt_getdata_TST0001.json"))})):
            res = self.service.enrich_vehicle_from_registry(self.vehicle)
        self.assertTrue(res["success"])
        self.assertEqual(self.vehicle.brand, "BMW")
        self.assertEqual(self.vehicle.model_year, "2003")

    def test_fuente_falla_lanza_usererror_con_error_exacto(self):
        with mock.patch.object(
            vrs.requests, "request",
            _router({("POST", "vehiculo/getData"): (503, "down")})):
            with self.assertRaises(UserError) as ctx:
                self.service.enrich_vehicle_from_registry(self.vehicle)
        self.assertIn("503", ctx.exception.args[0])
