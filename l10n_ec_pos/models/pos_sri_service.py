# -*- coding: utf-8 -*-
"""
SRI RUC/Cédula lookup service exposed to the POS frontend.

The POS is a standalone OWL app — Odoo's @api.onchange on res.partner
does NOT run there. This model provides a public method that the POS
JavaScript calls via RPC (`call("l10n_ec.pos.sri.service", "lookup", [...]`)
to validate an identification number and return official SRI data.

All data comes from the live SRI ConsolidadoContribuyente REST API
(verified 2026-10-16). No cached/fake data: if SRI is unreachable the
error is surfaced honestly.

Regulatory basis:
  - Res. NAC-DGERCGC25-00000017 (facturación electrónica)
  - SRI Ficha Técnica: every electronic voucher requires the buyer's
    RUC/cédula validated against the SRI taxpayer registry.
"""
import logging

from odoo import models

_logger = logging.getLogger(__name__)


class L10nEcPosSriService(models.AbstractModel):
    """Public RPC endpoint for POS SRI identification lookup."""
    _name = "l10n_ec.pos.sri.service"
    _description = "SRI Identification Lookup for POS"

    def lookup(self, identification):
        """Validate an identification number and return SRI data.

        Called from the POS frontend via:
            orm.call("l10n_ec.pos.sri.service", "lookup", [identification])

        :param identification: RUC (13 digits), cédula (10 digits),
                               or passport number.
        :return: dict with keys:
            success (bool), id_type (str), valid (bool),
            checksum_ok (bool), data (dict from SRI), error (str|None)
        """
        ident = str(identification or "").strip()
        if not ident:
            return {
                "success": False,
                "id_type": None,
                "valid": False,
                "checksum_ok": False,
                "data": {},
                "error": "Ingrese un número de identificación.",
            }

        # Determine identification type
        if len(ident) == 13 and ident.isdigit():
            id_type = "ruc"
        elif len(ident) == 10 and ident.isdigit():
            id_type = "cedula"
        else:
            id_type = "pasaporte"

        # Local checksum validation (fast, no network)
        checksum_ok = self._validate_checksum(ident, id_type)

        # SRI live lookup
        sri_data = {}
        sri_error = None
        try:
            service = self.env["l10n_ec.sri.ruc.service"]
            if id_type == "ruc":
                result = service.consultar_ruc(ident)
            elif id_type == "cedula":
                result = service.consultar_cedula(ident)
            else:
                result = {"success": False, "error": "Pasaporte no consultable en SRI"}

            if result.get("success"):
                sri_data = result["data"]
            else:
                sri_error = result.get("error", "No encontrado en SRI")
        except Exception as exc:
            _logger.warning("SRI lookup failed for %s: %s", ident, exc)
            sri_error = "Error de conexión con el SRI: %s" % str(exc)[:200]

        return {
            "success": bool(sri_data),
            "id_type": id_type,
            "valid": checksum_ok,
            "checksum_ok": checksum_ok,
            "data": sri_data,
            "error": sri_error,
        }

    @staticmethod
    def _validate_checksum(ident, id_type):
        """Validate mod-10 (cédula) or mod-11 (RUC) check digit."""
        if id_type == "cedula":
            return _mod10_ok(ident)
        if id_type == "ruc":
            return _mod11_ok(ident)
        return True  # passports have no checksum


def _mod10_ok(cedula):
    """Ecuadorian cédula mod-10 check."""
    if len(cedula) != 10 or not cedula.isdigit():
        return False
    province = int(cedula[:2])
    if not (1 <= province <= 24 or province == 30 or province == 90):
        return False
    third = int(cedula[2])
    if third not in (0, 1, 2, 3, 4, 5, 6):
        return False
    coefficients = [2, 1, 2, 1, 2, 1, 2, 1, 2]
    total = 0
    for i, c in enumerate(coefficients):
        val = int(cedula[i]) * c
        if val > 9:
            val -= 9
        total += val
    check = (10 - total % 10) % 10
    return check == int(cedula[9])


def _mod11_ok(ruc):
    """Ecuadorian RUC mod-11 check (13 digits)."""
    if len(ruc) != 13 or not ruc.isdigit():
        return False
    third = int(ruc[2])
    if third <= 5:
        # Natural person with RUC: same mod-10 as cédula + "001"
        if not ruc.endswith("001"):
            return False
        return _mod10_ok(ruc[:10])
    elif third == 6:
        # Public sector: mod-11 weights 3,2,7,6,5,4,3,2 on 8 digits
        weights = [3, 2, 7, 6, 5, 4, 3, 2]
        body = ruc[:8]
        check_digit = int(ruc[8])
    elif third == 9:
        # Private society: mod-11 weights 4,3,2,7,6,5,4,3,2 on 9 digits
        weights = [4, 3, 2, 7, 6, 5, 4, 3, 2]
        body = ruc[:9]
        check_digit = int(ruc[9])
    else:
        return False

    total = sum(int(body[i]) * weights[i] for i in range(len(body)))
    remainder = total % 11
    check = 11 - remainder
    if check == 11:
        check = 0
    elif check == 10:
        check = 1
    return check == check_digit
