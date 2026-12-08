# -*- coding: utf-8 -*-
"""
Lote de Pagos Bancarios — Ecuador.

Generación de archivos de pago masivo con estructura real de convenio
bancario (registros H/D/T para posiciones fijas) y validación de
identificaciones (cédula mod-10 / RUC mod-11 / pasaporte).  La
matemática de layout vive en ``bank_file_layout.py`` (puro, testeable
sin Odoo).
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
from datetime import date

from . import bank_file_layout as layout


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
    user_id = fields.Many2one(
        "res.users",
        "Responsable",
        default=lambda self: self.env.user,
        help="Usuario responsable de gestionar el lote y sus alertas.",
    )
    debit_account = fields.Char(
        "Cuenta de Débito",
        help="Cuenta de la empresa que se debita en el lote.  Obligatoria "
             "para formatos de posiciones fijas (registro de cabecera).",
    )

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
        """Valida el lote antes de generar el archivo.

        La identificación del beneficiario debe ser una cédula válida
        (mod-10), un RUC válido (mod-11) o un pasaporte; identificadores
        basura como "123" se rechazan.  Los validadores mod-10/mod-11 son
        los de ``l10n_ec_sut/wizard/sut_utilidades_calc.py`` (una sola
        implementación en el repositorio).
        """
        self.ensure_one()
        if not self.line_ids:
            raise ValidationError(_("No hay líneas de pago."))
        if self.bank_format_id.format_type == "txt_fixed" and not (
            self.debit_account or ""
        ).strip():
            raise ValidationError(
                _("El formato de posiciones fijas requiere la cuenta de "
                  "débito del lote (registro de cabecera).")
            )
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
            if layout.classify_identification(line.beneficiary_id_number) \
                    is None:
                raise ValidationError(
                    _("Línea %s: identificación %r inválida (debe ser "
                      "cédula mod-10 de 10 dígitos, RUC mod-11 de 13 "
                      "dígitos o pasaporte).")
                    % (line.beneficiary_name, line.beneficiary_id_number)
                )
        self.state = "validated"

    def _l10n_ec_generate_file(self):
        """Genera el archivo de pago según el formato bancario.

        * ``txt_fixed``: posiciones fijas con registros H/D/T (cabecera,
          detalle y control de líneas/monto total) según el layout del
          banco — ver ``bank_file_layout``.
        * ``csv``: filas con escaping estándar (``csv.QUOTE_MINIMAL``),
          un nombre como "Pérez, Ana" no corrompe las columnas.
        * ``txt_delimited``: valores saneados (el delimitador interno se
          reemplaza por espacio) y unidos por el delimitador del banco.

        Todos los formatos emiten el código de tipo de identificación
        (04 RUC / 05 cédula / 06 pasaporte).
        """
        self.ensure_one()
        self._l10n_ec_validate()
        fmt = self.bank_format_id
        rows = []
        for line in self.line_ids.sorted("sequence"):
            rows.append({
                "id_number": line.beneficiary_id_number,
                "name": line.beneficiary_name,
                "account": line.beneficiary_account or "",
                "bank_spi_code": line.beneficiary_bank_code or "",
                "amount": line.amount,
                "concept": line.concept or "",
            })
        if fmt.format_type == "txt_fixed":
            content = layout.build_fixed_width_file(
                bank_code=fmt.bank_code,
                company_ruc=self.company_id.vat or "",
                debit_account=self.debit_account or "",
                batch_date=self.date,
                batch_id=self.id,
                rows=rows,
            )
        else:
            lines = []
            for row in rows:
                values = layout.separated_values(row)
                if fmt.format_type == "csv":
                    lines.append(layout.csv_line(values))
                else:  # txt_delimited
                    lines.append(layout.delimited_line(values, fmt.delimiter))
            content = "\n".join(lines)
        extension = "csv" if fmt.format_type == "csv" else "txt"
        self.write({
            "file_data": content.encode(fmt.encoding or "utf-8"),
            "file_filename": "%s_%s.%s" % (
                self.bank_format_id.bank_code,
                self.date.strftime("%Y%m%d"),
                extension,
            ),
            "state": "generated",
        })

    def _l10n_ec_mark_sent(self):
        self.ensure_one()
        self.state = "sent"

    def _l10n_ec_mark_confirmed(self):
        self.ensure_one()
        self.state = "confirmed"

    def _l10n_ec_notify_responsible(self, summary, note=""):
        """Programa una ``mail.activity`` para el responsable (sin duplicados)."""
        self.ensure_one()
        responsible = self.user_id or self.create_uid or self.env.user
        model = self.env["ir.model"]._get(self._name)
        Activity = self.env["mail.activity"].sudo()
        existing = Activity.search([
            ("res_model_id", "=", model.id),
            ("res_id", "=", self.id),
            ("summary", "=", summary),
        ], limit=1)
        if existing:
            return existing
        activity_type = self.env.ref(
            "mail.mail_activity_data_todo", raise_if_not_found=False)
        return Activity.create({
            "activity_type_id": activity_type.id if activity_type else False,
            "res_model_id": model.id,
            "res_id": self.id,
            "user_id": responsible.id,
            "summary": summary,
            "note": note,
            "date_deadline": fields.Date.context_today(self),
        })

    def _l10n_ec_check_expirations(self):
        """Cron diario: alerta lotes con fecha valor vencida sin confirmar.

        Un archivo de pago bancario debe transmitirse y confirmarse en su
        fecha valor; los lotes cuya ``date`` ya pasó y siguen en
        borrador/validado/generado se consideran vencidos y se alerta al
        responsable para reemitirlos.
        """
        today = fields.Date.context_today(self)
        for rec in self.search([
            ("date", "<", today),
            ("state", "in", ["draft", "validated", "generated"]),
        ]):
            rec._l10n_ec_notify_responsible(
                _("Lote bancario vencido sin confirmar: %s") % rec.display_name,
                _("El lote %s (fecha %s) no fue confirmado por el banco.  "
                  "Reemitir el archivo de pago.")
                % (rec.display_name, rec.date),
            )
        return True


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
