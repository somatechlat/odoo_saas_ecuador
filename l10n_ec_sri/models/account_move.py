# -*- coding: utf-8 -*-
"""
account.move extensions owned by l10n_ec_sri.

The ``action_send_sri`` orchestration (key gen -> XML -> sign -> send)
lives in l10n_ec_edi: a shadowing copy that used to live here (with its
own ``_sign_xml`` helper and a hand-rolled reception response handling)
was removed so both modules share ONE implementation.  This module keeps
the authorization polling side (``action_check_sri`` + cron).
"""
import base64

from odoo import models, fields, api, _
from odoo.exceptions import UserError


class AccountMove(models.Model):
    """
    Extends account.move with SRI authorization polling.
    Field definitions inherited from l10n_ec_edi.
    """

    _inherit = "account.move"

    # Additional fields not in l10n_ec_edi
    l10n_ec_authorization_date = fields.Datetime(
        string="Authorization Date", copy=False
    )
    l10n_ec_sri_auth_number = fields.Char(
        string="SRI Authorization Number",
        copy=False,
        readonly=True,
        help="numeroAutorizacion del SRI (requisito legal del RIDE, "
        "Anexo 3 RDE).",
    )
    l10n_ec_sri_error = fields.Text(string="SRI Error Message", copy=False)

    def action_check_sri(self):
        """
        Check the SRI authorization status of the vouchers already sent.

        'EN PROCESO' / 'PENDING' are retryable states: the voucher stays
        "sent" and the cron polls again.  SRI messages are surfaced in
        l10n_ec_sri_error instead of being swallowed.
        """
        for move in self:
            if not move.l10n_ec_sri_access_key:
                raise UserError(_("No Access Key generated yet."))

            response = self.env["l10n_ec.sri.service"].check_authorization(
                move.l10n_ec_sri_access_key,
                environment=move.company_id.l10n_ec_sri_environment,
            )
            status = response.get("status")
            msgs = "\n".join(response.get("messages", []))

            if status == "AUTORIZADO":
                move.l10n_ec_sri_status = "authorized"
                move.l10n_ec_sri_error = False
                if response.get("date"):
                    move.l10n_ec_authorization_date = response["date"]
                if response.get("authorization_number"):
                    move.l10n_ec_sri_auth_number = response["authorization_number"]

                # The authorization service returns the authorized XML under
                # the "xml" key (see l10n_ec.sri.service.check_authorization).
                authorized_xml = response.get("xml")
                if authorized_xml:
                    if isinstance(authorized_xml, str):
                        authorized_xml = authorized_xml.encode("utf-8")
                    move.l10n_ec_xml_data = base64.b64encode(authorized_xml)
            elif status == "NO AUTORIZADO":
                move.l10n_ec_sri_status = "rejected"
                move.l10n_ec_sri_error = msgs
            elif status in ("EN PROCESO", "PENDING"):
                # Retryable: still in flight at the SRI, keep polling.
                pass
            else:
                move.l10n_ec_sri_error = msgs or status

    @api.model
    def _cron_check_sri_authorizations(self, limit=100):
        """
        Poll the SRI authorization service for every voucher still "sent"
        (received by the SRI, authorization pending).
        """
        moves = self.search(
            [("l10n_ec_sri_status", "=", "sent")],
            limit=limit,
            order="write_date asc",
        )
        for move in moves:
            try:
                move.action_check_sri()
                if not self.env.registry.in_test_mode():
                    # progress survives a later failure
                    self.env.cr.commit()
            except Exception:
                if not self.env.registry.in_test_mode():
                    self.env.cr.rollback()
                continue
        return True
