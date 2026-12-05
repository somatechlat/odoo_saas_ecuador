# -*- coding: utf-8 -*-
"""
Metadatos del certificado digital (evidencia en vivo, celcer 2026-12-04):

* ``action_validate`` debe poblar SIEMPRE las fechas de vigencia, también
  con ``cryptography`` < 42 (sin ``not_valid_*_utc``): con el atributo
  ``*_utc`` directo la extracción fallaba en silencio y el certificado
  quedaba "activo" sin vigencia validada;
* contraseña incorrecta → estado ``invalid`` + ``ValidationError``.
"""
import base64
import datetime
import os

from odoo.exceptions import ValidationError
from odoo.tests import common, tagged

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.x509.oid import NameOID


def _make_pkcs12(password=b"demo-pass"):
    """PKCS#12 de prueba generado en RUNTIME (nunca se commitea secreto)."""
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name(
        [
            x509.NameAttribute(NameOID.COUNTRY_NAME, "EC"),
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, "PRUEBA SA"),
            x509.NameAttribute(NameOID.COMMON_NAME, "CERTIFICADO PRUEBA VIGENCIA"),
        ]
    )
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(datetime.datetime(2026, 1, 1))
        .not_valid_after(datetime.datetime(2027, 1, 1))
        .sign(key, hashes.SHA256())
    )
    return pkcs12.serialize_key_and_certificates(
        b"demo", key, cert, None, serialization.BestAvailableEncryption(password)
    )


@tagged("post_install", "-at_install")
class TestCertificateMetadata(common.TransactionCase):

    def setUp(self):
        super().setUp()
        # Provide Fernet key for tests (exactly 32 bytes, urlsafe-base64)
        os.environ.setdefault(
            "ODOO_L10N_EC_SECRET_KEY",
            base64.urlsafe_b64encode(b"test-secret-key-for-certs-32byte").decode(),
        )

    def _make_cert(self, name, password):
        return self.env["l10n_ec.certificate"].create(
            {
                "name": name,
                "company_id": self.env.company.id,
                "content": base64.b64encode(_make_pkcs12()),
                "password": password,
            }
        )

    def test_validate_extracts_validity_dates(self):
        """Vigencia completa sin importar la versión de 'cryptography'."""
        cert = self._make_cert("Cert prueba vigencia", "demo-pass")
        cert.action_validate()
        self.assertEqual(cert.state, "active")
        self.assertEqual(cert.issue_date, datetime.date(2026, 1, 1))
        self.assertEqual(
            cert.expiration_date,
            datetime.date(2027, 1, 1),
            "expiration_date debe poblarse (fallback para cryptography < 42)",
        )
        self.assertTrue(cert.serial_number)
        self.assertIn("CERTIFICADO PRUEBA VIGENCIA", cert.subject_cn or "")

    def test_wrong_password_marks_invalid(self):
        cert = self._make_cert("Cert prueba clave mala", "clave-equivocada")
        # NOTA: NO usar assertRaises de Odoo aquí — BaseCase.assertRaises
        # envuelve el bloque en un savepoint que se revierte cuando la
        # excepción esperada se lanza (odoo/tests/common.py, _assertRaises),
        # lo que desharía el write de state que queremos verificar.
        # Captura manual = semántica real de producción (sonda 2026-12-05).
        caught = None
        try:
            cert.action_validate()
        except ValidationError as exc:
            caught = exc
        self.assertIsNotNone(caught, "contraseña incorrecta debe lanzar ValidationError")
        self.assertEqual(cert.state, "invalid")
