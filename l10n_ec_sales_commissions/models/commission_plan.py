# -*- coding: utf-8 -*-
"""Sales commission plan model.

Defines commission structures for sales teams.  Commissions in Ecuador
are part of the worker's remuneration (LSS Art. 11: full remuneration
for IESS contributions; CT Art. 95: remuneration includes variable pay).

Legal base:
  * LSS Art. 11: commission income is part of the IESS contribution base
  * CT Art. 95: remuneration = wages + variable pay (commissions, bonuses)
  * CT Art. 111: décimo tercero includes all perceived income
  * CT Art. 69/71: vacation base includes commissions
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class L10nEcCommissionPlan(models.Model):
    """Commission plan defining rates and tiers for sales commissions."""
    _name = "l10n_ec.commission.plan"
    _description = "Sales Commission Plan"
    _order = "name"

    name = fields.Char("Plan Name", required=True)
    active = fields.Boolean(default=True)
    company_id = fields.Many2one(
        "res.company", default=lambda self: self.env.company
    )

    commission_type = fields.Selection(
        [
            ("percentage", "Percentage of Sale"),
            ("fixed_per_unit", "Fixed Amount per Unit"),
            ("tiered", "Tiered by Target"),
            ("margin", "Percentage of Margin"),
        ],
        string="Commission Type",
        default="percentage",
        required=True,
    )

    base_amount = fields.Selection(
        [
            ("untaxed", "Untaxed Amount"),
            ("total", "Total Amount (incl. tax)"),
            ("margin", "Margin (Sale - Cost)"),
        ],
        string="Commission Base",
        default="untaxed",
        help="Base amount for commission calculation.\n"
        "LSS Art. 11: commission is part of remuneration for IESS.",
    )

    default_percent = fields.Float(
        string="Default Commission %",
        default=3.0,
        help="Default commission rate when no tier applies.",
    )

    # --- Tiered commission (target-based) ---
    tier_ids = fields.One2many(
        "l10n_ec.commission.tier", "plan_id", string="Tiers"
    )

    # --- Cap ---
    max_monthly_commission = fields.Float(
        string="Monthly Cap",
        default=0.0,
        help="Maximum commission per month per salesperson. "
        "0 = no cap.",
    )

    # --- Clawback ---
    clawback_days = fields.Integer(
        string="Clawback Period (days)",
        default=30,
        help="Days after sale within which returns/credit notes "
        "reduce the commission (clawback). "
        "Ley 21 Art. 45: 15-day consumer return right.",
    )

    # --- IESS treatment ---
    iess_included = fields.Boolean(
        string="Include in IESS Base",
        default=True,
        readonly=True,
        help="Commissions are ALWAYS included in the IESS contribution "
        "base (LSS Art. 11). This field documents the legal requirement.",
    )

    decimos_included = fields.Boolean(
        string="Include in Décimos",
        default=True,
        readonly=True,
        help="Commissions count toward décimo tercero/cuarto "
        "(CT Art. 111: all perceived income).",
    )

    vacation_included = fields.Boolean(
        string="Include in Vacation Base",
        default=True,
        readonly=True,
        help="Commissions count toward vacation pay "
        "(CT Art. 71: 1/24 of everything perceived).",
    )

    notes = fields.Text("Notes")

    def compute_commission(self, sale_amount, product_units=0.0, margin=0.0):
        """Compute commission amount for a given sale.

        Returns dict: {"amount": float, "tier_applied": str or None}
        """
        self.ensure_one()

        if self.commission_type == "percentage":
            amount = sale_amount * self.default_percent / 100.0
            return {"amount": round(amount, 2), "tier_applied": None}

        if self.commission_type == "fixed_per_unit":
            amount = product_units * self.default_percent
            return {"amount": round(amount, 2), "tier_applied": None}

        if self.commission_type == "margin":
            amount = margin * self.default_percent / 100.0
            return {"amount": round(amount, 2), "tier_applied": None}

        if self.commission_type == "tiered":
            # Find the applicable tier based on cumulative sales
            tier = self._find_tier(sale_amount)
            if tier:
                amount = sale_amount * tier.percent / 100.0
                return {
                    "amount": round(amount, 2),
                    "tier_applied": tier.name,
                }
            # No tier matched — use default
            amount = sale_amount * self.default_percent / 100.0
            return {"amount": round(amount, 2), "tier_applied": "default"}

        return {"amount": 0.0, "tier_applied": None}

    def _find_tier(self, amount):
        """Find the highest tier whose threshold ≤ amount."""
        self.ensure_one()
        applicable = self.tier_ids.filtered(
            lambda t: t.threshold <= amount
        )
        return applicable.sorted("threshold", reverse=True)[:1]


class L10nEcCommissionTier(models.Model):
    """Tiered commission threshold."""
    _name = "l10n_ec.commission.tier"
    _description = "Commission Tier"
    _order = "threshold asc"

    plan_id = fields.Many2one(
        "l10n_ec.commission.plan", required=True, ondelete="cascade"
    )
    name = fields.Char("Tier Name", required=True)
    threshold = fields.Float(
        "Minimum Amount",
        required=True,
        help="Minimum cumulative sales to reach this tier.",
    )
    percent = fields.Float(
        "Commission %",
        required=True,
        help="Commission rate for this tier.",
    )

    @api.constrains("threshold", "percent")
    def _check_tier_values(self):
        for rec in self:
            if rec.threshold < 0:
                raise ValidationError(
                    _("El umbral no puede ser negativo.")
                )
            if rec.percent < 0 or rec.percent > 100:
                raise ValidationError(
                    _(
                        "La comisión debe estar entre 0%% y 100%%."
                    )
                )
