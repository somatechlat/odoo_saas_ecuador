# -*- coding: utf-8 -*-
"""IESS planilla electrónica — internal extract builder (pure Python).

PHASE D — HONESTY GATE
======================
The OFFICIAL IESS "planilla electrónica" file layout is an external
specification that CANNOT be verified inside this repository. This module
therefore produces an **internal extract** (``PLANILLA_DISCLAIMER``) with a
complete, correct internal data model and NO claim of being the official
format. When the official layout is verified, only the column mapping of
:func:`planilla_csv` has to change — the row math and validation stay.

Internal data model (one row per payslip of the period)
-------------------------------------------------------
* ``cedula`` — worker cédula, validated mod-10 (:func:`is_cedula`).
* ``apellidos_nombres`` — worker full name.
* ``cargo`` — job position.
* ``dias_trabajados`` — days worked in the period.
* ``sueldo`` — materia gravada: the FULL remuneration of the period
  (LSS art. 11 — there is NO contribution ceiling in Ecuadorian law).
* ``aporte_personal``  = sueldo ×  9.45%
* ``aporte_patronal``  = sueldo × 11.15%
* ``secap``            = sueldo ×  0.50%
* ``iece``             = sueldo ×  0.50%
* ``total_aporte``     = aporte_personal + aporte_patronal + secap + iece
  (21.60% of the materia gravada at the verified rates).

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
    "is_cedula",
    "build_planilla_rows",
    "validate_planilla_rows",
    "planilla_totals",
    "planilla_csv",
    "parse_planilla_csv",
]

# The required honesty label — the official IESS layout is PENDING
# verification (PHASE D). Never claim an "official format" anywhere.
PLANILLA_DISCLAIMER = (
    "EXTRACTO INTERNO — FORMATO OFICIAL IESS PENDIENTE DE VERIFICACIÓN "
    "(PHASE D). El layout oficial de la planilla electrónica del IESS es "
    "una especificación externa no verificable en este repositorio; este "
    "archivo es un extracto interno de cumplimiento con columnario "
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
CSV_COLUMNS = (
    ("cedula", "cedula"),
    ("apellidos_nombres", "apellidos y nombres"),
    ("cargo", "cargo"),
    ("dias_trabajados", "dias trabajados"),
    ("sueldo", "sueldo (materia gravada)"),
    ("aporte_personal", "aporte personal 9.45%"),
    ("aporte_patronal", "aporte patronal 11.15%"),
    ("secap", "secap 0.5%"),
    ("iece", "iece 0.5%"),
    ("total_aporte", "total aporte"),
)

_MONEY_FIELDS = (
    "sueldo",
    "aporte_personal",
    "aporte_patronal",
    "secap",
    "iece",
    "total_aporte",
)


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


# ---------------------------------------------------------------------------
# Row building / validation / totals / CSV
# ---------------------------------------------------------------------------

def build_planilla_rows(records, rates=None):
    """Build planilla rows from payslip records (pure).

    ``records``: iterable of dicts with keys ``cedula``,
    ``apellidos_nombres``, ``cargo``, ``dias_trabajados`` and ``sueldo``
    (the materia gravada — full remuneration of the period).

    ``rates``: optional dict overriding :data:`DEFAULT_RATES` (the Odoo
    wizard passes the live ``ir.config_parameter`` rates).

    Every contribution is computed on the FULL ``sueldo`` — LSS art. 11
    has no ceiling. Raises ``ValueError`` for a negative sueldo.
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
    """Validate extract rows: cédula mod-10 + non-negative amounts.

    Returns the list of human-readable errors (empty when valid).
    No row is ever silently dropped — invalid rows are REJECTED with the
    full error list.
    """
    errors = []
    for index, row in enumerate(rows, start=1):
        cedula = row.get("cedula") or ""
        if not is_cedula(cedula):
            errors.append(
                "Fila %d: cédula %r inválida (dígito verificador mod-10 no "
                "verifica)." % (index, cedula)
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
