# -*- coding: utf-8 -*-
"""Bonus line: per-employee, per-period bonus amounts with legal split.

Each line records a bonus payment and splits it into:
  * ``amount_exempt``  — non-remunerative portion (excluded from IESS base)
  * ``amount_taxable`` — remunerative portion (in IESS base, décimos, vacation)

For a remunerative type, the whole amount is taxable.
For a non-remunerative type, the amount up to the statutory cap is exempt and
the excess becomes taxable (LSS Art. 11 + Acuerdos del Directorio del IESS).
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class L10nEcBonusLine(models.Model):
    """Individual bonus payment with IESS/décimo/vacation split."""
    _name = "l10n_ec.bonus.line"
    _description = "Bonus Line (Bonificación)"
    _order = "date desc, id desc"

    employee_id = fields.Many2one("hr.employee", "Employee", required=True)
    bonus_type_id = fields.Many2one(
        "l10n_ec.bonus.type", "Bonus Type", required=True
    )
    date = fields.Date("Payment Date", default=fields.Date.today, required=True)
    period = fields.Char(
        "Period",
        help="Payroll period (e.g. 2026-12) this bonus belongs to.",
    )

    amount = fields.Float("Gross Amount", required=True)
    amount_exempt = fields.Float(
        "Exempt Amount (Non-Remunerative)",
        compute="_compute_split",
        store=True,
        help="Portion excluded from the IESS contribution base "
        "(within the statutory cap).",
    )
    amount_taxable = fields.Float(
        "Taxable Amount (Remunerative)",
        compute="_compute_split",
        store=True,
        help="Portion in the IESS base, décimos and vacation.",
    )

    # --- Flags mirrored from the type for payroll reads ---
    iess_base = fields.Boolean(related="bonus_type_id.iess_base")
    decimos_base = fields.Boolean(related="bonus_type_id.decimos_base")
    vacation_base = fields.Boolean(related="bonus_type_id.vacation_base")

    payslip_id = fields.Many2one("l10n_ec.payslip", "Payslip", readonly=True)
    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("approved", "Approved"),
            ("paid", "Paid in Payslip"),
        ],
        default="draft",
        string="Status",
    )

    company_id = fields.Many2one(
        related="employee_id.company_id", store=True
    )

    @api.depends("amount", "bonus_type_id", "bonus_type_id.exempt_cap",
                 "bonus_type_id.classification")
    def _compute_split(self):
        for rec in self:
            amount = rec.amount or 0.0
            bt = rec.bonus_type_id
            if bt and bt.classification == "non_remunerative":
                cap = bt.exempt_cap or 0.0
                exempt = min(amount, cap) if cap > 0.0 else 0.0
                # Cap applies per month; excess is remunerative.
                rec.amount_exempt = round(exempt, 2)
                rec.amount_taxable = round(amount - exempt, 2)
            else:
                rec.amount_exempt = 0.0
                rec.amount_taxable = round(amount, 2)

    @api.constrains("amount")
    def _check_amount(self):
        for rec in self:
            if rec.amount < 0:
                raise ValidationError(
                    _(
                        "El monto de la bonificación no puede ser negativo. "
                        "Use una nota de crédito/débito de nómina para "
                        "reversos."
                    )
                )

    def action_approve(self):
        for rec in self:
            if rec.state != "draft":
                raise ValidationError(
                    _("Solo se pueden aprobar bonificaciones en borrador.")
                )
            rec.state = "approved"

    def action_link_payslip(self, payslip):
        """Link to payslip and mark paid."""
        for rec in self:
            rec.payslip_id = payslip.id
            rec.state = "paid"
