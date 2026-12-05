# -*- coding: utf-8 -*-
"""
Comprobante de Retención SRI 2.0.0 renderer.

All the format/catalog logic is PURE PYTHON in
``l10n_ec_edi/models/sri_catalog.py`` (standalone unit tests) and the
access key comes from ``l10n_ec_edi/models/access_key.py``.  This model
only collects REAL Odoo data and renders ``l10n_ec_sri.xml_retention``.

NO fabricated data anywhere: every value that cannot be produced (missing
retention code, unresolvable source document number, ...) raises a
blocking UserError.
"""
import secrets
import random

from odoo import models, _
from odoo.exceptions import UserError

from odoo.addons.l10n_ec_edi.models.access_key import AccessKey
from odoo.addons.l10n_ec_edi.models import sri_catalog


class L10nEcSriRetentionXml(models.AbstractModel):
    _name = "l10n_ec.sri.retention.xml"
    _description = "SRI Retention XML Generator"

    # ------------------------------------------------------------------
    # Access key
    # ------------------------------------------------------------------
    def _generate_retention_access_key(self, retention):
        """
        Clave de acceso del Comprobante de Retención (codDoc 07).

        Real data only: ambiente digit, 13-digit RUC, the company
        establishment/emission point and the real per-(company, estab,
        pto, 07) sequence.  Generated ONCE: an already stored key is
        returned as-is so the sequential is never consumed twice.
        """
        if retention.l10n_ec_sri_access_key:
            return retention.l10n_ec_sri_access_key

        if not retention.date_issue:
            raise UserError(
                _(
                    "No se puede generar la clave de acceso SRI de la retención "
                    "%s sin fecha de emisión."
                )
                % (retention.display_name,)
            )

        company = retention.company_id
        try:
            ruc = sri_catalog.normalize_ruc(company.vat)
        except sri_catalog.CatalogError as exc:
            raise UserError(
                _(
                    "No se puede generar la clave de acceso SRI de la retención "
                    "%(retention)s: %(reason)s"
                )
                % {"retention": retention.display_name, "reason": str(exc)}
            )

        estab, pto = self._retention_estab_pto(company)
        sequential = company._l10n_ec_sri_next_sequential(estab, pto, "07")

        key = AccessKey.generate(
            invoice_date=retention.date_issue,
            doc_type="07",
            ruc=ruc,
            environment=sri_catalog.environment_digit(
                company.l10n_ec_sri_environment
            ),
            establishment=estab,
            emission_point=pto,
            sequential=sequential,
            numeric_code="%08d" % secrets.randbelow(99999999) + 1,
        )
        if len(key) != 49 or not key.isdigit():
            raise UserError(
                _(
                    "Clave de acceso SRI inválida generada para la retención "
                    "%(retention)s: %(key)r (se esperan 49 dígitos)."
                )
                % {"retention": retention.display_name, "key": key}
            )
        return key

    def _retention_estab_pto(self, company):
        """Establecimiento / punto de emisión REALES de la compañía."""
        estab = str(company.l10n_ec_establishment or "")
        pto = str(company.l10n_ec_emission_point or "")
        for value, label in ((estab, "establecimiento"), (pto, "punto de emisión")):
            if not (value.isdigit() and len(value) == 3):
                raise UserError(
                    _(
                        "No se puede emitir la retención: la compañía %(company)s "
                        "no tiene un %(label)s SRI válido (3 dígitos)."
                    )
                    % {"company": company.name, "label": label}
                )
        return estab, pto

    # ------------------------------------------------------------------
    # Retention rows
    # ------------------------------------------------------------------
    def _retention_rows(self, retention):
        """
        ``retenciones`` rows: (codigo [126], codigoRetencion, base,
        porcentaje, valor) resolved from the real SRI catalog.

        Explicit ``account.tax.l10n_ec_retention_code_id`` link wins;
        otherwise the catalog is searched by rate.  Ambiguity/absence is
        a blocking UserError (codes are NEVER invented).
        """
        rows = []
        RetentionCode = self.env["l10n_ec.retention.code"].sudo()
        for line in retention.tax_ids:
            tax = line.tax_id
            linked = tax.l10n_ec_retention_code_id
            if linked:
                candidates = [
                    {
                        "code": linked.code,
                        "type": linked.type,
                        "rate": linked.rate,
                        "linked": True,
                    }
                ]
            else:
                candidates = [
                    {"code": c.code, "type": c.type, "rate": c.rate}
                    for c in RetentionCode.search([("active", "=", True)])
                ]
            try:
                resolved = sri_catalog.resolve_retention_code(
                    candidates, expected_rate=abs(tax.amount)
                )
            except sri_catalog.CatalogError as exc:
                raise UserError(
                    _(
                        "No se pudo determinar el código de retención SRI del "
                        "impuesto %(tax)s en la retención %(retention)s: "
                        "%(reason)s"
                    )
                    % {
                        "tax": tax.display_name,
                        "retention": retention.display_name,
                        "reason": str(exc),
                    }
                )
            rows.append(
                {
                    "codigo": resolved["codigo"],
                    "codigo_retencion": resolved["codigo_retencion"],
                    "base": abs(line.base_amount),
                    "porcentaje": resolved["porcentaje_retener"],
                    "valor": abs(line.amount),
                }
            )
        return rows

    # ------------------------------------------------------------------
    # Source document (documento sustento)
    # ------------------------------------------------------------------
    def _doc_sustento(self, retention):
        """
        ``docSustento`` values from the REAL linked purchase invoice.
        numDocSustento is 15 digits WITHOUT separators (XSD
        ``[0-9]{15}``), derived from the invoice access key or number.
        """
        invoice = retention.invoice_id
        if not invoice:
            raise UserError(
                _("La retención %s no tiene factura de origen vinculada.")
                % retention.display_name
            )
        if not invoice.invoice_date:
            raise UserError(
                _("La factura de origen %s no tiene fecha de emisión.")
                % invoice.display_name
            )

        reference = invoice.l10n_ec_sri_access_key or invoice.name or invoice.ref
        try:
            num_doc = sri_catalog.num_doc_sustento(reference)
        except sri_catalog.CatalogError as exc:
            raise UserError(
                _(
                    "No se puede emitir la retención %(retention)s: %(reason)s"
                )
                % {"retention": retention.display_name, "reason": str(exc)}
            )

        doc_type = invoice.l10n_latam_document_type_id.code
        try:
            cod_doc = sri_catalog.cod_doc_sustento(doc_type)
        except sri_catalog.CatalogError as exc:
            raise UserError(
                _(
                    "No se puede emitir la retención %(retention)s: %(reason)s"
                )
                % {"retention": retention.display_name, "reason": str(exc)}
            )

        # impuestosDocSustento: real tax aggregates of the source invoice
        # (codImpuestoDocSustento pattern [235]: 2 IVA, 3 ICE, 5 IRBPNR).
        aggregates = self.env["account.edi.format"]._compute_tax_aggregates(invoice)
        impuestos = []
        for agg in aggregates:
            if str(agg["codigo"]) not in ("2", "3", "5"):
                raise UserError(
                    _(
                        "El impuesto %(codigo)s del documento sustento %(move)s "
                        "no es válido en impuestosDocSustento (el esquema solo "
                        "admite 2=IVA, 3=ICE, 5=IRBPNR)."
                    )
                    % {"codigo": agg["codigo"], "move": invoice.display_name}
                )
            impuestos.append(
                {
                    "cod_impuesto": str(agg["codigo"]),
                    "codigo_porcentaje": str(agg["codigo_porcentaje"]),
                    "base": abs(agg["base"]),
                    "tarifa": agg["tarifa"],
                    "valor": abs(agg["amount"]),
                }
            )
        if not impuestos:
            raise UserError(
                _(
                    "El documento sustento %s no tiene impuestos declarables en "
                    "impuestosDocSustento (bloque obligatorio del esquema "
                    "ComprobanteRetencion 2.0.0)."
                )
                % invoice.display_name
            )

        # numAutDocSustento (optional): the authorization number IS the
        # 49-digit access key once the invoice carries one.
        num_aut = invoice.l10n_ec_sri_access_key or False

        pago = sri_catalog.payment_info(
            invoice.invoice_date, invoice.invoice_date_due, invoice.amount_total
        )
        try:
            total_sin = sri_catalog.format_amount(abs(invoice.amount_untaxed))
            importe_total = sri_catalog.format_amount(abs(invoice.amount_total))
        except sri_catalog.CatalogError as exc:
            raise UserError(str(exc))

        return {
            "values": {
                "cod_doc_sustento": cod_doc,
                "num_doc_sustento": num_doc,
                "fecha_emision": invoice.invoice_date.strftime("%d/%m/%Y"),
                "num_aut": num_aut or None,
                "total_sin_impuestos": total_sin,
                "importe_total": importe_total,
            },
            "impuestos": impuestos,
            "pagos": [
                {"code": pago["code"], "amount": pago["amount"]},
            ],
        }

    # ------------------------------------------------------------------
    # Render
    # ------------------------------------------------------------------
    def render_xml(self, retention):
        """
        Render the Comprobante de Retención 2.0.0 XML (UTF-8 bytes).
        """
        company = retention.company_id
        partner = retention.partner_id

        pkey = self._generate_retention_access_key(retention)
        retention.l10n_ec_sri_access_key = pkey

        try:
            ruc = sri_catalog.normalize_ruc(company.vat)
            identificacion = sri_catalog.normalize_identifier(partner.vat)
        except sri_catalog.CatalogError as exc:
            raise UserError(
                _(
                    "No se puede emitir la retención %(retention)s: %(reason)s"
                )
                % {"retention": retention.display_name, "reason": str(exc)}
            )

        doc = self._doc_sustento(retention)
        retenciones = self._retention_rows(retention)
        if not retenciones:
            raise UserError(
                _(
                    "La retención %s no tiene líneas de retención: el bloque "
                    "<retenciones> es obligatorio en ComprobanteRetencion 2.0.0."
                )
                % retention.display_name
            )

        values = {
            "record": retention,
            "company": company,
            "partner": partner,
            "access_key": pkey,
            "ambiente": sri_catalog.environment_digit(
                company.l10n_ec_sri_environment
            ),
            "ruc": ruc,
            # Consistent with the key by construction (key segments).
            "estab": pkey[24:27],
            "pto_emision": pkey[27:30],
            "secuencial": pkey[30:39],
            "formatted_date": retention.date_issue.strftime("%d/%m/%Y"),
            # periodoFiscal pattern (mm/20yy) per the XSD.
            "periodo_fiscal": retention.date_issue.strftime("%m/%Y"),
            "tipo_identificacion": self.env[
                "account.edi.format"
            ]._get_l10n_ec_identifier_code(partner),
            "parte_rel": retention.l10n_ec_parte_rel or "NO",
            "identificacion": identificacion,
            "cod_sustento": retention.l10n_ec_cod_sustento,
            "doc": doc["values"],
            "impuestos_doc": doc["impuestos"],
            "retenciones": retenciones,
            "pagos": doc["pagos"],
            "format_amount": sri_catalog.format_amount,
            "format_rate": sri_catalog.format_rate,
        }

        xml = self.env["ir.qweb"]._render("l10n_ec_sri.xml_retention", values)
        if isinstance(xml, str):
            xml = xml.encode("utf-8")
        return xml
