# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError
from odoo.addons.l10n_ec_edi.models.access_key import AccessKey
from . import sri_catalog
import base64
import datetime
from datetime import timedelta
from zoneinfo import ZoneInfo

# =========================================================================
# SRI 2026 CONFIGURACIÓN
# Todos los valores regulatorios se leen de ir.config_parameter
# para permitir actualizaciones sin modificar código.
# NO HARDCODED DEFAULTS - System must be properly configured.
# =========================================================================


class AccountMove(models.Model):
    _inherit = "account.move"

    l10n_ec_sri_access_key = fields.Char(
        string="SRI Access Key", copy=False, help="49-digit Clave de Acceso"
    )
    l10n_ec_sri_status = fields.Selection(
        [
            ("draft", "Draft"),
            ("signed", "Signed"),
            ("sent", "Sent"),
            ("authorized", "Authorized"),
            ("rejected", "Rejected"),
        ],
        string="SRI Status",
        default="draft",
        copy=False,
        index=True,
    )
    l10n_ec_xml_data = fields.Binary("Signed XML", attachment=True, copy=False)
    l10n_ec_sri_response = fields.Text("SRI Response", copy=False)

    # Purchses Extensions (ATS)
    l10n_ec_sustento_code = fields.Selection(
        [
            ("01", "01 - Crédito Tributario para IVA"),
            ("02", "02 - Costo o Gasto"),
            ("03", "03 - Activo Fijo"),
            ("04", "04 - Liquidación Gastos"),
            ("05", "05 - Liquidación Reembolsos"),
            ("06", "06 - Sin Crédito Tributario"),
            ("07", "07 - Pagos Reembolsos"),
        ],
        string="Sustento Tributario",
        help="SRI code explaining the purchase purpose (ATS)",
    )

    # =========================================================================
    # SRI 2026 REGULATORY VALIDATIONS
    # =========================================================================

    def _get_cf_ruc(self):
        """Retorna el RUC de Consumidor Final desde configuración."""
        param = (
            self.env["ir.config_parameter"]
            .sudo()
            .get_param("l10n_ec.consumidor_final_ruc")
        )
        if not param:
            raise ValidationError(
                _(
                    "Missing configuration: l10n_ec.consumidor_final_ruc\n"
                    "Please install l10n_ec module or configure System Parameters."
                )
            )
        return param

    def _get_cf_limit(self):
        """Retorna el límite de factura CF desde configuración."""
        param = (
            self.env["ir.config_parameter"]
            .sudo()
            .get_param("l10n_ec.consumidor_final_limit")
        )
        if not param:
            raise ValidationError(
                _(
                    "Missing configuration: l10n_ec.consumidor_final_limit\n"
                    "Please install l10n_ec module or configure System Parameters."
                )
            )
        return float(param)

    def _get_annulment_day(self):
        """Retorna el día límite para anulación desde configuración."""
        param = (
            self.env["ir.config_parameter"]
            .sudo()
            .get_param("l10n_ec.annulment_day_limit")
        )
        if not param:
            raise ValidationError(
                _(
                    "Missing configuration: l10n_ec.annulment_day_limit\n"
                    "Please install l10n_ec module or configure System Parameters."
                )
            )
        return int(param)

    @api.constrains("amount_total", "partner_id", "move_type")
    def _check_consumidor_final_limit(self):
        """
        SRI 2026 Rule: Consumidor Final invoices cannot exceed configured limit.
        Resolution NAC-DGERCGC25-00000017
        Default limit: $50 USD (configurable via l10n_ec.consumidor_final_limit)
        """
        for move in self:
            if move.move_type not in ("out_invoice", "out_refund"):
                continue

            cf_ruc = move._get_cf_ruc()
            cf_limit = move._get_cf_limit()

            if move.partner_id and move.partner_id.vat == cf_ruc:
                if move.amount_total > cf_limit:
                    raise ValidationError(
                        _(
                            "Regulación SRI 2026: Facturas a Consumidor Final (%s) "
                            "no pueden superar $%.2f USD.\n"
                            "Total actual: $%.2f"
                        )
                        % (cf_ruc, cf_limit, move.amount_total)
                    )

    @api.constrains("state")
    def _check_annulment_deadline(self):
        """
        SRI 2026 Rule: Authorized invoices can only be annulled until
        day 7 of the month following emission.
        Resolution NAC-DGERCGC25-00000017
        """
        from datetime import date

        for move in self:
            if move.state == "cancel" and move.l10n_ec_sri_status == "authorized":
                if move.invoice_date:
                    emission_date = move.invoice_date
                    today = date.today()

                    # Calculate deadline: day 7 of next month
                    if emission_date.month == 12:
                        deadline = date(emission_date.year + 1, 1, 7)
                    else:
                        deadline = date(emission_date.year, emission_date.month + 1, 7)

                    if today > deadline:
                        raise ValidationError(
                            _(
                                "SRI 2026 (Res. NAC-DGERCGC25-00000017): "
                                "No se puede anular esta factura autorizada.\n\n"
                                "Fecha de emisión: %s\n"
                                "Fecha límite de anulación: %s\n"
                                "Fecha actual: %s"
                            )
                            % (emission_date, deadline, today)
                        )

    # 2026 Mandate: No cancellation of Consumidor Final
    def button_cancel_sri(self):
        """Cancel invoice with SRI 2026 validations."""
        for move in self:
            if move.l10n_ec_sri_status == "authorized":
                # Check for Consumidor Final Rule - use configurable RUC
                cf_ruc = move._get_cf_ruc()
                if move.partner_id.vat == cf_ruc:
                    raise UserError(
                        _(
                            "SRI 2026: Facturas autorizadas a Consumidor Final (%s) "
                            "no pueden ser anuladas."
                        )
                        % cf_ruc
                    )

                # Check annulment deadline
                move._check_cancellation_allowed()

        return super(AccountMove, self).button_cancel()

    def _check_cancellation_allowed(self):
        """Validate cancellation deadline (day 7 of next month)."""
        from datetime import date

        self.ensure_one()

        if not self.invoice_date:
            return True

        annulment_day = self._get_annulment_day()
        today = date.today()
        emission = self.invoice_date

        # Calculate deadline
        if emission.month == 12:
            deadline = date(emission.year + 1, 1, annulment_day)
        else:
            deadline = date(emission.year, emission.month + 1, annulment_day)

        if today > deadline:
            raise ValidationError(
                _(
                    "SRI 2026: No se puede anular.\n\n"
                    "Fecha límite: día %s del mes siguiente.\n"
                    "Emisión: %s | Límite: %s | Hoy: %s"
                )
                % (annulment_day, emission, deadline, today)
            )

        return True

    def _l10n_ec_sri_estab_pto(self):
        """
        Establishment / emission point REALES: diario > compañía.
        Sin fallback fabricado: un valor faltante o inválido bloquea el
        comprobante con un mensaje claro.
        """
        self.ensure_one()
        company = self.company_id
        estab = self.journal_id.l10n_ec_establishment or company.l10n_ec_establishment
        pto = self.journal_id.l10n_ec_emission_point or company.l10n_ec_emission_point
        for value, label in (
            (estab, "establecimiento"),
            (pto, "punto de emisión"),
        ):
            value = str(value or "")
            if not (value.isdigit() and len(value) == 3):
                raise ValidationError(
                    _(
                        "No se puede generar la clave de acceso SRI de %(move)s: "
                        "falta un %(label)s válido (3 dígitos) en el diario "
                        "%(journal)s o en la compañía %(company)s."
                    )
                    % {
                        "move": self.display_name,
                        "label": label,
                        "journal": self.journal_id.name,
                        "company": company.name,
                    }
                )
        return str(estab), str(pto)

    def _generate_access_key(self):
        for move in self:
            # Only for Ecuador
            if move.company_id.country_id.code != "EC":
                continue

            # The access key identifies the voucher: generate it ONCE and
            # never regenerate (the sequential must not be consumed twice).
            if move.l10n_ec_sri_access_key:
                continue

            if not move.invoice_date:
                raise ValidationError(
                    _(
                        "No se puede generar la clave de acceso SRI de %s sin "
                        "fecha de emisión."
                    )
                    % move.display_name
                )

            # Fecha de emisión vs calendario ECUATORIANO (America/Guayaquil).
            # El SRI rechaza en recepción con error 65 (FECHA EMISIÓN
            # EXTEMPORANEA) si la fecha es futura para su servidor o está
            # fuera de la tolerancia de 129600 minutos (90 días) — evidencia
            # en vivo, celcer.sri.gob.ec, 2026-12-04.  El calendario de
            # referencia es el de Ecuador: a las 19:00 EC el día UTC ya
            # avanzado produce exactamente este rechazo.
            ec_today = datetime.datetime.now(ZoneInfo("America/Guayaquil")).date()
            if move.invoice_date > ec_today:
                raise ValidationError(
                    _(
                        "No se puede generar la clave de acceso SRI de "
                        "%(move)s: la fecha de emisión %(date)s es futura "
                        "para el calendario ecuatoriano (hoy en Ecuador: "
                        "%(today)s)."
                    )
                    % {
                        "move": move.display_name,
                        "date": move.invoice_date,
                        "today": ec_today,
                    }
                )
            if move.invoice_date < ec_today - timedelta(days=90):
                raise ValidationError(
                    _(
                        "No se puede generar la clave de acceso SRI de "
                        "%(move)s: la fecha de emisión %(date)s excede la "
                        "tolerancia del SRI de 129600 minutos (90 días) "
                        "contados desde hoy en Ecuador (%(today)s)."
                    )
                    % {
                        "move": move.display_name,
                        "date": move.invoice_date,
                        "today": ec_today,
                    }
                )

            company = move.company_id
            # Environment digit: 1 = pruebas, 2 = producción
            env = "2" if company.l10n_ec_sri_environment == "production" else "1"

            ruc = "".join(c for c in (company.vat or "") if c.isdigit())
            if len(ruc) != 13:
                raise ValidationError(
                    _(
                        "Company %s has no valid 13-digit RUC configured; "
                        "cannot generate the SRI access key."
                    )
                    % company.name
                )

            # Establishment/emission point: journal override > company.
            estab, pto = move._l10n_ec_sri_estab_pto()

            doc_type = move.l10n_latam_document_type_id.code
            if not doc_type:
                doc_type = "04" if move.move_type in ("out_refund", "in_refund") else "01"

            # Real per-(company, estab, pto, docType) ir.sequence: the
            # sequential is NOT derived from the journal entry name (which
            # is not a 9-digit SRI sequential).
            seq = company._l10n_ec_sri_next_sequential(estab, pto, doc_type)

            key = AccessKey.generate(
                invoice_date=move.invoice_date,
                doc_type=doc_type,
                ruc=ruc,
                environment=env,
                establishment=estab,
                emission_point=pto,
                sequential=seq,
            )
            if len(key) != 49 or not key.isdigit():
                raise ValidationError(
                    _(
                        "Generated SRI access key is invalid (got %r, expected "
                        "49 digits). Check the company RUC, journal "
                        "establishment/emission point and invoice sequence."
                    )
                    % key
                )
            move.l10n_ec_sri_access_key = key

    @api.depends(
        "l10n_latam_available_document_type_ids",
        "partner_id",
        "move_type",
        "debit_origin_id",
    )
    def _compute_l10n_latam_document_type(self):
        """
        Auto-select SRI codDoc 03 (Liquidación de Compra) for draft vendor
        bills whose supplier is NOT obligated to keep accounting
        (natural persons below the SRI threshold); obligated contributors
        keep codDoc 01 (Factura de Compra).
        """
        super()._compute_l10n_latam_document_type()

        liq_compra = self.env.ref("l10n_ec_base.ec_dt_03", raise_if_not_found=False)
        factura = self.env.ref("l10n_ec_base.ec_dt_01", raise_if_not_found=False)
        if not liq_compra:
            return

        for move in self:
            if (
                move.state != "draft"
                or move.move_type != "in_invoice"
                or move.debit_origin_id
            ):
                continue
            available = move.l10n_latam_available_document_type_ids._origin
            if liq_compra not in available:
                continue

            partner = move.partner_id
            obligated = (
                partner._l10n_ec_is_forced_to_keep_accounting() if partner else True
            )
            if not obligated:
                move.l10n_latam_document_type_id = liq_compra
            elif (
                move.l10n_latam_document_type_id == liq_compra
                and factura in available
            ):
                move.l10n_latam_document_type_id = factura

    def action_send_sri(self):
        """
        Trigger Manual Send to SRI.
        """
        for move in self:
            if move.state != "posted":
                raise UserError(_("Invoice must be Posted before sending to SRI."))

            # 1. Certificate Check
            certificate = move.company_id.l10n_ec_certificate_id
            if not certificate or certificate.state != "active":
                raise UserError(
                    _(
                        "SRI Error: No active Signing Certificate configured for company %s"
                    )
                    % move.company_id.name
                )

            # 2. Generate Access Key
            if not move.l10n_ec_sri_access_key:
                move._generate_access_key()

            # 3. Generate XML
            # Use the method injected into account.edi.format by our l10n_ec_edi module
            try:
                # We interpret 'account.edi.format' as the model where the method exists.
                # Since it's an override, we can call it on an empty recordset or any record.
                xml_content = self.env["account.edi.format"]._export_l10n_ec_edi(move)
            except AttributeError:
                # Fallback if method lookup fails (e.g. if _name was different)
                raise UserError(
                    _(
                        "EDI Format method _export_l10n_ec_edi not found. Check installation."
                    )
                )

            # 4. Sign XML
            signer = self.env["l10n_ec.sri.signer"]
            try:
                signed_xml_bytes = signer.sign_xml(
                    xml_content.encode("utf-8"),
                    certificate.content,
                    certificate.get_decrypted_password(),
                )
            except Exception as e:
                raise UserError(_("Signing Error: %s") % str(e))

            # 5. Send to SRI
            service = self.env["l10n_ec.sri.service"]
            env_code = (
                "2" if move.company_id.l10n_ec_sri_environment == "production" else "1"
            )

            response = service.send_document(signed_xml_bytes, env_code)

            # 6. Process Response
            classified = sri_catalog.classify_reception(
                response.get("status"), response.get("messages")
            )
            msgs = "\n".join(response.get("messages", []))
            if classified["state"] in ("recibida", "registered"):
                move.l10n_ec_sri_status = "sent"
                if classified["state"] == "recibida":
                    move.l10n_ec_sri_response = "RECIBIDA. Waiting for Authorization..."
                else:
                    # Error 43: la clave ya está registrada en el SRI; el
                    # documento existe y solo falta la autorización.
                    move.l10n_ec_sri_response = (
                        "Clave de acceso ya registrada en el SRI (error 43). "
                        "Waiting for Authorization..."
                    )
                if "l10n_ec_sri_error" in move._fields:
                    move.l10n_ec_sri_error = False

                # Store XML
                move.l10n_ec_xml_data = base64.b64encode(signed_xml_bytes)
            else:
                move.l10n_ec_sri_status = "rejected"
                move.l10n_ec_sri_response = f"{response.get('status')}: {msgs}"
                if "l10n_ec_sri_error" in move._fields:
                    move.l10n_ec_sri_error = msgs
                raise UserError(_("SRI Rechazado: %s") % (msgs or response.get("status")))

    # =========================================================================
    # AUTO-SEND TO SRI ON POST (2026 IMMEDIATE TRANSMISSION REQUIREMENT)
    # =========================================================================

    def action_post(self):
        """
        Override to auto-send to SRI when configured.

        SRI 2026 (Res. NAC-DGERCGC25-00000017):
        Transmisión INMEDIATA de comprobantes electrónicos.
        """
        result = super(AccountMove, self).action_post()

        # Check if auto-send is enabled
        auto_send = (
            self.env["ir.config_parameter"]
            .sudo()
            .get_param("l10n_ec.auto_send_sri", "False")
        )

        if auto_send.lower() in ("true", "1", "yes"):
            for move in self:
                # Only for Ecuador sales invoices
                if move.company_id.country_id.code != "EC":
                    continue
                if move.move_type not in ("out_invoice", "out_refund"):
                    continue

                # Check if certificate is configured
                certificate = move.company_id.l10n_ec_certificate_id
                if not certificate or certificate.state != "active":
                    # No certificate - skip auto-send, log warning
                    import logging

                    _logger = logging.getLogger(__name__)
                    _logger.warning(
                        "SRI Auto-send skipped for %s: No active certificate", move.name
                    )
                    continue

                # Auto-send to SRI
                try:
                    move.action_send_sri()
                except Exception as e:
                    # Log error but don't block posting
                    import logging

                    _logger = logging.getLogger(__name__)
                    _logger.error("SRI Auto-send failed for %s: %s", move.name, str(e))
                    move.l10n_ec_sri_response = f"Auto-send error: {e}"

        return result
