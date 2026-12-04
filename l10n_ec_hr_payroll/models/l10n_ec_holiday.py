# -*- coding: utf-8 -*-
"""Ecuadorian national public holidays (CT art. 55 — días de descanso
obligatorio). Work performed on these dates is *extraordinaria* (+100%).

The official calendar is seeded in ``data/l10n_ec_holiday_data.xml``; years
without records fall back to the pure Easter-based computation in
``l10n_ec_payroll_calc.ec_holidays``. The list is readable from other
modules (e.g. ``mcp_server`` may mirror it read-only).
"""
from odoo import fields, models


class L10nEcHoliday(models.Model):
    _name = "l10n_ec.holiday"
    _description = "Ecuadorian Public Holiday"
    _order = "date"

    name = fields.Char(required=True, translate=True)
    date = fields.Date(required=True, index=True)

    _sql_constraints = [
        ("date_uniq", "unique(date)", "Only one holiday per date is allowed."),
    ]
