# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
#
# Copyright 2026 Somatech.dev
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
"""
Campos SRI de account.move (contrato de nombres de la auditoría).

* ``l10n_ec_forma_pago``: forma de pago del catálogo oficial
  (``l10n_ec.payment.method``, Ficha Técnica SRI). REGLA DE VALOR POR
  DEFECTO al crear el asiento: diario de caja ("efectivo") → código 01
  ("Sin utilización del sistema financiero"); cualquier otro → código 20
  ("Otros con utilización del sistema financiero"). Un valor provisto
  explícitamente se respeta.
* ``l10n_ec_supplier_authorization``: autorización del proveedor (número de
  autorización del comprobante sustento en compras).
"""
from odoo import api, fields, models


class AccountMove(models.Model):
    _inherit = "account.move"

    l10n_ec_forma_pago = fields.Many2one(
        "l10n_ec.payment.method",
        string="Forma de Pago (SRI)",
        help="Forma de pago según el catálogo SRI (Ficha Técnica de "
             "Comprobantes Electrónicos). Valor por defecto al crear: "
             "efectivo (diario de caja) → código 01; otro → código 20. "
             "Puede cambiarse manualmente.",
    )
    l10n_ec_supplier_authorization = fields.Char(
        string="Autorización del Proveedor",
        help="Número de autorización del comprobante del proveedor "
             "(sustento tributario de la compra).",
    )

    @api.model_create_multi
    def create(self, vals_list):
        moves = super().create(vals_list)
        PaymentMethod = self.env["l10n_ec.payment.method"].sudo()
        cash_method = PaymentMethod.search([("code", "=", "01")], limit=1)
        other_method = PaymentMethod.search([("code", "=", "20")], limit=1)
        # El diario puede llegar por vals o por su valor por defecto, por eso
        # la regla se aplica DESPUÉS de super().create() (journal_id resuelto)
        # y sólo cuando el valor no fue provisto explícitamente.
        for move, vals in zip(moves, vals_list):
            if vals.get("l10n_ec_forma_pago"):
                continue
            method = cash_method if move.journal_id.type == "cash" else other_method
            move.l10n_ec_forma_pago = method
        return moves
