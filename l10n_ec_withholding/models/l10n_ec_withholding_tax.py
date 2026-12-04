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
    # Pre-audit rows whose xmlid does not match the SRI code they hold:
    # xmlid -> SRI code of the corrected record carried under that xmlid.
    # The 2026 rewrite of data/retention_codes_2026.xml uses xmlids that
    # match the codes, so the pre-audit rows would collide on
    # unique(code, type) with the corrected records and must go away. A
    # row found under one of these xmlids is stale ONLY when its code
    # differs from the corrected code, so a re-run can never destroy
    # corrected data.
    _STALE_TAX_XMLIDS = {
        "tax_ret_ir_344": "344",     # stale row holds code 325 (anticipo dividendos)
        "tax_ret_ir_332b": "332B",   # stale row holds code 332 (RIMPE Negocios Populares)
        "tax_ret_ir_343a": "343A",   # stale row holds code 343 (RIMPE Emprendedores)
    }

    # Shipped tariff rows (data/retention_tariff_data.xml, noupdate="1").
    # Pre-audit databases hold the OLD rows under these xmlids and
    # ir.model.data.noupdate=1 prevents the corrected values from ever
    # loading, so the rows are deleted once and recreated from the data
    # file at the end of the same module load (the file is loaded after
    # this model's data file).
    _TARIFF_XMLIDS = (
        "tariff_renta_goods_any",
        "tariff_renta_services_any",
        "tariff_renta_professional_any",
        "tariff_renta_transport_any",
        "tariff_renta_liquidacion_any",
        "tariff_iva_goods_any",
        "tariff_iva_services_any",
        "tariff_iva_professional_any",
        "tariff_iva_liquidacion_any",
        "tariff_iva_transport_any",
    )

    @api.model
    def _l10n_ec_migrate_retention_data(self):
        """
        One-shot, idempotent cleanup of the pre-audit retention data.

        Called from data/retention_codes_2026.xml (noupdate="0") before the
        corrected records load. Guarded by the ir.config_parameter
        ``l10n_ec_withholding.retention_data_migrated`` so it runs exactly
        once per database.

        0. Deletes the pre-audit ``l10n_ec.retention.tariff`` rows shipped
           under ``_TARIFF_XMLIDS`` so data/retention_tariff_data.xml
           recreates them with the corrected codes (guarded by
           ``l10n_ec_withholding.tariff_data_migrated``).
        1. Deletes the duplicated ``l10n_ec.retention.code`` records that
           l10n_ec_base/data/l10n_ec_config_data.xml used to ship (they
           collide with this module's own records on unique(code, type)
           and are read only by code, never linked from documents).
        2. Deletes the pre-audit ``l10n_ec.withholding.tax`` rows listed in
           ``_STALE_TAX_XMLIDS``. If a retention line already references
           such a row, the row is kept (history of what was applied at the
           time), archived, and its code is suffixed so the corrected
           record can be created without violating unique(code, type).
        3. Resets the legacy IVA split parameters to 100/0.
        """
        ICP = self.env["ir.config_parameter"].sudo()
        imd = self.env["ir.model.data"].sudo()

        # 0) Pre-audit tariff rows -> recreate from the corrected data file.
        if ICP.get_param("l10n_ec_withholding.tariff_data_migrated") != "2026-12":
            Tariff = self.env["l10n_ec.retention.tariff"].sudo()
            for xmlid in self._TARIFF_XMLIDS:
                ref = imd.search(
                    [("module", "=", "l10n_ec_withholding"), ("name", "=", xmlid)],
                    limit=1,
                )
                if not ref:
                    continue
                row = Tariff.browse(ref.res_id).exists()
                ref.unlink()
                if row:
                    row.unlink()
            ICP.set_param("l10n_ec_withholding.tariff_data_migrated", "2026-12")

        if ICP.get_param("l10n_ec_withholding.retention_data_migrated") == "2026-12":
            return True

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
        for xmlid, corrected_code in self._STALE_TAX_XMLIDS.items():
            ref = imd.search(
                [("module", "=", "l10n_ec_withholding"), ("name", "=", xmlid)],
                limit=1,
            )
            if not ref:
                continue
            row = self.sudo().browse(ref.res_id).exists()
            if row and row.code == corrected_code:
                # Already the corrected record (safe re-run): keep it.
                continue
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

        # 3) Legacy IVA split parameters (the fabricated "30% SRI / 70%
        #    IESS" split): force them back to 100/0 so upgraded databases
        #    can never route retained IVA away from the SRI, and drop the
        #    stale xmlid rows (the records are no longer shipped).
        ICP.set_param("l10n_ec.withholding_iva_sri_pct", "100")
        ICP.set_param("l10n_ec.withholding_iva_iess_pct", "0")
        for param_xmlid in (
            "l10n_ec_withholding_iva_sri_pct",
            "l10n_ec_withholding_iva_iess_pct",
        ):
            imd.search(
                [
                    ("module", "=", "l10n_ec_withholding"),
                    ("name", "=", param_xmlid),
                ],
                limit=1,
            ).unlink()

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
    #
    # NOTA: la base "40% del dividendo" (Res. NAC-DGERCGC20-00000013)
    # pertenece al RÉGIMEN ANTERIOR — fue sustituida por el nuevo art.
    # 39.2 LRTI (Disposición Reformatoria Cuarta de la Ley Orgánica de
    # Transparencia Social, RO Tercer Supl. 112, 28-08-2025): la tarifa
    # (12% general) se aplica sobre el VALOR DISTRIBUIDO, solo menos la
    # franja exenta de 3 SBU (D.E. 191, RLRTI art. 125: "Base: valor
    # distribuido menos franja exenta"). Verificado 2026-12-04.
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
