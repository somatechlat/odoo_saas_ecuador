# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
#
# Copyright 2026 Somatech.dev
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).

"""
Pure-python depreciation schedules for l10n_ec_asset (LORTI Art. 28 num. 6).

Standalone unit tests (no Odoo runtime):

    python3 l10n_ec_asset/tests/test_depreciation.py

The math is deliberately ORM-free so the same function is unit-testable and
the model layer only converts the returned dicts into ORM records.

Method: straight line ("lineal").  The yearly rate (e.g. the LORTI 33% for
computers, 3 useful years) is spread over ``useful_life_years * 12`` monthly
lines.  Because the yearly rate x life is often slightly under 100%
(33% x 3 years = 99%), the LAST line absorbs the remaining depreciable
value so the asset is always fully depreciated - no leaked cents on the
books.  When the rate x life exceeds 100%, the schedule simply stops once
the depreciable value is exhausted.

The value in ``remaining_value`` includes the residual value: it is the
book value of the asset (acquisition value minus accumulated depreciation).
"""

import calendar
from datetime import date

__all__ = ["linear_depreciation_schedule"]


def _add_month(value, months):
    """``value`` shifted by ``months`` keeping the day (clamped per month)."""
    month_index = value.month - 1 + months
    year = value.year + month_index // 12
    month = month_index % 12 + 1
    day = min(value.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def linear_depreciation_schedule(acquisition_value, residual_value,
                                 annual_rate, useful_life_years, start_date):
    """Straight-line monthly depreciation schedule.

    :param acquisition_value: cost of the asset
    :param residual_value: value that stays on the books at the end
    :param annual_rate: depreciation rate in PERCENT per year (e.g. 33.0)
    :param useful_life_years: useful life in years (integer)
    :param start_date: date of the first depreciation line
    :returns: list of dicts ``{'date', 'amount', 'depreciated_value',
              'remaining_value'}`` - one per month, chronological.
              ``depreciated_value`` is the accumulated depreciation and
              ``remaining_value`` the book value (incl. residual value).

    Raises ``ValueError`` on non-positive rate or useful life.  Returns an
    empty list when there is nothing to depreciate (acquisition value at or
    below the residual value).
    """
    rate = float(annual_rate)
    years = int(useful_life_years)
    if rate <= 0:
        raise ValueError("annual_rate must be > 0")
    if years <= 0:
        raise ValueError("useful_life_years must be > 0")

    acquisition_value = float(acquisition_value or 0.0)
    residual_value = float(residual_value or 0.0)
    depreciable_value = round(acquisition_value - residual_value, 2)
    if depreciable_value <= 0:
        return []

    total_months = years * 12
    monthly_amount = round(depreciable_value * (rate / 100.0) / 12.0, 2)

    lines = []
    accumulated = 0.0
    remaining = depreciable_value
    current_date = start_date
    for index in range(total_months):
        if remaining <= 0:
            break
        # last line (or rounding edge): absorb the remainder so the asset
        # is fully depreciated - e.g. 33% x 3y leaves 1% after 36 lines
        is_last = index == total_months - 1
        amount = remaining if is_last else min(monthly_amount, remaining)
        amount = round(amount, 2)
        if amount <= 0 and not is_last:
            current_date = _add_month(current_date, 1)
            continue
        remaining = round(remaining - amount, 2)
        accumulated = round(accumulated + amount, 2)
        lines.append({
            "date": current_date,
            "amount": amount,
            "depreciated_value": accumulated,
            "remaining_value": round(residual_value + remaining, 2),
        })
        current_date = _add_month(current_date, 1)
    return lines
