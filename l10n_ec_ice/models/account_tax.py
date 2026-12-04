# -*- coding: utf-8 -*-
"""Ecuador ICE (Impuesto a los Consumos Especiales) tax computation.

``_compute_amount`` is the single source of truth for the ICE math
(specific, specific-with-content, ad valorem and mixed tariffs — LRTI
arts. 75-82). The tests exercise it directly with real category records.

Odoo 18 note: ``account.tax`` no longer defines ``_compute_amount`` — the
tax engine dispatches through ``_eval_tax_amount_fixed_amount``,
``_eval_tax_amount_price_included`` and ``_eval_tax_amount_price_excluded``
(``account/models/account_tax.py``). This module implements
``_compute_amount`` and delegates those engine hooks to it, so real
invoices compute exactly the amounts the tests assert. The hooks and the
product-field extension are Python-side only (the JS mirror of the tax
engine does not know ICE).
"""
from odoo import api, fields, models
from odoo.exceptions import ValidationError

# Product fields the ICE math needs inside the tax evaluation context.
ICE_PRODUCT_FIELDS = {"l10n_ec_ice_unit_content", "l10n_ec_ice_unit_volume"}


class AccountTax(models.Model):
    _inherit = "account.tax"

    l10n_ec_ice_category_id = fields.Many2one(
        "l10n_ec.ice.category", string="ICE Category (SRI)"
    )

    # ------------------------------------------------------------------
    # ICE math (single source of truth)
    # ------------------------------------------------------------------
    def _ice_category(self):
        """Return the ICE category of this tax, or None if it is not ICE."""
        self.ensure_one()
        if self.country_id.code != "EC":
            return None
        return self.l10n_ec_ice_category_id or None

    @api.model
    def _ice_product_value(self, product, field_name, default):
        """Read ``field_name`` from a product record or an evaluation dict."""
        if not product:
            return default
        if isinstance(product, dict):
            value = product.get(field_name)
        else:
            value = getattr(product, field_name, None)
        return value if value else default

    def _compute_amount(
        self, base_amount, price_unit, quantity=1.0, product=None, partner=None
    ):
        """
        Compute the ICE (or standard) tax amount for one line.

        Handles Specific (quantity-based), Specific-with-Content
        (alcohol LAP / sugar grams), Ad Valorem (percentage of the base
        determined per LRTI art. 76) and Mixed tariffs (LRTI art. 82
        GRUPO IV: specific rate per liter of pure alcohol PLUS 75% ad
        valorem over the excess of the reference value of
        Res. NAC-DGERCGC25-00000042 — USD 4,72 per liter of beverage).

        ``product`` may be a ``product.product`` record or the product
        values dict of the tax evaluation context.
        """
        self.ensure_one()
        ice_cat = self._ice_category()

        if not ice_cat:
            # Odoo 18 removed account.tax._compute_amount: replicate the
            # price-excluded evaluators of the standard engine.
            if self.amount_type == "fixed":
                sign = -1 if price_unit < 0 else 1
                return sign * quantity * self.amount
            # 'percent' (and 'division' price-excluded equivalent)
            return base_amount * self.amount / 100.0

        # 1. Ad Valorem: % of the tax base (LRTI art. 76)
        if ice_cat.type == "ad_valorem":
            return base_amount * (ice_cat.ad_valorem_rate / 100)

        # Content factor (pure alcohol liters / sugar grams) per unit.
        content = self._ice_product_value(
            product, "l10n_ec_ice_unit_content", 1.0
        )

        # 2. Specific: Fixed Amount per Unit
        if ice_cat.type == "specific":
            return quantity * ice_cat.specific_rate

        # 3. Specific with Content (Alcohol LAP / Sugar)
        if ice_cat.type == "specific_content":
            return quantity * content * ice_cat.specific_rate

        # 4. Mixed (LRTI art. 82 GRUPO IV): specific per LAP + ad valorem
        #    over the excess of the reference value per liter of beverage.
        if ice_cat.type == "mixed_content":
            specific = quantity * content * ice_cat.specific_rate
            volume = self._ice_product_value(
                product, "l10n_ec_ice_unit_volume", 1.0
            )
            price_per_liter = price_unit / volume if volume else price_unit
            excess = max(0.0, price_per_liter - ice_cat.price_threshold)
            ad_valorem = (
                quantity * volume * excess * (ice_cat.ad_valorem_rate / 100)
            )
            return specific + ad_valorem

        return 0.0

    # ------------------------------------------------------------------
    # Odoo 18 tax engine hooks — delegate to ``_compute_amount``
    # ------------------------------------------------------------------
    def _eval_taxes_computation_prepare_product_fields(self):
        field_names = super()._eval_taxes_computation_prepare_product_fields()
        return set(field_names) | ICE_PRODUCT_FIELDS

    def _eval_tax_amount_fixed_amount(self, batch, raw_base, evaluation_context):
        if self._ice_category():
            return self._compute_amount(
                raw_base,
                evaluation_context["price_unit"],
                evaluation_context["quantity"],
                product=evaluation_context.get("product"),
            )
        return super()._eval_tax_amount_fixed_amount(
            batch, raw_base, evaluation_context
        )

    def _eval_tax_amount_price_included(self, batch, raw_base, evaluation_context):
        # ICE taxes must be price-excluded (see constraint below); this
        # branch only runs in special_mode total_included computations.
        if self._ice_category():
            return self._compute_amount(
                raw_base,
                evaluation_context["price_unit"],
                evaluation_context["quantity"],
                product=evaluation_context.get("product"),
            )
        return super()._eval_tax_amount_price_included(
            batch, raw_base, evaluation_context
        )

    def _eval_tax_amount_price_excluded(self, batch, raw_base, evaluation_context):
        if self._ice_category():
            return self._compute_amount(
                raw_base,
                evaluation_context["price_unit"],
                evaluation_context["quantity"],
                product=evaluation_context.get("product"),
            )
        return super()._eval_tax_amount_price_excluded(
            batch, raw_base, evaluation_context
        )

    # ------------------------------------------------------------------
    # Validation
    # ------------------------------------------------------------------
    @api.constrains("price_include_override", "l10n_ec_ice_category_id", "amount_type")
    def _check_ice_price_include(self):
        """ICE is computed on the base determined per LRTI art. 76 and must
        not be embedded in the price (the mixed tariff is not a simple
        percentage).

        Odoo 18: ``account.tax.price_include`` is a NON-STORED computed
        field backed by the writeable ``price_include_override`` and the
        company default (``account_price_include``); the constraint
        therefore watches the writeable field and validates the EFFECTIVE
        ``price_include`` (which also covers a company default of
        "tax included") on every create/write of the tax.
        """
        for rec in self:
            if rec.l10n_ec_ice_category_id and (
                rec.price_include or rec.price_include_override == "tax_included"
            ):
                raise ValidationError(
                    "Los impuestos ICE no pueden ser 'impuestos incluidos en "
                    "el precio': la tarifa se determina sobre la base del "
                    "art. 76 de la LRTI (art. 82 para tarifas específicas y "
                    "mixtas)."
                )
