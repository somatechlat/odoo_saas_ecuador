# -*- coding: utf-8 -*-
"""
Liquidación de Impuestos Municipales — Ecuador (COOTAD).

Tipos de impuesto:
- Predial: 0.025%-0.5% urbano (Art. 504) / 0.025%-0.3% rural (Art. 517)
- Alcabala: 1% (Art. 535); base = mayor valor entre el valor de
  transferencia y el avalúo catastral (Art. 532)
- ICIVI: vehículos según ordenanza
- Patente: fija según ordenanza (Arts. 546-551)
- 1,5 por mil activos totales (Art. 491)
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

# COOTAD Art. 504 (predio urbano): tarifa 0,025% a 0,5%.
# COOTAD Art. 517 (predio rural): tarifa 0,025% a 0,3%.
PREDIAL_RATE_BANDS = {
    "urban": (0.025, 0.5),
    "rural": (0.025, 0.3),
}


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
        compute="_compute_base_amount",
        store=True,
        readonly=False,
        help="Avalúo catastral, valor contractual o activos totales según "
             "tipo.  Alcabala (Art. 532): mayor valor entre el valor de "
             "transferencia y el avalúo catastral.",
    )
    transfer_price = fields.Float(
        "Valor de Transferencia",
        help="COOTAD Art. 532: valor contractual de la transferencia.  "
             "La base imponible de la alcabala es el mayor valor entre "
             "este valor y el avalúo catastral.",
    )
    tax_rate = fields.Float(
        "Tasa (%)",
        required=True,
        help="Tasa según ordenanza municipal.  "
             "Alcabala: 1% (Art. 535).  "
             "Predial: 0.025%-0.5% urbano (Art. 504), "
             "0.025%-0.3% rural (Art. 517).",
    )

    # --- Cálculo ---
    tax_amount = fields.Float(
        "Impuesto",
        compute="_compute_tax_amount",
        store=True,
    )
    discount = fields.Float(
        "Descuento Pronto Pago",
        help="COOTAD Art. 512: descuentos por pronto pago ene-jun — "
             "1ª quincena 10, 8, 6, 4, 3, 2%; "
             "2ª quincena 9, 7, 5, 3, 2, 1%.",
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

    @api.depends("tax_type", "transfer_price", "property_id", "property_id.cadastral_value")
    def _compute_base_amount(self):
        """COOTAD Art. 532: base de la alcabala = mayor valor entre el valor
        de transferencia y el avalúo catastral."""
        for rec in self:
            if rec.tax_type == "alcabala":
                cadastral = rec.property_id.cadastral_value if rec.property_id else 0.0
                rec.base_amount = max(rec.transfer_price or 0.0, cadastral)
            else:
                # Demás impuestos: la base se ingresa manualmente (avalúo,
                # activos totales, etc.); se conserva el valor actual.
                rec.base_amount = rec.base_amount or 0.0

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
    @api.constrains("tax_rate", "tax_type", "property_id")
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
            if rec.tax_type == "predial":
                # COOTAD Art. 504 (urbano) / Art. 517 (rural): la tasa del
                # impuesto predial debe respetar los límites de ley.
                zone = rec.property_id.property_type if rec.property_id else "urban"
                zone = zone or "urban"
                min_rate, max_rate = PREDIAL_RATE_BANDS[zone]
                if rec.tax_rate < min_rate or rec.tax_rate > max_rate:
                    art = "517" if zone == "rural" else "504"
                    raise ValidationError(
                        _("COOTAD Art. %s: la tasa del impuesto predial "
                          "(predio %s) debe estar entre %s%% y %s%%.  "
                          "Valor ingresado: %s%%.")
                        % (art, zone, min_rate, max_rate, rec.tax_rate)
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

        Tabla legal de descuentos (ene-jun), según quincena de pago:

        =============  ==========  ==========
        Mes            1ª quincena 2ª quincena
        =============  ==========  ==========
        Enero               10%         9%
        Febrero              8%         7%
        Marzo                6%         5%
        Abril                4%         3%
        Mayo                 3%         2%
        Junio                2%         1%
        =============  ==========  ==========

        Desde julio: recargo del 10%.

        :param payment_date: fecha de pago
        :return: dict con descuento o recargo
        """
        self.ensure_one()
        # COOTAD Art. 512: (1ª quincena, 2ª quincena) por mes.
        TABLE = {1: (10, 9), 2: (8, 7), 3: (6, 5), 4: (4, 3), 5: (3, 2), 6: (2, 1)}
        month = payment_date.month
        if month <= 6:
            pct = TABLE[month][0 if payment_date.day <= 15 else 1]
            return {
                "type": "discount",
                "percent": pct,
                "amount": self.tax_amount * pct / 100.0,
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
