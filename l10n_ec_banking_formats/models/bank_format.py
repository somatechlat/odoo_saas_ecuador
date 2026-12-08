# -*- coding: utf-8 -*-
"""
Formatos Bancarios Ecuatorianos — Configuración por banco.
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class L10nEcBankFormat(models.Model):
    """Configuración de formato bancario por banco."""

    _name = "l10n_ec.bank.format"
    _description = "Formato Bancario Ecuatoriano"
    _order = "bank_code"

    name = fields.Char("Nombre del Banco", required=True)
    bank_code = fields.Char("Código del Banco", required=True)

    # --- Formato ---
    format_type = fields.Selection(
        [
            ("txt_delimited", "TXT Delimitado"),
            ("txt_fixed", "TXT Posiciones Fijas"),
            ("csv", "CSV"),
        ],
        string="Tipo de Formato",
        required=True,
        default="txt_delimited",
    )
    delimiter = fields.Char("Delimitador", default="|")
    encoding = fields.Selection(
        [
            ("utf-8", "UTF-8"),
            ("latin-1", "Latin-1"),
            ("cp1252", "Windows-1252"),
        ],
        string="Codificación",
        default="utf-8",
    )

    # --- Tipos de pago soportados ---
    supports_vendor_payment = fields.Boolean("Pago Proveedores", default=True)
    supports_payroll = fields.Boolean("Pago Planilla", default=True)
    supports_tax_payment = fields.Boolean("Pago Impuestos", default=True)
    supports_iess_payment = fields.Boolean("Pago IESS", default=True)

    # --- Estado ---
    active = fields.Boolean(default=True)

    # ==================================================================
    # Validaciones
    # ==================================================================
    @api.constrains("bank_code")
    def _check_bank_code(self):
        for rec in self:
            if rec.bank_code and not rec.bank_code.strip():
                raise ValidationError(_("El código del banco es obligatorio."))

    @api.constrains("delimiter")
    def _check_delimiter(self):
        """El delimitador debe ser exactamente un carácter.

        Un delimitador vacío o multicharacter corrompe las columnas del
        archivo delimitado (valores que contienen el delimitador ya se
        sanean al emitir, pero el separador en sí no puede variar).
        """
        for rec in self:
            if len(rec.delimiter or "") != 1:
                raise ValidationError(
                    _("El delimitador debe ser exactamente un carácter.  "
                      "Ingresado: %r.") % (rec.delimiter,)
                )
