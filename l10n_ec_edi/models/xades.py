# -*- coding: utf-8 -*-
"""
XAdES-BES enveloped signature engine for SRI electronic vouchers.

PURE PYTHON (no Odoo imports) so the REAL signing implementation can be
unit-tested standalone (see ``l10n_ec_sri/tests/test_sri_signer.py``).

Ground truth: SRI "Ficha Técnica Comprobantes Electrónicos Esquema
Off-line" (Firma Digital), ETSI TS 101 903 (XAdES-BES) and XML-DSig core.

The produced signature is exactly the shape the SRI validates:

* ``ds:Signature`` enveloped (appended to the document root);
* ``ds:SignedInfo`` with exactly TWO ``ds:Reference`` entries:

  1. ``URI="#comprobante"`` for the document root (SRI Ficha Técnica: the
     root element carries ``id="comprobante"`` and the Reference MUST point
     at it — verified live against celcer.sri.gob.ec on 2026-12-04: an
     empty ``URI=""`` is rejected at authorization with
     "El nodo [comprobante] no se encuentra firmado"), with the
     ``enveloped-signature`` and canonical C14N transforms (and NO
     ``Type`` attribute);
  2. ``URI="#SignedProperties-..."`` with
     ``Type="http://uri.etsi.org/01903#SignedProperties"``;

* ``xades:QualifyingProperties`` with ``xades:SigningCertificate``
  (``xades:CertDigest``: SHA-1 over the certificate DER, plus
  ``xades:IssuerSerial``);
* ``xades:SigningTime`` in UTC (``...Z``);
* RSA-SHA1 signature over C14N(SignedInfo); SHA-1 digests.

SHA-1 / RSA-SHA1 are mandated by the SRI specification for XAdES-BES
comprobantes (this is NOT a free choice of this implementation).
"""

import base64
import datetime
import hashlib
import uuid

from lxml import etree

try:
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding
    from cryptography.hazmat.primitives.serialization import pkcs12
    from cryptography.x509.oid import NameOID
except ImportError:  # pragma: no cover - declared in external_dependencies
    x509 = None

DSIG_NS = "http://www.w3.org/2000/09/xmldsig#"
XADES_NS = "http://uri.etsi.org/01903/v1.3.2#"
C14N_ALGORITHM = "http://www.w3.org/TR/2001/REC-xml-c14n-20010315"
ENVELOPED_SIGNATURE = "http://www.w3.org/2000/09/xmldsig#enveloped-signature"
RSA_SHA1 = "http://www.w3.org/2000/09/xmldsig#rsa-sha1"
SHA1_DIGEST = "http://www.w3.org/2000/09/xmldsig#sha1"
SIGNED_PROPERTIES_TYPE = "http://uri.etsi.org/01903#SignedProperties"


class XadesError(ValueError):
    """The document cannot be signed (bad PKCS#12, bad XML...)."""


# RFC 2253 short names for the X509 issuer/subject attributes commonly
# found in SRI certificates.
_NAME_ATTRS = {}
if x509 is not None:
    _NAME_ATTRS = {
        NameOID.COMMON_NAME: "CN",
        NameOID.COUNTRY_NAME: "C",
        NameOID.LOCALITY_NAME: "L",
        NameOID.STATE_OR_PROVINCE_NAME: "ST",
        NameOID.ORGANIZATION_NAME: "O",
        NameOID.ORGANIZATIONAL_UNIT_NAME: "OU",
        NameOID.SERIAL_NUMBER: "serialNumber",
        NameOID.EMAIL_ADDRESS: "emailAddress",
        NameOID.DOMAIN_COMPONENT: "DC",
        NameOID.SURNAME: "SN",
        NameOID.GIVEN_NAME: "GN",
        NameOID.POSTAL_CODE: "postalCode",
        NameOID.STREET_ADDRESS: "street",
        NameOID.BUSINESS_CATEGORY: "businessCategory",
    }


def _decode_p12(p12_binary):
    """Accept raw PKCS#12 DER bytes or base64 (str/bytes) as Odoo's
    Binary fields return them.  Never guesses: invalid input raises."""
    if isinstance(p12_binary, str):
        data = base64.b64decode(p12_binary)
    elif isinstance(p12_binary, memoryview):
        data = bytes(p12_binary)
    elif isinstance(p12_binary, (bytes, bytearray)):
        data = bytes(p12_binary)
    else:
        raise XadesError("el contenedor PKCS#12 debe ser bytes o base64")

    if data[:1] == b"0":  # DER SEQUENCE (0x30): raw PKCS#12
        return data
    try:
        decoded = base64.b64decode(data)
    except Exception as exc:
        raise XadesError("contenedor PKCS#12 ilegible: %s" % exc)
    if decoded[:1] != b"0":
        raise XadesError("el contenido no es un contenedor PKCS#12 (DER)")
    return decoded


def load_pkcs12(p12_binary, password):
    """Returns ``(private_key, certificate)`` for the PKCS#12 container."""
    if x509 is None:  # pragma: no cover
        raise XadesError("la librería 'cryptography' no está instalada")
    data = _decode_p12(p12_binary)
    pwd = password.encode("utf-8") if isinstance(password, str) else (password or b"")
    try:
        key, cert, _extra = pkcs12.load_key_and_certificates(data, pwd)
    except Exception as exc:
        raise XadesError("PKCS#12 inválido o contraseña incorrecta: %s" % exc)
    if key is None or cert is None:
        raise XadesError(
            "el contenedor PKCS#12 no contiene llave privada y certificado"
        )
    return key, cert


def _escape_rdn(value):
    text = str(value)
    out = []
    for i, char in enumerate(text):
        if char in ',+"\\<>;=':
            out.append("\\" + char)
        elif char == "#" and i == 0:
            out.append("\\#")
        elif char == " " and (i == 0 or i == len(text) - 1):
            out.append("\\ ")
        else:
            out.append(char)
    return "".join(out)


def _render_name(name):
    """X500 name in RFC 2253 form (most specific RDN first)."""
    rdns = []
    for rdn in name.rdns:
        parts = []
        for attr in rdn:
            key = _NAME_ATTRS.get(attr.oid, attr.oid.dotted_string)
            parts.append("%s=%s" % (key, _escape_rdn(attr.value)))
        rdns.append("+".join(parts))
    return ",".join(reversed(rdns))


def _signing_time(value):
    if value is None:
        dt = datetime.datetime.now(datetime.timezone.utc)
    elif isinstance(value, datetime.datetime):
        dt = value
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
        dt = dt.astimezone(datetime.timezone.utc)
    else:
        raise XadesError("signing_time debe ser un datetime")
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def _digest_b64(data):
    return base64.b64encode(hashlib.sha1(data).digest()).decode("ascii")


def sign_xml(xml_content, p12_binary, p12_password, signing_time=None):
    """
    Return the XAdES-BES signed document as UTF-8 bytes.

    :param xml_content:   unsigned XML (bytes or str)
    :param p12_binary:    PKCS#12 container (raw bytes or base64)
    :param p12_password:  container password (str or bytes)
    :param signing_time:  optional datetime for xades:SigningTime (UTC)
    """
    private_key, certificate = load_pkcs12(p12_binary, p12_password)

    if isinstance(xml_content, str):
        xml_content = xml_content.encode("utf-8")
    try:
        parser = etree.XMLParser(
            remove_blank_text=False, resolve_entities=False, strip_cdata=False
        )
        doc = etree.fromstring(xml_content, parser)
    except etree.XMLSyntaxError as exc:
        raise XadesError("XML inválido: %s" % exc)

    def ds(tag):
        return "{%s}%s" % (DSIG_NS, tag)

    def xades(tag):
        return "{%s}%s" % (XADES_NS, tag)

    signature_id = "Signature-%s" % uuid.uuid4().hex
    ref_doc_id = "Reference-%s" % uuid.uuid4().hex
    ref_props_id = "Reference-%s" % uuid.uuid4().hex
    props_id = "SignedProperties-%s" % uuid.uuid4().hex

    # SRI Ficha Técnica: la Reference del documento debe apuntar al nodo
    # raíz id="comprobante" (URI="#comprobante").  Con URI="" el SRI
    # rechaza en autorización con "El nodo [comprobante] no se encuentra
    # firmado" (evidencia en vivo, celcer.sri.gob.ec, 2026-12-04).
    root_id = doc.get("id") or doc.get("Id")
    if not root_id:
        raise XadesError(
            "el nodo raíz del comprobante debe tener el atributo "
            "id=\"comprobante\" (Ficha Técnica SRI): sin él la firma no "
            "puede referenciar al nodo comprobante"
        )

    signature = etree.Element(ds("Signature"), nsmap={"ds": DSIG_NS})
    signature.set("Id", signature_id)

    signed_info = etree.SubElement(signature, ds("SignedInfo"))
    canon = etree.SubElement(signed_info, ds("CanonicalizationMethod"))
    canon.set("Algorithm", C14N_ALGORITHM)
    sig_method = etree.SubElement(signed_info, ds("SignatureMethod"))
    sig_method.set("Algorithm", RSA_SHA1)

    # Reference 1: the document (enveloped signature).  SRI exige que
    # apunte al nodo raíz del comprobante.
    ref_doc = etree.SubElement(signed_info, ds("Reference"))
    ref_doc.set("Id", ref_doc_id)
    ref_doc.set("URI", "#%s" % root_id)
    transforms = etree.SubElement(ref_doc, ds("Transforms"))
    trans_env = etree.SubElement(transforms, ds("Transform"))
    trans_env.set("Algorithm", ENVELOPED_SIGNATURE)
    trans_c14n = etree.SubElement(transforms, ds("Transform"))
    trans_c14n.set("Algorithm", C14N_ALGORITHM)
    digest_method1 = etree.SubElement(ref_doc, ds("DigestMethod"))
    digest_method1.set("Algorithm", SHA1_DIGEST)
    digest_value1 = etree.SubElement(ref_doc, ds("DigestValue"))

    # Reference 2: the XAdES SignedProperties.
    ref_props = etree.SubElement(signed_info, ds("Reference"))
    ref_props.set("Id", ref_props_id)
    ref_props.set("Type", SIGNED_PROPERTIES_TYPE)
    ref_props.set("URI", "#%s" % props_id)
    transforms2 = etree.SubElement(ref_props, ds("Transforms"))
    trans_c14n2 = etree.SubElement(transforms2, ds("Transform"))
    trans_c14n2.set("Algorithm", C14N_ALGORITHM)
    digest_method2 = etree.SubElement(ref_props, ds("DigestMethod"))
    digest_method2.set("Algorithm", SHA1_DIGEST)
    digest_value2 = etree.SubElement(ref_props, ds("DigestValue"))

    signature_value = etree.SubElement(signature, ds("SignatureValue"))
    signature_value.set("Id", "SignatureValue-%s" % uuid.uuid4().hex)

    key_info = etree.SubElement(signature, ds("KeyInfo"))
    key_info.set("Id", "KeyInfo-%s" % uuid.uuid4().hex)
    x509_data = etree.SubElement(key_info, ds("X509Data"))
    x509_cert = etree.SubElement(x509_data, ds("X509Certificate"))
    cert_der = certificate.public_bytes(serialization.Encoding.DER)
    x509_cert.text = base64.b64encode(cert_der).decode("ascii")

    # xades:QualifyingProperties / SignedProperties
    obj = etree.SubElement(signature, ds("Object"))
    qualifying = etree.SubElement(
        obj, xades("QualifyingProperties"), nsmap={"xades": XADES_NS}
    )
    qualifying.set("Target", "#%s" % signature_id)

    signed_props = etree.SubElement(qualifying, xades("SignedProperties"))
    signed_props.set("Id", props_id)

    signed_sig_props = etree.SubElement(
        signed_props, xades("SignedSignatureProperties")
    )
    signing_time_el = etree.SubElement(signed_sig_props, xades("SigningTime"))
    signing_time_el.text = _signing_time(signing_time)

    signing_cert = etree.SubElement(signed_sig_props, xades("SigningCertificate"))
    cert_el = etree.SubElement(signing_cert, xades("Cert"))
    cert_digest = etree.SubElement(cert_el, xades("CertDigest"))
    cert_digest_method = etree.SubElement(cert_digest, ds("DigestMethod"))
    cert_digest_method.set("Algorithm", SHA1_DIGEST)
    cert_digest_value = etree.SubElement(cert_digest, ds("DigestValue"))
    cert_digest_value.text = base64.b64encode(
        hashlib.sha1(cert_der).digest()
    ).decode("ascii")
    issuer_serial = etree.SubElement(cert_el, xades("IssuerSerial"))
    issuer_name = etree.SubElement(issuer_serial, ds("X509IssuerName"))
    issuer_name.text = _render_name(certificate.issuer)
    serial_number = etree.SubElement(issuer_serial, ds("X509SerialNumber"))
    serial_number.text = str(certificate.serial_number)

    signed_data_obj_props = etree.SubElement(
        signed_props, xades("SignedDataObjectProperties")
    )
    data_obj_format = etree.SubElement(
        signed_data_obj_props, xades("DataObjectFormat")
    )
    data_obj_format.set("ObjectReference", "#%s" % ref_doc_id)
    mime_type = etree.SubElement(data_obj_format, xades("MimeType"))
    mime_type.text = "text/xml"

    # ---- Digests ------------------------------------------------------
    # Insert first so the SignedProperties digest is computed with exactly
    # the in-scope namespace nodes a verifier will canonicalize.
    doc.append(signature)

    digest_value2.text = _digest_b64(
        etree.tostring(
            signed_props, method="c14n", exclusive=False, with_comments=False
        )
    )

    # Document digest: the enveloped-signature transform removes the
    # ds:Signature subtree, so hash the document without it.
    doc.remove(signature)
    digest_value1.text = _digest_b64(
        etree.tostring(doc, method="c14n", exclusive=False, with_comments=False)
    )
    doc.append(signature)

    # RSA-SHA1 over C14N(SignedInfo) with both digests in place.
    signature_value.text = base64.b64encode(
        private_key.sign(
            etree.tostring(
                signed_info, method="c14n", exclusive=False, with_comments=False
            ),
            padding.PKCS1v15(),
            hashes.SHA1(),
        )
    ).decode("ascii")

    return etree.tostring(
        doc, xml_declaration=True, encoding="UTF-8", standalone="yes"
    )
