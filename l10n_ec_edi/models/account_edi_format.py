# -*- coding: utf-8 -*-
from html import unescape as _html_unescape

from odoo import models, _
from odoo.exceptions import UserError
from collections import defaultdict
import base64
import logging
import re

from . import sri_catalog


def _plain_from_html(value):
    """HTML -> texto plano estricto para campos simples de los XSD SRI.

    Los esquemas SRI (campoAdicional, motivo) son simpleType: jamás deben
    contener elementos hijos.  Este aplanador elimina etiquetas HTML y
    decodifica entidades antes de que el render QWeb las vuelva a escapar
    correctamente en el XML.  A diferencia de ``html2plaintext`` NO deja
    marcas de énfasis (*negrita* / _itálica_) como artefactos — defecto
    detectado en campaña V-1 (celcer, 2026-12-09: el campo traía
    "*campana*" en lugar de "campana").

    Colapsa espacios y recorta.  No altera caracteres legítimos del texto
    del usuario y nunca inventa contenido.
    """
    if not value:
        return ""
    text = re.sub(r"<[^>]*>", " ", str(value))
    text = _html_unescape(text)
    return re.sub(r"\s+", " ", text).strip()

_logger = logging.getLogger(__name__)

# SRI Table 17 (codigoPorcentaje) fallback keyed by IVA rate. Used only when
# the l10n_ec.tax.code catalog (l10n_ec_base) cannot resolve the tax.
# NOTE: the codigoPorcentaje does NOT match the Odoo tax amount:
# IVA 15% -> "4", IVA 5% -> "5", IVA 12% -> "2", IVA 14% -> "3", IVA 0% -> "0".
L10N_EC_SRI_CODIGO_PORCENTAJE_BY_RATE = {
    0.0: "0",
    5.0: "5",
    12.0: "2",
    14.0: "3",
    15.0: "4",
}


class AccountEdiFormat(models.Model):
    _inherit = "account.edi.format"

    def _get_l10n_ec_identifier_code(self, partner):
        """
        Maps Partner Identifier type to SRI Table 07:
        RUC = 04, Cedula = 05, Pasaporte = 06, Consumidor Final = 07, Exterior = 08
        """
        # Get CF RUC from config (not hardcoded)
        cf_ruc = (
            self.env["ir.config_parameter"]
            .sudo()
            .get_param("l10n_ec.consumidor_final_ruc", "9999999999999")
        )

        if partner.vat == cf_ruc:
            return "07"

        id_type = partner.l10n_ec_identifier_type
        if not id_type and partner.vat and str(partner.vat).strip().isdigit():
            # Fallback: infer from the identifier length when the type is not set
            vat = str(partner.vat).strip()
            id_type = "ruc" if len(vat) == 13 else ("cedula" if len(vat) == 10 else False)

        type_map = {"ruc": "04", "cedula": "05", "pasaporte": "06"}
        return type_map.get(id_type, "08")

    def _get_sri_tax_codes(self, tax):
        """
        Resolve (codigo, codigoPorcentaje) for an account.tax record.

        * codigo         -> SRI Table 16 (2 = IVA, 3 = ICE, 5 = IRBPNR,
                            6 = ISD)
        * codigoPorcentaje -> SRI Table 17 (4 = 15%, 5 = 5%, 6 = No Objeto,
                            7 = Exento, 0 = 0%, ...). These codes do NOT match
                            the Odoo tax amount, so they must be resolved from
                            the l10n_ec.tax.code catalog or the IVA rate
                            fallback below.

        ICE/ISD/IRBPNR codes are per-product/per-regime (ICE: 3011/3023/...):
        they are resolved from the catalog (explicit tax_id link first, then
        tax_type + rate) or from the l10n_ec_ice category field when that
        module is installed.  When nothing resolves, a blocking UserError is
        raised: SRI codes are never invented.
        """
        name = (tax.name or "").upper()

        # Tax family from the tax nature (never from the amount).
        if "ICE" in name:
            family, codigo = "ice", "3"
        elif "ISD" in name:
            family, codigo = "isd", "6"
        elif "IRBPNR" in name:
            family, codigo = "irbpnr", "5"
        else:
            family, codigo = "iva", "2"

        TaxCode = self.env["l10n_ec.tax.code"].sudo()

        # 1. Explicit link tax -> catalog (manually maintained mapping).
        catalog = TaxCode.search([("tax_id", "=", tax.id), ("active", "=", True)], limit=1)

        # 2. Catalog search by type + rate (IVA keeps its historical
        #    behaviour incl. the ambiguous 0% codes).
        if not catalog:
            rate = round(float(tax.amount or 0.0), 2)
            domain = [("active", "=", True), ("rate", "=", rate)]
            if family == "iva":
                domain.append(("tax_type", "=", "iva"))
                if not rate:
                    # 0% is ambiguous: "0" (0%), "6" (No Objeto) and "7" (Exento)
                    # all share rate 0.0 in the catalog, so pin the code.
                    if "NO OBJETO" in name:
                        domain.append(("code", "=", "6"))
                    elif "EXENT" in name:
                        domain.append(("code", "=", "7"))
                    else:
                        domain.append(("code", "=", "0"))
                catalog = TaxCode.search(domain, limit=1)
            elif family in ("ice", "isd"):
                domain.append(("tax_type", "=", family))
                catalog = TaxCode.search(domain, limit=1)

        if catalog:
            if family in ("ice", "isd", "irbpnr"):
                pass  # the family of the tax wins (catalog supplies the code)
            else:
                codigo = {"ice": "3", "isd": "6"}.get(catalog.tax_type, "2")
            return codigo, str(catalog.code)

        if family == "iva":
            # 3. IVA rate fallback when the catalog is empty/unavailable.
            codigo_porcentaje = L10N_EC_SRI_CODIGO_PORCENTAJE_BY_RATE.get(
                round(float(tax.amount or 0.0), 2)
            )
            if codigo_porcentaje is not None:
                return "2", codigo_porcentaje
            _logger.warning(
                "l10n_ec_edi: no SRI codigoPorcentaje found for tax %r "
                "(amount=%s); falling back to 0%%.",
                tax.name,
                tax.amount,
            )
            return "2", "0"

        if family == "ice":
            # Soft-check the per-product ICE category (l10n_ec_ice) whose
            # SRI code is the codigoPorcentaje (3011/3023/3031...).
            category = getattr(tax, "l10n_ec_ice_category_id", None)
            if category:
                for attr in ("sri_code", "code", "l10n_ec_code"):
                    value = getattr(category, attr, None)
                    if value and str(value).strip().isdigit():
                        return "3", str(value).strip()

        raise UserError(
            _(
                "No se pudo resolver el código SRI del impuesto %(tax)r "
                "(tipo %(family)s). Vincule el impuesto a un código de "
                "l10n_ec.tax.code (campo 'Impuesto Odoo') o configure la "
                "categoría ICE correspondiente; no se inventan códigos SRI."
            )
            % {"tax": tax.name, "family": family}
        )

    def _get_l10n_ec_line_taxes(self, invoice):
        """
        SRI <impuesto> entries for each invoice line (detalle level).

        Returns {invoice_line_id: [ {codigo, codigo_porcentaje, tarifa,
        base, valor}, ... ]}. Untaxed lines get a single IVA 0% entry because
        SRI XSDs require at least one <impuesto> per <detalle>
        (LiquidacionCompra 1.1.0).
        """
        line_taxes = {}
        for line in invoice.invoice_line_ids.filtered(lambda l: l.display_type == "product"):
            entries = []

            price_reduce = line.price_unit * (1 - (line.discount or 0.0) / 100.0)
            taxes_res = line.tax_ids.compute_all(
                price_reduce,
                quantity=line.quantity,
                product=line.product_id,
                partner=invoice.partner_id,
            )

            for tax_val in taxes_res["taxes"]:
                tax = self.env["account.tax"].browse(tax_val["id"])
                codigo, codigo_porcentaje = self._get_sri_tax_codes(tax)
                entries.append(
                    {
                        "codigo": codigo,
                        "codigo_porcentaje": codigo_porcentaje,
                        "tarifa": tax.amount,
                        "base": tax_val["base"],
                        "valor": tax_val["amount"],
                    }
                )

            if not entries:
                entries.append(
                    {
                        "codigo": "2",
                        "codigo_porcentaje": "0",
                        "tarifa": 0.0,
                        "base": line.price_subtotal,
                        "valor": 0.0,
                    }
                )

            line_taxes[line.id] = entries
        return line_taxes

    def _compute_tax_aggregates(self, invoice):
        """
        Groups taxes by SRI Table 16 (Codigo) and Table 17 (Porcentaje).
        Returns list of dicts for <totalImpuesto>. Untaxed documents still
        produce one IVA 0% aggregate because the SRI XSDs require
        at least one <totalImpuesto>.
        """
        tax_grouped = defaultdict(lambda: {"base": 0.0, "amount": 0.0, "tarifa": 0.0})

        for entries in self._get_l10n_ec_line_taxes(invoice).values():
            for entry in entries:
                key = (entry["codigo"], entry["codigo_porcentaje"])
                tax_grouped[key]["base"] += entry["base"]
                tax_grouped[key]["amount"] += entry["valor"]
                tax_grouped[key]["tarifa"] = entry["tarifa"]

        results = []
        for (code, perc), vals in tax_grouped.items():
            results.append(
                {
                    "codigo": code,
                    "codigo_porcentaje": perc,
                    "tarifa": vals["tarifa"],
                    "base": vals["base"],
                    "amount": vals["amount"],
                }
            )
        return results

    def _get_l10n_ec_modified_doc(self, invoice):
        """
        Values of the document modified by a Nota de Crédito (04) or
        Nota de Débito (05): codDocModificado, numDocModificado and
        fechaEmisionDocSustento per the SRI XSDs (numDocModificado pattern
        XXX-XXX-XXXXXXXXX), plus the mandatory motivo.

        NO fabricated data: a credit/debit note without a linked origin
        document, or whose document number cannot be resolved, blocks with
        a clear UserError.
        """
        doc_code = invoice.l10n_latam_document_type_id.code
        if not doc_code:
            doc_code = "04" if invoice.move_type in ("out_refund", "in_refund") else "01"
        if doc_code not in ("04", "05"):
            return None

        original = invoice.reversed_entry_id or invoice.debit_origin_id
        if not original:
            raise UserError(
                _(
                    "La nota de crédito/débito %(move)s no tiene documento de "
                    "origen vinculado (reverso de factura u origen de débito). "
                    "Sin él no pueden declararse codDocModificado/"
                    "numDocModificado reales."
                )
                % {"move": invoice.display_name}
            )

        cod_doc = original.l10n_latam_document_type_id.code
        if not cod_doc:
            raise UserError(
                _(
                    "El documento de origen %s no tiene tipo de documento SRI "
                    "(codDocModificado)."
                )
                % original.display_name
            )

        num_doc = None
        key = original.l10n_ec_sri_access_key or ""
        if len(key) == 49 and key.isdigit():
            num_doc = sri_catalog.format_doc_number(key[24:27], key[27:30], key[30:39])
        else:
            parsed = sri_catalog.parse_doc_number(
                original.name
            ) or sri_catalog.parse_doc_number(original.ref)
            if parsed:
                num_doc = sri_catalog.format_doc_number(*parsed)
        if not num_doc:
            raise UserError(
                _(
                    "No se pudo determinar el número del documento de origen "
                    "%(move)s para numDocModificado (se espera XXX-XXX-"
                    "XXXXXXXXX o una clave de acceso de 49 dígitos). Registre "
                    "el número real del comprobante: no se inventan números "
                    "de documentos."
                )
                % {"move": original.display_name}
            )

        if not original.invoice_date:
            raise UserError(
                _(
                    "El documento de origen %s no tiene fecha de emisión "
                    "(fechaEmisionDocSustento)."
                )
                % original.display_name
            )

        # narration is a fields.Html (Odoo wraps it in <p>...): flatten it to
        # the plain string the SRI <motivo> element requires (xsd:string) --
        # never emit nested markup inside <motivo>.  _plain_from_html (no
        # html2plaintext): sin artefactos *negrita* en el XML firmado.
        motivo = _plain_from_html(invoice.narration)[:300]
        if not motivo:
            raise UserError(
                _(
                    "Debe indicar el motivo de la nota de crédito/débito %s "
                    "(campo obligatorio en los esquemas SRI NotaCredito/"
                    "NotaDebito)."
                )
                % invoice.display_name
            )

        return {
            "cod_doc_modificado": cod_doc,
            "num_doc_modificado": num_doc,
            "fecha_emision_doc_sustento": original.invoice_date.strftime("%d/%m/%Y"),
            "motivo": motivo[:300],
        }

    def _get_l10n_ec_payment_info(self, invoice):
        """
        <pagos>/<pago> per the SRI payment catalog (Tabla 24): cash sales
        use "01"; credit sales use "20" with plazo/unidadTiempo as the
        Ficha Técnica requires for ventas a crédito.
        """
        info = sri_catalog.payment_info(
            invoice.invoice_date, invoice.invoice_date_due, invoice.amount_total
        )
        return info

    def _get_l10n_ec_edi_values(self, invoice):
        """
        Prepares the dictionary of values for the QWeb template.
        """
        total_discount = 0.0
        for line in invoice.invoice_line_ids:
            if line.discount:
                untaxed = line.price_unit * line.quantity
                discount_amt = untaxed * (line.discount / 100.0)
                total_discount += discount_amt

        taxes = self._compute_tax_aggregates(invoice)
        if not taxes:
            # The SRI XSDs require >= 1 <totalImpuesto>: untaxed documents are
            # declared as IVA 0% over the full untaxed base.
            taxes = [
                {
                    "codigo": "2",
                    "codigo_porcentaje": "0",
                    "tarifa": 0.0,
                    "base": invoice.amount_untaxed,
                    "amount": 0.0,
                }
            ]

        # codigoPorcentaje per Odoo tax id (used by legacy template callers).
        tax_map = {}
        for line in invoice.invoice_line_ids:
            for tax in line.tax_ids:
                tax_map[tax.id] = self._get_sri_tax_codes(tax)[1]

        try:
            ruc = sri_catalog.normalize_ruc(invoice.company_id.vat)
        except sri_catalog.CatalogError as exc:
            raise UserError(
                _(
                    "No se puede emitir el comprobante %(move)s: %(reason)s"
                )
                % {"move": invoice.display_name, "reason": str(exc)}
            )

        # narration es fields.Html (Markup): t-out NO lo escapa y sus
        # <p> se colaban como elementos XML dentro de <campoAdicional>
        # (XSD: simpleType sin hijos) — rechazo SRI 35 "ARCHIVO NO
        # CUMPLE ESTRUCTURA XML" detectado en la campaña V-1
        # (celcer, 2026-12-09). Texto plano REAL: se eliminan etiquetas,
        # entidades HTML y marcas de énfasis (*negrita* / _itálica_) que
        # html2plaintext deja como artefactos; colapsado, acotado a 300.
        vals = {
            "move": invoice,
            "company": invoice.company_id,
            "partner": invoice.partner_id,
            "narration_text": _plain_from_html(invoice.narration)[:300],
            "environment": sri_catalog.environment_digit(
                invoice.company_id.l10n_ec_sri_environment
            ),
            "access_key": invoice.l10n_ec_sri_access_key,
            "ruc": ruc,
            # SRI monetary fields are decimalPositivo (>= 0): amounts are
            # rendered with abs() (credit notes keep positive amounts).
            "format_monetary": lambda x: "%.2f" % abs(x),
            "format_float": lambda x, p: ("%." + str(p) + "f") % x,
            "l10n_ec_identifier_code": self._get_l10n_ec_identifier_code(
                invoice.partner_id
            ),
            "vals": {
                "total_sin_impuestos": invoice.amount_untaxed,
                "total_descuento": total_discount,
                "taxes": taxes,
                "pagos": [self._get_l10n_ec_payment_info(invoice)],
                "modificado": self._get_l10n_ec_modified_doc(invoice),
            },
            "tax_map": tax_map,
            "line_taxes": self._get_l10n_ec_line_taxes(invoice),
        }
        return vals

    def _get_l10n_ec_edi_template(self, invoice):
        """
        Map the latam document type (codDoc) to the matching SRI template:
        01 Factura, 03 Liquidación de Compra, 04 Nota de Crédito,
        05 Nota de Débito.
        """
        doc_code = invoice.l10n_latam_document_type_id.code
        if not doc_code:
            doc_code = "04" if invoice.move_type in ("out_refund", "in_refund") else "01"
        return {
            "01": "l10n_ec_edi.l10n_ec_edi_factura",
            "03": "l10n_ec_edi.l10n_ec_edi_liquidacion_compra",
            "04": "l10n_ec_edi.l10n_ec_edi_nota_credito",
            "05": "l10n_ec_edi.l10n_ec_edi_nota_debito",
        }.get(doc_code, "l10n_ec_edi.l10n_ec_edi_factura")

    def _export_l10n_ec_edi(self, invoice):
        """
        Generates the XML content using the template for the document type.
        """
        values = self._get_l10n_ec_edi_values(invoice)
        xml_content = self.env["ir.qweb"]._render(
            self._get_l10n_ec_edi_template(invoice), values
        )
        return xml_content

    def _post_invoice_edi(self, invoices):
        """
        Main entry point for EDI transmission.
        """
        ec_invoices = invoices.filtered(lambda i: i.company_id.country_id.code == "EC")
        if not ec_invoices:
            return super()._post_invoice_edi(invoices)

        res = {}
        for invoice in ec_invoices:
            if not invoice.l10n_ec_sri_access_key:
                invoice._generate_access_key()

            xml_content = self._export_l10n_ec_edi(invoice)

            # Check Active Certificate (New Model Link)
            certificate = invoice.company_id.l10n_ec_certificate_id
            if not certificate or certificate.state != "active":
                res[invoice] = {
                    "error": _("SRI Error: No active Signing Certificate configured.")
                }
                continue

            try:
                # Use AbstractModels from l10n_ec_edi
                signer = self.env["l10n_ec.sri.signer"]
                service = self.env["l10n_ec.sri.service"]

                # Sign
                # The signer expect bytes, xml_content is str
                signed_xml_bytes = signer.sign_xml(
                    xml_content.encode("utf-8"),
                    certificate.content,  # This is binary (base64)
                    certificate.get_decrypted_password(),
                )

                # Transmit
                env_code = (
                    "1" if invoice.company_id.l10n_ec_sri_environment == "test" else "2"
                )
                response_data = service.send_document(signed_xml_bytes, env_code)

                # Process Response
                classified = sri_catalog.classify_reception(
                    response_data.get("status"), response_data.get("messages")
                )
                msgs = "\n".join(response_data.get("messages", []))
                if classified["state"] in ("recibida", "registered"):
                    invoice.l10n_ec_sri_status = "sent"
                    if classified["state"] == "recibida":
                        invoice.l10n_ec_sri_response = (
                            "RECIBIDA. Waiting for Authorization..."
                        )
                    else:
                        # Error 43: clave de acceso ya registrada; el
                        # comprobante existe en el SRI y solo falta la
                        # autorización (se consulta por cron).
                        invoice.l10n_ec_sri_response = (
                            "Clave de acceso ya registrada en el SRI (error 43). "
                            "Waiting for Authorization..."
                        )
                    invoice.l10n_ec_xml_data = base64.b64encode(signed_xml_bytes)
                    res[invoice] = {
                        "success": True,
                        "attachment": invoice.l10n_ec_xml_data,
                    }
                else:
                    # DEVUELTA/ERROR: the voucher was NOT accepted. This is a
                    # failure with the SRI messages, not a success.
                    invoice.l10n_ec_sri_status = "rejected"
                    invoice.l10n_ec_sri_response = (
                        f"{response_data.get('status')}: {msgs}"
                    )
                    if "l10n_ec_sri_error" in invoice._fields:
                        invoice.l10n_ec_sri_error = msgs
                    res[invoice] = {
                        "error": _(
                            "SRI rechazó el comprobante (%(status)s): %(msgs)s"
                        )
                        % {
                            "status": response_data.get("status"),
                            "msgs": msgs or "-",
                        }
                    }

            except Exception as e:
                _logger.error("EDI Logic Error: %s", str(e), exc_info=True)
                res[invoice] = {"error": _("SRI Transmission Error: %s") % str(e)}

        return res
