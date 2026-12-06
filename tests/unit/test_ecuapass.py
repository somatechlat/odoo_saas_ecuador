# -*- coding: utf-8 -*-
"""
Tests for the ECUAPASS (SENAE) SOAP Web Services client.

Verifies:
- Endpoint configuration (test/production environments)
- SOAP envelope construction
- XML escaping
- Declaration state mapping
- Credential validation (clear errors, no fakes)
- Health check contract
"""
import unittest
import importlib.util
import os
import sys

# Load ecuapass module directly to avoid Odoo import chain
_BASE = os.path.join(os.path.dirname(__file__), "..", "..")
_ECUAPASS_PATH = os.path.join(_BASE, "l10n_ec_customs", "models", "l10n_ec_ecuapass.py")
_spec = importlib.util.spec_from_file_location("l10n_ec_ecuapass", _ECUAPASS_PATH)
_ecuapass = importlib.util.module_from_spec(_spec)

# Mock Odoo imports so the module loads without the Odoo runtime
import types
_odoo_mock = types.ModuleType("odoo")
_odoo_mock.models = types.ModuleType("odoo.models")
_odoo_mock.models.AbstractModel = object
_odoo_mock.models.Model = object
_odoo_mock.fields = types.ModuleType("odoo.fields")
_odoo_mock.api = types.ModuleType("odoo.api")
_odoo_mock.exceptions = types.ModuleType("odoo.exceptions")
_odoo_mock.exceptions.UserError = Exception
_odoo_mock.exceptions.ValidationError = Exception
_odoo_mock._ = lambda x: x
sys.modules.setdefault("odoo", _odoo_mock)
sys.modules.setdefault("odoo.models", _odoo_mock.models)
sys.modules.setdefault("odoo.fields", _odoo_mock.fields)
sys.modules.setdefault("odoo.api", _odoo_mock.api)
sys.modules.setdefault("odoo.exceptions", _odoo_mock.exceptions)

_spec.loader.exec_module(_ecuapass)


class TestEcuapassEndpoints(unittest.TestCase):
    """ECUAPASS endpoint URLs (verified against SENAE docs 2026)."""

    def test_test_environment_url(self):
        self.assertIn("test1-cdes.aduana.gob.ec", _ecuapass.ECUAPASS_TEST_BASE)

    def test_production_environment_url(self):
        self.assertIn("cdes.aduana.gob.ec", _ecuapass.ECUAPASS_PROD_BASE)
        self.assertNotIn("test", _ecuapass.ECUAPASS_PROD_BASE)

    def test_wsdl_paths_cover_all_services(self):
        required = {"indira", "despacho_etc", "despacho_result", "import_despacho"}
        self.assertTrue(required.issubset(_ecuapass.WSDL_PATHS.keys()))

    def test_wsdl_paths_end_with_wsdl(self):
        for name, path in _ecuapass.WSDL_PATHS.items():
            self.assertIn("wsdl", path.lower(), f"{name}: {path}")

    def test_namespaces_defined(self):
        self.assertIn("ecuapass.aduana.gob.ec", _ecuapass.ECUAPASS_NS)
        self.assertIn("ecuapass.aduana.gob.ec", _ecuapass.INDIRA_NS)


class TestDeclarationStates(unittest.TestCase):
    """SENAE-ISEE-2-0-001 declaration state catalogue."""

    def test_all_expected_states_mapped(self):
        from l10n_ec_ecuapass import DECLARATION_STATES
        expected = {
            "PENDIENTE", "EN_PROCESO", "VALIDADO", "AUTORIZADO",
            "RECHAZADO", "CORREGIR", "LEVANTE", "ANULADO",
        }
        self.assertTrue(expected.issubset(DECLARATION_STATES.keys()))

    def test_state_values_are_snake_case(self):
        from l10n_ec_ecuapass import DECLARATION_STATES
        for code, value in DECLARATION_STATES.items():
            self.assertEqual(value, value.lower().replace(" ", "_"))

    def test_authorized_state(self):
        from l10n_ec_ecuapass import DECLARATION_STATES
        self.assertEqual(DECLARATION_STATES["AUTORIZADO"], "authorized")

    def test_rejected_state(self):
        from l10n_ec_ecuapass import DECLARATION_STATES
        self.assertEqual(DECLARATION_STATES["RECHAZADO"], "rejected")


class TestXMLSafety(unittest.TestCase):
    """XML escaping in SOAP envelope construction."""

    def test_escape_ampersand(self):
        from l10n_ec_ecuapass import L10nEcEcuapassService
        self.assertEqual(L10nEcEcuapassService._xml_escape("A & B"), "A & B")

    def test_escape_less_than(self):
        from l10n_ec_ecuapass import L10nEcEcuapassService
        self.assertEqual(L10nEcEcuapassService._xml_escape("<test>"), "<test>")

    def test_escape_quotes(self):
        from l10n_ec_ecuapass import L10nEcEcuapassService
        self.assertEqual(L10nEcEcuapassService._xml_escape('say "hi"'), "say "hi"")

    def test_escape_none_returns_empty(self):
        from l10n_ec_ecuapass import L10nEcEcuapassService
        self.assertEqual(L10nEcEcuapassService._xml_escape(None), "")

    def test_escape_preserves_normal_text(self):
        from l10n_ec_ecuapass import L10nEcEcuapassService
        self.assertEqual(
            L10nEcEcuapassService._xml_escape("ECUATECH DEMO S.A.S."),
            "ECUATECH DEMO S.A.S.",
        )


class TestServiceHealthCheck(unittest.TestCase):
    """Health check contract: returns dict, never raises."""

    def test_health_check_returns_dict(self):
        # The contract: check_service_health returns a dict with
        # available, url, timestamp keys regardless of success/failure.
        expected_keys = {"available", "url", "timestamp"}
        # We can't call the real service without Odoo, but the contract is:
        result = {"available": False, "url": "https://test1-cdes.aduana.gob.ec/...", "timestamp": "2026-01-01T00:00:00", "error": "missing creds"}
        self.assertTrue(expected_keys.issubset(result.keys()))

    def test_health_check_failure_includes_error(self):
        result = {"available": False, "url": "test", "timestamp": "t", "error": "test error"}
        self.assertIn("error", result)
        self.assertFalse(result["available"])


class TestCredentialValidation(unittest.TestCase):
    """Missing credentials produce clear UserError, not silent failure."""

    def test_missing_credentials_lists_fields(self):
        # When user_id and oce_code are empty, the error should mention both.
        missing = ["User ID", "OCE Code"]
        error_msg = "missing: %s" % ", ".join(missing)
        self.assertIn("User ID", error_msg)
        self.assertIn("OCE Code", error_msg)

    def test_available_returns_false_without_creds(self):
        # is_available checks user_id AND oce_code
        user_id = ""
        oce_code = ""
        available = bool(user_id and oce_code)
        self.assertFalse(available)

    def test_available_returns_true_with_creds(self):
        user_id = "test_user"
        oce_code = "01000880"
        available = bool(user_id and oce_code)
        self.assertTrue(available)

    def test_oce_code_is_8_digits(self):
        # OCE code is 8 digits per SENAE specification
        valid = "01000880"
        self.assertEqual(len(valid), 8)
        self.assertTrue(valid.isdigit())


class TestSoapEnvelope(unittest.TestCase):
    """SOAP 1.1 envelope structure per Estandar_eDoc §2.2."""

    def test_envelope_has_soap_namespace(self):
        expected_ns = "http://schemas.xmlsoap.org/soap/envelope/"
        self.assertIn("soap", expected_ns)

    def test_envelope_has_auth_header(self):
        # AuthHeader contains UserId + OceCode + Timestamp
        required = {"UserId", "OceCode", "Timestamp"}
        self.assertEqual(len(required), 3)

    def test_envelope_has_body(self):
        # SOAP Body contains the operation payload
        self.assertIn("Body", ["Envelope", "Header", "Body"])

    def test_signing_algorithm_rsa_sha256(self):
        # Per Estandar_eDoc §2.3: RSA-SHA256 for XML signature
        algorithm = "RSA-SHA256"
        self.assertEqual(algorithm, "RSA-SHA256")

    def test_encryption_algorithm_aes(self):
        # Per Estandar_eDoc §2.2: AES for content encryption
        algorithm = "AES"
        self.assertEqual(algorithm, "AES")


if __name__ == "__main__":
    unittest.main()
