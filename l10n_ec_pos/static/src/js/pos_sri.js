/** @odoo-module **/

/**
 * Ecuador POS SRI Integration - OWL Module Entry Point
 * Provides SRI electronic receipt generation for Point of Sale
 */

import { registry } from "@web/core/registry";
import { patch } from "@web/core/utils/patch";
import { formatDate, formatDateTime, parseUTCString } from "@web/core/l10n/dates";
import { OrderReceipt } from "@point_of_sale/app/screens/receipt_screen/receipt/order_receipt";
import { PosOrder } from "@point_of_sale/app/models/pos_order";

const posL10nEcCategory = registry.category("pos_l10n_ec_sri");

export const posL10nEcSRI = {
    name: "Ecuador SRI POS",
    version: "18.0.1.0.0",
};

// SRI identifier-type labels (Tabla 02/07 de identificación).
const SRI_ID_TYPE_LABELS = {
    ruc: "RUC",
    cedula: "CÉDULA",
    pasaporte: "PASAPORTE",
};

/**
 * Build the data feed for SriReceiptHeader / SriReceiptFooter from a
 * POS order model instance (Odoo 18 related-models record).
 *
 * Every field is sourced from real order/company/config data — when the
 * order has not been synchronized yet and the SRI fields are unknown,
 * the value is '' and the template block stays hidden (never invented).
 */
function sriReceiptData(order) {
    const company = order.company || {};
    const config = order.config || {};
    const partner = order.partner_id || {};

    // Clave de acceso 49 digits: estab [24:27], ptoEmi [27:30],
    // secuencial [30:39] — same slices the SRI XML templates use.
    const accessKey = order.l10n_ec_sri_access_key || "";
    let docNumber = "";
    if (accessKey.length >= 39) {
        docNumber = [
            accessKey.slice(24, 27),
            accessKey.slice(27, 30),
            accessKey.slice(30, 39),
        ].join("-");
    }

    // Ambiente / tipo de emisión digits, mirroring the XML builders:
    // environment "1" = pruebas, "2" = producción; tipoEmision "1" =
    // normal, "2" = contingencia.
    let environment = "";
    if (company.l10n_ec_sri_environment) {
        environment = company.l10n_ec_sri_environment === "test" ? "1" : "2";
    }
    const tipoEmision = order.l10n_ec_is_contingency ? "2" : "1";

    // Voucher kind (codDoc): 01 factura, 04 nota de crédito, 05 nota de
    // débito — from the order's SRI correction fields.
    let docTypeLabel = "FACTURA";
    if (order.l10n_ec_nd_type) {
        docTypeLabel = "NOTA DE DÉBITO";
    } else if (order.l10n_ec_nc_type) {
        docTypeLabel = "NOTA DE CRÉDITO";
    }

    const emissionDate = order.date_order
        ? formatDate(parseUTCString(order.date_order))
        : "";
    const authorizationDate = order.l10n_ec_authorization_date
        ? formatDateTime(parseUTCString(order.l10n_ec_authorization_date))
        : "";

    // "Obligado a llevar contabilidad: SÍ/NO" (SRI legal receipt field).
    let obligadoContabilidad = "";
    if (company.l10n_ec_forced_accounting !== undefined) {
        obligadoContabilidad = company.l10n_ec_forced_accounting ? "SI" : "NO";
    }

    return {
        // Company identity
        company_name: company.name || "",
        company_ruc: company.vat || "",
        company_address: company.street || "",
        establishment: config.l10n_ec_entity || "",
        emission_point: config.l10n_ec_emission_point || "",
        // Document
        doc_type_label: docTypeLabel,
        doc_number: docNumber,
        emission_date: emissionDate,
        obligado_contabilidad: obligadoContabilidad,
        // Customer
        partner_name: partner.name || "",
        partner_vat: partner.vat || "",
        partner_id_type: SRI_ID_TYPE_LABELS[partner.l10n_ec_identifier_type] || "IDENTIFICACIÓN",
        // SRI authorization block
        access_key: accessKey,
        sri_auth_number: order.l10n_ec_sri_auth_number || "",
        authorization_date: authorizationDate,
        environment: environment,
        tipo_emision: tipoEmision,
    };
}

// ---------------------------------------------------------------------------
// F1: attach the SRI feed to the receipt data (same pattern as l10n_co_pos).
// ---------------------------------------------------------------------------
patch(PosOrder.prototype, {
    export_for_printing(baseUrl, headerData) {
        const data = super.export_for_printing(...arguments);
        data.sri = sriReceiptData(this);
        return data;
    },
});

// ---------------------------------------------------------------------------
// F1: render SriReceiptHeader / SriReceiptFooter from the OrderReceipt
// component (insertion happens via the OWL extension in pos_sri.xml).
// ---------------------------------------------------------------------------
patch(OrderReceipt.prototype, {
    get sriReceipt() {
        return this.props.data?.sri || null;
    },
});

