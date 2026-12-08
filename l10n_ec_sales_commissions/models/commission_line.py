# -*- coding: utf-8 -*-
"""Commission line: tracks individual commission accruals.

Each line links a sale order to a commission amount, ready for
payslip integration.  Commissions are part of remuneration (LSS Art. 11,
CT Art. 95) and flow into IESS base, décimos, and vacation pay.
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class L10nEcCommissionLine(models.Model):
    """Individual commission accrual linked to a sale."""
    _name = "l10n_ec.commission.line"
    _description = "Commission Line"
    _order = "date desc"

    sale_order_id = fields.Many2one(
        "sale.order", string="Sale Order", required=True, ondelete="cascade"
    )
    employee_id = fields.Many2one(
        "hr.employee", string="Salesperson", required=True
    )
    plan_id = fields.Many2one(
        "l10n_ec.commission.plan", string="Commission Plan", required=True
    )
    date = fields.Date(
        "Accrual Date", default=fields.Date.today, required=True
    )
    base_amount = fields.Float("Base Amount", required=True)
    commission_percent = fields.Float("Commission %")
    commission_amount = fields.Float("Commission Amount", required=True)
    tier_applied = fields.Char("Tier Applied")

    state = fields.Selection(
        [
            ("accrued", "Accrued"),
            ("approved", "Approved"),
            ("paid", "Paid in Payslip"),
            ("clawed_back", "Clawed Back"),
        ],
        default="accrued",
        string="Status",
    )

    clawback_amount = fields.Float(
        "Clawback Amount",
        help="Amount deducted due to returns/credit notes within "
        "the clawback period (plan clawback_days).",
    )

    payslip_id = fields.Many2one(
        "l10n_ec.payslip", string="Payslip", readonly=True
    )

    company_id = fields.Many2one(
        related="sale_order_id.company_id", store=True
    )

    @api.constrains("commission_amount", "base_amount")
    def _check_amounts(self):
        for rec in self:
            if rec.commission_amount < 0:
                raise ValidationError(
                    _("La comisión no puede ser negativa.")
                )
            if rec.base_amount < 0:
                raise ValidationError(
                    _("El monto base no puede ser negativo.")
                )

    def action_approve(self):
        for rec in self:
            if rec.state != "accrued":
                raise ValidationError(
                    _("Solo se pueden aprobar comisiones en estado "
                      "'Acumulada'.")
                )
            rec.state = "approved"

    def action_link_payslip(self, payslip):
        """Link commission to payslip and mark as paid."""
        for rec in self:
            rec.payslip_id = payslip.id
            rec.state = "paid"

    def action_clawback(self, amount):
        """Apply clawback for returns/credit notes."""
        for rec in self:
            if amount > rec.commission_amount:
                raise ValidationError(
                    _("El clawback no puede exceder la comisión original.")
                )
            rec.clawback_amount = amount
            if amount >= rec.commission_amount:
                rec.state = "clawed_back"
