# -*- coding: utf-8 -*-
"""
Reporte de residuos de envases de agroquímicos — MAATE (Acuerdo 367).

Acuerdo 367 del MAATE (Registro de Envases Vacíos de Agroquímicos):
todo productor agrícola que utilice agroquímicos está obligado a
devolver los envases vacíos a un centro de acopio autorizado y a
reportar las cantidades entregadas, para su disposición final por un
gestor autorizado.  Este modelo registra cada reporte/entrega por lote.
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class L10nEcCropResidueReport(models.Model):
    """Reporte MAATE Acuerdo 367 — entrega de envases vacíos por lote."""

    _name = "l10n_ec.crop.residue.report"
    _description = "MAATE Acuerdo 367 Residue Report (Envases Vacíos)"
    _order = "fecha desc, id desc"

    name = fields.Char("Nombre", compute="_compute_name", store=True)
    plot_id = fields.Many2one(
        "l10n_ec.crop.plot",
        "Lote",
        required=True,
        ondelete="cascade",
        help="Lote/Plantación al que pertenecen los envases.",
    )
    crop_id = fields.Many2one(
        related="plot_id.crop_id", store=True, string="Cultivo",
    )
    company_id = fields.Many2one(
        related="plot_id.company_id", store=True,
    )

    # --- Reporte (Acuerdo 367) ---
    fecha = fields.Date(
        "Fecha de Entrega / Reporte",
        required=True,
        default=fields.Date.today,
    )
    cantidad_envases = fields.Integer(
        "Cantidad de Envases",
        required=True,
        help="Número de envases vacíos de agroquímicos entregados al "
             "centro de acopio autorizado.",
    )
    destino = fields.Selection(
        [
            ("acopio", "Centro de Acopio Autorizado"),
            ("gestor", "Gestor Autorizado de Residuos Peligrosos"),
            ("planta", "Planta de Reciclaje / Disposición Final"),
            ("otro", "Otro"),
        ],
        string="Destino",
        required=True,
        default="acopio",
        help="Destino de los envases vacíos según Acuerdo 367 MAATE.",
    )

    numero_acta = fields.Char(
        "Nº de Acta / Guía",
        help="Número del acta de entrega o guía de transporte de residuos "
             "peligrosos.",
    )
    notes = fields.Text("Notas")

    # ==================================================================
    # Computes
    # ==================================================================
    @api.depends("plot_id", "fecha", "cantidad_envases")
    def _compute_name(self):
        for rec in self:
            rec.name = "Acuerdo 367 — %s (%s): %s envases" % (
                rec.plot_id.name or _("Sin lote"),
                rec.fecha or _("sin fecha"),
                rec.cantidad_envases,
            )

    # ==================================================================
    # Validaciones
    # ==================================================================
    @api.constrains("cantidad_envases")
    def _check_cantidad_envases(self):
        for rec in self:
            if rec.cantidad_envases < 0:
                raise ValidationError(
                    _("La cantidad de envases no puede ser negativa.")
                )

    # ==================================================================
    # Métodos
    # ==================================================================
    def _l10n_ec_total_envases_plot(self, plot, date_from=None, date_to=None):
        """Total de envases reportados para un lote en un rango de fechas."""
        domain = [("plot_id", "=", plot.id)]
        if date_from:
            domain.append(("fecha", ">=", date_from))
        if date_to:
            domain.append(("fecha", "<=", date_to))
        return sum(self.search(domain).mapped("cantidad_envases"))
