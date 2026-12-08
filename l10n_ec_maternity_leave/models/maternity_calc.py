# -*- coding: utf-8 -*-
"""
Maternity/paternity leave durations — Ecuador (CT arts. 152-154).

Pure calculation library (NO Odoo imports) so every legal figure can be
unit-tested standalone::

    python3 -m pytest tests/unit/test_maternity_leave_standalone.py

Legal sources (2026-12 legal convergence review):

===============================  ==========================================
Figure                           Source
===============================  ==========================================
Maternity 84 days (12 weeks)     CT art. 152: 2 weeks pre-parto + 10
                                 post-parto.
Maternity +5 days                 CT art. 152: cesarean or multiple birth.
Maternity +8 days                 CT art. 152: premature birth.
Paternity 15 business days       CT art. 152: "quince (15) días hábiles
                                 consecutivos" — Sundays and national
                                 holidays (l10n_ec.holiday) are NOT
                                 counted.
Adoption 56 days (8 weeks)       CT art. 152.3.
Illness extension 150 days       CT art. 154: up to 5 months.
===============================  ==========================================
"""
from datetime import timedelta

__all__ = [
    "MATERNITY_BASE_DAYS",
    "MATERNITY_CESAREAN_OR_MULTIPLE_DAYS",
    "MATERNITY_PREMATURE_DAYS",
    "PATERNITY_BUSINESS_DAYS",
    "ADOPTION_DAYS",
    "EXTENSION_MAX_DAYS",
    "LEGAL_DAYS",
    "legal_days",
    "is_business_day",
    "add_business_days",
    "leave_end_date",
]

MATERNITY_BASE_DAYS = 84
MATERNITY_CESAREAN_OR_MULTIPLE_DAYS = 5
MATERNITY_PREMATURE_DAYS = 8
PATERNITY_BUSINESS_DAYS = 15
ADOPTION_DAYS = 56
EXTENSION_MAX_DAYS = 150

LEGAL_DAYS = {
    "maternity": MATERNITY_BASE_DAYS,
    "paternity": PATERNITY_BUSINESS_DAYS,
    "adoption": ADOPTION_DAYS,
    "extension": EXTENSION_MAX_DAYS,
}


def legal_days(leave_type, is_cesarean_or_multiple=False, is_premature=False):
    """CT arts. 152-154: legal duration of the leave.

    Maternity extensions (art. 152): +5 days for cesarean or multiple
    birth, +8 days for premature birth.  The extensions only apply to
    maternity leave.
    """
    days = LEGAL_DAYS.get(leave_type, 0)
    if leave_type == "maternity":
        if is_cesarean_or_multiple:
            days += MATERNITY_CESAREAN_OR_MULTIPLE_DAYS
        if is_premature:
            days += MATERNITY_PREMATURE_DAYS
    return days


def is_business_day(day, holidays=()):
    """CT art. 152 "días hábiles": not a Sunday, not a national holiday.

    ``holidays`` is an iterable of ``date`` objects (the l10n_ec.holiday
    calendar).
    """
    return day.weekday() != 6 and day not in set(holidays)


def add_business_days(date_start, business_days, holidays=()):
    """Date of the ``business_days``-th business day from ``date_start``.

    Counting starts at ``date_start`` when it is a business day (art. 152:
    "días hábiles consecutivos a partir de la fecha del parto"); Sundays
    and national holidays are skipped and never counted.
    """
    if business_days <= 0:
        raise ValueError("business_days must be positive")
    holidays = set(holidays)
    day = date_start
    remaining = int(business_days)
    while True:
        if is_business_day(day, holidays):
            remaining -= 1
            if remaining == 0:
                return day
        day += timedelta(days=1)


def leave_end_date(
    leave_type,
    date_start,
    holidays=(),
    is_cesarean_or_multiple=False,
    is_premature=False,
):
    """Last day of the legal leave.

    * maternity / adoption / extension: calendar days
      (``date_start + legal_days - 1``).
    * paternity: the 15th business day (CT art. 152 "días hábiles").

    Returns ``None`` when the leave type has no legal duration.
    """
    days = legal_days(
        leave_type,
        is_cesarean_or_multiple=is_cesarean_or_multiple,
        is_premature=is_premature,
    )
    if not days:
        return None
    if leave_type == "paternity":
        return add_business_days(date_start, days, holidays)
    return date_start + timedelta(days=days - 1)
