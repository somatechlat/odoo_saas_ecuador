# -*- coding: utf-8 -*-
"""
Standalone tests: XAdES-BES signing engine
===========================================

These tests load the REAL implementation module
``l10n_ec_edi/models/xades.py`` via importlib and verify the produced
signature against the SRI Ficha Técnica / ETSI TS 101 903 (XAdES-BES):

* enveloped ``ds:Signature`` with exactly TWO ``ds:Reference`` entries
  (``URI="#comprobante"`` pointing at the root ``id="comprobante"``
  without Type + SignedProperties reference with
  ``Type="http://uri.etsi.org/01903#SignedProperties"``);
* ``xades:SigningCertificate`` (CertDigest SHA-1 over DER + IssuerSerial);
* RSA-SHA1 over C14N(SignedInfo); SHA-1 digests; SigningTime UTC.

The PKCS#12 container is generated at RUNTIME (self-signed, throwaway):
nothing is committed.  Tests run OUTSIDE Odoo::

    python3 l10n_ec_sri/tests/test_sri_signer.py
"""
import base64
import datetime
import hashlib
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _load(name, *parts):
    path = ROOT.joinpath(*parts)
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


xades = _load("l10n_ec_xades", "l10n_ec_edi", "models", "xades.py")

from lxml import etree  # noqa: E402

from cryptography import x509  # noqa: E402
from cryptography.hazmat.primitives import hashes, serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import rsa  # noqa: E402
from cryptography.hazmat.primitives.serialization import pkcs12  # noqa: E402
from cryptography.x509.oid import NameOID  # noqa: E402

DSIG_NS = "http://www.w3.org/2000/09/xmldsig#"
XADES_NS = "http://uri.etsi.org/01903/v1.3.2#"

SAMPLE_XML = (
    '<?xml version="1.0" encoding="UTF-8"?>'
    '<factura id="comprobante" version="2.1.0">'
    "<infoTributaria>"
    "<ambiente>1</ambiente><tipoEmision>1</tipoEmision>"
    "<razonSocial>DEMO SA</razonSocial><ruc>1792088887001</ruc>"
    "<claveAcceso>2101202501179208888700120010010000000011234567813</claveAcceso>"
    "<codDoc>01</codDoc><estab>001</estab><ptoEmi>001</ptoEmi>"
    "<secuencial>000000001</secuencial><dirMatriz>Av. Siempre Viva</dirMatriz>"
    "</infoTributaria>"
    "</factura>"
).encode("utf-8")


def _make_pkcs12(password=b"demo-pass"):
    """Self-signed throwaway certificate + PKCS#12, generated at runtime."""
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name(
        [
            x509.NameAttribute(NameOID.COUNTRY_NAME, "EC"),
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, "DEMO SA"),
            x509.NameAttribute(NameOID.COMMON_NAME, "DEMO CERTIFICADO DE PRUEBA"),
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
    p12 = pkcs12.serialize_key_and_certificates(
        b"demo", key, cert, None, serialization.BestAvailableEncryption(password)
    )
    return p12, cert


# Odoo's test base class when the odoo runtime is importable (container /
# odoo shell); plain unittest.TestCase for standalone `python3` runs.  See
# the "Odoo --test-enable integration" block at the bottom.
try:
    from odoo.tests.common import BaseCase as _TestCaseBase
except ImportError:  # no odoo on sys.path (host / standalone runs)
    _TestCaseBase = unittest.TestCase


class TestXadesBES(_TestCaseBase):
    @classmethod
    def setUpClass(cls):
        cls.password = b"demo-pass"
        cls.p12, cls.cert = _make_pkcs12(cls.password)
        cls.cert_der = cls.cert.public_bytes(serialization.Encoding.DER)

    def _sign(self, xml=SAMPLE_XML, password=None, **kw):
        return xades.sign_xml(
            xml, self.p12, self.password if password is None else password, **kw
        )

    def _parse(self, signed_bytes):
        return etree.fromstring(signed_bytes)

    # -- API contract --------------------------------------------
    def test_01_sign_xml_stable_api_returns_bytes(self):
        """sign_xml(xml_content_bytes, p12_binary, p12_password) -> bytes."""
        signed = self._sign()
        self.assertIsInstance(signed, bytes)
        self.assertTrue(signed.startswith(b"<?xml"))

    def test_02_load_pkcs12_accepts_raw_and_base64(self):
        """Odoo Binary fields return base64 (str or bytes): all forms load."""
        for form in (
            self.p12,  # raw DER bytes
            base64.b64encode(self.p12),  # base64 bytes
            base64.b64encode(self.p12).decode("ascii"),  # base64 str
        ):
            key, cert = xades.load_pkcs12(form, self.password)
            self.assertIsNotNone(key)
            self.assertEqual(
                cert.public_bytes(serialization.Encoding.DER), self.cert_der
            )

    def test_03_load_pkcs12_wrong_password_raises(self):
        with self.assertRaises(xades.XadesError):
            xades.load_pkcs12(self.p12, b"wrong")

    def test_04_load_pkcs12_garbage_raises(self):
        with self.assertRaises(xades.XadesError):
            xades.load_pkcs12(b"this is not a pkcs12 container", b"")

    # -- XAdES-BES structure -------------------------------------
    def test_10_signature_enveloped_with_two_references(self):
        doc = self._parse(self._sign())
        signature = doc.find("{%s}Signature" % DSIG_NS)
        self.assertIsNotNone(signature, "ds:Signature missing")
        self.assertIs(doc[-1], signature, "signature must be appended to root")

        signed_info = signature.find("{%s}SignedInfo" % DSIG_NS)
        refs = signed_info.findall("{%s}Reference" % DSIG_NS)
        self.assertEqual(len(refs), 2, "XAdES-BES requires exactly 2 references")

        # Reference 1: the document root (enveloped), no Type attribute.
        # SRI exige URI="#comprobante": con URI="" el SRI responde
        # "El nodo [comprobante] no se encuentra firmado" al autorizar
        # (evidencia en vivo, celcer.sri.gob.ec, 2026-12-04).
        self.assertEqual(doc.get("id"), "comprobante")
        self.assertEqual(refs[0].get("URI"), "#comprobante")
        self.assertIsNone(refs[0].get("Type"))
        algs = [t.get("Algorithm") for t in refs[0].find("{%s}Transforms" % DSIG_NS)]
        self.assertIn(xades.ENVELOPED_SIGNATURE, algs)
        self.assertIn(xades.C14N_ALGORITHM, algs)

        # Reference 2: the SignedProperties.
        self.assertEqual(
            refs[1].get("Type"), "http://uri.etsi.org/01903#SignedProperties"
        )
        self.assertTrue(refs[1].get("URI", "").startswith("#SignedProperties-"))

    def test_11_signature_value_verifies_over_c14n_signed_info(self):
        doc = self._parse(self._sign())
        signature = doc.find("{%s}Signature" % DSIG_NS)
        signed_info = signature.find("{%s}SignedInfo" % DSIG_NS)
        signature_value = signature.find("{%s}SignatureValue" % DSIG_NS)

        from cryptography.hazmat.primitives.asymmetric import padding

        self.cert.public_key().verify(
            base64.b64decode(signature_value.text),
            etree.tostring(signed_info, method="c14n", exclusive=False),
            padding.PKCS1v15(),
            hashes.SHA1(),
        )

    def test_12_document_digest_is_enveloped_hash(self):
        """DigestValue[0] = SHA-1 of C14N(document WITHOUT the signature)."""
        doc = self._parse(self._sign())
        signature = doc.find("{%s}Signature" % DSIG_NS)
        refs = signature.findall("{%s}SignedInfo/{%s}Reference" % (DSIG_NS, DSIG_NS))

        doc.remove(signature)
        expected = base64.b64encode(
            hashlib.sha1(
                etree.tostring(doc, method="c14n", exclusive=False)
            ).digest()
        ).decode("ascii")
        doc.append(signature)

        self.assertEqual(refs[0].findtext("{%s}DigestValue" % DSIG_NS), expected)

    def test_13_signed_properties_digest(self):
        """DigestValue[1] = SHA-1 of C14N(xades:SignedProperties)."""
        doc = self._parse(self._sign())
        signature = doc.find("{%s}Signature" % DSIG_NS)
        refs = signature.findall("{%s}SignedInfo/{%s}Reference" % (DSIG_NS, DSIG_NS))
        props = signature.find(
            "{%s}Object/{%s}QualifyingProperties/{%s}SignedProperties"
            % (DSIG_NS, XADES_NS, XADES_NS)
        )
        self.assertIsNotNone(props)
        self.assertEqual(
            refs[1].get("URI"), "#%s" % props.get("Id"),
            "Reference 2 must point at the SignedProperties Id",
        )
        expected = base64.b64encode(
            hashlib.sha1(
                etree.tostring(props, method="c14n", exclusive=False)
            ).digest()
        ).decode("ascii")
        self.assertEqual(refs[1].findtext("{%s}DigestValue" % DSIG_NS), expected)

    def test_14_signing_certificate_cert_digest_and_issuer_serial(self):
        doc = self._parse(self._sign())
        cert_el = doc.find(
            "{%s}Signature/{%s}Object/{%s}QualifyingProperties/"
            "{%s}SignedProperties/{%s}SignedSignatureProperties/"
            "{%s}SigningCertificate/{%s}Cert"
            % (
                DSIG_NS,
                DSIG_NS,
                XADES_NS,
                XADES_NS,
                XADES_NS,
                XADES_NS,
                XADES_NS,
            )
        )
        self.assertIsNotNone(cert_el, "xades:SigningCertificate/xades:Cert missing")

        digest = cert_el.find(
            "{%s}CertDigest/{%s}DigestValue" % (XADES_NS, DSIG_NS)
        )
        expected = base64.b64encode(
            hashlib.sha1(self.cert_der).digest()
        ).decode("ascii")
        self.assertEqual(digest.text, expected)

        serial = cert_el.find(
            "{%s}IssuerSerial/{%s}X509SerialNumber" % (XADES_NS, DSIG_NS)
        )
        self.assertEqual(serial.text, str(self.cert.serial_number))

        issuer = cert_el.find(
            "{%s}IssuerSerial/{%s}X509IssuerName" % (XADES_NS, DSIG_NS)
        )
        self.assertIn("CN=DEMO CERTIFICADO DE PRUEBA", issuer.text)
        self.assertIn("O=DEMO SA", issuer.text)

    def test_15_signing_time_utc(self):
        when = datetime.datetime(2026, 1, 15, 10, 30, 0)
        doc = self._parse(self._sign(signing_time=when))
        value = doc.findtext(
            "{%s}Signature/{%s}Object/{%s}QualifyingProperties/"
            "{%s}SignedProperties/{%s}SignedSignatureProperties/"
            "{%s}SigningTime"
            % (DSIG_NS, DSIG_NS, XADES_NS, XADES_NS, XADES_NS, XADES_NS)
        )
        self.assertEqual(value, "2026-01-15T10:30:00Z")

    def test_16_data_object_format_text_xml(self):
        doc = self._parse(self._sign())
        mime = doc.findtext(
            "{%s}Signature/{%s}Object/{%s}QualifyingProperties/"
            "{%s}SignedProperties/{%s}SignedDataObjectProperties/"
            "{%s}DataObjectFormat/{%s}MimeType"
            % (
                DSIG_NS,
                DSIG_NS,
                XADES_NS,
                XADES_NS,
                XADES_NS,
                XADES_NS,
                XADES_NS,
            )
        )
        self.assertEqual(mime, "text/xml")

    def test_17_bad_xml_raises(self):
        with self.assertRaises(xades.XadesError):
            self._sign(xml=b"<factura><unclosed>")

    def test_18_root_id_required_for_document_reference(self):
        """Sin id en la raíz no puede existir Reference="#comprobante"."""
        bad = SAMPLE_XML.replace(b' id="comprobante"', b"")
        with self.assertRaises(xades.XadesError):
            self._sign(xml=bad)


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
    "l10n_ec_sri",
    TestXadesBES,
)


if __name__ == "__main__":
    unittest.main(verbosity=2)
