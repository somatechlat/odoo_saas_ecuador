# -*- coding: utf-8 -*-
"""
Cuotas de Amortización de Préstamos — Ecuador.
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class L10nEcLoanInstallment(models.Model):
    """Cuota de amortización de préstamo."""

    _name = "l10n_ec.loan.installment"
    _description = "Cuota de Préstamo (Ecuador)"
    _order = "loan_id, sequence"

    loan_id = fields.Many2one(
        "l10n_ec.employee.loan",
        "Préstamo",
        required=True,
        ondelete="cascade",
    )
    sequence = fields.Integer("Nº Cuota", required=True)
    due_date = fields.Date("Fecha de Vencimiento")
    capital_amount = fields.Float("Capital")
    interest_amount = fields.Float("Interés")
    total_payment = fields.Float("Cuota Total")
    remaining_balance = fields.Float("Saldo Insoluto")

    # --- Pago ---
    paid = fields.Boolean("Pagada", default=False)
    paid_date = fields.Date("Fecha de Pago")

    # ==================================================================
    # Validaciones
    # ==================================================================
    @api.constrains("capital_amount", "interest_amount")
    def _check_amounts(self):
        for rec in self:
            if rec.capital_amount < 0:
                raise ValidationError(
                    _("El capital no puede ser negativo.")
                )
            if rec.interest_amount < 0:
                raise ValidationError(
                    _("El interés no puede ser negativo.")
                )

    # ==================================================================
    # Métodos
    # ==================================================================
    def _l10n_ec_mark_paid(self):
        self.ensure_one()
        self.write({
            "paid": True,
            "paid_date": fields.Date.today(),
        })
