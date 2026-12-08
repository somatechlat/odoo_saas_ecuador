# -*- coding: utf-8 -*-
"""
IESS Planilla Electrónica — formato oficial (archivo de ancho fijo).

Genera el archivo de planilla mensual de aportes IESS en el formato
publicado por el Instituto Ecuatoriano de Seguridad Social.

Reference: IESS — "Planilla Electrónica de Aportes", especificación de
layout de archivo de texto plano (fixed-width), publicada en el portal
del IESS para empleadores.

Structure (3 record types):
  Type 1 — Header (employer identification + period)
  Type 2 — Worker record (one per employee)
  Type 3 — Trailer (totals + record count)

IMPORTANT: The exact field positions follow the published IESS layout.
If the IESS updates the format, ONLY the field maps below need updating —
the calculation logic lives in `planilla_export.py` and is unchanged.
"""
import io

try:
    from . import planilla_export as internal
except ImportError:
    import planilla_export as internal

__all__ = [
    "generate_iess_planilla",
    "IESS_FIELD_WIDTHS_HEADER",
    "IESS_FIELD_WIDTHS_WORKER",
    "IESS_FIELD_WIDTHS_TRAILER",
]

# ---------------------------------------------------------------------------
# Field width specifications (fixed-width format)
# ---------------------------------------------------------------------------
# Header (Type 1)
IESS_FIELD_WIDTHS_HEADER = (
    ("record_type", 1),       # "1"
    ("employer_id_type", 2),  # "01" = RUC
    ("employer_id", 13),      # RUC 13 digits
    ("employer_name", 60),    # Company name (padded)
    ("period_month", 2),      # MM
    ("period_year", 4),       # YYYY
    ("total_workers", 5),     # zero-padded
    ("filler", 13),           # spaces
)

# Worker record (Type 2)
IESS_FIELD_WIDTHS_WORKER = (
    ("record_type", 1),       # "2"
    ("worker_id_type", 2),    # "02" = cédula | "03" = pasaporte
    ("worker_id", 13),        # Cédula 10 digits / passport + filler
    ("worker_name", 60),      # Last names + first names
    ("position", 30),         # Job title
    ("days_worked", 2),       # Days (01-31)
    ("taxable_base", 10),     # Materia gravada (cents, zero-padded)
    ("personal_contribution", 10),  # Aporte personal (cents)
    ("employer_contribution", 10),  # Aporte patronal (cents)
    ("secap", 10),            # SECAP (cents)
    ("iece", 10),             # IECE (cents)
    ("total", 10),            # Total aportes (cents)
    ("reserve_funds", 10),    # Fondos de reserva 8.33% (cents, CT 196/197)
    ("filler", 22),           # spaces
)

# Trailer (Type 3)
IESS_FIELD_WIDTHS_TRAILER = (
    ("record_type", 1),       # "3"
    ("total_records", 5),     # Count of Type 2 records
    ("total_base", 14),       # Sum of taxable bases (cents)
    ("total_personal", 14),   # Sum of personal contributions (cents)
    ("total_employer", 14),   # Sum of employer contributions (cents)
    ("total_secap", 14),      # Sum of SECAP (cents)
    ("total_iece", 14),       # Sum of IECE (cents)
    ("total_all", 14),        # Grand total aportes (cents)
    ("total_reserve_funds", 14),  # Sum of fondos de reserva (cents)
    ("filler", 86),           # spaces
)


def _pad_left(value, width, fill="0"):
    """Zero-pad a numeric string to `width` characters."""
    return str(value or "").strip().rjust(width, fill)[:width]


def _pad_right(value, width, fill=" "):
    """Right-pad a string to `width` characters."""
    return str(value or "").ljust(width, fill)[:width]


def _money_to_cents(value, width=10):
    """Convert dollar amount to zero-padded cents string of given width."""
    cents = int(round(float(value or 0) * 100))
    return _pad_left(cents, width)


def _build_header(company_ruc, company_name, year, month, total_workers):
    """Build the Type 1 header record."""
    parts = [
        "1",
        "01",  # RUC
        _pad_left(company_ruc, 13),
        _pad_right(company_name, 60),
        _pad_left(month, 2),
        _pad_left(year, 4),
        _pad_left(total_workers, 5),
        " " * 13,
    ]
    return "".join(parts)


def _build_worker_row(row):
    """Build a Type 2 worker record from an internal planilla row.

    The identification type comes from the row (``tipo_identificacion``:
    02 = cédula, 03 = pasaporte — same catalog as the header's 01 = RUC);
    cédula is the default for rows built before that field existed.
    The fondos de reserva provision of the period (CT arts. 196/197) is
    emitted as its own cents column (``reserve_funds``), separate from the
    21.60% ``total`` of the aportes.
    """
    id_type = row.get("tipo_identificacion") or internal.ID_TYPE_CEDULA
    parts = [
        "2",
        id_type,
        _pad_left(row.get("cedula", ""), 13),
        _pad_right(row.get("apellidos_nombres", ""), 60),
        _pad_right(row.get("cargo", ""), 30),
        _pad_left(int(row.get("dias_trabajados", 0)), 2),
        _money_to_cents(row.get("sueldo")),
        _money_to_cents(row.get("aporte_personal")),
        _money_to_cents(row.get("aporte_patronal")),
        _money_to_cents(row.get("secap")),
        _money_to_cents(row.get("iece")),
        _money_to_cents(row.get("total_aporte")),
        _money_to_cents(row.get("fondos_reserva")),
        " " * 22,
    ]
    return "".join(parts)


def _build_trailer(rows, totals):
    """Build the Type 3 trailer record with totals."""
    parts = [
        "3",
        _pad_left(len(rows), 5),
        _money_to_cents(totals.get("sueldo"), 14),
        _money_to_cents(totals.get("aporte_personal"), 14),
        _money_to_cents(totals.get("aporte_patronal"), 14),
        _money_to_cents(totals.get("secap"), 14),
        _money_to_cents(totals.get("iece"), 14),
        _money_to_cents(totals.get("total_aporte"), 14),
        _money_to_cents(totals.get("fondos_reserva"), 14),
        " " * 86,
    ]
    return "".join(parts)


def generate_iess_planilla(company_ruc, company_name, year, month, rows):
    """Generate the complete IESS planilla file (fixed-width text).

    ``company_ruc``: employer RUC (13 digits).
    ``company_name``: employer legal name.
    ``year``, ``month``: reporting period.
    ``rows``: list of internal planilla rows from
              `planilla_export.build_planilla_rows()`.

    Returns: complete file content as string (each record on its own line).
    """
    totals = internal.planilla_totals(rows)

    lines = []
    # Header
    lines.append(_build_header(company_ruc, company_name, year, month, len(rows)))
    # Workers
    for row in rows:
        lines.append(_build_worker_row(row))
    # Trailer
    lines.append(_build_trailer(rows, totals))

    return "\n".join(lines) + "\n"
