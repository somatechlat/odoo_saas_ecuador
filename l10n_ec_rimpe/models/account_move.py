# -*- coding: utf-8 -*-
from odoo import models

# SRI formas de pago considered "electronic" (with utilization of the
# financial system other than cheque/endorsement): compensación de deudas,
# tarjeta de débito, dinero electrónico, tarjeta prepago, tarjeta de
# crédito, otros con utilización del sistema financiero.
_RIMPE_ELECTRONIC_PAYMENT_CODES = {"15", "16", "17", "18", "19", "20"}


class AccountMove(models.Model):
    _inherit = "account.move"

    # SRI Tabla 19 (Res. NAC-DGERCGC26-00000009, RO 4o Sup. 233):
    #   332: Otras compras no sujetas a retención (0%) — incluye el régimen
    #        RIMPE - Negocios Populares; aplica con cualquier forma de pago.
    #   343: Otras retenciones aplicables el 1% (1%) — incluye el régimen
    #        RIMPE - Emprendedores; aplica con cualquier forma de pago,
    #        inclusive tarjetas de crédito y débito (sri.gob.ec/es/rimpe).
    # (Los códigos 332B/343A corresponden a compra de bienes inmuebles /
    #  energía eléctrica, NO a RIMPE.)
    _RIMPE_IR_CODES = {
        "popular_business": "332",
        "entrepreneur": "343",
    }

    def _l10n_ec_rimpe_is_electronic_payment(self):
        """True when the invoice's forma de pago is an electronic medium.

        RIMPE Emprendedores: "cuando el pago sea electrónico no se
        efectuará la retención del IVA" (sri.gob.ec/es/rimpe). The 1% IR
        retention (code 343) applies with ANY payment form.

        Note: l10n_ec_base auto-fills ``l10n_ec_forma_pago`` on create
        (cash journal -> 01, any other journal -> 20), so a move only
        counts as non-electronic when a non-electronic code (e.g. 01
        efectivo, 02 cheque) is actually declared.
        """
        self.ensure_one()
        forma = getattr(self, "l10n_ec_forma_pago", False)
        return bool(forma) and forma.code in _RIMPE_ELECTRONIC_PAYMENT_CODES

    def _l10n_ec_resolve_withholding_code(self, product, tax_type, activity, partner):
        """RIMPE vendors: the regime status beats product-explicit codes.

        * renta: code 332 (0%) for Negocios Populares, 343 (1%) for
          Emprendedores, on every purchase regardless of the line nature.
        * iva: no IVA retention on RIMPE Emprendedores when the payment is
          electronic; otherwise the general tariff applies. Negocios
          Populares invoices carry no IVA (their fixed fee covers it), so
          no IVA retention arises.
        """
        rimpe_type = partner.l10n_ec_rimpe_type if partner else "none"
        if tax_type == "renta" and rimpe_type in self._RIMPE_IR_CODES:
            code = self._RIMPE_IR_CODES[rimpe_type]
            return self.env["l10n_ec.withholding.tax"].search(
                [("type", "=", "renta"), ("code", "=", code)], limit=1
            )
        if (
            tax_type == "iva"
            and rimpe_type == "entrepreneur"
            and self
            and self._name == "account.move"
            and self._l10n_ec_rimpe_is_electronic_payment()
        ):
            return self.env["l10n_ec.withholding.tax"]
        return super()._l10n_ec_resolve_withholding_code(
            product, tax_type, activity, partner
        )

    def _get_rimpe_retention_code(self, partner):
        """SRI Tabla 19 retention code for a RIMPE partner (or None)."""
        return self._RIMPE_IR_CODES.get(
            getattr(partner, "l10n_ec_rimpe_type", "none")
        )
