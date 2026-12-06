/** @odoo-module **/

/**
 * SRI Identification Lookup Service for POS
 * ==========================================
 *
 * Calls the backend l10n_ec.pos.sri.service via RPC to validate
 * RUC/cédula and return official SRI data. Used by the partner
 * creation/edit form in the POS.
 *
 * All data comes from the live SRI ConsolidadoContribuyente REST API.
 */

import { registry } from "@web/core/registry";

export class SriLookupService {
    constructor(env) {
        this.env = env;
    }

    /**
     * Validate an identification number against SRI.
     * @param {string} identification - RUC (13d), cédula (10d), or passport
     * @returns {Promise<Object>} { success, id_type, valid, checksum_ok, data, error }
     */
    async lookup(identification) {
        try {
            return await this.env.services.orm.call(
                "l10n_ec.pos.sri.service",
                "lookup",
                [identification],
            );
        } catch (error) {
            return {
                success: false,
                id_type: null,
                valid: false,
                checksum_ok: false,
                data: {},
                error: `Error de conexión: ${error.message || error}`,
            };
        }
    }
}

registry
    .category("services")
    .add("sri_lookup", SriLookupService);
