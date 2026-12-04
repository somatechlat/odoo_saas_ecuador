# -*- coding: utf-8 -*-
"""
SRI catalog / format / response helpers (PURE PYTHON - NO Odoo imports).

Ground truth: SRI "Ficha Técnica Comprobantes Electrónicos Esquema Off-line"
and the official schemas:

* ``factura_V2.1.0.xsd``
* ``ComprobanteRetencion_V2.0.0.xsd`` (comprobante de retención "versión
  ATS": bloque ``docsSustento``/``docSustento`` con ``impuestosDocSustento``
  y ``retenciones``).
* ``NotaCredito_V1.1.0.xsd`` / ``NotaDebito_V1.0.0.xsd`` (``numDocModificado``
  con patrón ``[0-9]{3}-[0-9]{3}-[0-9]{9}``).

This module is kept free of Odoo imports so the REAL implementation can be
unit-tested standalone (see ``l10n_ec_sri/tests/``).  Every helper raises
:class:`CatalogError` instead of fabricating data when a required value
cannot be produced.
"""

import re

# "environment" values used across the codebase: the company selection
# ("test"/"production") and the SRI digits ("1"/"2").
PRODUCTION_ENVIRONMENTS = ("2", "prod", "production")

# SRI tabla de identificación del sujeto (04 RUC, 05 cédula, 06 pasaporte,
# 07 consumidor final, 08 identificación del exterior).  The schemas
# restrict tipoIdentificacion* to the pattern [0][4-8].
IDENTIFIER_TYPE_CODES = {"ruc": "04", "cedula": "05", "pasaporte": "06"}

# Consumidor final RUC default (overridable through the system parameter
# "l10n_ec.consumidor_final_ruc").
CF_RUC_DEFAULT = "9999999999999"

# numDocModificado (Notas de Crédito/Débito): XXX-XXX-XXXXXXXXX.
_DOC_NUMBER_RE = re.compile(r"^([0-9]{3})-([0-9]{3})-([0-9]{1,9})$")
_ACCESS_KEY_RE = re.compile(r"^[0-9]{49}$")

# Document types that can be referenced as "documento sustento" by a
# Comprobante de Retención 2.0.0 (codDocSustento).
COD_DOC_SUSTENTO_MAP = {"01": "01", "03": "03", "04": "04", "05": "05"}

# Comprobante de Retención 2.0.0 <codigo> (patrón [126]{1}): 1 renta,
# 2 IVA, 6 ISD.
RETENTION_CODIGO_BY_TYPE = {"ir": "1", "iva": "2", "isd": "6"}


class CatalogError(ValueError):
    """A required SRI catalog/format value cannot be produced."""


def environment_digit(environment):
    """Ambiente SRI: '1' = pruebas (celcer), '2' = producción (cel)."""
    value = str(environment or "").strip().lower()
    return "2" if value in PRODUCTION_ENVIRONMENTS else "1"


def normalize_ruc(vat):
    """RUC de 13 dígitos sin separadores; ``CatalogError`` si no lo es."""
    digits = "".join(c for c in str(vat or "") if c.isdigit())
    if len(digits) != 13:
        raise CatalogError(
            "se requiere un RUC de 13 dígitos (se recibió %r)" % (vat,)
        )
    return digits


def normalize_identifier(vat):
    """Identificación del comprador/sujeto retenido sin separadores."""
    raw = str(vat or "").strip()
    digits = "".join(c for c in raw if c.isdigit())
    if digits and len(digits) == len(raw.replace("-", "").replace(" ", "")):
        return digits
    if not raw:
        raise CatalogError("el sujeto no tiene identificación configurada")
    return raw[:20]


def identifier_code(vat, identifier_type, cf_ruc=CF_RUC_DEFAULT):
    """
    Tipo de identificación SRI: RUC 04, cédula 05, pasaporte 06,
    consumidor final 07, exterior/otros 08.
    """
    digits = "".join(c for c in str(vat or "") if c.isdigit())
    cf_digits = "".join(c for c in str(cf_ruc or "") if c.isdigit())
    if digits and cf_digits and digits == cf_digits:
        return "07"

    id_type = str(identifier_type or "").strip().lower()
    if id_type in IDENTIFIER_TYPE_CODES:
        return IDENTIFIER_TYPE_CODES[id_type]
    if not id_type and digits:
        if len(digits) == 13:
            return "04"
        if len(digits) == 10:
            return "05"
    return "08"


def _field_digits(value, width, label):
    digits = "".join(c for c in str(value or "") if c.isdigit())
    if not digits or len(digits) > width:
        raise CatalogError(
            "el %s debe tener hasta %d dígitos (se recibió %r)"
            % (label, width, value)
        )
    return digits.zfill(width)


def format_doc_number(estab, pto_emision, sequential):
    """
    Número de comprobante ``XXX-XXX-XXXXXXXXX`` (patrón ``numDocModificado``
    de NotaCredito/NotaDebito).
    """
    estab = _field_digits(estab, 3, "establecimiento")
    pto = _field_digits(pto_emision, 3, "punto de emisión")
    seq = _field_digits(sequential, 9, "secuencial")
    return "%s-%s-%s" % (estab, pto, seq)


def parse_doc_number(reference):
    """
    ``(estab, ptoEmision, secuencial)`` desde una clave de acceso de 49
    dígitos (posiciones 24:27 / 27:30 / 30:39) o un número
    ``XXX-XXX-XXXXXXXXX``.  ``None`` si no puede resolverse.
    """
    raw = str(reference or "").strip()
    if _ACCESS_KEY_RE.match(raw):
        return raw[24:27], raw[27:30], raw[30:39]
    match = _DOC_NUMBER_RE.match(raw)
    if match:
        return match.group(1), match.group(2), match.group(3).zfill(9)
    return None


def num_doc_sustento(reference):
    """
    ``numDocSustento`` del Comprobante de Retención 2.0.0: 15 dígitos sin
    guiones (XSD ``[0-9]{15}``), derivado de la clave de acceso o del
    número ``XXX-XXX-XXXXXXXXX`` del documento de origen.
    """
    parts = parse_doc_number(reference)
    if not parts:
        raise CatalogError(
            "no se pudo determinar el número del documento sustento desde %r "
            "(se espera una clave de acceso de 49 dígitos o XXX-XXX-XXXXXXXXX)"
            % (reference,)
        )
    return "".join(parts)


def cod_doc_sustento(doc_type):
    """codDocSustento del documento de origen (01/03/04/05)."""
    code = str(doc_type or "").strip()
    if code not in COD_DOC_SUSTENTO_MAP:
        raise CatalogError(
            "tipo de documento sustento no soportado por el Comprobante de "
            "Retención 2.0.0: %r" % (doc_type,)
        )
    return COD_DOC_SUSTENTO_MAP[code]


def resolve_retention_code(candidates, expected_rate=None):
    """
    Resuelve ``(codigo, codigoRetencion, porcentajeRetener)`` de una línea
    de retención a partir de los códigos candidatos del catálogo.

    ``candidates``: iterable de dicts ``{code, type, rate, linked}`` donde
    ``linked`` marca el código al que apunta explícitamente el impuesto.

    El enlace explícito gana; sin enlace se exige coincidencia ÚNICA de
    tasa.  Ambigüedad o ausencia => :class:`CatalogError` (nunca se
    inventa un código).
    """
    rows = [dict(c) for c in candidates or []]
    if not rows:
        raise CatalogError(
            "no hay códigos de retención configurados (catálogo "
            "l10n_ec.retention.code vacío)"
        )

    linked = [c for c in rows if c.get("linked")]
    if len(linked) > 1:
        raise CatalogError(
            "el impuesto apunta a varios códigos de retención: %s"
            % sorted({str(c.get("code")) for c in linked})
        )

    if linked:
        chosen = linked[0]
    else:
        if expected_rate is None:
            raise CatalogError(
                "no se pudo determinar el código de retención: el impuesto no "
                "tiene código vinculado y no se indicó la tasa"
            )
        expected = float(expected_rate)
        matched = [
            c
            for c in rows
            if c.get("rate") is not None
            and abs(float(c["rate"]) - expected) < 0.005
        ]
        if not matched:
            raise CatalogError(
                "ningún código de retención del catálogo tiene tasa %s; "
                "vincule el código en el impuesto (campo 'Código de Retención "
                "SRI')" % (expected_rate,)
            )
        codes = sorted({str(c.get("code")) for c in matched})
        if len(matched) > 1:
            raise CatalogError(
                "códigos de retención ambiguos para la tasa %s: %s; vincule "
                "uno explícitamente en el impuesto"
                % (expected_rate, codes)
            )
        chosen = matched[0]

    tipo = str(chosen.get("type") or "").strip().lower()
    codigo = RETENTION_CODIGO_BY_TYPE.get(tipo)
    if not codigo:
        raise CatalogError("tipo de retención desconocido: %r" % (chosen.get("type"),))

    code = str(chosen.get("code") or "").strip()
    if not code or len(code) > 5:
        raise CatalogError("código de retención inválido: %r" % (chosen.get("code"),))

    rate = chosen.get("rate")
    if rate is None:
        raise CatalogError(
            "el código de retención %s no define porcentaje" % code
        )
    return {
        "codigo": codigo,
        "codigo_retencion": code,
        "porcentaje_retener": float(rate),
    }


def format_amount(value):
    """Importes monetarios (XSD decimalPositivo 14,2): ``'1234.56'``."""
    try:
        number = float(value or 0.0)
    except (TypeError, ValueError):
        raise CatalogError("importe no numérico: %r" % (value,))
    return "%.2f" % number


def format_rate(value):
    """
    Tarifas/porcentajes con ``totalDigits=3, fractionDigits=2``
    (ComprobanteRetencion 2.0.0: ``porcentajeRetener`` y ``tarifa``):
    máximo 3 cifras significativas y sin ceros a la derecha
    (``30``, ``1.75``, ``100``) — ver ejemplo de la Ficha Técnica
    ``<porcentajeRetener>30</porcentajeRetener>``.
    """
    try:
        number = float(value or 0.0)
    except (TypeError, ValueError):
        raise CatalogError("tasa no numérica: %r" % (value,))
    if number < 0:
        raise CatalogError("tasa negativa: %r" % (value,))
    text = ("%.2f" % number).rstrip("0").rstrip(".")
    digits = text.replace(".", "")
    if not digits or len(digits) > 3:
        raise CatalogError(
            "la tasa %r no cabe en totalDigits=3 del esquema SRI" % (value,)
        )
    return text or "0"


def is_clave_acceso_registrada(messages):
    """True si las respuestas contienen el error 43 ('clave de acceso
    registrada'): el comprobante YA está en el SRI y solo falta la
    autorización."""
    for msg in messages or []:
        text = str(msg)
        head = text.split(":", 1)[0].strip()
        if head.isdigit() and int(head) == 43:
            return True
        if "CLAVE DE ACCESO REGISTRADA" in text.upper():
            return True
    return False


def classify_reception(status, messages=None):
    """
    Normaliza la respuesta del WS RecepcionComprobantes a uno de:
    ``recibida``, ``registered`` (error 43: clave ya registrada; tratable
    como recibida para efectos de polling de autorización), ``devuelta``
    (rechazo con motivos) o ``error``.
    """
    state = str(status or "").strip().upper()
    msgs = [str(m) for m in (messages or [])]
    if state == "RECIBIDA":
        return {"state": "recibida", "messages": msgs}
    if state == "DEVUELTA":
        if is_clave_acceso_registrada(msgs):
            return {"state": "registered", "messages": msgs}
        return {"state": "devuelta", "messages": msgs}
    return {"state": "error", "messages": msgs}


def payment_info(invoice_date, due_date, amount):
    """
    Forma de pago (Tabla 24 SRI) a partir de las condiciones de pago:
    contado => ``01`` (sin utilización del sistema financiero); crédito
    (vencimiento posterior a la emisión) => ``20`` con ``plazo`` (días) y
    ``unidadTiempo`` ``dias``, como exige la Ficha Técnica para ventas a
    crédito.
    """
    try:
        total = float(amount or 0.0)
    except (TypeError, ValueError):
        raise CatalogError("importe de pago no numérico: %r" % (amount,))
    if invoice_date and due_date and due_date > invoice_date:
        days = (due_date - invoice_date).days
        return {
            "code": "20",
            "amount": total,
            "plazo": str(int(days)),
            "unidad_tiempo": "dias",
        }
    return {"code": "01", "amount": total}
