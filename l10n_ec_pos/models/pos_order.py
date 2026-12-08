# -*- coding: utf-8 -*-
"""
SRI electronic transmission for POS tickets (facturación en línea).

State machine (`l10n_ec_sri_status`):

    draft ──transmit()──► sent ──check_authorization()──► authorized
      │                    │                                  │
      └──(rejected)◄──────┘ (DEVUELTA)      request_annulment()►
                                                   │
    authorized ──(CF ticket: NEVER)──► cancel forbidden
    authorized ──(factura, before day 7)──► annulled

Rules implemented (SRI 2026 / Res. NAC-DGERCGC25-00000017):
  * Every ticket must be transmitted inside the mandatory window
    (`l10n_ec_transmission_window_hours`, default 24h).
  * Consumidor Final tickets (CF RUC) that were transmitted CANNOT be
    cancelled/annulled — validation raises with a clear message.
  * Other authorized tickets are annulable only until day
    `l10n_ec.annulment_day_limit` (default 7) of the following month.
  * Offline contingency is allowed (mode/manual) but does NOT extend the
    transmission window.

NETWORK NOTE: the actual SOAP calls are performed by the shared
`l10n_ec.sri.service` (zeep) and `l10n_ec.sri.signer` (XAdES-BES) from
`l10n_ec_edi`; this module only wires them for POS. The remaining piece
is validation against the live celcer/cel endpoints (requires network
access + a real .p12 certificate).
"""
from datetime import datetime, timedelta

from odoo import _, api, fields, models
from odoo.exceptions import UserError

import logging

_logger = logging.getLogger(__name__)


class PosOrder(models.Model):
    _inherit = "pos.order"

    # --- SRI access key / authorization --------------------------------
    l10n_ec_sri_access_key = fields.Char(
        string="SRI Access Key", copy=False, help="49-digit Access Key"
    )
    l10n_ec_sri_status = fields.Selection(
        [
            ("draft", "Draft (no transmitido)"),
            ("signed", "Signed"),
            ("sent", "Sent (recibido SRI)"),
            ("authorized", "Authorized"),
            ("rejected", "Rejected (devuelto SRI)"),
            ("annul_requested", "Anulación solicitada"),
            ("annulled", "Anulado"),
        ],
        string="SRI Status",
        default="draft",
        copy=False,
        index=True,
        tracking=True,
    )
    l10n_ec_authorization_date = fields.Datetime(
        string="Authorization Date", copy=False
    )
    l10n_ec_sri_auth_number = fields.Char(
        string="SRI Authorization Number",
        copy=False,
        readonly=True,
        help="numeroAutorizacion del SRI (requisito legal del RIDE).",
    )
    l10n_ec_last_transmission_date = fields.Datetime(
        string="Last Transmission", copy=False, readonly=True
    )
    l10n_ec_transmission_error = fields.Text(
        string="Transmission Error", copy=False, readonly=True
    )
    l10n_ec_is_contingency = fields.Boolean(
        string="Contingency Voucher",
        copy=False,
        readonly=True,
        help="Ticket emitted in offline contingency mode; it must still be "
        "transmitted within the mandatory window.",
    )
    l10n_ec_annul_reason = fields.Text(string="Annulment Reason", copy=False)
    l10n_ec_annul_date = fields.Datetime(string="Annulment Date", copy=False)

    # ==================================================================
    # Helpers
    # ==================================================================
    def _l10n_ec_get_param(self, key, default):
        return (
            self.env["ir.config_parameter"].sudo().get_param(key) or default
        )

    def _l10n_ec_get_cf_ruc(self):
        """Consumidor Final RUC (shared config key with l10n_ec_edi)."""
        return self._l10n_ec_get_param("l10n_ec.consumidor_final_ruc", "9999999999999")

    def _l10n_ec_is_consumidor_final(self):
        """
        Consumidor Final ticket?

        A CF sale normally has NO partner at all (that is what makes it
        CF), and some flows instead set a partner carrying the generic CF
        RUC. Both cases must count as CF, consistently with
        _l10n_ec_identifier_code() which returns SRI code 07 for either.
        Treating "no partner" as non-CF made every ordinary CF ticket
        annulable, breaking the SRI 2026 rule that transmitted CF tickets
        can never be annulled.
        """
        self.ensure_one()
        return (not self.partner_id) or (
            self.partner_id.vat == self._l10n_ec_get_cf_ruc()
        )

    def _l10n_ec_identifier_code(self, partner):
        """SRI Table 07: RUC=04, Cedula=05, Pasaporte=06, CF=07."""
        if not partner or partner.vat == self._l10n_ec_get_cf_ruc():
            return "07"
        return {"ruc": "04", "cedula": "05", "pasaporte": "06"}.get(
            partner.l10n_ec_identifier_type, "05"
        )

    def _l10n_ec_annulment_deadline(self):
        """Day N of the month following emission (default 7)."""
        self.ensure_one()
        import calendar

        day = int(self._l10n_ec_get_param("l10n_ec.annulment_day_limit", "7"))
        emission = self.date_order.date() if self.date_order else fields.Date.today()
        if emission.month == 12:
            year, month = emission.year + 1, 1
        else:
            year, month = emission.year, emission.month + 1
        day = min(day, calendar.monthrange(year, month)[1])
        return datetime(year, month, day).date()

    def _l10n_ec_is_annulable(self):
        """
        (annulable, reason) for a ticket already sent/authorized.

        * Consumidor Final transmitted tickets: NEVER annulable
          (SRI 2026 mandate — CF has no annulment mechanism).
        * Other tickets: only until day 7 of the following month.
        """
        self.ensure_one()
        if self.l10n_ec_sri_status not in ("sent", "authorized", "annul_requested"):
            return True, ""
        if self._l10n_ec_is_consumidor_final():
            return False, _(
                "Consumidor Final tickets (%s) transmitted to the SRI CANNOT "
                "be cancelled, annulled or corrected with a nota de crédito "
                "(Res. NAC-DGERCGC25-00000017, effective 01-ene-2026). Use "
                "the internal CF refund (action_l10n_ec_cf_refund): payment "
                "reversal + stock return, with no SRI voucher."
            ) % self._l10n_ec_get_cf_ruc()
        deadline = self._l10n_ec_annulment_deadline()
        if fields.Date.context_today(self) > deadline:
            return False, _(
                "The annulment deadline has passed (day %s of the following "
                "month: %s)."
            ) % (
                self._l10n_ec_get_param("l10n_ec.annulment_day_limit", "7"),
                deadline,
            )
        return True, ""

    # ==================================================================
    # Access key (kept from previous implementation, sequential fixed)
    # ==================================================================
    def _generate_pos_access_key(self, doc_type="01"):
        """49-digit access key for the POS ticket.

        :param doc_type: SRI codDoc — '01' factura, '04' nota crédito,
                         '05' nota débito.
        """
        for order in self:
            if order.l10n_ec_sri_access_key:
                continue
            from odoo.addons.l10n_ec_edi.models.access_key import AccessKey

            env = (
                "2" if order.company_id.l10n_ec_sri_environment == "production" else "1"
            )
            estab = order.config_id.l10n_ec_entity or "001"
            pto_emision = order.config_id.l10n_ec_emission_point or "001"
            # Use the REAL per-(company, estab, pto, docType) SRI sequence
            # instead of extracting digits from pos_reference.
            seq_num = order.company_id._l10n_ec_sri_next_sequential(
                estab, pto_emision, doc_type
            )

            key = AccessKey.generate(
                invoice_date=order.date_order.date() if order.date_order else fields.Date.today(),
                doc_type=doc_type,
                ruc=order.company_id.vat,
                environment=env,
                establishment=estab,
                emission_point=pto_emision,
                sequential=seq_num,
            )
            order.l10n_ec_sri_access_key = key

    def _l10n_ec_ensure_access_key(self, doc_type="01"):
        """Lazy access-key generation with the CORRECT codDoc (F12/F13).

        The 49-digit key embeds codDoc at positions 9-10 (SRI Ficha
        Técnica: Date(8) + DocType(2) + ...).  A nota de crédito/débito
        whose key carries codDoc 01 is REJECTED by the SRI for key/doc
        mismatch — and generating every voucher from the factura sequence
        also corrupts the per-docType SRI sequences.  Therefore:

          * nothing generates a key at ``create()`` time;
          * each voucher generates its key lazily, right before its own
            XML is built, with its own codDoc (01 factura, 04 NC, 05 ND).

        If a key already exists with a DIFFERENT codDoc embedded, the
        voucher is corrupt — raise instead of transmitting a document the
        SRI will reject.
        """
        self.ensure_one()
        if self.l10n_ec_sri_access_key:
            embedded = self.l10n_ec_sri_access_key[8:10]
            if embedded != doc_type:
                raise UserError(
                    _(
                        "Ticket %s has an SRI access key for codDoc %s but a "
                        "codDoc %s voucher is being generated. The key/doc "
                        "mismatch would be rejected by the SRI — the voucher "
                        "data is corrupt; regenerate it from the original "
                        "order."
                    )
                    % (self.pos_reference, embedded, doc_type)
                )
            return
        self._generate_pos_access_key(doc_type=doc_type)

    # ==================================================================
    # XML generation (integration hook)
    # ==================================================================
    def _l10n_ec_prepare_tax_groups(self):
        """SRI Table 16/17 aggregates from POS lines.

        Uses the REAL l10n_ec.tax.code catalog resolver from l10n_ec_edi
        (`_get_sri_tax_codes`) — never string-matches on tax names.
        Production-grade: handles IVA 15%/5%/0%/No Objeto/Exento, ICE,
        IRBPNR, ISD with exact SRI codes.
        """
        from collections import defaultdict

        edi_format = self.env["account.edi.format"].search(
            [("code", "=", "l10n_ec_edi")], limit=1
        )
        if not edi_format:
            raise UserError(_(
                "l10n_ec_edi is not installed — cannot resolve SRI tax codes. "
                "Install l10n_ec_edi to generate electronic vouchers."
            ))

        grouped = defaultdict(lambda: {"base": 0.0, "impuesto": 0.0, "tarifa": 0.0})
        for line in self.lines:
            if line.tax_ids:
                taxes_res = line.tax_ids.compute_all(
                    line.price_unit * (1 - (line.discount or 0.0) / 100.0),
                    currency=self.currency_id,
                    quantity=line.qty,
                    product=line.product_id,
                    partner=self.partner_id,
                )
                for tax_val in taxes_res["taxes"]:
                    tax = self.env["account.tax"].browse(tax_val["id"])
                    # REAL SRI catalog resolver — raises UserError if
                    # unresolvable (never invents codes).
                    sri_code, sri_perc = edi_format._get_sri_tax_codes(tax)
                    key = (sri_code, str(sri_perc))
                    grouped[key]["base"] += tax_val["base"]
                    grouped[key]["impuesto"] += tax_val["amount"]
                    # SRI tarifa: the percentage from the catalog rate
                    grouped[key]["tarifa"] = round(float(tax.amount or 0.0), 2)
            else:
                # No tax -> IVA 0% (codigo 2, codigoPorcentaje 0)
                grouped[("2", "0")]["base"] += line.price_subtotal
        return [
            {
                "codigo": c,
                "codigo_porcentaje": p,
                "base": v["base"],
                "impuesto": v["impuesto"],
                "tarifa": v["tarifa"],
            }
            for (c, p), v in sorted(grouped.items())
        ]

    def _l10n_ec_prepare_payment_codes(self):
        """SRI <pagos>/<pago> entries (code + amount) for the ticket.

        Returns one ``{"code": ..., "amount": ...}`` dict per distinct
        formaPago code, with the amount actually paid through that code
        (payments aggregated per code; change lines excluded — el vuelto
        no es una forma de pago).  SRI Ficha Técnica de Comprobantes
        Electrónicos, Tabla 24 (Formas de Pago — catálogo ATS).  Exactly
        8 valid codes; anything else is rejected by the SRI:
          01 = Sin utilización del sistema financiero (efectivo)
          15 = Compensación de deudas
          16 = Tarjeta de débito
          17 = Dinero electrónico
          18 = Tarjeta prepago
          19 = Tarjeta de crédito
          20 = Otros con utilización del sistema financiero
               (transferencia, cheque, depósito)
          21 = Endoso de títulos
        """
        _SRI_FORMAS_PAGO = {
            "01", "15", "16", "17", "18", "19", "20", "21",
        }
        amounts = {}
        for payment in self.payment_ids:
            if payment.is_change:
                # Change returned to the customer is not a formaPago.
                continue
            code = (
                payment.payment_method_id.l10n_ec_payment_code
                or "01"  # default: efectivo (sin sistema financiero)
            )
            if code not in _SRI_FORMAS_PAGO:
                _logger.warning(
                    "POS payment code '%s' not in SRI Tabla 24, using '01' "
                    "(efectivo)", code,
                )
                code = "01"
            amounts[code] = amounts.get(code, 0.0) + payment.amount
        if not amounts:
            # No payment records (e.g. ND/NC adjustment vouchers): a
            # single <pago> covering the full total as efectivo.
            return [{"code": "01", "amount": round(self.amount_total, 2)}]
        return [
            {"code": code, "amount": round(amount, 2)}
            for code, amount in sorted(amounts.items())
        ]

    def _l10n_ec_prepare_line_taxes(self, line):
        """SRI <impuesto> entries for a POS line (detalle level).

        Uses the REAL l10n_ec.tax.code catalog resolver from l10n_ec_edi
        (`_get_sri_tax_codes`) — never references non-existent fields.
        Returns list of dicts: {codigo, codigo_porcentaje, tarifa, base, valor}.
        """
        edi_format = self.env["account.edi.format"].search(
            [("code", "=", "l10n_ec_edi")], limit=1
        )
        if not edi_format:
            raise UserError(_(
                "l10n_ec_edi is not installed — cannot resolve SRI tax codes."
            ))

        result = []
        if not line.tax_ids:
            return result

        taxes_res = line.tax_ids.compute_all(
            line.price_unit * (1 - (line.discount or 0.0) / 100.0),
            currency=self.currency_id,
            quantity=line.qty,
            product=line.product_id,
            partner=self.partner_id,
        )
        for tax_val in taxes_res["taxes"]:
            tax = self.env["account.tax"].browse(tax_val["id"])
            sri_code, sri_perc = edi_format._get_sri_tax_codes(tax)
            result.append({
                "codigo": sri_code,
                "codigo_porcentaje": str(sri_perc),
                "tarifa": round(float(tax.amount or 0.0), 2),
                "base": round(tax_val["base"], 2),
                "valor": round(tax_val["amount"], 2),
            })
        return result

    def _l10n_ec_build_comprobante_xml(self):
        """
        Render the electronic factura XML (codDoc 01) for this POS ticket.
        Returns bytes (utf-8). Reuses the l10n_ec_edi signer afterwards.
        """
        self.ensure_one()
        self._l10n_ec_ensure_access_key(doc_type="01")
        date_order = self.date_order or fields.Datetime.now()
        total_descuento = sum(
            (l.price_unit * l.qty * (l.discount or 0.0) / 100.0) for l in self.lines
        )

        # tipoEmision: 1=normal, 2=contingencia (SRI Ficha Técnica §3.1)
        tipo_emision = "2" if self.l10n_ec_is_contingency else "1"

        values = {
            "order": self,
            "company": self.company_id,
            "environment": (
                "1" if self.company_id.l10n_ec_sri_environment == "test" else "2"
            ),
            "tipo_emision": tipo_emision,
            "access_key": self.l10n_ec_sri_access_key,
            "fecha_emision": date_order.strftime("%d/%m/%Y"),
            "partner": self.partner_id or self.config_id.l10n_ec_default_partner_id,
            "partner_id_code": self._l10n_ec_identifier_code(
                self.partner_id or self.config_id.l10n_ec_default_partner_id
            ),
            "total_sin_impuestos": sum(self.lines.mapped("price_subtotal")),
            "total_descuento": total_descuento,
            "importe_total": self.amount_total,
            "tax_groups": self._l10n_ec_prepare_tax_groups(),
            "payment_codes": self._l10n_ec_prepare_payment_codes(),
            "line_tax_map": {
                line.id: self._l10n_ec_prepare_line_taxes(line)
                for line in self.lines
            },
            "format_float": lambda x, p: ("%." + str(p) + "f") % x,
        }
        return self.env["ir.qweb"]._render(
            "l10n_ec_pos.l10n_ec_pos_factura_xml", values
        )

    # ==================================================================
    # Transmission (wires l10n_ec_edi signer + SRI SOAP client)
    # ==================================================================
    def _l10n_ec_check_transmission_window(self, force=False):
        """Raise if the mandatory transmission window has been exceeded."""
        self.ensure_one()
        config = self.config_id
        if not config.l10n_ec_transmission_window_hours or force:
            return True
        window_start = self.date_order or fields.Datetime.now()
        deadline = window_start + timedelta(
            hours=config.l10n_ec_transmission_window_hours
        )
        if fields.Datetime.now() > deadline and self.l10n_ec_sri_status in (
            "draft",
            "signed",
        ):
            raise UserError(
                _(
                    "SRI transmission window exceeded for ticket %s.\n"
                    "The voucher was emitted at %s and the mandatory window "
                    "is %s hours. Transmit immediately with 'force' "
                    "(contingency) — the delay must be reported in the "
                    "SRI contingency log."
                )
                % (self.pos_reference, window_start, config.l10n_ec_transmission_window_hours)
            )
        return True

    def action_l10n_ec_transmit(self):
        """Sign + transmit this ticket to the SRI reception web service.

        The XML and the access key are chosen by voucher kind (F12/F13):
        codDoc 01 factura, 04 nota de crédito, 05 nota de débito.  Internal
        CF refunds (F22) carry NO SRI voucher and are never transmitted.
        """
        for order in self:
            if not order.config_id.l10n_ec_sri_active:
                continue
            if order["l10n_ec_internal_refund"]:
                # F22: Res. NAC-DGERCGC25-00000017 — CF corrections are
                # internal only; there is no SRI voucher to transmit.
                continue
            if order.l10n_ec_sri_status == "annulled":
                raise UserError(
                    _("Ticket %s is annulled and cannot be transmitted.")
                    % order.pos_reference
                )
            force = self.env.context.get("l10n_ec_force_transmission")
            order._l10n_ec_check_transmission_window(force=force)

            # 1. Build XML for the voucher kind — the access key is
            #    generated lazily with the matching codDoc inside the
            #    builder (01 / 04 / 05), never consumed at create().
            if order.l10n_ec_nd_type:
                xml_content = order._l10n_ec_build_debit_note_xml(
                    order._l10n_ec_find_original_order()
                )
            elif order.l10n_ec_nc_type:
                xml_content = order._l10n_ec_build_credit_note_xml(
                    order._l10n_ec_find_original_order()
                )
            else:
                xml_content = order._l10n_ec_build_comprobante_xml()

            # 2. Sign with the company certificate (XAdES-BES)
            certificate = order.company_id.l10n_ec_certificate_id
            if not certificate or certificate.state != "active":
                raise UserError(
                    _("No active SRI signing certificate configured on the company.")
                )
            signed_xml = self.env["l10n_ec.sri.signer"].sign_xml(
                xml_content if isinstance(xml_content, bytes) else xml_content.encode("utf-8"),
                certificate.content,
                certificate.get_decrypted_password(),
            )
            order.l10n_ec_sri_status = "signed"

            # 3. Transmit — NETWORK CALL lives in l10n_ec.sri.service
            #    (zeep SOAP client against celcer/cel endpoints).
            env_code = (
                "1" if order.company_id.l10n_ec_sri_environment == "test" else "2"
            )
            response = self.env["l10n_ec.sri.service"].send_document(
                signed_xml if isinstance(signed_xml, bytes) else signed_xml.encode("utf-8"),
                env_code,
            )

            # 4. Process response
            order.l10n_ec_last_transmission_date = fields.Datetime.now()
            if response.get("status") == "RECIBIDA":
                order.l10n_ec_sri_status = "sent"
                order.l10n_ec_transmission_error = False
                # Flag contingency if emitted outside the window
                window = order.config_id.l10n_ec_transmission_window_hours or 0
                if window and order.date_order and fields.Datetime.now() > (
                    order.date_order + timedelta(hours=window)
                ):
                    order.l10n_ec_is_contingency = True
            else:
                order.l10n_ec_sri_status = "rejected"
                msgs = "\n".join(response.get("messages") or [])
                order.l10n_ec_transmission_error = "%s\n%s" % (
                    response.get("status"),
                    msgs,
                )
                _logger.warning(
                    "POS SRI transmission rejected for %s: %s",
                    order.pos_reference,
                    order.l10n_ec_transmission_error,
                )
        return True

    def action_l10n_ec_check_authorization(self):
        """Poll the SRI authorization web service for 'sent' tickets."""
        service = self.env["l10n_ec.sri.service"]
        for order in self:
            if order.l10n_ec_sri_status != "sent" or not order.l10n_ec_sri_access_key:
                continue
            response = service.check_authorization(
                    order.l10n_ec_sri_access_key,
                    environment=order.company_id.l10n_ec_sri_environment,
                )
            status = response.get("status")
            if status == "AUTORIZADO":
                order.l10n_ec_sri_status = "authorized"
                order.l10n_ec_authorization_date = response.get("date") or fields.Datetime.now()
                if response.get("authorization_number"):
                    order.l10n_ec_sri_auth_number = response["authorization_number"]
                order.l10n_ec_transmission_error = False
            elif status == "NO AUTORIZADO":
                order.l10n_ec_sri_status = "rejected"
                order.l10n_ec_transmission_error = "\n".join(
                    response.get("messages") or []
                )
            # 'PENDING' / 'ERROR' -> keep 'sent' (retry later)
        return True

    # ==================================================================
    # Annulment / cancellation rules
    # ==================================================================
    def action_l10n_ec_request_annulment(self):
        for order in self:
            if order.l10n_ec_sri_status == "annulled":
                continue
            annulable, reason = order._l10n_ec_is_annulable()
            if not annulable:
                raise UserError(reason)
            if not order.l10n_ec_annul_reason:
                raise UserError(
                    _("Provide the annulment reason before requesting it.")
                )
            order.l10n_ec_sri_status = "annul_requested"
        return True

    def action_l10n_ec_annul(self):
        for order in self:
            if order.l10n_ec_sri_status != "annul_requested":
                raise UserError(
                    _("Ticket %s has no pending annulment request.")
                    % order.pos_reference
                )
            order.write(
                {
                    "l10n_ec_sri_status": "annulled",
                    "l10n_ec_annul_date": fields.Datetime.now(),
                    "state": "cancel",
                }
            )
        return True

    def action_l10n_ec_cancel(self):
        """
        Cancel a POS ticket with SRI validation.

        A non-annulable ticket (transmitted Consumidor Final, or an
        authorized one past the day-7 deadline) CANNOT be cancelled.
        """
        for order in self:
            annulable, reason = order._l10n_ec_is_annulable()
            if not annulable:
                raise UserError(
                    _("SRI 2026: this ticket cannot be cancelled.\n%s") % reason
                )
            if order.l10n_ec_sri_status in ("sent", "authorized"):
                order.l10n_ec_sri_status = "annulled"
                order.l10n_ec_annul_date = fields.Datetime.now()
            order.state = "cancel"
        return True

    def unlink(self):
        """Transmitted vouchers must never be deleted (audit trail)."""
        for order in self:
            if order.l10n_ec_sri_status in ("sent", "authorized", "annulled"):
                raise UserError(
                    _(
                        "Ticket %s was transmitted to the SRI (status: %s) "
                        "and cannot be deleted; cancel/annul it instead."
                    )
                    % (order.pos_reference, order.l10n_ec_sri_status)
                )
        return super().unlink()

    # ==================================================================
    # Nota de Crédito (codDoc 04) — returns, exchanges, corrections
    # ==================================================================
    # SRI RULE: an authorized factura CANNOT be modified or deleted.
    # The ONLY legal correction is a Nota de Crédito (codDoc 04)
    # referencing the original: codDocModificado=01, numDocModificado=
    # clave de acceso, fechaEmisionDocSustento=original date.
    # CF tickets can NEVER be annulled AND NEVER receive a NC
    # (Res. NAC-DGERCGC25-00000017, effective 01-ene-2026) — the only
    # lawful CF correction is the INTERNAL refund
    # (action_l10n_ec_cf_refund: payment reversal + stock return, no
    # SRI voucher).

    def _l10n_ec_is_return_order(self):
        """Is this a refund/return order (negative quantities)?"""
        self.ensure_one()
        return all(line.qty < 0 for line in self.lines) and self.lines

    def _l10n_ec_find_original_order(self):
        """Find the original POS order this refund references.

        Odoo POS creates refund orders with `refund_via` or via the
        `refunded_order_ids` field.  Falls back to searching by the
        parent order reference.
        """
        self.ensure_one()
        # Odoo 18 POS refund linking
        if hasattr(self, "refunded_order_ids") and self.refunded_order_ids:
            return self.refunded_order_ids[0]
        # Manual link via l10n_ec_original_access_key
        if self.l10n_ec_original_access_key:
            orig = self.search(
                [("l10n_ec_sri_access_key", "=",
                  self.l10n_ec_original_access_key)],
                limit=1,
            )
            if orig:
                return orig
        return None

    l10n_ec_original_access_key = fields.Char(
        string="Original Access Key (for NC)",
        copy=False,
        help="Clave de acceso of the original factura being corrected/"
             "returned.  Written into the nota de crédito as "
             "numDocModificado.",
    )
    l10n_ec_nc_type = fields.Selection(
        [
            ("annulment", "Anulación de operación"),
            ("return", "Aceptación de devolución"),
            ("discount", "Descuento o bonificación"),
        ],
        string="Credit Note Type",
        copy=False,
        help="Causal de la nota de crédito (codDoc 04).  Solo las 3 "
             "causales legales del RCV Art. 15; no existen otras.  Un "
             "cambio de producto se acredita como 'Aceptación de "
             "devolución'.",
    )
    l10n_ec_nc_reason = fields.Text(
        string="Credit Note Reason", copy=False,
        help="Motivo de la nota de crédito (obligatorio SRI, RCV Art. 25 #4).",
    )
    l10n_ec_nd_type = fields.Selection(
        [
            ("late_interest", "Cobro de intereses de mora"),
            ("cost_recovery", "Recuperación de costos y gastos"),
            ("tax_charge", "Cobro de tributos o recargos"),
        ],
        string="Debit Note Type",
        copy=False,
        help="Causal de la nota de débito (codDoc 05).  Solo las 3 "
             "causales legales del RCV Art. 16; no existen otras.",
    )
    l10n_ec_nd_reason = fields.Text(
        string="Debit Note Reason", copy=False,
        help="Motivo de la nota de débito (obligatorio SRI, RCV Art. 25 #4).",
    )
    l10n_ec_internal_refund = fields.Boolean(
        string="Internal CF Refund (no SRI voucher)",
        copy=False,
        help="Set on refunds of Consumidor Final tickets.  Res. "
             "NAC-DGERCGC25-00000017 forbids credit notes and annulments "
             "for CF, so the correction is internal only: payment reversal "
             "+ stock return, with no electronic voucher.  Such orders are "
             "never transmitted to the SRI.",
    )
    l10n_ec_nc_id = fields.Many2one(
        "pos.order",
        string="Credit Note (Nota de Crédito)",
        copy=False,
        readonly=True,
        help="The nota de crédito generated for this order (if any).",
    )

    # ==================================================================
    # Shared NC/ND legal gates (RCV Art. 15/16 + Art. 25)
    # ==================================================================
    def _l10n_ec_nc_legal_gate(self, nc_type, original=None,
                               is_negotiated=False,
                               sustains_tax_refund=False):
        """
        SHARED nota de crédito legal gate (F8) — RCV Art. 15 +
        Res. NAC-DGERCGC25-00000017.

        EVERY path that emits a NC (full/partial return, exchange, price
        adjustment) must go through here BEFORE creating any voucher:
          * only the 3 legal causes: annulment | return | discount;
          * facturas a consumidor final: NO NC ever (since 01-ene-2026);
          * facturas comerciales negociables negociadas: NO NC;
          * comprobantes que sustentan devolución de impuestos: NO NC.
        Raises UserError when the NC is not legally permitted.
        """
        self.ensure_one()
        from . import l10n_ec_pos_rules as _rules
        original = original or self._l10n_ec_find_original_order() or self
        partner_vat = (
            self.partner_id.vat
            or self.config_id.l10n_ec_default_partner_id.vat
            or None
        )
        legal = _rules.credit_note_ok(
            doc_type=(
                "consumidor_final" if self._l10n_ec_is_consumidor_final()
                else "invoice"
            ),
            issued_date=(original.date_order or fields.Datetime.now()).date(),
            nc_reason=nc_type,
            partner_vat=partner_vat,
            is_negotiated=is_negotiated,
            sustains_tax_refund=sustains_tax_refund,
        )
        if not legal["allowed"]:
            message = _(
                "SRI 2026: nota de crédito not permitted.\n%s"
            ) % legal["reason"]
            if self._l10n_ec_is_consumidor_final():
                message += _(
                    "\n\nRes. NAC-DGERCGC25-00000017: there is NO tax "
                    "correction for Consumidor Final tickets. Use the "
                    "internal CF refund (action_l10n_ec_cf_refund): payment "
                    "reversal + stock return, with no SRI voucher."
                )
            raise UserError(message)
        return legal

    def _l10n_ec_nc_nd_art25_values(self, original, reason):
        """The 9 filling requirements of RCV Art. 25 for a NC/ND.

        Feeds `l10n_ec_pos_rules.validate_nc_nd_fields` right before
        signing (F10).  Values are taken from the real voucher data — never
        fabricated.
        """
        self.ensure_one()
        partner = self.partner_id or self.config_id.l10n_ec_default_partner_id
        tax_groups = self._l10n_ec_prepare_tax_groups()
        ice_amount = sum(
            grp["impuesto"] for grp in tax_groups if grp["codigo"] == "3"
        )
        vat_amount = sum(
            grp["impuesto"] for grp in tax_groups if grp["codigo"] == "2"
        )
        return {
            "buyer_name": partner.name,
            "buyer_identification": partner.vat,
            "modified_doc": original.l10n_ec_sri_access_key,
            "reason": reason,
            "modified_value": abs(self.amount_total),
            "ice_amount": ice_amount or 0.0,
            "vat_amount": vat_amount or 0.0,
            "total_amount": abs(self.amount_total),
            "emission_date": (
                self.date_order or fields.Datetime.now()
            ).date().isoformat(),
        }

    def _l10n_ec_nc_nd_art25_gate(self, original, reason):
        """Raise unless the NC/ND satisfies the 9 RCV Art. 25 requirements."""
        self.ensure_one()
        from . import l10n_ec_pos_rules as _rules
        values = self._l10n_ec_nc_nd_art25_values(original, reason)
        check = _rules.validate_nc_nd_fields(values)
        if not check["valid"]:
            raise UserError(
                _(
                    "RCV Art. 25: this nota de crédito/débito is missing "
                    "required filling fields and the SRI would reject it: "
                    "%s.\nComplete the voucher data (buyer identification, "
                    "modified document, reason, amounts) before signing."
                )
                % ", ".join(check["missing"])
            )
        return values

    def _l10n_ec_build_credit_note_xml(self, original_order):
        """
        Render the nota de crédito XML (codDoc 04) for this refund order.

        :param original_order: the pos.order being corrected/returned
        :return: bytes (utf-8) of the XML
        """
        self.ensure_one()
        if not original_order:
            raise UserError(
                _("Cannot generate nota de crédito: no original order found "
                  "for this refund.")
            )
        # F12/F13: the NC access key embeds codDoc 04 and consumes the NC
        # (04) SRI sequence — never the factura one.
        self._l10n_ec_ensure_access_key(doc_type="04")
        if not original_order.l10n_ec_sri_access_key:
            raise UserError(
                _("The original order %s has no SRI access key — it was "
                  "never transmitted.  Cancel it directly instead of "
                  "issuing a nota de crédito.")
                % original_order.pos_reference
            )
        date_order = self.date_order or fields.Datetime.now()
        orig_date = original_order.date_order or fields.Datetime.now()
        motivo = self.l10n_ec_nc_reason or "Devolución de mercadería"

        values = {
            "order": self,
            "original_order": original_order,
            "company": self.company_id,
            "environment": (
                "1" if self.company_id.l10n_ec_sri_environment == "test"
                else "2"
            ),
            "tipo_emision": "2" if self.l10n_ec_is_contingency else "1",
            "access_key": self.l10n_ec_sri_access_key,
            "fecha_emision": date_order.strftime("%d/%m/%Y"),
            "partner": (
                self.partner_id or self.config_id.l10n_ec_default_partner_id
            ),
            "partner_id_code": self._l10n_ec_identifier_code(
                self.partner_id or self.config_id.l10n_ec_default_partner_id
            ),
            "modificado": {
                "cod_doc_modificado": "01",
                "num_doc_modificado": original_order.l10n_ec_sri_access_key,
                "fecha_emision_doc_sustento": orig_date.strftime("%d/%m/%Y"),
                "motivo": motivo,
            },
            "total_sin_impuestos": abs(
                sum(self.lines.mapped("price_subtotal"))
            ),
            "valor_modificacion": abs(self.amount_total),
            "tax_groups": self._l10n_ec_prepare_tax_groups(),
            "line_tax_map": {
                line.id: self._l10n_ec_prepare_line_taxes(line)
                for line in self.lines
            },
            "format_float": lambda x, p: ("%." + str(int(p)) + "f") % x,
            "format_monetary": lambda x: "%.2f" % abs(x),
        }
        xml_content = self.env["ir.qweb"]._render(
            "l10n_ec_pos.l10n_ec_pos_nota_credito", values
        )
        return xml_content if isinstance(xml_content, bytes) else \
            xml_content.encode("utf-8")

    def _l10n_ec_build_debit_note_xml(self, original_order):
        """
        Render the nota de débito XML (codDoc 05) for this order.

        :param original_order: the pos.order the ND charges against
        :return: bytes (utf-8) of the XML
        """
        self.ensure_one()
        if not original_order:
            raise UserError(
                _("Cannot generate nota de débito: no original order found.")
            )
        # F12/F13: the ND access key embeds codDoc 05 and consumes the ND
        # (05) SRI sequence — never the factura one.
        self._l10n_ec_ensure_access_key(doc_type="05")
        if not original_order.l10n_ec_sri_access_key:
            raise UserError(
                _("The original order %s has no SRI access key — it was "
                  "never transmitted.") % original_order.pos_reference
            )
        date_order = self.date_order or fields.Datetime.now()
        orig_date = original_order.date_order or fields.Datetime.now()
        motivo = self.l10n_ec_nd_reason or self.l10n_ec_nc_reason or ""
        values = {
            "order": self,
            "original_order": original_order,
            "company": self.company_id,
            "environment": (
                "1" if self.company_id.l10n_ec_sri_environment == "test"
                else "2"
            ),
            "tipo_emision": "2" if self.l10n_ec_is_contingency else "1",
            "access_key": self.l10n_ec_sri_access_key,
            "fecha_emision": date_order.strftime("%d/%m/%Y"),
            "partner": (
                self.partner_id or self.config_id.l10n_ec_default_partner_id
            ),
            "partner_id_code": self._l10n_ec_identifier_code(
                self.partner_id or self.config_id.l10n_ec_default_partner_id
            ),
            "modificado": {
                "cod_doc_modificado": "01",
                "num_doc_modificado":
                    original_order.l10n_ec_sri_access_key,
                "fecha_emision_doc_sustento":
                    orig_date.strftime("%d/%m/%Y"),
                "motivo": motivo,
            },
            "total_sin_impuestos": abs(
                sum(self.lines.mapped("price_subtotal"))
            ),
            "valor_modificacion": abs(self.amount_total),
            "tax_groups": self._l10n_ec_prepare_tax_groups(),
            "payment_codes": self._l10n_ec_prepare_payment_codes(),
            "line_tax_map": {
                line.id: self._l10n_ec_prepare_line_taxes(line)
                for line in self.lines
            },
            "format_float": lambda x, p: ("%." + str(int(p)) + "f") % x,
            "format_monetary": lambda x: "%.2f" % abs(x),
        }
        xml_content = self.env["ir.qweb"]._render(
            "l10n_ec_pos.l10n_ec_pos_nota_debito", values
        )
        return xml_content if isinstance(xml_content, bytes) else \
            xml_content.encode("utf-8")

    def action_l10n_ec_create_credit_note(self, nc_type="return",
                                          reason=None, lines=None):
        """
        Generate + transmit a nota de crédito (codDoc 04) for this order.

        LEGAL VALIDATION (2026):
        - NC only for 3 cases (RCV Art. 15): annulment, return, discount.
        - CF facturas: NO credit notes (NAC-DGERCGC25-00000017).
        - Comercial negociable negociada: NO NC.
        - Tax refund sustenance: NO NC.
        - No 12-month limit (ELIMINATED ago-2025).

        :param nc_type: 'return' | 'discount' | 'annulment'
        :param reason: mandatory SRI motivo (RCV Art. 25 #4)
        :param lines: optional subset of line IDs (partial return).
                      If None, ALL lines are credited (full return).
        :return: dict with credit_note info
        """
        self.ensure_one()
        if not self.l10n_ec_sri_access_key:
            raise UserError(
                _("Order %s was never transmitted to the SRI.  Cancel it "
                  "directly — a nota de crédito requires an authorized "
                  "original factura.") % self.pos_reference
            )
        if not reason:
            raise UserError(
                _("A nota de crédito requires a legal reason (motivo) — "
                  "RCV Art. 25 #4.")
            )
        original = self._l10n_ec_find_original_order() or self

        # --- LEGAL GATE (shared with price adjustments, F8):
        # rules.credit_note_ok (RCV Art. 15 + Res. 25-00000017)
        self._l10n_ec_nc_legal_gate(nc_type, original=original)

        # Validate annulment rules ONLY for full annulments.
        if nc_type == "annulment":
            annulable, block = self._l10n_ec_is_annulable()
            if not annulable:
                raise UserError(
                    _("This ticket cannot be annulled.\n%s\n\n"
                      "Issue a nota de crédito for the returned items "
                      "instead.") % block
                )

        # Filter lines for partial return
        target_lines = self.lines
        if lines:
            target_lines = self.lines.filtered(lambda l: l.id in lines)
            if not target_lines:
                raise UserError(_("None of the specified lines found."))

        # Generate the NC XML
        nc_order = self.copy({
            "l10n_ec_sri_access_key": False,
            "l10n_ec_sri_status": "draft",
            "l10n_ec_nc_type": nc_type,
            "l10n_ec_nc_reason": reason,
            "l10n_ec_nd_type": False,
            "l10n_ec_nd_reason": False,
            "l10n_ec_internal_refund": False,
            "l10n_ec_original_access_key":
                original.l10n_ec_sri_access_key,
        })
        # Keep only the credited lines (absolute values)
        nc_order.lines.unlink()
        for line in target_lines:
            self.env["pos.order.line"].create({
                "order_id": nc_order.id,
                "product_id": line.product_id.id,
                "qty": -abs(line.qty),
                "price_unit": line.price_unit,
                "discount": line.discount,
                "tax_ids": [(6, 0, line.tax_ids.ids)],
                "name": line.name,
            })

        # F10 — RCV Art. 25: the 9 filling requirements must be complete
        # BEFORE signing/transmission.
        nc_order._l10n_ec_nc_nd_art25_gate(original, reason)

        # Build NC XML
        xml_content = nc_order._l10n_ec_build_credit_note_xml(original)

        # Sign + transmit (same pipeline as factura)
        certificate = nc_order.company_id.l10n_ec_certificate_id
        if not certificate or certificate.state != "active":
            raise UserError(
                _("No active SRI signing certificate on the company.")
            )
        signed_xml = self.env["l10n_ec.sri.signer"].sign_xml(
            xml_content if isinstance(xml_content, bytes)
            else xml_content.encode("utf-8"),
            certificate.content,
            certificate.get_decrypted_password(),
        )
        nc_order.l10n_ec_sri_status = "signed"
        env_code = (
            "1" if nc_order.company_id.l10n_ec_sri_environment == "test"
            else "2"
        )
        response = self.env["l10n_ec.sri.service"].send_document(
            signed_xml if isinstance(signed_xml, bytes)
            else signed_xml.encode("utf-8"),
            env_code,
        )
        nc_order.l10n_ec_last_transmission_date = fields.Datetime.now()
        if response.get("status") == "RECIBIDA":
            nc_order.l10n_ec_sri_status = "sent"
            nc_order.l10n_ec_is_contingency = self.l10n_ec_is_contingency
            self.l10n_ec_nc_id = nc_order.id
        else:
            nc_order.l10n_ec_sri_status = "rejected"
            nc_order.l10n_ec_transmission_error = "\n".join(
                response.get("messages") or []
            )
            raise UserError(
                _("SRI rejected the nota de crédito:\n%s")
                % nc_order.l10n_ec_transmission_error
            )

        # Poll authorization immediately (online mode)
        if self.config_id.l10n_ec_transmission_mode == "online":
            nc_order.action_l10n_ec_check_authorization()

        return {
            "nc_order_id": nc_order.id,
            "nc_reference": nc_order.pos_reference,
            "nc_access_key": nc_order.l10n_ec_sri_access_key,
            "nc_status": nc_order.l10n_ec_sri_status,
            "nc_auth_number": nc_order.l10n_ec_sri_auth_number,
            "original_access_key": original.l10n_ec_sri_access_key,
            "nc_type": nc_type,
            "reason": reason,
        }

    def action_l10n_ec_exchange(self, return_lines=None, new_order_vals=None,
                                reason="Cambio de producto: devolución de "
                                       "mercadería"):
        """
        Product exchange: NC for returned items + new POS sale.

        LEGAL (F7 — RCV Art. 15): there is NO 'exchange' NC cause.  The
        returned goods are credited with the legal cause 'return'
        (aceptación de devolución) and the replacement is a NEW sale.

        :param return_lines: list of line IDs being returned (None = all)
        :param new_order_vals: dict for the replacement order (products)
        :param reason: SRI motivo
        :return: dict with NC + new sale info
        """
        self.ensure_one()
        # 1. Generate NC for returned items — legal cause 'return'
        nc_result = self.action_l10n_ec_create_credit_note(
            nc_type="return", reason=reason, lines=return_lines
        )
        # 2. Create replacement sale (if items provided)
        new_order = None
        if new_order_vals and new_order_vals.get("lines"):
            new_order = self.copy({
                "l10n_ec_sri_access_key": False,
                "l10n_ec_sri_status": "draft",
                "lines": [],
            })
            for line_vals in new_order_vals["lines"]:
                self.env["pos.order.line"].create({
                    "order_id": new_order.id,
                    "product_id": line_vals["product_id"],
                    "qty": line_vals.get("qty", 1),
                    "price_unit": line_vals.get("price_unit", 0),
                    "tax_ids": [(6, 0, line_vals.get("tax_ids", []))],
                })
        return {
            "exchange": True,
            "credit_note": nc_result,
            "new_order_id": new_order.id if new_order else None,
        }

    def action_l10n_ec_partial_return(self, lines=None, reason=None):
        """Partial return: NC for specific lines only (None = all lines)."""
        if not reason:
            raise UserError(
                _("A nota de crédito requires a legal reason (motivo) — "
                  "RCV Art. 25 #4.")
            )
        return self.action_l10n_ec_create_credit_note(
            nc_type="return", reason=reason, lines=lines
        )

    def action_l10n_ec_price_adjustment(self, line_ids=None, new_prices=None,
                                        reason="Corrección de precio"):
        """
        Price change: NC for the price difference.

        LEGAL (F8): a price adjustment IS a nota de crédito with the legal
        cause 'discount' (RCV Art. 15) and must pass the SAME legal gate as
        any other NC — a CF factura can NEVER receive one
        (Res. NAC-DGERCGC25-00000017).

        :param line_ids: list of line IDs to adjust
        :param new_prices: dict {line_id: new_unit_price}
        :param reason: SRI motivo
        """
        self.ensure_one()
        if not line_ids or not new_prices:
            raise UserError(_(
                "Price adjustment requires the line IDs to adjust and their "
                "new unit prices (new_prices = {line_id: new_price})."))
        if not self.l10n_ec_sri_access_key:
            raise UserError(
                _("Order %s was never transmitted to the SRI.  A price "
                  "adjustment nota de crédito requires an authorized "
                  "original factura.") % self.pos_reference
            )
        if not reason:
            raise UserError(
                _("A nota de crédito requires a legal reason (motivo) — "
                  "RCV Art. 25 #4.")
            )
        # --- LEGAL GATE (F8, shared helper): NC 'discount' cause only.
        original = self._l10n_ec_find_original_order() or self
        self._l10n_ec_nc_legal_gate("discount", original=original)

        diffs = []
        for line in self.lines.filtered(lambda l: l.id in line_ids):
            new_price = new_prices.get(line.id)
            if new_price is None:
                continue
            diff = new_price - line.price_unit
            if abs(diff) < 0.001:
                continue
            diffs.append((line, diff))
        if not diffs:
            raise UserError(_("No price differences found to credit."))
        # Generate NC for the total price difference
        nc_order = self.copy({
            "l10n_ec_sri_access_key": False,
            "l10n_ec_sri_status": "draft",
            "l10n_ec_nc_type": "discount",
            "l10n_ec_nc_reason": reason,
            "l10n_ec_nd_type": False,
            "l10n_ec_nd_reason": False,
            "l10n_ec_internal_refund": False,
            "l10n_ec_original_access_key": self.l10n_ec_sri_access_key,
        })
        nc_order.lines.unlink()
        for line, diff in diffs:
            self.env["pos.order.line"].create({
                "order_id": nc_order.id,
                "product_id": line.product_id.id,
                "qty": -1 if diff > 0 else 1,
                "price_unit": abs(diff),
                "tax_ids": [(6, 0, line.tax_ids.ids)],
                "name": "Ajuste de precio: %s" % line.name,
            })
        # F10 — RCV Art. 25 filling requirements validated before signing.
        nc_order._l10n_ec_nc_nd_art25_gate(original, reason)
        xml_content = nc_order._l10n_ec_build_credit_note_xml(original)
        certificate = nc_order.company_id.l10n_ec_certificate_id
        if not certificate or certificate.state != "active":
            raise UserError(_("No active SRI signing certificate."))
        signed_xml = self.env["l10n_ec.sri.signer"].sign_xml(
            xml_content if isinstance(xml_content, bytes)
            else xml_content.encode("utf-8"),
            certificate.content,
            certificate.get_decrypted_password(),
        )
        nc_order.l10n_ec_sri_status = "signed"
        env_code = (
            "1" if nc_order.company_id.l10n_ec_sri_environment == "test"
            else "2"
        )
        response = self.env["l10n_ec.sri.service"].send_document(
            signed_xml if isinstance(signed_xml, bytes)
            else signed_xml.encode("utf-8"),
            env_code,
        )
        nc_order.l10n_ec_last_transmission_date = fields.Datetime.now()
        if response.get("status") == "RECIBIDA":
            nc_order.l10n_ec_sri_status = "sent"
            self.l10n_ec_nc_id = nc_order.id
            if self.config_id.l10n_ec_transmission_mode == "online":
                nc_order.action_l10n_ec_check_authorization()
        else:
            nc_order.l10n_ec_sri_status = "rejected"
            nc_order.l10n_ec_transmission_error = "\n".join(
                response.get("messages") or []
            )
            raise UserError(
                _("SRI rejected the price adjustment NC:\n%s")
                % nc_order.l10n_ec_transmission_error
            )
        return {
            "nc_order_id": nc_order.id,
            "nc_access_key": nc_order.l10n_ec_sri_access_key,
            "nc_status": nc_order.l10n_ec_sri_status,
            "type": "price_adjustment",
        }

    # ==================================================================
    # Consumidor Final internal refund (F22 — Res. NAC-DGERCGC25-00000017)
    # ==================================================================
    def action_l10n_ec_cf_refund(self, lines=None,
                                 reason="Devolución de venta a consumidor "
                                        "final"):
        """
        Internal refund for a Consumidor Final ticket (NO SRI voucher).

        Res. NAC-DGERCGC25-00000017 (effective 01-ene-2026): facturas a
        consumidor final can NEVER be annulled and NEVER receive a nota de
        crédito.  When a CF customer returns goods there is therefore NO
        tax correction possible — the only lawful mechanism is an INTERNAL
        refund:

          * a refund pos.order with the returned quantities (negative),
          * a payment reversal through the original payment methods,
          * the stock return through the standard POS picking flow.

        The refund order is flagged `l10n_ec_internal_refund` and is never
        transmitted to the SRI (there is no electronic voucher for it).

        :param lines: optional subset of original line IDs (partial refund)
        :param reason: internal justification (kept on the refund order)
        :return: dict with the refund order info
        """
        self.ensure_one()
        if not self._l10n_ec_is_consumidor_final():
            raise UserError(_(
                "Ticket %s is not a Consumidor Final sale.  For identified "
                "customers the legal correction is a nota de crédito "
                "(RCV Art. 15), not an internal refund.") % self.pos_reference)
        if self.state not in ("paid", "done", "invoiced"):
            raise UserError(_(
                "Only paid Consumidor Final tickets can be refunded."))
        if not self.l10n_ec_sri_access_key:
            raise UserError(_(
                "Ticket %s has no SRI access key — it was never transmitted "
                "and can be cancelled directly.") % self.pos_reference)
        already = self.l10n_ec_nc_id or self.l10n_ec_internal_refund or \
            self.search([
                ("l10n_ec_original_access_key", "=",
                 self.l10n_ec_sri_access_key),
                ("l10n_ec_internal_refund", "=", True),
            ], limit=1)
        if already:
            raise UserError(_(
                "Ticket %s already has a correction (nota de crédito or "
                "internal refund).") % self.pos_reference)
        if not reason:
            raise UserError(_("An internal refund requires a reason."))

        target_lines = self.lines
        if lines:
            target_lines = self.lines.filtered(lambda l: l.id in lines)
            if not target_lines:
                raise UserError(_("None of the specified lines found."))

        payments = self.payment_ids
        total_paid = sum(payments.mapped("amount"))
        if not total_paid:
            raise UserError(_(
                "Ticket %s has no recorded payments to reverse — record the "
                "refund against the accounting entry of the original sale.")
                % self.pos_reference)

        refund = self.copy({
            "l10n_ec_sri_access_key": False,
            "l10n_ec_sri_status": "draft",
            "l10n_ec_internal_refund": True,
            "l10n_ec_nc_id": False,
            "l10n_ec_nc_type": False,
            "l10n_ec_nc_reason": reason,
            "l10n_ec_original_access_key": self.l10n_ec_sri_access_key,
            "lines": [],
        })
        for line in target_lines:
            self.env["pos.order.line"].create({
                "order_id": refund.id,
                "product_id": line.product_id.id,
                "qty": -abs(line.qty),
                "price_unit": line.price_unit,
                "discount": line.discount,
                "tax_ids": [(6, 0, line.tax_ids.ids)],
                "name": line.name,
            })
        if "refunded_order_ids" in self._fields:
            refund.write({"refunded_order_ids": [(6, 0, self.ids)]})

        # --- Payment reversal: give the money back through the SAME
        #     methods, proportionally to the refunded amount (last method
        #     absorbs the rounding so the reversal sums exactly).
        refund_total = refund.amount_total
        remaining = refund_total
        reversal = []
        for idx, payment in enumerate(payments):
            if idx < len(payments) - 1:
                amount = round(refund_total * payment.amount / total_paid, 2)
                remaining = round(remaining - amount, 2)
            else:
                amount = remaining
            if not amount:
                continue
            self.env["pos.payment"].create({
                "pos_order_id": refund.id,
                "payment_method_id": payment.payment_method_id.id,
                "amount": amount,
            })
            reversal.append({
                "payment_method_id": payment.payment_method_id.id,
                "amount": amount,
            })

        # --- Validate the refund and return the stock through the standard
        #     POS picking flow (negative quantities = return to inventory).
        refund.action_pos_order_paid()
        if hasattr(refund, "_create_order_picking"):
            refund._create_order_picking()

        return {
            "refund_order_id": refund.id,
            "refund_reference": refund.pos_reference,
            "refund_total": refund_total,
            "reversed_payments": reversal,
            "internal_refund": True,
            "note": _(
                "Res. NAC-DGERCGC25-00000017: Consumidor Final tickets admit "
                "NO nota de crédito and NO annulment; this is an INTERNAL "
                "refund (payment reversal + stock return) with no SRI "
                "voucher."),
        }

    # ==================================================================
    # Reprint receipt (legal reimpresión)
    # ==================================================================
    def action_l10n_ec_reprint_receipt(self):
        """Reprint the POS receipt with full SRI legal fields.

        RCV Art. 25: reprints must carry the same legal fields as the
        original.  Returns the POS receipt report action.
        """
        self.ensure_one()
        if not self.l10n_ec_sri_access_key:
            raise UserError(
                _("Ticket %s has no SRI access key — it was never "
                  "transmitted.  No receipt can be reprinted.")
                % self.pos_reference
            )
        return self.env.ref(
            "point_of_sale.action_report_pos_order"
        ).report_action(self)

    def action_l10n_ec_reprint_ride(self):
        """Reprint as full RIDE-style receipt with all legal fields."""
        self.ensure_one()
        return self.action_l10n_ec_reprint_receipt()

    def action_l10n_ec_create_debit_note(self, nd_reason="late_interest",
                                         reason=None, amount=None):
        """
        Generate + transmit a nota de débito (codDoc 05).

        LEGAL (F7): only late_interest, cost_recovery, tax_charge
        (RCV Art. 16) — no other causes exist.  CF facturas: NO ND.

        :param nd_reason: 'late_interest' | 'cost_recovery' | 'tax_charge'
        :param reason: mandatory SRI motivo
        :param amount: total amount of the debit note (mandatory)
        """
        self.ensure_one()
        if not self.l10n_ec_sri_access_key:
            raise UserError(
                _("Order %s was never transmitted.  A nota de débito "
                  "requires an original factura.") % self.pos_reference
            )
        if not reason:
            raise UserError(
                _("A nota de débito requires a legal reason (motivo) — "
                  "RCV Art. 25 #4.")
            )
        if not amount:
            raise UserError(
                _("A nota de débito requires the amount to debit "
                  "(RCV Art. 25 #5: valor por el que se modifica).")
            )
        original = self._l10n_ec_find_original_order() or self

        # Legal gate (RCV Art. 16): only the 3 legal ND causes, never CF.
        from . import l10n_ec_pos_rules as _rules
        legal = _rules.debit_note_ok(
            doc_type=(
                "consumidor_final" if self._l10n_ec_is_consumidor_final()
                else "invoice"
            ),
            nd_reason=nd_reason,
            partner_vat=self.partner_id.vat or None,
        )
        if not legal["allowed"]:
            raise UserError(
                _("SRI 2026: nota de débito not permitted.\n%s")
                % legal["reason"]
            )

        nd_order = self.copy({
            "l10n_ec_sri_access_key": False,
            "l10n_ec_sri_status": "draft",
            "l10n_ec_nc_type": False,
            "l10n_ec_nc_reason": False,
            "l10n_ec_nd_type": nd_reason,
            "l10n_ec_nd_reason": reason,
            "l10n_ec_internal_refund": False,
            "l10n_ec_original_access_key":
                original.l10n_ec_sri_access_key,
        })
        nd_order.lines.unlink()
        self.env["pos.order.line"].create({
            "order_id": nd_order.id,
            "product_id": self.lines[0].product_id.id if self.lines
                          else False,
            "qty": 1,
            "price_unit": abs(float(amount)),
            "name": reason,
        })

        # F10 — RCV Art. 25 filling requirements validated before signing.
        nd_order._l10n_ec_nc_nd_art25_gate(original, reason)

        # Build ND XML
        xml_bytes = nd_order._l10n_ec_build_debit_note_xml(original)
        certificate = nd_order.company_id.l10n_ec_certificate_id
        if not certificate or certificate.state != "active":
            raise UserError(_("No active SRI signing certificate."))
        signed_xml = self.env["l10n_ec.sri.signer"].sign_xml(
            xml_bytes, certificate.content,
            certificate.get_decrypted_password(),
        )
        nd_order.l10n_ec_sri_status = "signed"
        env_code = (
            "1" if nd_order.company_id.l10n_ec_sri_environment == "test"
            else "2"
        )
        response = self.env["l10n_ec.sri.service"].send_document(
            signed_xml if isinstance(signed_xml, bytes)
            else signed_xml.encode("utf-8"),
            env_code,
        )
        nd_order.l10n_ec_last_transmission_date = fields.Datetime.now()
        if response.get("status") == "RECIBIDA":
            nd_order.l10n_ec_sri_status = "sent"
            self.l10n_ec_nc_id = nd_order.id
            if self.config_id.l10n_ec_transmission_mode == "online":
                nd_order.action_l10n_ec_check_authorization()
        else:
            nd_order.l10n_ec_sri_status = "rejected"
            nd_order.l10n_ec_transmission_error = "\n".join(
                response.get("messages") or []
            )
            raise UserError(
                _("SRI rejected the nota de débito:\n%s")
                % nd_order.l10n_ec_transmission_error
            )
        return {
            "nd_order_id": nd_order.id,
            "nd_access_key": nd_order.l10n_ec_sri_access_key,
            "nd_status": nd_order.l10n_ec_sri_status,
            "nd_type": nd_reason,
            "reason": reason,
        }

    # ==================================================================
    # Hooks + cron
    # ==================================================================
    def action_pos_order_paid(self):
        """Auto-transmit in 'online' mode right after payment."""
        # SRI 2026: Consumidor Final sales without identification
        # are limited to $50 (Ficha Técnica §3.4).
        for order in self:
            if order._l10n_ec_is_consumidor_final() and order.amount_total > 50.0:
                raise UserError(_(
                    "SRI 2026: Consumidor Final sales without RUC/cédula "
                    "are limited to $50.00.\n\n"
                    "Ticket total: $%.2f\n\n"
                    "To complete this sale:\n"
                    "1. Ask the customer for their RUC or cédula, OR\n"
                    "2. Split the sale into multiple tickets of $50 or less."
                ) % order.amount_total)
        res = super().action_pos_order_paid()
        for order in self:
            config = order.config_id
            if not config.l10n_ec_sri_active:
                continue
            if order.l10n_ec_internal_refund:
                # F22: internal CF refunds have no SRI voucher.
                continue
            if config.l10n_ec_transmission_mode == "online":
                try:
                    order.action_l10n_ec_transmit()
                except Exception as err:  # noqa: BLE001 - keep the POS usable
                    # Offline contingency: keep the ticket; the cron retries
                    # inside the mandatory window.
                    order.l10n_ec_is_contingency = True
                    order.l10n_ec_transmission_error = str(err)
                    _logger.warning(
                        "POS SRI auto-transmission failed for %s (%s); "
                        "kept as offline contingency.",
                        order.pos_reference,
                        err,
                    )
        return res

    @api.model
    def _l10n_ec_cron_transmit_pending(self):
        """
        Cron (hourly): transmit pending tickets and poll authorizations.

        * 'online' mode -> transmit everything not yet sent/annulled.
        * 'batch' mode  -> transmit once the session is closed/closing.
        * 'manual' mode -> skipped (operator action only), except tickets
          older than the transmission window which are always attempted
          (mandatory window; delay logged as contingency).
        """
        now = fields.Datetime.now()
        pending = self.search(
            [
                ("l10n_ec_sri_status", "in", ("draft", "signed", "rejected")),
                ("config_id.l10n_ec_sri_active", "=", True),
                ("l10n_ec_internal_refund", "=", False),
                ("state", "in", ("paid", "done", "invoiced")),
            ]
        )
        for order in pending:
            config = order.config_id
            overdue = config.l10n_ec_transmission_window_hours and order.date_order and (
                now > order.date_order + timedelta(hours=config.l10n_ec_transmission_window_hours)
            )
            if config.l10n_ec_transmission_mode == "manual" and not overdue:
                continue
            if config.l10n_ec_transmission_mode == "batch" and not overdue:
                if order.session_id.state not in ("closing_control", "closed", "done"):
                    continue
            try:
                order.action_l10n_ec_transmit()
            except Exception as err:  # noqa: BLE001 - keep the cron resilient
                _logger.warning(
                    "POS SRI cron: could not transmit %s: %s", order.pos_reference, err
                )

        # Poll authorizations for sent tickets (older than 5 minutes)
        sent_limit = now - timedelta(minutes=5)
        sent = self.search(
            [
                ("l10n_ec_sri_status", "=", "sent"),
                ("l10n_ec_last_transmission_date", "<=", sent_limit),
            ]
        )
        try:
            sent.action_l10n_ec_check_authorization()
        except Exception as err:  # noqa: BLE001
            _logger.warning("POS SRI cron: authorization check failed: %s", err)
        return True

    # NOTE (F12/F13): there is deliberately NO create() override generating
    # the SRI access key.  The key embeds codDoc (01/04/05) and consumes the
    # per-docType SRI sequence, so it must be generated lazily by each
    # voucher builder with its own codDoc via
    # `_l10n_ec_ensure_access_key(doc_type)` — see action_l10n_ec_transmit,
    # _l10n_ec_build_credit_note_xml (04) and _l10n_ec_build_debit_note_xml
    # (05).  Generating it at create() burned the factura sequence (01) on
    # every voucher and made NC/ND carry a key/doc mismatch the SRI rejects.
