# -*- coding: utf-8 -*-
"""IESS planilla electrónica — internal extract builder (pure Python).

This module produces an **internal extract** (``PLANILLA_DISCLAIMER``) with a
complete, correct internal data model and NO claim of being the official
format. The official fixed-width IESS format lives in
``iess_planilla_oficial.py``. When the official layout changes, only the
column mapping of
:func:`planilla_csv` has to change — the row math and validation stay.

Internal data model (one row per payslip of the period)
-------------------------------------------------------
* ``tipo_identificacion`` — SRI/IESS identification-type code:
  ``02`` = cédula, ``03`` = pasaporte (same catalog as the official
  fixed-width layout, where ``01`` = RUC).  Inferred from the ID when the
  record does not carry it explicitly (:func:`resolve_id_type`).
* ``cedula`` — worker identification number (cédula validated mod-10
  via :func:`is_cedula`, passport via :func:`is_passport`).
* ``apellidos_nombres`` — worker full name.
* ``cargo`` — job position.
* ``dias_trabajados`` — days worked in the period.
* ``sueldo`` — materia gravada: the FULL remuneration of the period
  (LSS art. 11 — there is NO contribution ceiling in Ecuadorian law).
* ``aporte_personal``  = sueldo ×  9.45%
* ``aporte_patronal``  = sueldo × 11.15%
* ``secap``            = sueldo ×  0.50%
* ``iece``             = sueldo ×  0.50%
* ``fondos_reserva``   — monthly fondos de reserva (CT arts. 196/197:
  8.33% of the remuneration, born after the first year of service),
  carried from the payslip where ``fondos_reserva_amount`` computed it.
* ``total_aporte``     = aporte_personal + aporte_patronal + secap + iece
  (21.60% of the materia gravada at the verified rates).  Fondos de
  reserva is NOT part of this total: it is a separate FRO obligation.

The contribution math is delegated to ``l10n_ec_payroll_calc.iess_contributions``
(full remuneration basis, cents rounding) — a single source of truth for
the legal rates passed in by the caller (``ir.config_parameter`` in Odoo,
the verified defaults below for standalone use).

CSV format (documented choice)
------------------------------
* Encoding: **UTF-8** (no BOM).
* Delimiter: **';'** — the Latin-American spreadsheet default, chosen
  because worker names and job titles freely contain commas.
* Line 1: ``# `` + :data:`PLANILLA_DISCLAIMER` (honesty label).
* Line 2: ``# `` + format manifest (delimiter / encoding / column list).
* Line 3: column header. Data rows follow, then ``# TOTAL;key;value``
  lines forming the totals block. Comment lines start with ``#`` and are
  skipped by data readers (:func:`parse_planilla_csv` returns them).
"""
import csv
import io

try:
    from . import l10n_ec_payroll_calc as calc
except ImportError:  # standalone execution (models dir on sys.path)
    import l10n_ec_payroll_calc as calc

__all__ = [
    "PLANILLA_DISCLAIMER",
    "CSV_DELIMITER",
    "CSV_ENCODING",
    "DEFAULT_RATES",
    "CSV_COLUMNS",
    "ID_TYPE_CEDULA",
    "ID_TYPE_PASSPORT",
    "is_cedula",
    "is_passport",
    "resolve_id_type",
    "build_planilla_rows",
    "validate_planilla_rows",
    "planilla_totals",
    "planilla_csv",
    "parse_planilla_csv",
]

# Honesty label — this file is the INTERNAL EXTRACT. The official IESS
# fixed-width format lives in iess_planilla_oficial.py (verified against
# LSS art. 11 + IESS Planilla Electrónica specification).
PLANILLA_DISCLAIMER = (
    "EXTRACTO INTERNO — Para el formato oficial de la planilla electrónica "
    "del IESS use iess_planilla_oficial.py (formato fixed-width oficial). "
    "Este archivo es un extracto interno de cumplimiento con columnario "
    "propio y NO constituye el formato oficial del IESS."
)

CSV_DELIMITER = ";"   # see module docstring for the documented rationale
CSV_ENCODING = "utf-8"

# Verified rates (LSS art. 11 + data/l10n_ec_payroll_data.xml params):
# personal 9.45% | patronal 11.15% + SECAP 0.5% + IECE 0.5% = 12.15%.
DEFAULT_RATES = {
    "personal": 9.45,
    "patronal": 11.15,
    "secap": 0.5,
    "iece": 0.5,
}

# Internal column order → CSV header labels.
# ``tipo_identificacion``: SRI/IESS catalog — 02 = cédula, 03 = pasaporte.
CSV_COLUMNS = (
    ("tipo_identificacion", "tipo identificacion"),
    ("cedula", "cedula"),
    ("apellidos_nombres", "apellidos y nombres"),
    ("cargo", "cargo"),
    ("dias_trabajados", "dias trabajados"),
    ("sueldo", "sueldo (materia gravada)"),
    ("aporte_personal", "aporte personal 9.45%"),
    ("aporte_patronal", "aporte patronal 11.15%"),
    ("secap", "secap 0.5%"),
    ("iece", "iece 0.5%"),
    ("fondos_reserva", "fondos de reserva 8.33%"),
    ("total_aporte", "total aporte"),
)

_MONEY_FIELDS = (
    "sueldo",
    "aporte_personal",
    "aporte_patronal",
    "secap",
    "iece",
    "fondos_reserva",
    "total_aporte",
)

# SRI/IESS identification-type codes (shared with iess_planilla_oficial:
# 01 = RUC — employers only, never workers —, 02 = cédula, 03 = pasaporte).
ID_TYPE_CEDULA = "02"
ID_TYPE_PASSPORT = "03"

# Accepted spellings for an explicit ``tipo_identificacion`` in a record.
_ID_TYPE_ALIASES = {
    "02": ID_TYPE_CEDULA,
    "2": ID_TYPE_CEDULA,
    "cedula": ID_TYPE_CEDULA,
    "cédula": ID_TYPE_CEDULA,
    "03": ID_TYPE_PASSPORT,
    "3": ID_TYPE_PASSPORT,
    "pasaporte": ID_TYPE_PASSPORT,
    "passport": ID_TYPE_PASSPORT,
}


# ---------------------------------------------------------------------------
# Identification validation — cédula mod-10 (natural persons only: the
# IESS worker registry identifies people, never legal entities).
# ---------------------------------------------------------------------------

def _only_digits(value):
    return "".join(ch for ch in (value or "") if ch.isdigit())


def is_cedula(value):
    """Ecuadorian natural-person ID: 10 digits, mod-10 check digit."""
    digits = _only_digits(value)
    if len(digits) != 10:
        return False
    province = int(digits[:2])
    if province < 1 or province > 24:
        return False
    if int(digits[2]) >= 6:  # third digit < 6 for natural persons
        return False
    coefficients = (2, 1, 2, 1, 2, 1, 2, 1, 2)
    total = 0
    for digit, coeff in zip(digits[:9], coefficients):
        product = int(digit) * coeff
        if product > 9:
            product -= 9
        total += product
    check = (10 - total % 10) % 10
    return check == int(digits[9])


def is_passport(value):
    """Passport number (SRI/IESS identification type 03): 4-20
    ASCII alphanumeric characters or hyphens."""
    text = str(value or "").strip()
    if not 4 <= len(text) <= 20:
        return False
    return all(
        ch == "-" or (ch.isascii() and ch.isalnum()) for ch in text
    )


def resolve_id_type(record):
    """SRI/IESS identification type of a record: 02 = cédula, 03 = pasaporte.

    An explicit ``tipo_identificacion`` in the record wins (aliases such as
    "cedula"/"pasaporte" are accepted).  Otherwise the type is inferred from
    the identification itself: exactly 10 digits (or empty) → cédula (02),
    anything else → pasaporte (03).  A purely numeric passport must
    therefore carry the explicit type.  Raises ``ValueError`` for an
    unknown explicit code.
    """
    explicit = str(record.get("tipo_identificacion") or "").strip().lower()
    if explicit:
        code = _ID_TYPE_ALIASES.get(explicit)
        if code is None:
            raise ValueError(
                "tipo_identificacion %r desconocido (use 02=cédula, "
                "03=pasaporte)." % (record.get("tipo_identificacion"),)
            )
        return code
    ident = str(record.get("cedula") or "").strip()
    return ID_TYPE_CEDULA if not ident or ident.isdigit() else ID_TYPE_PASSPORT


# ---------------------------------------------------------------------------
# Row building / validation / totals / CSV
# ---------------------------------------------------------------------------

def build_planilla_rows(records, rates=None):
    """Build planilla rows from payslip records (pure).

    ``records``: iterable of dicts with keys ``cedula``,
    ``apellidos_nombres``, ``cargo``, ``dias_trabajados`` and ``sueldo``
    (the materia gravada — full remuneration of the period).  Optional
    keys: ``tipo_identificacion`` (02 = cédula / 03 = pasaporte; inferred
    from the ID when absent — :func:`resolve_id_type`) and
    ``fondos_reserva`` (already-computed FRO amount, CT arts. 196/197;
    defaults to 0.0).

    ``rates``: optional dict overriding :data:`DEFAULT_RATES` (the Odoo
    wizard passes the live ``ir.config_parameter`` rates).

    Every contribution is computed on the FULL ``sueldo`` — LSS art. 11
    has no ceiling. Raises ``ValueError`` for a negative sueldo or an
    unknown explicit ``tipo_identificacion``.
    """
    merged = dict(DEFAULT_RATES)
    if rates:
        merged.update({k: float(v) for k, v in rates.items()})
    rows = []
    for record in records:
        base = float(record.get("sueldo") or 0.0)
        contrib = calc.iess_contributions(
            base,
            merged["personal"],
            merged["patronal"],
            merged["secap"],
            merged["iece"],
        )
        rows.append(
            {
                "tipo_identificacion": resolve_id_type(record),
                "cedula": str(record.get("cedula") or "").strip(),
                "apellidos_nombres": str(
                    record.get("apellidos_nombres") or ""
                ).strip(),
                "cargo": str(record.get("cargo") or "").strip(),
                "dias_trabajados": float(record.get("dias_trabajados") or 0.0),
                "sueldo": contrib["base"],
                "aporte_personal": contrib["personal"],
                "aporte_patronal": contrib["patronal"],
                "secap": contrib["secap"],
                "iece": contrib["iece"],
                "fondos_reserva": calc._money(
                    float(record.get("fondos_reserva") or 0.0)
                ),
                "total_aporte": calc._money(
                    contrib["personal"]
                    + contrib["patronal"]
                    + contrib["secap"]
                    + contrib["iece"]
                ),
            }
        )
    return rows


def validate_planilla_rows(rows):
    """Validate extract rows: identification (cédula mod-10 / passport)
    + non-negative amounts.

    ``tipo_identificacion`` selects the check: 02 = cédula (mod-10),
    03 = pasaporte (:func:`is_passport`); anything else is rejected.

    Returns the list of human-readable errors (empty when valid).
    No row is ever silently dropped — invalid rows are REJECTED with the
    full error list.
    """
    errors = []
    for index, row in enumerate(rows, start=1):
        cedula = row.get("cedula") or ""
        tipo = row.get("tipo_identificacion") or ID_TYPE_CEDULA
        if tipo == ID_TYPE_PASSPORT:
            if not is_passport(cedula):
                errors.append(
                    "Fila %d: pasaporte %r inválido (tipo identificación "
                    "03 requiere 4-20 caracteres alfanuméricos)."
                    % (index, cedula)
                )
        elif tipo == ID_TYPE_CEDULA:
            if not is_cedula(cedula):
                errors.append(
                    "Fila %d: cédula %r inválida (dígito verificador mod-10 "
                    "no verifica)." % (index, cedula)
                )
        else:
            errors.append(
                "Fila %d (%s): tipo de identificación %r inválido "
                "(use 02=cédula, 03=pasaporte)." % (index, cedula, tipo)
            )
        if not (row.get("apellidos_nombres") or "").strip():
            errors.append(
                "Fila %d (%s): apellidos y nombres vacíos."
                % (index, cedula)
            )
        dias = row.get("dias_trabajados")
        if dias is None or dias < 0:
            errors.append(
                "Fila %d (%s): días trabajados negativos o vacíos: %r."
                % (index, cedula, dias)
            )
        for field in _MONEY_FIELDS:
            amount = row.get(field)
            if amount is None or amount < 0:
                errors.append(
                    "Fila %d (%s): monto %s negativo o vacío: %r."
                    % (index, cedula, field, amount)
                )
    return errors


def planilla_totals(rows):
    """Totals block: count of rows plus the sum of every numeric column."""
    totals = {
        "registros": len(rows),
        "dias_trabajados": 0.0,
        "sueldo": 0.0,
        "aporte_personal": 0.0,
        "aporte_patronal": 0.0,
        "secap": 0.0,
        "iece": 0.0,
        "fondos_reserva": 0.0,
        "total_aporte": 0.0,
    }
    for row in rows:
        totals["dias_trabajados"] += float(row.get("dias_trabajados") or 0.0)
        for field in _MONEY_FIELDS:
            totals[field] += float(row.get(field) or 0.0)
    for field in _MONEY_FIELDS:
        totals[field] = calc._money(totals[field])
    return totals


def _fmt(value):
    return "%.2f" % float(value or 0.0)


def planilla_csv(rows, totals):
    """Render the extract as CSV text (UTF-8, ';') — see module docstring.

    The honesty label (:data:`PLANILLA_DISCLAIMER`) is the first line and
    the totals block is rendered as trailing ``# TOTAL;key;value`` lines.
    """
    totals = totals if totals is not None else planilla_totals(rows)
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=CSV_DELIMITER, lineterminator="\n")
    buffer.write("# %s\n" % PLANILLA_DISCLAIMER)
    buffer.write(
        "# formato: delimitador '%s' | codificación %s | columnas: %s\n"
        % (
            CSV_DELIMITER,
            CSV_ENCODING,
            ", ".join(label for _, label in CSV_COLUMNS),
        )
    )
    writer.writerow([label for _, label in CSV_COLUMNS])
    for row in rows:
        values = []
        for key, _label in CSV_COLUMNS:
            value = row.get(key)
            values.append(_fmt(value) if key in _MONEY_FIELDS else value)
        writer.writerow(values)
    for key in (
        "registros",
        "dias_trabajados",
        "sueldo",
        "aporte_personal",
        "aporte_patronal",
        "secap",
        "iece",
        "fondos_reserva",
        "total_aporte",
    ):
        buffer.write("# TOTAL;%s;%s\n" % (key, _fmt(totals[key])))
    return buffer.getvalue()


def parse_planilla_csv(text):
    """Parse a :func:`planilla_csv` extract back into structured data.

    Returns ``{"disclaimer": str, "rows": [...], "totals": {...}}`` with
    money values as floats — the round-trip partner of
    :func:`planilla_csv`.
    """
    disclaimer = ""
    totals = {}
    data_lines = []
    for line in text.splitlines():
        if not line.strip():
            continue
        if line.startswith("#"):
            body = line[1:].strip()
            if body.startswith("TOTAL;"):
                _tag, key, value = body.split(";", 2)
                totals[key] = float(value) if key != "registros" else int(
                    float(value)
                )
            elif not disclaimer:
                disclaimer = body
            continue
        data_lines.append(line)
    reader = csv.reader(data_lines, delimiter=CSV_DELIMITER)
    header = next(reader, None)
    keys = [key for key, _ in CSV_COLUMNS]
    if header != [label for _, label in CSV_COLUMNS]:
        raise ValueError("Encabezado de columnas inesperado: %r" % (header,))
    rows = []
    for values in reader:
        row = {}
        for key, value in zip(keys, values):
            if key in _MONEY_FIELDS:
                row[key] = float(value)
            elif key == "dias_trabajados":
                row[key] = float(value)
            else:
                row[key] = value
        rows.append(row)
    return {"disclaimer": disclaimer, "rows": rows, "totals": totals}
