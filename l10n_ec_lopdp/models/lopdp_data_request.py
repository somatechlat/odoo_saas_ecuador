# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
#
# Copyright 2026 Somatech.dev
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
"""LOPDP arts. 15-18: solicitudes de ejercicio de derechos ARCO.

Registro de las solicitudes de acceso, rectificación, cancelación u
oposición y de la atención dada a cada una.  El plazo de respuesta es de 15
días contados desde la recepción (art. 32).
"""
from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

from .. import lopdp_logic


class LopdpDataRequest(models.Model):
    _name = "lopdp.data.request"
    _description = "Solicitud ARCO (acceso, rectificación, cancelación, oposición)"
    _order = "requested_date desc, id desc"
    _rec_name = "name"

    name = fields.Char(
        string="Referencia",
        required=True,
        readonly=True,
        copy=False,
        default=lambda self: self.env["ir.sequence"].next_by_code("lopdp.data.request")
        or _("New"),
    )
    partner_id = fields.Many2one(
        "res.partner",
        string="Titular",
        required=True,
        ondelete="cascade",
        index=True,
        help="Titular de los datos personales que ejerce el derecho.",
    )
    company_id = fields.Many2one(
        "res.company",
        string="Compañía",
        required=True,
        default=lambda self: self.env.company,
        index=True,
    )
    request_type = fields.Selection(
        [
            ("access", "Acceso"),
            ("rectification", "Rectificación"),
            ("cancellation", "Cancelación"),
            ("opposition", "Oposición"),
        ],
        string="Derecho ejercido",
        required=True,
        help="Derecho ARCO ejercido por el titular (LOPDP arts. 15-18).",
    )
    status = fields.Selection(
        [
            ("draft", "Borrador"),
            ("in_progress", "En curso"),
            ("completed", "Atendida"),
            ("rejected", "Rechazada"),
        ],
        string="Estado",
        required=True,
        default="draft",
        copy=False,
    )
    requested_date = fields.Datetime(
        string="Fecha de recepción",
        required=True,
        default=fields.Datetime.now,
        help="Momento en que la solicitud fue recibida (art. 32).",
    )
    response_date = fields.Datetime(
        string="Fecha de respuesta",
        readonly=True,
    )
    deadline = fields.Datetime(
        string="Plazo de respuesta",
        compute="_compute_deadline",
        store=True,
        readonly=True,
        help="LOPDP art. 32: quince (15) días contados desde la recepción de "
        "la solicitud.",
    )
    response = fields.Text(
        string="Respuesta",
        help="Detalle de la atención dada a la solicitud.  Requerida para "
        "cerrarla (atendida o rechazada); la negativa debe estar fundada.",
    )

    # ------------------------------------------------------------------
    # Plazo legal (lopdp_logic.arco_deadline, art. 32)
    # ------------------------------------------------------------------
    @api.depends("requested_date")
    def _compute_deadline(self):
        for request in self:
            request.deadline = lopdp_logic.arco_deadline(request.requested_date) or False

    # ------------------------------------------------------------------
    # Ciclo de vida: borrador → en curso → atendida | rechazada
    # ------------------------------------------------------------------
    def action_start(self):
        for request in self:
            request._ensure_not_closed()
            request.write({"status": "in_progress"})
        return True

    def action_complete(self):
        return self._close("completed")

    def action_reject(self):
        return self._close("rejected")

    def action_reset(self):
        """Devuelve la solicitud a borrador para reabrir su atención."""
        for request in self:
            request.write({"status": "draft", "response_date": False})
        return True

    def _close(self, status):
        if any(not (request.response or "").strip() for request in self):
            raise ValidationError(
                _("Para cerrar una solicitud ARCO debe registrar la respuesta "
                  "dada al titular; la negativa debe estar fundada (LOPDP "
                  "arts. 15-18).")
            )
        now = fields.Datetime.now()
        for request in self:
            request._ensure_not_closed()
            request.write(
                {"status": status, "response_date": request.response_date or now}
            )
        return True

    def _ensure_not_closed(self):
        self.ensure_one()
        if self.status in ("completed", "rejected"):
            raise ValidationError(
                _("La solicitud %s ya fue cerrada; use 'Reabrir' si necesita "
                  "modificar su atención.") % self.display_name
            )

    # ------------------------------------------------------------------
    # Validaciones
    # ------------------------------------------------------------------
    @api.constrains("requested_date", "response_date", "status", "response")
    def _check_lopdp_data_request(self):
        for request in self:
            if (
                request.requested_date
                and request.response_date
                and request.response_date < request.requested_date
            ):
                raise ValidationError(
                    _("La fecha de respuesta no puede ser anterior a la fecha "
                      "de recepción de la solicitud.")
                )
            if request.status in ("completed", "rejected"):
                if not (request.response or "").strip():
                    raise ValidationError(
                        _("Una solicitud cerrada debe registrar la respuesta "
                          "dada al titular.")
                    )
                if not request.response_date:
                    raise ValidationError(
                        _("Una solicitud cerrada debe registrar la fecha de "
                          "respuesta.")
                    )
