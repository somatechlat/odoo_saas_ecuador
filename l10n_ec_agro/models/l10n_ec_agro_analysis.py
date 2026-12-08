# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
#
# Copyright 2026 Somatech.dev
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
"""Análisis de laboratorio por lote — FR-AG-01/FR-AG-03.

Analito **con código congelado** (`lab_codes.ANALYTE_CODES` — contrato
compartido Odoo <-> SomaFood, mismo patrón que los crop codes): los valores
de sustancia viven SOLO como filas de análisis, jamás como columnas del
lote (D-05). El gate de laboratorio (FR-AG-03) usa `passed = False`.
`limit = 0.0` significa "sin límite documentado"; para `thc` el límite
documentado es 1% en peso seco con frontera ESTRICTA (`Disposición General
Tercera`, reformada por art. 127 Ley Orgánica Reformatoria al COIP,
RO Sup. 107, 24-XII-2019): exactamente 1% es sustancia fiscalizada.
"""
from odoo import api, fields, models
from odoo.exceptions import ValidationError

from ..lab_codes import (
    ANALYTE_CODES,
    PANELS,
    is_strict_max,
    legal_limit_for,
    panel_for,
    unit_for,
    value_conforms,
)

ANALYTE_SELECTION = [
    (code, entry["label"]) for code, entry in sorted(ANALYTE_CODES.items())
]
PANEL_SELECTION = [
    (code, label) for code, label in sorted(PANELS.items())
]


class L10nEcAgroAnalysis(models.Model):
    _name = "l10n_ec.agro.analysis"
    _description = "Análisis de laboratorio por lote"
    _order = "analysis_date desc, id desc"
    _check_company_auto = True

    lot_id = fields.Many2one(
        "stock.lot", string="Lote", required=True, ondelete="cascade", index=True
    )
    product_id = fields.Many2one(related="lot_id.product_id", store=True, index=True)
    analyte = fields.Selection(
        ANALYTE_SELECTION,
        string="Analito",
        required=True,
        index=True,
        help="Código congelado del contrato LAB (lab_codes.ANALYTE_CODES).",
    )
    panel = fields.Selection(
        PANEL_SELECTION,
        string="Panel",
        compute="_compute_panel",
        store=True,
        readonly=True,
        help="Panel del laboratorio derivado del código de analito.",
    )
    value = fields.Float(string="Valor", required=True)
    unit = fields.Char(
        string="Unidad",
        help="%, mg/kg, ppm… — por defecto la unidad canónica del código.",
    )
    limit = fields.Float(
        string="Límite legal/configurado",
        help="0.0 = sin límite documentado. Para thc se sugiere el máximo "
             "legal (1% en peso seco, frontera estricta).",
    )
    loq = fields.Float(
        string="LOQ (límite de cuantificación)",
        help="Límite de cuantificación reportado por el laboratorio.",
    )
    passed = fields.Boolean(
        string="Conforme",
        compute="_compute_passed",
        store=True,
        help="False cuando el valor excede el límite: bloquea la salida del "
             "lote (FR-AG-03). Para thc la frontera es estricta (value < "
             "limit): 1% exacto NO es conforme.",
    )
    lab_name = fields.Char(string="Laboratorio")
    lab_accreditation = fields.Char(
        string="Acreditación del laboratorio",
        help="Ej.: SAE — NTE INEN-ISO/IEC 17025:2018 con alcance THC en "
             "muestras de plantas (AM 003-2025, def. 23).",
    )
    coa_ref = fields.Char(
        string="Referencia COA",
        help="Número/identificador del Certificate of Analysis emitido por "
             "el laboratorio.",
    )
    certificate = fields.Binary(string="Certificado", attachment=True)
    analysis_date = fields.Date(string="Fecha", required=True, default=fields.Date.context_today)
    company_id = fields.Many2one(related="lot_id.company_id", store=True, index=True)
    client_ref = fields.Char(
        string="Client Reference",
        index=True,
        help="Idempotency key from the caller (MCP/outbox). Retries with the "
             "same key never create a second event.",
    )
    display_name = fields.Char(compute="_compute_display_name")

    _sql_constraints = [
        (
            "company_client_ref_uniq",
            "unique(company_id, client_ref)",
            "Ya existe un análisis con este client_ref para la empresa (la "
            "clave de idempotencia es única por empresa).",
        ),
    ]

    @api.depends("analyte")
    def _compute_panel(self):
        for analysis in self:
            analysis.panel = panel_for(analysis.analyte)

    @api.onchange("analyte")
    def _onchange_analyte_unit(self):
        """Suggest the canonical unit of the analyte code."""
        for analysis in self:
            unit = unit_for(analysis.analyte)
            if unit:
                analysis.unit = unit
            if not analysis.limit:
                legal_max = legal_limit_for(analysis.analyte)
                if legal_max:
                    analysis.limit = legal_max

    @api.depends("value", "limit", "analyte")
    def _compute_passed(self):
        for analysis in self:
            analysis.passed = value_conforms(analysis.analyte, analysis.value, analysis.limit)

    @api.constrains("loq")
    def _check_loq(self):
        for analysis in self:
            if analysis.loq and analysis.loq < 0:
                raise ValidationError("LOQ no puede ser negativa.")

    @api.constrains("value", "limit", "analyte")
    def _check_strict_boundary(self):
        """THC: exactly 1% is a controlled substance, not a rounding.

        Disposición General Tercera — 'inferior a 1% en peso seco'.
        """
        for analysis in self:
            if (
                is_strict_max(analysis.analyte)
                and analysis.limit
                and analysis.value == analysis.limit
            ):
                raise ValidationError(
                    "THC %s%% = límite %s%%: la ley exige INFERIOR al límite "
                    "(< 1%% en peso seco). Este lote es sustancia fiscalizada, "
                    "no cáñamo." % (analysis.value, analysis.limit)
                )

    @api.depends("lot_id", "analyte", "analysis_date")
    def _compute_display_name(self):
        for analysis in self:
            analysis.display_name = "%s · %s · %s" % (
                analysis.lot_id.display_name,
                analysis.analyte,
                analysis.analysis_date or "",
            )
