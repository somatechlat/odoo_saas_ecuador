# -*- coding: utf-8 -*-
import secrets
from odoo import models, api
from odoo.exceptions import ValidationError
import random
import logging

_logger = logging.getLogger(__name__)


class L10nEcSriXml(models.AbstractModel):
    _name = "l10n_ec.sri.xml"
    _description = "SRI XML Generator"

    @api.model
    def generate_access_key(self, record):
        """
        Generate 49-digit Access Key.
        Format:
        [0:8]   Date (DDMMYYYY)
        [8:10]  Doc Type (01)
        [10:23] RUC (1792088887001)
        [23:24] Environment (1 or 2)
        [24:27] Establishment (001)
        [27:30] Emission Point (001)
        [30:39] Sequential (000000001)
        [39:47] Random Number (8 digits)
        [47:48] Emission Type (1)
        [48:49] Verifier Digit (Mod 11)

        Real data only: establishment/emission point come from the journal
        override or the company fields (validated, 3 digits) and the
        sequential comes from the real per-(company, estab, pto, docType)
        sequence.  A document that already carries an access key keeps it:
        keys are generated ONCE so the sequential is never consumed twice.
        """
        # 1. Extraction
        if getattr(record, "l10n_ec_sri_access_key", False):
            return record.l10n_ec_sri_access_key

        if not record.invoice_date:
            raise ValidationError(
                "Cannot generate the SRI access key without an invoice date."
            )
        date_inv = record.invoice_date.strftime("%d%m%Y")
        doc_type = record.l10n_latam_document_type_id.code
        if not doc_type:
            doc_type = "04" if record.move_type in ("out_refund", "in_refund") else "01"

        company = record.company_id
        ruc = "".join(c for c in (company.vat or "") if c.isdigit())
        if len(ruc) != 13:
            raise ValidationError(
                "Company %s has no valid 13-digit RUC configured; "
                "cannot generate the SRI access key." % company.name
            )

        # Environment: the access key digit is 1 (test) or 2 (production),
        # NOT the company selection value ("test"/"production").
        env = "2" if company.l10n_ec_sri_environment == "production" else "1"

        # Establishment / emission point: journal override > company.
        # No digit-stripping fallback and no fabricated "001": an invalid
        # value blocks the document with a clear message.
        journal = record.journal_id
        entity = (
            getattr(journal, "l10n_ec_establishment", None)
            or company.l10n_ec_establishment
        )
        emission = (
            getattr(journal, "l10n_ec_emission_point", None)
            or company.l10n_ec_emission_point
        )
        for value, label in ((entity, "establecimiento"), (emission, "punto de emisión")):
            value = str(value or "")
            if not (value.isdigit() and len(value) == 3):
                raise ValidationError(
                    "Cannot generate the SRI access key: missing a valid "
                    "3-digit %s on journal %s or company %s."
                    % (label, journal.display_name, company.name)
                )
        serie = "%s%s" % (entity, emission)

        # Real per-(company, estab, pto, docType) ir.sequence.
        sequential = company._l10n_ec_sri_next_sequential(entity, emission, doc_type)

        # Random 8 digits
        code_numeric = f"{secrets.randbelow(99999999) + 1:08d}"
        # tipoEmisión (SRI Ficha Técnica): 1 = Normal, 2 = Contingencia.
        # Data-driven via an optional ``l10n_ec_emission_type`` field on the
        # record; defaults to Normal.  Never hard-coded.
        emission_type = str(
            getattr(record, "l10n_ec_emission_type", None) or "1"
        )
        if emission_type not in ("1", "2"):
            raise ValidationError(
                "tipoEmisión inválido: use '1' (Normal) o '2' (Contingencia)."
            )

        # 2. Construction (Pre-Verifier)
        base_key = f"{date_inv}{doc_type}{ruc}{env}{serie}{sequential}{code_numeric}{emission_type}"

        # 3. Check Digit (Modulo 11)
        verifier = self._get_modulo_11(base_key)

        access_key = f"{base_key}{verifier}"

        if len(access_key) != 49 or not access_key.isdigit():
            raise ValidationError(
                f"Generated Access Key is invalid (got {access_key!r}, "
                "expected 49 digits)."
            )

        return access_key

    def _get_modulo_11(self, key):
        """
        Standard SRI Modulo 11 Algorithm
        """
        key = key[::-1]
        total = 0
        factor = 2

        for char in key:
            total += int(char) * factor
            factor += 1
            if factor > 7:
                factor = 2

        remainder = total % 11
        check_digit = 11 - remainder

        if check_digit == 11:
            check_digit = 0
        elif check_digit == 10:
            check_digit = 1

        return str(check_digit)

    @api.model
    def render_xml(self, record):
        """
        Render the SRI XML for *record*.

        Delegates to the l10n_ec_edi template engine (factura 01 /
        liquidación de compra 03 / nota de crédito 04 / nota de débito 05)
        so both emission paths share one XSD-compliant implementation.
        The previously referenced 'l10n_ec_sri.xml_invoice' template never
        existed under that id.
        """
        return self.env["account.edi.format"]._export_l10n_ec_edi(record)
