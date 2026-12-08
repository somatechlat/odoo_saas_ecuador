# -*- coding: utf-8 -*-
"""Sale order integration: auto-compute commission on confirmation.

When a sale order is confirmed, the commission is computed based on
the salesperson's commission plan and stored as a commission line.
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class SaleOrderEC(models.Model):
    """Sale order with commission computation."""
    _inherit = "sale.order"

    l10n_ec_commission_plan_id = fields.Many2one(
        "l10n_ec.commission.plan",
        string="Commission Plan",
        compute="_compute_commission_plan",
        store=True,
        readonly=False,
    )
    l10n_ec_commission_amount = fields.Float(
        string="Commission Amount",
        compute="_compute_commission",
        store=True,
    )
    l10n_ec_commission_line_ids = fields.One2many(
        "l10n_ec.commission.line",
        "sale_order_id",
        string="Commission Lines",
    )

    @api.depends("user_id")
    def _compute_commission_plan(self):
        """Default commission plan from salesperson's contract."""
        for order in self:
            if not order.l10n_ec_commission_plan_id:
                # Try to find plan from employee's contract
                employee = order.user_id.employee_id
                if employee:
                    plan = self.env["l10n_ec.commission.plan"].search(
                        [("company_id", "=", order.company_id.id)],
                        limit=1,
                    )
                    order.l10n_ec_commission_plan_id = plan

    @api.depends(
        "amount_untaxed",
        "amount_total",
        "l10n_ec_commission_plan_id",
        "order_line.margin",
    )
    def _compute_commission(self):
        """Compute commission on the order."""
        for order in self:
            plan = order.l10n_ec_commission_plan_id
            if not plan:
                order.l10n_ec_commission_amount = 0.0
                continue

            margin = sum(order.order_line.mapped("margin"))
            result = plan.compute_commission(
                sale_amount=order.amount_untaxed,
                margin=margin,
            )
            order.l10n_ec_commission_amount = result["amount"]

    def action_confirm(self):
        """On confirmation: create commission line for the salesperson."""
        res = super().action_confirm()
        for order in self:
            if order.l10n_ec_commission_plan_id and order.l10n_ec_commission_amount > 0:
                employee = order.user_id.employee_id
                if employee:
                    margin = sum(order.order_line.mapped("margin"))
                    result = order.l10n_ec_commission_plan_id.compute_commission(
                        sale_amount=order.amount_untaxed,
                        margin=margin,
                    )
                    self.env["l10n_ec.commission.line"].create({
                        "sale_order_id": order.id,
                        "employee_id": employee.id,
                        "plan_id": order.l10n_ec_commission_plan_id.id,
                        "date": fields.Date.today(),
                        "base_amount": order.amount_untaxed,
                        "commission_amount": result["amount"],
                        "tier_applied": result.get("tier_applied") or "",
                        "commission_percent": (
                            order.l10n_ec_commission_plan_id.default_percent
                        ),
                    })
        return res
