# -*- coding: utf-8 -*-

from . import models
from . import report


import logging

_logger = logging.getLogger(__name__)


def post_init_hook(env):
    """
    Validate that the EC localization is installed and that each company is
    configured (RUC + chart of accounts), warning loudly otherwise so the
    module is never left silently non-compliant.
    """
    # l10n_ec provides the Ecuadorian chart of accounts and SRI tax presets.
    module = env["ir.module.module"].sudo().search(
        [("name", "=", "l10n_ec")], limit=1
    )
    if not module or module.state not in ("installed", "to upgrade"):
        _logger.warning(
            "l10n_ec_sri: el módulo base 'l10n_ec' no está instalado. "
            "Sin el plan de cuentas ecuatoriano los comprobantes SRI no "
            "tienen contrapartida contable válida."
        )
    companies = env["res.company"].sudo().search([])
    for company in companies:
        ruc = (
            getattr(company, "vat", None)
            or getattr(company, "l10n_ec_ruc", None)
            or ""
        )
        if not str(ruc).strip():
            _logger.warning(
                "l10n_ec_sri: la compañía %s no tiene RUC configurado; "
                "los XML SRI exigirán identificación del contribuyente.",
                company.display_name,
            )


def uninstall_hook(env):
    """
    Warn about the legal implications of removing the module: signed SRI
    vouchers and their authorization history are legally required to be
    retained (Ley de Comercio Electrónico; normativa SRI de conservación
    de comprobantes electrónicos).  Uninstalling must not destroy them.
    """
    _logger.warning(
        "l10n_ec_sri: desinstalación del módulo SRI. Los comprobantes "
        "electrónicos firmados y su historial de autorización deben "
        "conservarse según la normativa SRI y la Ley de Comercio "
        "Electrónico; asegúrese de haber respaldado los XML y claves de "
        "acceso antes de continuar."
    )
