# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class AccountJournal(models.Model):
    _inherit = "account.journal"

    l10n_ec_establishment = fields.Char(
        string="SRI Establishment",
        size=3,
        help="Establecimiento SRI de este diario (3 dígitos). Si se deja "
        "vacío se usa el de la compañía.",
    )
    l10n_ec_emission_point = fields.Char(
        string="SRI Emission Point",
        size=3,
        help="Punto de emisión SRI de este diario (3 dígitos). Si se deja "
        "vacío se usa el de la compañía.",
    )

    @api.constrains("l10n_ec_establishment", "l10n_ec_emission_point")
    def _check_l10n_ec_estab_point(self):
        for journal in self:
            for fname, label in (
                ("l10n_ec_establishment", "establecimiento"),
                ("l10n_ec_emission_point", "punto de emisión"),
            ):
                value = journal[fname]
                if value and not (value.isdigit() and len(value) == 3):
                    raise ValidationError(
                        _(
                            "El %(label)s SRI del diario %(journal)s debe "
                            "tener exactamente 3 dígitos (valor: %(value)r)."
                        )
                        % {"label": label, "journal": journal.name, "value": value}
                    )
