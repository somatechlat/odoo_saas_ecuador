# -*- coding: utf-8 -*-
"""Vacation scheduling on the contract — CT arts. 72-73 (fraccionamiento).

Art. 73: the vacation period must be stated in the written contract; when
it is not, the employer must notify the worker of the period THREE MONTHS
in advance. Art. 72: vacation is an irrenunciable right — it may be enjoyed
in fractions (fraccionamiento) but cannot be replaced by money while the
contract is in force (see l10n_ec.vacation.ledger constraints).
"""
from odoo import models, fields, api
from odoo.exceptions import ValidationError
from odoo.tools.translate import _


class HrContractVacation(models.Model):
    _inherit = "hr.contract"

    l10n_ec_vacation_period_stipulated = fields.Boolean(
        "Vacation Period Stipulated in Contract",
        default=False,
        help="When checked, the vacation period is stipulated in the written "
        "contract (CT art. 73, first paragraph) and no notice is required.",
    )
    l10n_ec_vacation_period_start = fields.Date(
        "Vacation Period Start",
        help="First day of the vacation period granted to the worker "
        "(CT art. 73).",
    )
    l10n_ec_vacation_notice_date = fields.Date(
        "Vacation Notice Date",
        help="Date the employer notified the worker of the vacation period "
        "(CT art. 73, second paragraph): at least 3 months before the start "
        "when the written contract does not stipulate the period.",
    )

    @api.constrains(
        "l10n_ec_vacation_period_start",
        "l10n_ec_vacation_notice_date",
        "l10n_ec_vacation_period_stipulated",
    )
    def _check_vacation_notice(self):
        """CT art. 73: 3-month notice unless the contract stipulates it."""
        for contract in self:
            if (
                contract.l10n_ec_vacation_period_stipulated
                or not contract.l10n_ec_vacation_period_start
            ):
                continue
            if not contract.l10n_ec_vacation_notice_date:
                raise ValidationError(
                    _(
                        "CT art. 73: when the written contract does not "
                        "stipulate the vacation period, the employer must "
                        "notify the worker 3 months in advance. Set the "
                        "notice date (or mark the period as stipulated in "
                        "the contract)."
                    )
                )
            days = (
                contract.l10n_ec_vacation_period_start
                - contract.l10n_ec_vacation_notice_date
            ).days
            if days < 90:
                raise ValidationError(
                    _(
                        "CT art. 73: the vacation period must be notified at "
                        "least 3 months (90 days) in advance — only %(days)d "
                        "days were given."
                    )
                    % {"days": days}
                )
