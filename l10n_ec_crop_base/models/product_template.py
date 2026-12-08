# -*- coding: utf-8 -*-
"""Product template — shared crop-type sync seam (SomaFood ProductProfile).

MiMo-SFT freeze (2026-12-08): SomaFood ``ProductProfile`` (``crop_type`` +
``Variety.name``) syncs into these fields on ``product.template``; the
reverse key ``ProductProfile.erp_ref`` stores the ``product.product`` id.

Type contract (declared to the peer, string -> string):
  * ``l10n_ec_crop_type`` holds the FROZEN shared crop code
    (``banana``/``plantain``/``cacao``/``coffee``) — exactly what
    ``ProductProfile.crop_type`` carries.  The code must exist in
    ``l10n_ec.crop.catalog`` (the shared registry; NEW codes are added to
    both catalogs before use — same rule as stage keys and LAB codes).
  * ``l10n_ec_variety`` holds the variety name (``Variety.name``).

Ecuadorian base: MAGAP — registro de productor y trazabilidad de lote por
cultivo/variedad.
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class ProductTemplate(models.Model):
    _inherit = "product.template"

    l10n_ec_crop_type = fields.Char(
        string="Crop Type (shared code)",
        index=True,
        help="Frozen shared crop code (banana/plantain/cacao/coffee) — maps "
             "to SomaFood ProductProfile.crop_type. Must exist in the crop "
             "catalog (l10n_ec.crop.catalog).",
    )
    l10n_ec_variety = fields.Char(
        string="Variety",
        help="Variety name — maps to SomaFood catalog Variety.name.",
    )

    @api.constrains("l10n_ec_crop_type")
    def _check_crop_type_shared_code(self):
        """The crop type must be a catalogued shared code — never a guess.

        NEW crop codes: propose first, add to ``l10n_ec.crop.catalog`` on
        both sides before use (shared-code freeze with SomaFood).
        """
        for product in self:
            code = (product.l10n_ec_crop_type or "").strip()
            if not code:
                continue
            known = self.env["l10n_ec.crop.catalog"].search(
                [("code", "=", code)], limit=1)
            if not known:
                raise ValidationError(
                    _("%s is not a catalogued crop code. Add it to "
                      "l10n_ec.crop.catalog (shared registry with SomaFood) "
                      "before using it on a product.") % code
                )
