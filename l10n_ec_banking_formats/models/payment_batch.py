# -*- coding: utf-8 -*-
"""
Lote de Pagos Bancarios — Ecuador.
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
from datetime import date


class L10nEcPaymentBatch(models.Model):
    """Lote de pagos para generación de archivo bancario."""

    _name = "l10n_ec.payment.batch"
    _description = "Lote de Pagos Bancarios (Ecuador)"
    _order = "date desc"

    name = fields.Char("Nombre", compute="_compute_name", store=True)
    company_id = fields.Many2one(
        "res.company",
        "Empresa",
        required=True,
        default=lambda self: self.env.company,
    )
    bank_format_id = fields.Many2one(
        "l10n_ec.bank.format",
        "Formato Bancario",
        required=True,
    )
    payment_type = fields.Selection(
        [
            ("vendor", "Pago Proveedores"),
            ("payroll", "Pago Planilla"),
            ("tax", "Pago Impuestos"),
            ("iess", "Pago IESS"),
        ],
        string="Tipo de Pago",
        required=True,
    )
    date = fields.Date("Fecha", required=True, default=fields.Date.today)

    # --- Líneas ---
    line_ids = fields.One2many(
        "l10n_ec.payment.batch.line",
        "batch_id",
        "Líneas de Pago",
    )

    # --- Totales ---
    total_amount = fields.Float(
        "Monto Total",
        compute="_compute_totals",
        store=True,
    )
    line_count = fields.Integer(
        "Nº Líneas",
        compute="_compute_totals",
        store=True,
    )

    # --- Archivo ---
    file_data = fields.Binary("Archivo Generado")
    file_filename = fields.Char("Nombre del Archivo")

    # --- Estado ---
    state = fields.Selection(
        [
            ("draft", "Borrador"),
            ("validated", "Validado"),
            ("generated", "Archivo Generado"),
            ("sent", "Enviado al Banco"),
            ("confirmed", "Confirmado por Banco"),
        ],
        string="Estado",
        default="draft",
    )

    # ==================================================================
    # Computes
    # ==================================================================
    @api.depends("bank_format_id", "payment_type", "date")
    def _compute_name(self):
        for rec in self:
            rec.name = _("%s — %s — %s") % (
                rec.bank_format_id.name or _("Banco"),
                dict(rec._fields["payment_type"].selection).get(rec.payment_type, ""),
                rec.date or "",
            )

    @api.depends("line_ids", "line_ids.amount")
    def _compute_totals(self):
        for rec in self:
            rec.total_amount = sum(rec.line_ids.mapped("amount"))
            rec.line_count = len(rec.line_ids)

    # ==================================================================
    # Validaciones
    # ==================================================================
    @api.constrains("line_ids")
    def _check_lines(self):
        for rec in self:
            if not rec.line_ids:
                raise ValidationError(
                    _("El lote debe tener al menos una línea de pago.")
                )

    # ==================================================================
    # Métodos
    # ==================================================================
    def _l10n_ec_validate(self):
        """Valida el lote antes de generar el archivo."""
        self.ensure_one()
        if not self.line_ids:
            raise ValidationError(_("No hay líneas de pago."))
        for line in self.line_ids:
            if line.amount <= 0:
                raise ValidationError(
                    _("Línea %s: el monto debe ser positivo.")
                    % line.beneficiary_name
                )
            if not line.beneficiary_id_number:
                raise ValidationError(
                    _("Línea %s: falta la identificación del beneficiario.")
                    % line.beneficiary_name
                )
        self.state = "validated"

    def _l10n_ec_generate_file(self):
        """Genera el archivo de pago según el formato bancario."""
        self.ensure_one()
        self._l10n_ec_validate()
        fmt = self.bank_format_id
        lines = []
        for line in self.line_ids.sorted("sequence"):
            fields_list = [
                line.beneficiary_id_number,
                line.beneficiary_name,
                line.beneficiary_account,
                "%.2f" % line.amount,
                line.concept or "",
            ]
            if fmt.format_type == "txt_delimited":
                lines.append(fmt.delimiter.join(fields_list))
            elif fmt.format_type == "csv":
                lines.append(",".join(fields_list))
            else:  # txt_fixed
                lines.append("".join(f.ljust(30)[:30] for f in fields_list))
        content = "\n".join(lines)
        self.write({
            "file_data": content.encode(fmt.encoding or "utf-8"),
            "file_filename": "%s_%s.txt" % (
                self.bank_format_id.bank_code,
                self.date.strftime("%Y%m%d"),
            ),
            "state": "generated",
        })

    def _l10n_ec_mark_sent(self):
        self.ensure_one()
        self.state = "sent"

    def _l10n_ec_mark_confirmed(self):
        self.ensure_one()
        self.state = "confirmed"


class L10nEcPaymentBatchLine(models.Model):
    """Lnea de pago bancario."""

    _name = "l10n_ec.payment.batch.line"
    _description = "Línea de Pago Bancario (Ecuador)"
    _order = "batch_id, sequence"

    batch_id = fields.Many2one(
        "l10n_ec.payment.batch",
        "Lote",
        required=True,
        ondelete="cascade",
    )
    sequence = fields.Integer("Nº", default=1)
    beneficiary_id_number = fields.Char(
        "Identificación Beneficiario",
        required=True,
        help="RUC o cédula del beneficiario.",
    )
    beneficiary_name = fields.Char("Nombre del Beneficiario", required=True)
    beneficiary_account = fields.Char("Cuenta del Beneficiario")
    beneficiary_bank_code = fields.Char("Código Banco Beneficiario")
    amount = fields.Float("Monto", required=True)
    concept = fields.Char("Concepto")

    @api.constrains("amount")
    def _check_amount(self):
        for rec in self:
            if rec.amount <= 0:
                raise ValidationError(
                    _("El monto debe ser positivo.")
                )
