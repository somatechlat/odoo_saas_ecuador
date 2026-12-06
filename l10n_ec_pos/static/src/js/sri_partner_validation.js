/** @odoo-module **/

/**
 * POS Partner SRI Validation Component
 * =====================================
 *
 * Patches the POS partner edit form to add:
 *   1. A "Validar en SRI" button next to the VAT/identification field
 *   2. Live SRI lookup: validates checksum + queries the official
 *      SRI ConsolidadoContribuyente REST API
 *   3. Auto-population of name, address, taxpayer type from SRI data
 *   4. Visual validation badge (green/red)
 *
 * The POS is a standalone OWL app — Odoo's @api.onchange on res.partner
 * does NOT run here. This component replicates that behavior natively.
 */

import { PartnerDetailsEdit } from "@point_of_sale/app/screens/partner_list/partner_editor/partner_editor";
import { patch } from "@web/core/utils/patch";
import { useService } from "@web/core/utils/hooks";
import { useState } from "@odoo/owl";

patch(PartnerDetailsEdit.prototype, {
    setup() {
        super.setup(...arguments);
        this.sriLookup = useService("sri_lookup");
        this.sriState = useState({
            checking: false,
            checked: false,
            valid: false,
            idType: null,
            data: null,
            error: null,
        });
    },

    /**
     * Trigger SRI lookup when the identification field changes.
     */
    async onSriValidate() {
        const ident = this.changes.vat || "";
        if (!ident || ident.trim().length < 5) {
            this.sriState.checked = true;
            this.sriState.valid = false;
            this.sriState.error = "Ingrese un número de identificación válido.";
            return;
        }

        this.sriState.checking = true;
        this.sriState.checked = false;
        this.sriState.error = null;

        try {
            const result = await this.sriLookup.lookup(ident.trim());
            this.sriState.checked = true;
            this.sriState.valid = result.valid && result.success;
            this.sriState.idType = result.id_type;
            this.sriState.data = result.data;
            this.sriState.error = result.error;

            // Auto-populate partner fields from SRI data
            if (result.success && result.data) {
                const d = result.data;

                // Name (razón social) — only if empty or "CONSUMIDOR FINAL"
                if (!this.changes.name || this.changes.name === "CONSUMIDOR FINAL") {
                    this.changes.name = d.razon_social || this.changes.name;
                }

                // Address
                if (!this.changes.street && d.direccion) {
                    this.changes.street = d.direccion;
                }
                if (!this.changes.city && d.canton) {
                    this.changes.city = d.canton;
                }
                if (!this.changes.state_id && d.provincia) {
                    // Province name → will be resolved by the partner editor
                    this.changes.state_id = d.provincia;
                }

                // Country
                if (!this.changes.country_id) {
                    this.changes.country_id = "Ecuador";
                }

                // Phone / Email
                if (!this.changes.phone && d.telefono) {
                    this.changes.phone = d.telefono;
                }
                if (!this.changes.email && d.email) {
                    this.changes.email = d.email;
                }

                // Company type
                if (d.tipo_contribuyente === "SOCIEDAD") {
                    this.changes.company_type = "company";
                } else {
                    this.changes.company_type = "person";
                }
            }

            if (result.id_type === "cedula") {
                this.changes.l10n_ec_identifier_type = "cedula";
            } else if (result.id_type === "ruc") {
                this.changes.l10n_ec_identifier_type = "ruc";
            } else {
                this.changes.l10n_ec_identifier_type = "pasaporte";
            }
        } catch (err) {
            this.sriState.checked = true;
            this.sriState.valid = false;
            this.sriState.error = `Error: ${err.message || err}`;
        } finally {
            this.sriState.checking = false;
        }
    },
});
