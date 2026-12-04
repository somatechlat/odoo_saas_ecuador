# -*- coding: utf-8 -*-
"""
XAdES-BES Signer Service (Odoo façade).

The signature engine itself lives in ``l10n_ec_edi/models/xades.py``
(pure python, standalone-testable).  This AbstractModel only adapts the
Odoo layer: binary fields, passwords and UserError reporting.

API (kept stable for callers in ``account_edi_format``,
``account.move.action_send_sri`` and ``l10n_ec.retention.action_send_sri``)::

    sign_xml(xml_content_bytes, p12_binary, p12_password) -> bytes
"""
from odoo import models, _
from odoo.exceptions import UserError

from . import xades


class SriSigner(models.AbstractModel):
    _name = "l10n_ec.sri.signer"
    _description = "XAdES-BES Signer Service"

    def sign_xml(self, xml_content_bytes, p12_binary, p12_password):
        """
        Signs the XML with the XAdES-BES standard (enveloped), exactly as
        mandated by the SRI Ficha Técnica: RSA-SHA1 signature, SHA-1
        digests, xades:SigningCertificate (CertDigest + IssuerSerial) and
        a second ds:Reference over the SignedProperties.

        :param xml_content_bytes: The XML to sign (bytes or str)
        :param p12_binary: .p12 content (base64 or raw bytes)
        :param p12_password: Password for the .p12
        :return: Signed XML bytes
        """
        try:
            return xades.sign_xml(xml_content_bytes, p12_binary, p12_password)
        except xades.XadesError as exc:
            raise UserError(
                _("Invalid Certificate Password or File: %s") % str(exc)
            )
        except UserError:
            raise
        except Exception as exc:  # unexpected engine failure: report cleanly
            raise UserError(_("Signing Error: %s") % str(exc))
