# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.exceptions import UserError


class L10nEcWithholdingTax(models.Model):
    _name = "l10n_ec.withholding.tax"
    _description = "Ecuador Withholding Tax Code (SRI Tabla 19 / Tabla 21 / ISD)"
    _rec_name = "code"

    code = fields.Char(
        "Code", required=True, index=True, help="SRI Code (e.g., 303, 332B)"
    )
    name = fields.Char("Description", required=True)

    type = fields.Selection(
        [
            ("renta", "Impuesto a la Renta (Tabla 19)"),
            ("iva", "IVA (Tabla 21)"),
            ("isd", "ISD"),
        ],
        string="Tax Type",
        required=True,
    )

    percentage = fields.Float("Percentage %", digits=(12, 2), required=True)

    active = fields.Boolean(default=True)

    _sql_constraints = [
        ("code_uniq", "unique(code, type)", "Tax Code must be unique per type!")
    ]

    # ------------------------------------------------------------------
    # DATA MIGRATION (legal audit 2026)
    # ------------------------------------------------------------------
    # Pre-audit rows whose xmlid does not match the SRI code they hold.
    # The 2026 rewrite of data/retention_codes_2026.xml uses xmlids that
    # match the codes, so these three rows would collide on
    # unique(code, type) with the corrected records and must go away.
    _STALE_TAX_XMLIDS = (
        "tax_ret_ir_344",   # actually holds code 325 (anticipo dividendos)
        "tax_ret_ir_332b",  # actually holds code 332 (RIMPE Negocios Populares)
        "tax_ret_ir_343a",  # actually holds code 343 (RIMPE Emprendedores)
    )

    @api.model
    def _l10n_ec_migrate_retention_data(self):
        """
        One-shot, idempotent cleanup of the pre-audit retention data.

        Called from data/retention_codes_2026.xml (noupdate="0") before the
        corrected records load. Guarded by the ir.config_parameter
        ``l10n_ec_withholding.retention_data_migrated`` so it runs exactly
        once per database.

        1. Deletes the duplicated ``l10n_ec.retention.code`` records that
           l10n_ec_base/data/l10n_ec_config_data.xml used to ship (they
           collide with this module's own records on unique(code, type)
           and are read only by code, never linked from documents).
        2. Deletes the pre-audit ``l10n_ec.withholding.tax`` rows listed in
           ``_STALE_TAX_XMLIDS``. If a retention line already references
           such a row, the row is kept (history of what was applied at the
           time), archived, and its code is suffixed so the corrected
           record can be created without violating unique(code, type).
        """
        ICP = self.env["ir.config_parameter"].sudo()
        if ICP.get_param("l10n_ec_withholding.retention_data_migrated") == "2026-12":
            return True

        imd = self.env["ir.model.data"].sudo()

        # 1) Legacy duplicated l10n_ec.retention.code rows (unreferenced).
        legacy_refs = imd.search(
            [
                ("model", "=", "l10n_ec.retention.code"),
                ("module", "in", ("l10n_ec_base", "l10n_ec_withholding")),
            ]
        )
        legacy_codes = (
            self.env["l10n_ec.retention.code"]
            .sudo()
            .browse([ref.res_id for ref in legacy_refs])
            .exists()
        )
        legacy_refs.unlink()
        legacy_codes.unlink()

        # 2) Pre-audit l10n_ec.withholding.tax rows with mismatched xmlids.
        Line = self.env["account.retention.line"].sudo()
        for xmlid in self._STALE_TAX_XMLIDS:
            ref = imd.search(
                [("module", "=", "l10n_ec_withholding"), ("name", "=", xmlid)],
                limit=1,
            )
            if not ref:
                continue
            row = self.sudo().browse(ref.res_id).exists()
            # The xmlid entry always goes: if it survived, loading the
            # corrected record with the same xmlid would UPDATE the stale
            # row instead of creating the corrected one.
            ref.unlink()
            if row and Line.search_count([("tax_id", "=", row.id)]):
                # Referenced by existing documents: keep for history but
                # archive and rename so the corrected record can load
                # without violating unique(code, type).
                row.write(
                    {
                        "code": _("%s (pre-audit)") % row.code,
                        "active": False,
                    }
                )
            elif row:
                row.unlink()

        ICP.set_param("l10n_ec_withholding.retention_data_migrated", "2026-12")
        return True

    # ------------------------------------------------------------------
    # LORTI art. 39.2 — distribution of dividends / profits
    # ------------------------------------------------------------------
    # Tariffs (LRTI art. 39.2, as amended by the Ley Orgánica de
    # Transparencia Social, RO Supl. 112, 28-08-2025):
    #   * 12% dividends distributed to resident natural persons;
    #   * 10% dividends distributed to non-residents (CDIs may reduce the
    #     rate to 3/5/8/10%);
    #   * 14% when the beneficiary is in a tax haven / lower-taxation
    #     regime or the corporate-ownership reporting duty is breached.
    # The first 3 SBU per company distributed to a resident natural person
    # are exempt (franja exenta). The withholding agent retains 100% of
    # the computed tax at the time of the distribution.
    _DIVIDEND_TARIFFS = {
        "resident_pn": 12.0,
        "nonresident": 10.0,
        "nonresident_beneficiary_pn": 12.0,
        "nonresident_info_fail": 14.0,
        "paraiso": 14.0,
        "resident_society": 0.0,
        "resident_trust": 0.0,
        "resident_actions": 0.0,
    }

    @api.model
    def _l10n_ec_get_sbu(self, year=None):
        """SBU of ``year`` (Ministerio del Trabajo). 2026: USD 482.00."""
        ICP = self.env["ir.config_parameter"].sudo()
        return float(ICP.get_param("l10n_ec.sbu", "482") or 0.0)

    @api.model
    def compute_dividend_withholding(
        self, beneficiary, distribution, sbu=None, exempt_band=True
    ):
        """
        Compute the withholding on a dividend / profit distribution
        (LRTI art. 39.2).

        :param beneficiary: one of ``_DIVIDEND_TARIFFS`` keys:
            ``resident_pn`` (12%), ``nonresident`` (10%),
            ``nonresident_beneficiary_pn`` (12%),
            ``nonresident_info_fail`` (14%), ``paraiso`` (14%) and the
            0% residents' cases (``resident_society``, ``resident_trust``,
            ``resident_actions`` — SRI Tabla 19 codes 328/329/331).
        :param distribution: gross amount distributed (USD).
        :param sbu: SBU of the fiscal year; defaults to the
            ``l10n_ec.sbu`` config parameter (2026: 482.00).
        :param exempt_band: apply the 3 SBU per company exempt band for
            distributions to resident natural persons.
        :return: dict with ``rate``, ``exempt_base``, ``taxable_base``
            and ``withholding`` (the agent retains 100% of the computed
            tax).
        """
        if beneficiary not in self._DIVIDEND_TARIFFS:
            raise UserError(
                _("Unknown dividend beneficiary type: %s") % beneficiary
            )
        distribution = float(distribution)
        if distribution < 0:
            raise UserError(_("Distribution amount cannot be negative."))

        rate = self._DIVIDEND_TARIFFS[beneficiary]
        exempt_base = 0.0
        if beneficiary == "resident_pn" and exempt_band:
            # Franja exenta: 3 SBU por sociedad (2026: 3 x 482 = 1,446.00).
            band = 3.0 * (sbu if sbu is not None else self._l10n_ec_get_sbu())
            exempt_base = min(distribution, band)
        taxable_base = distribution - exempt_base
        withholding = round(taxable_base * rate / 100.0, 2)
        return {
            "rate": rate,
            "exempt_base": round(exempt_base, 2),
            "taxable_base": round(taxable_base, 2),
            "withholding": withholding,
        }
