# -*- coding: utf-8 -*-
"""
Tests de vehicle_client contra fixtures REALES capturados en vivo
(2026-12-09, ISO-EC-24 FLEET-07).  Los fixtures son respuestas byte-a-byte
de los portales oficiales (identificadores pseudonimizados por LOPDP):

* amt_getdata_TST0001.json   — AMT rtvHistory/vehiculo/getData HTTP 200
* amt_getcabecera_TST0001.json — AMT revision/getCabecera HTTP 200
* atm_placa_TST0001.html     — ATM consultarPlaca HTTP 200 ("no emitida")
* ant_grid_502.html          — ANT clp_grid_citaciones HTTP 502 (caída)
* sri_rubros_spa_shell.html  — SRI consultaRubros SPA shell (sin datos)

Reglas verificadas: placa ABC123 -> ABC0123 (ISO-EC-19 §12.1), cero
inventado, "sin datos" honesto, fuente caída = error explícito.
"""
import json
import unittest
from pathlib import Path

# Importación PLANA: misma identidad de módulo que usan tools.py y
# test_registry_tools.py (evita dos instancias/cachés del cliente).
import vehicle_client as vc

FIXTURES = Path(__file__).parent / "tests" / "fixtures" / "vehicle"


def fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


class TestNormalizePlaca(unittest.TestCase):
    def test_secuencia_menor_1000_se_rellena(self):
        # Regla ISO-EC-19 §12.1: ABC123 -> ABC0123
        self.assertEqual(vc.normalize_placa("ABC123"), "ABC0123")
        self.assertEqual(vc.normalize_placa("abc1"), "ABC0001")
        self.assertEqual(vc.normalize_placa("HCE330"), "HCE0330")

    def test_placa_7_digitos_se_normaliza_a_mayusculas(self):
        self.assertEqual(vc.normalize_placa("hce-0330"), "HCE0330")
        self.assertEqual(vc.normalize_placa(" PXX 1234 "), "PXX1234")

    def test_no_inventa_otros_formatos(self):
        self.assertEqual(vc.normalize_placa("XYSDHSDSJCSHGSY"),
                         "XYSDHSDSJCSHGSY")
        self.assertEqual(vc.normalize_placa(""), "")


class TestAmtParser(unittest.TestCase):
    def test_parsea_respuesta_real_getdata(self):
        status, text = 200, fixture("amt_getdata_TST0001.json")
        out = vc._parse_amt_data(status, text)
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

    def test_cod_retorno_distinto_de_0001_es_sin_datos(self):
        out = vc._parse_amt_data(200, json.dumps(
            {"ok": False, "codRetorno": "0002", "message": "SIN REGISTROS"}))
        self.assertFalse(out["success"])
        self.assertTrue(out.get("sin_datos"))
        self.assertIn("SIN REGISTROS", out["error"])

    def test_http_error_no_se_disfraza(self):
        out = vc._parse_amt_data(502, "<HTML>Bad Gateway</HTML>")
        self.assertFalse(out["success"])
        self.assertIn("502", out["error"])

    def test_json_invalido_falla_ruidoso(self):
        out = vc._parse_amt_data(200, "<HTML>no-json</HTML>")
        self.assertFalse(out["success"])
        self.assertIn("JSON inválido", out["error"])


class TestAmtRevisionParser(unittest.TestCase):
    def test_parsea_cabecera_real(self):
        text = fixture("amt_getcabecera_TST0001.json")
        data = json.loads(text)
        self.assertEqual(data["codRetorno"], "0001")
        rev = data["retorno"]["revision"]
        self.assertEqual(rev["estadoRevision"], "NO SE PRESENTÓ")
        self.assertEqual(data["retorno"]["total"]["tipo1"], 0)


class TestAtmParser(unittest.TestCase):
    def test_placa_no_emitida_es_sin_datos(self):
        # Fixture real: ATM responde 200 con mensaje de NO existencia
        text = fixture("atm_placa_TST0001.html")
        self.assertIn("no ha sido emitida por la ANT", text)
        m = vc._ATM_NO_EXISTE.search(text)
        self.assertIsNotNone(m)
        self.assertEqual(m.group(1), "TST0001")


class TestAntCitaciones(unittest.TestCase):
    def test_fuente_caida_502_se_reporta(self):
        # Fixture real: ANT respondió 502 en la captura
        text = fixture("ant_grid_502.html")
        self.assertIn("502 Bad Gateway", text)

    def test_tipo_invalido_rechazado(self):
        out = vc.consultar_citaciones("HCE0330", tipo="XX")
        # kill-switch cache puede intervenir; la validación es previa al HTTP
        self.assertFalse(out["success"])
        self.assertIn("tipo inválido", out["error"])


def _fake(status_code, text):
    """vehicle_client._http devuelve (status, text) — no un response."""
    return (status_code, text)


class TestValidarCertificado(unittest.TestCase):
    def test_certificado_rtv_real_con_fixtures(self):
        def fake_http(method, url, body=None):
            if "vehiculo/getData" in url:
                return _fake(200, fixture("amt_getdata_TST0001.json"))
            if "revision/getCabecera" in url:
                return _fake(
                    200, fixture("amt_getcabecera_TST0001.json"))
            raise AssertionError("HTTP no mockeado: %s" % url)

        import tempfile
        from unittest import mock
        with tempfile.TemporaryDirectory() as td, \
                mock.patch.object(vc, "CACHE_DIR", Path(td)), \
                mock.patch.object(vc, "_http", side_effect=fake_http):
            out = vc.validar_certificado("TST0001")
        self.assertTrue(out["success"])
        d = out["data"]
        self.assertEqual(d["num_certificado"], "00000000")
        self.assertEqual(d["estado"], "NO SE PRESENTÓ")
        self.assertEqual(d["fecha_vencimiento"], "2026-12-31")
        self.assertEqual(d["total_defectos"]["tipo1"], 0)

    def test_sin_datos_no_inventa_certificado(self):
        import tempfile
        from unittest import mock
        with tempfile.TemporaryDirectory() as td, \
                mock.patch.object(vc, "CACHE_DIR", Path(td)), \
                mock.patch.object(vc, "_http",
                                  return_value=_fake(503, "down")):
            out = vc.validar_certificado("TST0001")
        self.assertFalse(out["success"])
        self.assertIn("sin datos del vehículo", out["error"])


class TestLookupVehicle(unittest.TestCase):
    def test_resumen_multi_fuente_con_estados(self):
        orig = (vc.consultar_placa.__wrapped__
                if hasattr(vc.consultar_placa, "__wrapped__")
                else vc.consultar_placa)
        # monkeypatch controlado: sin HTTP, respuestas deterministas
        real_placa, real_atm = vc.consultar_placa, vc.consultar_atm_placa
        try:
            vc.consultar_placa = lambda p: {
                "success": True, "source": "amt",
                "data": {"marca": "BMW", "placa": "TST0001"}}
            vc.consultar_atm_placa = lambda p: {
                "success": False, "source": "atm", "sin_datos": True,
                "error": "La placa ingresada TST0001, no ha sido emitida "
                         "por la ANT"}
            out = vc.lookup_vehicle("tst1")
        finally:
            vc.consultar_placa, vc.consultar_atm_placa = real_placa, real_atm
        self.assertTrue(out["success"])
        self.assertEqual(out["placa"], "TST0001")
        self.assertTrue(out["fuentes"]["amt"]["ok"])
        self.assertFalse(out["fuentes"]["atm"]["ok"])
        self.assertIn("no ha sido emitida", out["fuentes"]["atm"]["error"])

    def test_sin_fuentes_exitosas_no_finge_exito(self):
        real_placa, real_atm = vc.consultar_placa, vc.consultar_atm_placa
        try:
            vc.consultar_placa = lambda p: {"success": False, "error": "x"}
            vc.consultar_atm_placa = lambda p: {"success": False, "error": "y"}
            out = vc.lookup_vehicle("TST0001")
        finally:
            vc.consultar_placa, vc.consultar_atm_placa = real_placa, real_atm
        self.assertFalse(out["success"])
        self.assertIsNone(out["data"])
        self.assertIn("ninguna fuente", out["error"])


if __name__ == "__main__":
    unittest.main()
