# -*- coding: utf-8 -*-
"""
Tests de las herramientas MCP de registro vehicular (lookup_plate,
lookup_fines, lookup_vehicle_taxes, verify_certificate).

Dos rutas verificadas:
* via 'odoo'  — despacha al servicio l10n_ec.vehicle.registry.service
  vía _odoo_call (fake client; se verifica EXACTAMENTE el model/method/args).
* via 'direct' — vehicle_client standalone (HTTP interceptado con los
  fixtures reales, sin red).

Regla re-verificada: jamás inventar datos — error honesto con el mensaje
exacto de la fuente cuando algo falla.
"""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from mcp_server import tools
# Importación PLANA (misma identidad de módulo que resuelve tools.py con
# su import perezoso `import vehicle_client`) — patchear la instancia del
# paquete mcp_server.vehicle_client NO intercepta al tools.
import vehicle_client as vc

FIXTURES = Path(__file__).parent / "tests" / "fixtures" / "vehicle"


def fixture(name):
    return (FIXTURES / name).read_text(encoding="utf-8")


class FakeOdoo:
    """Cliente mínimo: execute(model, method, args, kwargs) grabando calls."""

    def __init__(self, result=None):
        self.calls = []
        self.result = result if result is not None else {"success": True}

    def execute(self, model, method, args=None, kwargs=None):
        self.calls.append((model, method, args, kwargs))
        return self.result


def _fake(status_code, text):
    """vehicle_client._http devuelve (status, text) — no un response."""
    return (status_code, text)


class TestToolRegistry(unittest.TestCase):
    def test_cuatro_tools_registradas(self):
        names = {t["name"] for t in tools.list_tools()}
        for n in ("lookup_plate", "lookup_fines",
                  "lookup_vehicle_taxes", "verify_certificate"):
            self.assertIn(n, names)
            self.assertIn(n, tools._HANDLERS)


class TestLookupPlate(unittest.TestCase):
    def test_via_odoo_despacha_al_servicio(self):
        fake = FakeOdoo({"success": True,
                         "data": {"marca": "BMW", "placa": "TST0001"}})
        out = tools.tool_lookup_plate(fake, {"placa": "tst1"})
        self.assertEqual(out["status"], "ok")
        self.assertEqual(len(fake.calls), 1)
        model, method, args, _ = fake.calls[0]
        self.assertEqual(model, "l10n_ec.vehicle.registry.service")
        self.assertEqual(method, "consultar_placa")
        self.assertEqual(args, ["tst1"])

    def test_via_odoo_error_honesto_no_finge_exito(self):
        fake = FakeOdoo({"success": False,
                         "error": "AMT HTTP 503: down"})
        out = tools.tool_lookup_plate(fake, {"placa": "TST0001"})
        self.assertEqual(out["status"], "error")
        self.assertIn("503", out["lookup"]["error"])

    def test_via_direct_con_fixture_real(self):
        with tempfile.TemporaryDirectory() as td, \
                mock.patch.object(vc, "CACHE_DIR", Path(td)), \
                mock.patch.object(
                    vc, "_http",
                    return_value=_fake(
                        200, fixture("amt_getdata_TST0001.json"))):
            out = tools.tool_lookup_plate(None,
                                          {"placa": "TST0001", "via": "direct"})
        self.assertEqual(out["status"], "ok")
        self.assertEqual(out["lookup"]["data"]["marca"], "BMW")

    def test_sin_placa_rechaza(self):
        with self.assertRaises(tools.ToolError):
            tools.tool_lookup_plate(FakeOdoo(), {})

    def test_via_invalida_rechaza(self):
        with self.assertRaises(tools.ToolError):
            tools.tool_lookup_plate(FakeOdoo(),
                                    {"placa": "TST0001", "via": "smtp"})


class TestLookupFines(unittest.TestCase):
    def test_autodetecta_cedula(self):
        fake = FakeOdoo({"success": True, "data": {"texto_resultado": ""}})
        tools.tool_lookup_fines(fake, {"identificacion": "1713423422"})
        _, _, args, _ = fake.calls[0]
        self.assertEqual(args, ["1713423422", "CED"])

    def test_autodetecta_placa(self):
        fake = FakeOdoo({"success": True, "data": {"texto_resultado": ""}})
        tools.tool_lookup_fines(fake, {"identificacion": "HCE0330"})
        _, _, args, _ = fake.calls[0]
        self.assertEqual(args, ["HCE0330", "PLA"])

    def test_fuente_caida_reportada(self):
        fake = FakeOdoo({"success": False, "fuente_caida": True,
                         "error": "ANT HTTP 502 (fuente caída o bloqueada)"})
        out = tools.tool_lookup_fines(fake, {"identificacion": "HCE0330"})
        self.assertEqual(out["status"], "error")
        self.assertTrue(out["lookup"]["fuente_caida"])


class TestLookupVehicleTaxes(unittest.TestCase):
    def test_via_odoo_despacha(self):
        fake = FakeOdoo({"success": True, "sri": {"requiere_auth": True},
                         "amt": {"valores": []}})
        out = tools.tool_lookup_vehicle_taxes(fake, {"placa": "TST0001"})
        self.assertEqual(out["status"], "ok")
        model, method, args, _ = fake.calls[0]
        self.assertEqual(method, "consultar_rubros_matricula")
        self.assertEqual(args, ["TST0001"])

    def test_sin_placa_rechaza(self):
        with self.assertRaises(tools.ToolError):
            tools.tool_lookup_vehicle_taxes(FakeOdoo(), {})


class TestVerifyCertificate(unittest.TestCase):
    def test_via_odoo_despacha(self):
        fake = FakeOdoo({"success": True, "data": {
            "num_certificado": "00000000", "estado": "NO SE PRESENTÓ"}})
        out = tools.tool_verify_certificate(fake, {"placa": "TST0001"})
        self.assertEqual(out["status"], "ok")
        model, method, args, _ = fake.calls[0]
        self.assertEqual(method, "validar_certificado")
        self.assertEqual(args, ["TST0001"])

    def test_via_direct_con_fixtures_reales(self):
        def fake_http(method, url, body=None):
            if "vehiculo/getData" in url:
                return _fake(200, fixture("amt_getdata_TST0001.json"))
            if "revision/getCabecera" in url:
                return _fake(
                    200, fixture("amt_getcabecera_TST0001.json"))
            raise AssertionError("HTTP no mockeado: %s" % url)

        with tempfile.TemporaryDirectory() as td, \
                mock.patch.object(vc, "CACHE_DIR", Path(td)), \
                mock.patch.object(vc, "_http", side_effect=fake_http):
            out = tools.tool_verify_certificate(
                None, {"placa": "TST0001", "via": "direct"})
        self.assertEqual(out["status"], "ok")
        d = out["lookup"]["data"]
        self.assertEqual(d["num_certificado"], "00000000")
        self.assertEqual(d["estado"], "NO SE PRESENTÓ")
        self.assertEqual(d["total_defectos"]["tipo1"], 0)


class TestCallToolDispatch(unittest.TestCase):
    def test_call_tool_despacha_sin_cliente_a_via_direct(self):
        with tempfile.TemporaryDirectory() as td, \
                mock.patch.object(vc, "CACHE_DIR", Path(td)), \
                mock.patch.object(
                    vc, "_http",
                    return_value=_fake(
                        200, fixture("amt_getdata_TST0001.json"))):
            out = tools.call_tool(None, "lookup_plate",
                                  {"placa": "TST0001", "via": "direct"})
        self.assertEqual(out["status"], "ok")

    def test_call_tool_nombre_desconocido_no_explota(self):
        out = tools.call_tool(None, "lookup_ufo", {})
        self.assertEqual(out["status"], "error")
        self.assertIn("desconocida", out["error"])


if __name__ == "__main__":
    unittest.main()
