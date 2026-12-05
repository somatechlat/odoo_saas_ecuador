# -*- coding: utf-8 -*-
"""
``l10n_ec.sri.service.check_authorization`` debe extraer el
``numeroAutorizacion`` del WS de autorización: es el número legal del
comprobante (requisito del RIDE, Anexo 3 RDE) y se almacena en
``l10n_ec_sri_auth_number`` de los documentos.

El cliente SOAP se sustituye por un doble: estos tests NO usan red.
"""
import types
from unittest.mock import patch

from odoo.tests import common, tagged


@tagged("post_install", "-at_install")
class TestSriServiceAuthorizationNumber(common.TransactionCase):

    def _service(self, response):
        fake_client = types.SimpleNamespace(
            service=types.SimpleNamespace(
                autorizacionComprobante=lambda **kw: response
            )
        )
        service = self.env["l10n_ec.sri.service"]
        return service, patch.object(
            type(service), "_get_client", lambda self, url: fake_client
        )

    def test_authorization_number_is_extracted(self):
        auth_obj = types.SimpleNamespace(
            estado="AUTORIZADO",
            fechaAutorizacion="2026-12-04 21:59:10-05:00",
            comprobante="<factura/>",
            numeroAutorizacion="0412202601171348818500110010010000000038470116219",
            mensajes=None,
        )
        response = types.SimpleNamespace(
            autorizaciones=types.SimpleNamespace(autorizacion=[auth_obj])
        )
        service, client_patch = self._service(response)
        with client_patch:
            result = service.check_authorization("0" * 49, "1")
        self.assertEqual(result["status"], "AUTORIZADO")
        self.assertEqual(
            result["authorization_number"],
            "0412202601171348818500110010010000000038470116219",
        )
        self.assertEqual(result["date"], "2026-12-04 21:59:10-05:00")
        self.assertEqual(result["xml"], "<factura/>")

    def test_pending_without_authorization_record(self):
        response = types.SimpleNamespace(autorizaciones=None)
        service, client_patch = self._service(response)
        with client_patch:
            result = service.check_authorization("0" * 49, "1")
        self.assertEqual(result["status"], "PENDING")
        self.assertIsNone(result.get("authorization_number"))
