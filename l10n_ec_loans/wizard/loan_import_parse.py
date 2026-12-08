# -*- coding: utf-8 -*-
"""Pure-python IESS/employer loan planilla parser (std. lib only).

Shared by ``l10n_ec_loans/wizard/loan_import_wizard.py`` and the
standalone unit tests (multi-quota CSV fixture). No Odoo imports.

Finds real quota schedules (audit finding 11): rows are grouped into ONE
loan with N installments instead of fabricating a 1-installment loan per
row. Two layouts are supported:

**A. Schedule layout** — one row per installment::

    cedula;tipo;monto_total;fecha_inicio;fecha_cuota;valor_cuota[;tasa_interes]

    Rows sharing (cedula, tipo, monto_total, fecha_inicio) become a single
    loan whose ``l10n_ec.loan.line`` installments are the (fecha_cuota,
    valor_cuota) pairs — in file order.

**B. Summary layout** — one row per loan::

    cedula;tipo;monto_total;fecha_inicio;numero_cuotas;valor_cuota[;tasa_interes]

    Expands to ``numero_cuotas`` monthly installments starting at
    ``fecha_inicio`` (same day-of-month).

``tipo`` maps to the ``l10n_ec.loan.loan_type`` selection; unknown values
are errors (never guessed). ``tasa_interes`` (annual %) is taken from the
data when present: "> 0" sets the rate, "0" is an EXPLICIT interest-free
declaration. When absent the loan is returned with no rate and must not
be activated silently (no fallback rate exists in this code base).

EVERY invalid row is reported with its line number; nothing is dropped
silently. Identification is validated cédula mod-10 / RUC mod-11 (same
rules as ``l10n_ec_sut/wizard/sut_utilidades_calc.py``).
"""
from datetime import date
from decimal import Decimal, InvalidOperation

# --- identification validation (mod-10 cédula / mod-11 RUC) ---------------
# Deliberately local: l10n_ec_loans does not depend on l10n_ec_sut.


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
    if int(digits[2]) >= 6:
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


def is_ruc(value):
    """Ecuadorian RUC: 13 digits, mod-11 check digit (see SUT validators)."""
    digits = _only_digits(value)
    if len(digits) != 13:
        return False
    if digits.endswith("001") and int(digits[2]) < 6:
        return is_cedula(digits[:10])
    third = int(digits[2])
    if third == 9:
        weights = (4, 3, 2, 7, 6, 5, 4, 3, 2)
        body, check_digit = digits[:9], int(digits[9])
    elif third == 6:
        if not digits.endswith("001"):
            return False
        weights = (3, 2, 7, 6, 5, 4, 3, 2)
        body, check_digit = digits[:8], int(digits[8])
    else:
        return False
    total = sum(int(d) * w for d, w in zip(body, weights))
    check = 11 - total % 11
    if check == 10:
        check = 0
    elif check == 11:
        check = 1
    return check == check_digit


def valid_identification(value):
    return is_cedula(value) or is_ruc(value)


# --- value parsing --------------------------------------------------------

LOAN_TYPE_MAP = {
    "qui": "iess_qui",
    "quirografario": "iess_qui",
    "iess_qui": "iess_qui",
    "iess quirografario": "iess_qui",
    "prestamo quirografario": "iess_qui",
    "hip": "iess_hip",
    "hipotecario": "iess_hip",
    "iess_hip": "iess_hip",
    "iess hipotecario": "iess_hip",
    "prestamo hipotecario": "iess_hip",
    "company": "company",
    "compania": "company",
    "empresa": "company",
    "anticipo": "company",
    "adelanto": "company",
    # ISO-EC-06 §1.2 — IESS directos
    "anticipo de cesantia": "iess_cesantia",
    "anticipo cesantia": "iess_cesantia",
    "cesantia": "iess_cesantia",
    "credito educativo iece": "iess_educativo",
    "credito educativo": "iess_educativo",
    # ISO-EC-06 §1.3 — internos patronales
    "anticipo de remuneracion": "anticipo_remuneracion",
    "anticipo remuneracion": "anticipo_remuneracion",
    "prestamo patronal consumo": "patronal_consumo",
    "prestamo patronal emergencia": "patronal_emergencia",
    "prestamo emergencia": "patronal_emergencia",
    "adelanto de vacaciones": "adelanto_vacaciones",
    "adelanto vacaciones": "adelanto_vacaciones",
    "adelanto de decimos": "adelanto_decimos",
    "adelanto decimos": "adelanto_decimos",
    "adelanto de utilidades": "adelanto_utilidades",
    "adelanto utilidades": "adelanto_utilidades",
    "prestamo vivienda": "patronal_vivienda",
    "prestamo educativo": "patronal_educativo",
    "prestamo salud": "patronal_salud",
    "prestamo emergencia salud": "patronal_salud",
    "descuento terceros": "descuento_terceros",
    "descuento por planilla": "descuento_terceros",
    # ISO-EC-06 §1.4 — bancarios por descuento de planilla
    "prestamo personal bancario": "banco_personal",
    "prestamo bancario": "banco_personal",
    "tarjeta de credito": "banco_tarjeta",
    "tarjeta credito": "banco_tarjeta",
    "credito hipotecario bancario": "banco_hipotecario",
    "credito vehicular": "banco_vehicular",
    "credito educativo bancario": "banco_educativo",
    "microcredito": "banco_microcredito",
}

# Column aliases (lowercased, stripped): canonical -> accepted spellings.
COLUMN_ALIASES = {
    "cedula": ("cedula", "cédula", "identificacion", "identificación", "id"),
    "tipo": ("tipo", "loan_type", "clase"),
    "monto_total": ("monto_total", "monto total", "monto", "valor_total"),
    "fecha_inicio": ("fecha_inicio", "fecha inicio", "date_start", "inicio"),
    "fecha_cuota": ("fecha_cuota", "fecha cuota", "fecha_vencimiento", "vencimiento"),
    "valor_cuota": ("valor_cuota", "valor cuota", "cuota", "valor"),
    "numero_cuotas": ("numero_cuotas", "nro_cuotas", "cuotas", "numero de cuotas"),
    "tasa_interes": ("tasa_interes", "tasa", "interes", "annual_interest_rate"),
}

LAYOUT_A_REQUIRED = ("cedula", "tipo", "monto_total", "fecha_inicio", "fecha_cuota", "valor_cuota")
LAYOUT_B_REQUIRED = ("cedula", "tipo", "monto_total", "fecha_inicio", "numero_cuotas", "valor_cuota")


def _normalize_header(fieldnames):
    """Map actual CSV headers to canonical column names."""
    lookup = {}
    for canonical, spellings in COLUMN_ALIASES.items():
        for spelling in spellings:
            lookup[spelling] = canonical
    mapping = {}
    for raw in fieldnames or ():
        key = (raw or "").strip().lower()
        if key in lookup:
            mapping[raw] = lookup[key]
    return mapping


def parse_amount(value):
    """Parse '1.234,56' / '1,234.56' / '1234.56' style amounts."""
    text = (value or "").strip().replace(" ", "").replace("$", "")
    if not text:
        raise InvalidOperation("empty amount")
    if "," in text and "." in text:
        # The last separator is the decimal one.
        if text.rfind(",") > text.rfind("."):
            text = text.replace(".", "").replace(",", ".")
        else:
            text = text.replace(",", "")
    elif "," in text:
        text = text.replace(",", ".")
    return float(Decimal(text))


def parse_date(value):
    """Parse YYYY-MM-DD or DD/MM/YYYY."""
    text = (value or "").strip()
    for fmt, sep in (("%Y-%m-%d", "-"), ("%d/%m/%Y", "/"), ("%d-%m-%Y", "-")):
        parts = text.replace("/", "-").split("-")
        if len(parts) != 3:
            continue
        try:
            if fmt.startswith("%Y"):
                return date(int(parts[0]), int(parts[1]), int(parts[2]))
            return date(int(parts[2]), int(parts[1]), int(parts[0]))
        except ValueError:
            continue
    raise ValueError("invalid date: %r" % value)


def map_loan_type(value):
    """Map a planilla 'tipo' cell to the l10n_ec.loan.loan_type selection."""
    key = (value or "").strip().lower()
    return LOAN_TYPE_MAP.get(key)


def add_months(start, months):
    """Same day-of-month ``months`` after ``start`` (clamped to month end)."""
    year = start.year + (start.month - 1 + months) // 12
    month = (start.month - 1 + months) % 12 + 1
    day = start.day
    while True:
        try:
            return date(year, month, day)
        except ValueError:
            day -= 1  # clamp: 31-jan + 1m -> 28/29-feb


def parse_planilla(text, delimiter=";"):
    """Parse a planilla file into loan dicts + a list of errors.

    Returns ``(loans, errors)``. Each loan dict::

        {
            "identification": str,
            "loan_type": "iess_qui" | "iess_hip" | "company",
            "amount_total": float,
            "date_start": date,
            "annual_interest_rate": float | None,   # None = not in file
            "interest_free": bool,                  # explicit 0% in file
            "installments": [{"date_due": date, "amount": float}, ...],
            "rows": [line numbers of the source rows],
        }

    ``errors`` is a list of "Fila N: ..." strings. When it is non-empty
    the caller must NOT import anything (no partial/silent imports).
    """
    import csv
    import io

    errors = []
    loans = []

    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    mapping = _normalize_header(reader.fieldnames)
    columns = set(mapping.values())

    if set(LAYOUT_A_REQUIRED) <= columns:
        layout = "A"
    elif set(LAYOUT_B_REQUIRED) <= columns:
        layout = "B"
    else:
        missing_a = sorted(set(LAYOUT_A_REQUIRED) - columns)
        missing_b = sorted(set(LAYOUT_B_REQUIRED) - columns)
        errors.append(
            "Encabezado no reconocido. Layout A (cuotas por fila) requiere "
            "%s; layout B (resumen por préstamo) requiere %s. Faltan "
            "respectivamente: %s / %s."
            % (LAYOUT_A_REQUIRED, LAYOUT_B_REQUIRED, missing_a, missing_b)
        )
        return loans, errors

    def cell(row, canonical):
        for raw, name in mapping.items():
            if name == canonical:
                return (row.get(raw) or "").strip()
        return ""

    groups = {}
    group_order = []

    for line_number, row in enumerate(reader, start=2):
        row_errors = []

        identification = cell(row, "cedula")
        if not valid_identification(identification):
            row_errors.append(
                "identificación %r inválida (cédula mod-10 / RUC mod-11)"
                % identification
            )

        loan_type = map_loan_type(cell(row, "tipo"))
        if loan_type is None:
            row_errors.append(
                "tipo %r desconocido (esperado: quirografario, hipotecario, "
                "company/anticipo)" % cell(row, "tipo")
            )

        try:
            amount_total = parse_amount(cell(row, "monto_total"))
            if amount_total <= 0:
                row_errors.append("monto_total debe ser > 0")
        except (InvalidOperation, ValueError):
            amount_total = 0.0
            row_errors.append("monto_total %r no es un monto válido" % cell(row, "monto_total"))

        try:
            date_start = parse_date(cell(row, "fecha_inicio"))
        except ValueError:
            date_start = None
            row_errors.append("fecha_inicio %r no es una fecha válida" % cell(row, "fecha_inicio"))

        rate_value = cell(row, "tasa_interes")
        rate, interest_free = None, False
        if rate_value:
            try:
                rate = parse_amount(rate_value)
            except (InvalidOperation, ValueError):
                row_errors.append("tasa_interes %r no es un número válido" % rate_value)
            else:
                if rate < 0:
                    row_errors.append("tasa_interes no puede ser negativa")
                elif rate == 0:
                    rate, interest_free = None, True  # explicit 0%

        installments = []
        if layout == "A":
            try:
                date_due = parse_date(cell(row, "fecha_cuota"))
            except ValueError:
                date_due = None
                row_errors.append("fecha_cuota %r no es una fecha válida" % cell(row, "fecha_cuota"))
            try:
                amount = parse_amount(cell(row, "valor_cuota"))
                if amount <= 0:
                    row_errors.append("valor_cuota debe ser > 0")
            except (InvalidOperation, ValueError):
                amount = 0.0
                row_errors.append("valor_cuota %r no es un monto válido" % cell(row, "valor_cuota"))
            if date_due and amount > 0:
                installments.append({"date_due": date_due, "amount": amount})
            key = (identification, loan_type, round(amount_total, 2), date_start)
        else:
            try:
                count = int(parse_amount(cell(row, "numero_cuotas")))
                if count <= 0:
                    row_errors.append("numero_cuotas debe ser >= 1")
            except (InvalidOperation, ValueError):
                count = 0
                row_errors.append("numero_cuotas %r no es un entero válido" % cell(row, "numero_cuotas"))
            try:
                amount = parse_amount(cell(row, "valor_cuota"))
                if amount <= 0:
                    row_errors.append("valor_cuota debe ser > 0")
            except (InvalidOperation, ValueError):
                amount = 0.0
                row_errors.append("valor_cuota %r no es un monto válido" % cell(row, "valor_cuota"))
            if date_start and count > 0 and amount > 0:
                installments = [
                    {"date_due": add_months(date_start, i), "amount": amount}
                    for i in range(count)
                ]
            key = (identification, loan_type, round(amount_total, 2), date_start)

        if row_errors:
            errors.extend("Fila %d: %s" % (line_number, e) for e in row_errors)
            continue

        if key in groups:
            loan = groups[key]
            loan["installments"].extend(installments)
            loan["rows"].append(line_number)
            if interest_free:
                loan["interest_free"] = True
            if rate is not None:
                loan["annual_interest_rate"] = rate
        else:
            loan = {
                "identification": identification,
                "loan_type": loan_type,
                "amount_total": amount_total,
                "date_start": date_start,
                "annual_interest_rate": rate,
                "interest_free": interest_free,
                "installments": installments,
                "rows": [line_number],
            }
            groups[key] = loan
            group_order.append(key)

    loans = [groups[key] for key in group_order]
    if not loans and not errors:
        errors.append("El archivo no contiene filas de datos.")
    return loans, errors
