# -*- coding: utf-8 -*-
from odoo import models, fields


class ResCompany(models.Model):
    """
    Extends res.company with additional SRI fields not in l10n_ec_edi.
    The l10n_ec_sri_environment field is inherited from l10n_ec_edi.

    NOTE: the old WSDL URL fields (l10n_ec_sri_reception_url /
    l10n_ec_sri_authorization_url) were removed: they were dead code (the
    URL resolution goes through ir.config_parameter with official SRI
    fallbacks in l10n_ec_edi/models/sri_endpoints.py) and their defaults
    forced test traffic even in production.
    """

    _inherit = "res.company"
