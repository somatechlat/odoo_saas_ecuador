# -*- coding: utf-8 -*-
"""Laid-out bank payment files (pago masivo) — pure python, stdlib only.

Compartido por ``l10n_ec_banking_formats/models/payment_batch.py`` y las
pruebas unitarias independientes (mismo patrón que
``l10n_ec_hr_payroll/models/l10n_ec_payroll_calc.py`` y
``l10n_ec_loans/models/loan_deduction_caps.py``).

Estructura del archivo de pago masivo (convenios bancarios de pago
masivo) — INVARIANTE, aplica a todos los bancos:

* **Registro H** (cabecera): tipo de registro, RUC de la empresa (13
  dígitos), cuenta de débito, fecha AAAAMMDD, identificador del lote.
* **Registro D** (detalle, uno por pago): tipo de identificación
  (``04`` RUC, ``05`` cédula, ``06`` pasaporte — códigos del SPI/SRI),
  identificación, cuenta del beneficiario, código SPI del banco,
  monto en CENTAVOS ENTEROS y concepto.
* **Registro T** (control): tipo de registro, número de líneas y monto
  total de control (suma de los centavos de los registros D).

Las LONGITUDES de cada campo son configuración por banco
(``BANK_LAYOUTS``) y deben ajustarse al convenio firmado con cada
banco; la estructura H/D/T, los tipos de identificación y los montos en
centavos enteros no varían.

Validación de identificaciones: cédula mod-10 / RUC mod-11 delegada a
los validadores existentes de
``l10n_ec_sut/wizard/sut_utilidades_calc.py`` (una sola implementación
del algoritmo en el repositorio; este módulo no duplica la matemática).
"""
import csv
import io
from datetime import date, datetime

try:  # Odoo runtime
    from odoo.addons.l10n_ec_sut.wizard.sut_utilidades_calc import (
        is_cedula,
        is_ruc,
    )
except ImportError:  # standalone (pruebas / herramientas): mismo patrón que
    # l10n_ec_loans/models/loan_deduction_caps.py
    from sut_utilidades_calc import is_cedula, is_ruc


# -------------------------------------------------------------------------
# Identificación del beneficiario (SRI / SPI)
# -------------------------------------------------------------------------
ID_TYPE_RUC = "04"
ID_TYPE_CEDULA = "05"
ID_TYPE_PASSPORT = "06"

_ID_TYPE_CODES = {
    "ruc": ID_TYPE_RUC,
    "cedula": ID_TYPE_CEDULA,
    "pasaporte": ID_TYPE_PASSPORT,
}


def is_passport(value):
    """Pasaporte: 6-20 caracteres alfanuméricos con al menos una letra."""
    text = str(value or "").strip()
    if not (6 <= len(text) <= 20):
        return False
    if not text.isalnum():
        return False
    return any(ch.isalpha() for ch in text)


def classify_identification(value):
    """``'ruc'`` / ``'cedula'`` / ``'pasaporte'`` / ``None`` (inválida).

    Cédula: 10 dígitos con dígito verificador mod-10.  RUC: 13 dígitos
    con dígito verificador mod-11.  Identificadores basura como "123"
    NO clasifican.
    """
    text = "".join(ch for ch in str(value or "").strip() if not ch.isspace())
    if not text:
        return None
    if is_ruc(text):
        return "ruc"
    if is_cedula(text):
        return "cedula"
    if is_passport(text):
        return "pasaporte"
    return None


def id_type_code(value):
    """Código SPI/SRI del tipo de identificación: 04 RUC, 05 cédula,
    06 pasaporte.  ``ValueError`` si la identificación no es válida."""
    kind = classify_identification(value)
    if kind is None:
        raise ValueError(
            "Identificación inválida: %r (cédula mod-10 / RUC mod-11 / "
            "pasaporte)." % (value,)
        )
    return _ID_TYPE_CODES[kind]


# -------------------------------------------------------------------------
# Layout posiciones fijas (definición de datos por banco)
# -------------------------------------------------------------------------
# Cada campo se define como (nombre, tipo, ancho):
#   "text"   — texto libre: espacios a la derecha, truncado al ancho
#   "digits" — solo dígitos: ceros a la izquierda
#   "amount" — monto en centavos enteros (1500.00 -> 000000000150000)
#   "count"  — entero con ceros a la izquierda
#   "date"   — AAAAMMDD
DEFAULT_LAYOUT = {
    "header": (
        ("record_type", "text", 1),
        ("company_ruc", "digits", 13),
        ("debit_account", "digits", 17),
        ("date", "date", 8),
        ("batch_id", "text", 10),
    ),
    "detail": (
        ("record_type", "text", 1),
        ("id_type", "text", 2),
        ("id_number", "text", 13),
        ("account", "digits", 17),
        ("bank_spi_code", "text", 4),
        ("amount", "amount", 15),
        ("concept", "text", 40),
    ),
    "trailer": (
        ("record_type", "text", 1),
        ("line_count", "count", 6),
        ("total_amount", "amount", 15),
    ),
}


def _variant(base, **width_overrides):
    """Variante de layout: copia de ``base`` con anchos sustituidos.

    ``width_overrides``: nombre de registro -> {nombre de campo: ancho}.
    """
    layout = {}
    for record, spec in base.items():
        overrides = width_overrides.get(record, {})
        layout[record] = tuple(
            (name, kind, overrides.get(name, width))
            for (name, kind, width) in spec
        )
    return layout


# Layouts por banco (clave = bank_code de l10n_ec.bank.format).  Los
# anchos por banco son CONFIGURACIÓN del convenio firmado; la estructura
# H/D/T es común.  Bancos sin variante usan DEFAULT_LAYOUT.
BANK_LAYOUTS = {
    "PICH": _variant(DEFAULT_LAYOUT, detail={"concept": 60}),
    "GUAY": _variant(DEFAULT_LAYOUT, detail={"concept": 40}),
    "PROD": _variant(DEFAULT_LAYOUT, detail={"concept": 30}),
    "PACI": _variant(DEFAULT_LAYOUT, detail={"concept": 60}),
    "BINT": _variant(DEFAULT_LAYOUT, detail={"concept": 40}),
    "COOP": _variant(DEFAULT_LAYOUT, detail={"concept": 40}),
}


def get_layout(bank_code):
    """Layout del banco; ``DEFAULT_LAYOUT`` para bancos sin variante."""
    return BANK_LAYOUTS.get((bank_code or "").strip().upper(), DEFAULT_LAYOUT)


def _amount_cents(value):
    cents = int(round(float(value or 0.0) * 100))
    if cents < 0:
        raise ValueError("El monto no puede ser negativo: %r" % (value,))
    return cents


def _render_value(value, kind, width):
    if kind == "text":
        text = " ".join(str(value or "").split())
        return text[:width].ljust(width)
    if kind == "digits":
        digits = "".join(ch for ch in str(value or "") if ch.isdigit())
        if len(digits) > width:
            raise ValueError(
                "Valor %r excede el ancho %d del campo numérico."
                % (value, width)
            )
        return digits.rjust(width, "0")
    if kind == "amount":
        cents = _amount_cents(value)
        if cents >= 10 ** width:
            raise ValueError(
                "Monto %r excede el ancho %d (centavos)." % (value, width)
            )
        return str(cents).rjust(width, "0")
    if kind == "count":
        count = int(value or 0)
        if count < 0 or count >= 10 ** width:
            raise ValueError(
                "Contador %r excede el ancho %d." % (value, width)
            )
        return str(count).rjust(width, "0")
    if kind == "date":
        if isinstance(value, datetime):
            return value.strftime("%Y%m%d")
        if isinstance(value, date):
            return value.strftime("%Y%m%d")
        digits = "".join(ch for ch in str(value or "") if ch.isdigit())
        if len(digits) != 8:
            raise ValueError("Fecha inválida: %r" % (value,))
        return digits
    raise ValueError("Tipo de campo desconocido: %r" % (kind,))


def render_record(spec, values, record_length=None):
    """Renderiza un registro de posiciones fijas según ``spec``.

    Todos los registros del archivo comparten ``record_length``: los más
    cortos se rellenan con espacios a la derecha; un registro más largo
    que el ancho del archivo es un error de configuración del layout.
    """
    line = "".join(
        _render_value(values.get(name), kind, width)
        for (name, kind, width) in spec
    )
    if record_length is not None:
        if len(line) > record_length:
            raise ValueError(
                "Registro de %d caracteres excede el largo %d del archivo."
                % (len(line), record_length)
            )
        line = line.ljust(record_length)
    return line


def build_fixed_width_file(
    bank_code, company_ruc, debit_account, batch_date, batch_id, rows
):
    """Construye el archivo de pago masivo (registros H/D/T).

    ``rows``: iterable de dicts con claves ``id_number``, ``account``,
    ``bank_spi_code``, ``amount`` y ``concept``.  El tipo de
    identificación se deriva aquí (04/05/06) a partir del número, que
    debe ser una identificación válida.
    """
    layout = get_layout(bank_code)
    record_length = max(
        sum(width for _, _, width in spec) for spec in layout.values()
    )
    lines = [
        render_record(
            layout["header"],
            {
                "record_type": "H",
                "company_ruc": company_ruc,
                "debit_account": debit_account,
                "date": batch_date,
                "batch_id": batch_id,
            },
            record_length,
        )
    ]
    line_count = 0
    total_cents = 0
    for row in rows:
        line_count += 1
        total_cents += _amount_cents(row.get("amount"))
        lines.append(
            render_record(
                layout["detail"],
                {
                    "record_type": "D",
                    "id_type": id_type_code(row.get("id_number")),
                    "id_number": row.get("id_number"),
                    "account": row.get("account"),
                    "bank_spi_code": row.get("bank_spi_code") or "",
                    "amount": row.get("amount"),
                    "concept": row.get("concept") or "",
                },
                record_length,
            )
        )
    lines.append(
        render_record(
            layout["trailer"],
            {
                "record_type": "T",
                "line_count": line_count,
                "total_amount": total_cents / 100.0,
            },
            record_length,
        )
    )
    return "\n".join(lines)


# -------------------------------------------------------------------------
# TXT delimitado / CSV (valores separados)
# -------------------------------------------------------------------------
# Columnas del detalle en formatos de valores separados (CSV y TXT
# delimitado): tipo de identificación + datos del pago.
SEPARATED_COLUMNS = (
    "id_type",
    "id_number",
    "beneficiary_name",
    "account",
    "bank_spi_code",
    "amount",
    "concept",
)


def separated_values(row):
    """Valores de detalle en orden de columna para CSV/TXT delimitado.

    ``row``: dict con claves ``id_number``, ``name``, ``account``,
    ``bank_spi_code``, ``amount``, ``concept``.  Devuelve los valores ya
    formateados; el tipo de identificación (04/05/06) se deriva del
    número.
    """
    return [
        id_type_code(row.get("id_number")),
        str(row.get("id_number") or "").strip(),
        str(row.get("name") or "").strip(),
        str(row.get("account") or "").strip(),
        str(row.get("bank_spi_code") or "").strip(),
        "%.2f" % float(row.get("amount") or 0.0),
        str(row.get("concept") or "").strip(),
    ]


def csv_line(values):
    """Fila CSV con escaping estándar (``csv.QUOTE_MINIMAL``).

    Un nombre como "Pérez, Ana" queda entrecomillado y las columnas no
    se corrompen.
    """
    buffer = io.StringIO()
    writer = csv.writer(buffer, quoting=csv.QUOTE_MINIMAL, lineterminator="")
    writer.writerow(["" if v is None else v for v in values])
    return buffer.getvalue()


def delimited_line(values, delimiter):
    """Fila TXT delimitada: valores saneados + unión por ``delimiter``.

    El delimitador y los saltos de línea DENTRO de los valores se
    reemplazan por espacio, para que un valor nunca desplace las
    columnas.  ``ValueError`` si el delimitador no es exactamente un
    carácter.
    """
    if len(delimiter or "") != 1:
        raise ValueError(
            "El delimitador debe ser exactamente un carácter: %r"
            % (delimiter,)
        )
    parts = []
    for value in values:
        text = "" if value is None else str(value)
        for char in (delimiter, "\r", "\n"):
            text = text.replace(char, " ")
        parts.append(text.strip())
    return delimiter.join(parts)
