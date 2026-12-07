# -*- coding: utf-8 -*-
from odoo import models, fields


class PosConfig(models.Model):
    _inherit = "pos.config"

    l10n_ec_sri_active = fields.Boolean(
        string="Active SRI Electronic Invoicing", default=True
    )
    l10n_ec_entity = fields.Char(
        string="Establishment", default="001", help="SRI Establishment Code (e.g. 001)"
    )
    l10n_ec_emission_point = fields.Char(
        string="Emission Point",
        default="001",
        help="SRI Emission Point for this POS (e.g. 002)",
    )
    l10n_ec_default_partner_id = fields.Many2one(
        "res.partner", string="Default Customer (Consumidor Final)"
    )

    # --- SRI transmission policy (facturación en línea) -----------------
    l10n_ec_transmission_mode = fields.Selection(
        [
            ("online", "En línea (transmitir cada ticket)"),
            ("batch", "Agregado (transmitir al cerrar la sesión)"),
            ("manual", "Manual (botón / cron)"),
        ],
        string="Transmission Mode",
        default="online",
        required=True,
        help="SRI 'facturación en línea': every electronic voucher must be "
        "transmitted. 'online' sends each ticket right after payment; "
        "'batch' sends them when the session closes; 'manual' relies on the "
        "cron/back-office button (contingency mode).",
    )
    l10n_ec_offline_contingency = fields.Boolean(
        string="Allow Offline Contingency",
        default=True,
        help="Permits tickets to be created without reaching SRI "
        "(offline contingency). Contingency vouchers MUST still be "
        "transmitted within the mandatory window below.",
    )
    l10n_ec_transmission_window_hours = fields.Integer(
        string="Transmission Window (hours)",
        default=24,
        help="Mandatory maximum time (hours) between ticket emission and "
        "SRI transmission. Tickets older than this are flagged by the cron "
        "as overdue (SRI requires same-day/next-day transmission; 24h is "
        "the conservative default).",
    )


class PosPaymentMethod(models.Model):
    _inherit = "pos.payment.method"

    l10n_ec_payment_code = fields.Selection(
        [
            ("01", "01 - Sin utilización del sistema financiero (efectivo)"),
            ("15", "15 - Compensación de deudas"),
            ("16", "16 - Tarjeta de débito"),
            ("17", "17 - Dinero electrónico"),
            ("18", "18 - Tarjeta prepago"),
            ("19", "19 - Tarjeta de crédito"),
            ("20", "20 - Otros con utilización del sistema financiero "
                     "(transferencia, cheque, depósito)"),
            ("21", "21 - Endoso de títulos"),
        ],
        string="SRI Payment Code (Tabla 24)",
        default="01",
        help="SRI Ficha Técnica de Comprobantes Electrónicos, Tabla 24 "
             "(Formas de Pago — catálogo ATS).  Written into the electronic "
             "voucher <formaPago> for payments made with this method.  "
             "01=efectivo, 16=débito, 19=crédito, 17=dinero electrónico, "
             "18=prepago, 20=transferencia/cheque/depósito, 15=compensación, "
             "21=endoso.",
    )
