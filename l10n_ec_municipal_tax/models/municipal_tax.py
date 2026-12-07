# -*- coding: utf-8 -*-
"""
Liquidación de Impuestos Municipales — Ecuador (COOTAD).

Tipos de impuesto:
- Predial: 0.025%-0.5% según ordenanza (urbano/rural)
- Alcabala: 1% (Art. 535) sobre mayor valor contractual/avalúo
- ICIVI: vehículos según ordenanza
- Patente: fija según ordenanza (Arts. 546-551)
- 1,5 por mil activos totales (Art. 491)
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class L10nEcMunicipalTax(models.Model):
    """Liquidación de impuesto municipal."""

    _name = "l10n_ec.municipal.tax"
    _description = "Impuesto Municipal (Ecuador)"
    _order = "period_year desc, period_month desc"

    name = fields.Char("Nombre", compute="_compute_name", store=True)
    company_id = fields.Many2one(
        "res.company",
        "Empresa",
        required=True,
        default=lambda self: self.env.company,
    )
    period_year = fields.Integer("Año", required=True, default=lambda self: fields.Date.today().year)
    period_month = fields.Integer("Mes", default=lambda self: fields.Date.today().month)

    # --- Tipo de impuesto ---
    tax_type = fields.Selection(
        [
            ("predial", "Impuesto Predial (Arts. 493-526)"),
            ("alcabala", "Alcabala 1% (Arts. 527-537)"),
            ("icivi", "ICIVI Vehículos"),
            ("patente", "Patente Municipal (Arts. 546-551)"),
            ("activos", "1,5 por mil Activos (Art. 491)"),
        ],
        string="Tipo de Impuesto",
        required=True,
        default="predial",
    )

    # --- Base ---
    property_id = fields.Many2one(
        "l10n_ec.municipal.property",
        "Predio",
        help="Predio inmobiliario (para impuesto predial).",
    )
    base_amount = fields.Float(
        "Base Imponible",
        required=True,
        help="Avalúo catastral, valor contractual o activos totales según tipo.",
    )
    tax_rate = fields.Float(
        "Tasa (%)",
        required=True,
        help="Tasa según ordenanza municipal.  "
             "Alcabala: 1% (Art. 535).  "
             "Predial: variable 0.025%-0.5%.",
    )

    # --- Cálculo ---
    tax_amount = fields.Float(
        "Impuesto",
        compute="_compute_tax_amount",
        store=True,
    )
    discount = fields.Float(
        "Descuento Pronto Pago",
        help="COOTAD Art. 512: descuentos 10→2% ene-jun.",
    )
    surcharge = fields.Float(
        "Recargo por Mora",
        help="COOTAD Art. 512: recargo 10% desde julio.",
    )
    total_amount = fields.Float(
        "Total a Pagar",
        compute="_compute_total",
        store=True,
    )

    # --- Estado ---
    state = fields.Selection(
        [
            ("draft", "Borrador"),
            ("confirmed", "Confirmado"),
            ("paid", "Pagado"),
        ],
        string="Estado",
        default="draft",
    )
    due_date = fields.Date("Fecha Vencimiento")
    payment_date = fields.Date("Fecha de Pago")

    # ==================================================================
    # Computes
    # ==================================================================
    @api.depends("tax_type", "period_year", "period_month")
    def _compute_name(self):
        type_labels = dict(self._fields["tax_type"].selection)
        for rec in self:
            rec.name = _("%s %d/%02d") % (
                type_labels.get(rec.tax_type, rec.tax_type),
                rec.period_year,
                rec.period_month or 12,
            )

    @api.depends("base_amount", "tax_rate")
    def _compute_tax_amount(self):
        for rec in self:
            rec.tax_amount = rec.base_amount * rec.tax_rate / 100.0

    @api.depends("tax_amount", "discount", "surcharge")
    def _compute_total(self):
        for rec in self:
            rec.total_amount = rec.tax_amount - rec.discount + rec.surcharge

    # ==================================================================
    # Validaciones
    # ==================================================================
    @api.constrains("tax_rate")
    def _check_rate(self):
        for rec in self:
            if rec.tax_rate < 0:
                raise ValidationError(
                    _("La tasa no puede ser negativa.")
                )
            if rec.tax_type == "alcabala" and rec.tax_rate != 1.0:
                raise ValidationError(
                    _("COOTAD Art. 535: la alcabala es del 1%%.  "
                      "Valor ingresado: %s%%.") % rec.tax_rate
                )

    @api.constrains("base_amount")
    def _check_base(self):
        for rec in self:
            if rec.base_amount < 0:
                raise ValidationError(
                    _("La base imponible no puede ser negativa.")
                )

    @api.constrains("tax_amount", "discount", "surcharge")
    def _check_total_non_negative(self):
        for rec in self:
            if rec.total_amount < 0:
                raise ValidationError(
                    _("El total a pagar no puede ser negativo.  "
                      "Verifique descuentos y recargos.")
                )

    # ==================================================================
    # Métodos de negocio
    # ==================================================================
    def _l10n_ec_calc_quick_pay_discount(self, payment_date):
        """COOTAD Art. 512: descuento/recargo por pronto pago.

        :param payment_date: fecha de pago
        :return: dict con descuento o recargo
        """
        self.ensure_one()
        month = payment_date.month
        if month <= 6:
            # Ene-Jun: descuento 10% → 2% (decreciente)
            discount_pct = 10.0 - (month - 1) * 1.6
            return {
                "type": "discount",
                "percent": max(2.0, discount_pct),
                "amount": self.tax_amount * max(2.0, discount_pct) / 100.0,
            }
        else:
            # Jul-Dic: recargo 10%
            return {
                "type": "surcharge",
                "percent": 10.0,
                "amount": self.tax_amount * 10.0 / 100.0,
            }

    def _l10n_ec_confirm(self):
        """Confirma la liquidación del impuesto."""
        self.ensure_one()
        self.state = "confirmed"

    def _l10n_ec_mark_paid(self, payment_date=None):
        """Marca como pagado."""
        self.ensure_one()
        self.write({
            "state": "paid",
            "payment_date": payment_date or fields.Date.today(),
        })
