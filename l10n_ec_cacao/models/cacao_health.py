# -*- coding: utf-8 -*-
"""Cacao phytosanitary evaluation.

Tracks the main cacao phytosanitary causes in Ecuador with severity and
affected-tree count per plot.  The cause catalog (enfermedades, plagas y
deficiencias nutricionales) lives in ``cacao_cause_catalog.py`` — pure
Python, the single source of truth for the ``cause_type``/``cause_code``
Selection fields and their coherence constraint, shared 1:1 with the SFT
AI agent's diagnosis codes.

AI boundary rule: el reconocimiento de imágenes es exclusivo del agente IA
existente en SomaFood; Odoo solo persiste y orquesta.  This model stores the
field evidence (foto + síntomas observados), builds the request payload for
``POST /api/v1/ai/plant-diagnosis`` (``action_ai_payload``) and persists the
diagnosis the agent returns (``action_record_ai_result``); it never runs
inference itself.

Ecuadorian base:
  * ARCSA — registro sanitario de productos de control.
  * MAGAP — BPA, manejo integrado de plagas.
  * MAATE — residuos de envases de agroquímicos.
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

from ..cacao_cause_catalog import (
    CAUSE_CODE_GROUPS,
    cause_code_selection,
    cause_type_selection,
    plan_ai_result,
)


class L10nEcCacaoHealth(models.Model):
    _name = "l10n_ec.cacao.health"
    _description = "Cacao Phytosanitary Evaluation"
    _order = "date desc, id desc"

    plot_id = fields.Many2one(
        "l10n_ec.crop.plot", "Plot", required=True, ondelete="cascade",
    )
    crop_id = fields.Many2one(related="plot_id.crop_id", store=True, string="Crop")
    date = fields.Date("Evaluation Date", required=True, default=fields.Date.today)

    cause_type = fields.Selection(
        cause_type_selection(),
        string="Cause Type",
        required=True,
        default="disease",
    )
    cause_code = fields.Selection(
        cause_code_selection(),
        string="Cause Code",
        required=True,
        help="Phytosanitary cause catalog code (shared with the SFT AI agent).",
    )
    severity = fields.Selection(
        [
            ("none", "Sin presencia"),
            ("low", "Baja"),
            ("medium", "Media"),
            ("high", "Alta"),
            ("critical", "Crítica"),
        ],
        string="Severity",
        required=True,
        default="low",
    )
    affected_trees = fields.Integer("Affected Trees", default=0)
    responsible_id = fields.Many2one("hr.employee", "Evaluator")
    action_taken = fields.Char("Action Taken")
    notes = fields.Text("Notes")
    company_id = fields.Many2one(related="plot_id.company_id", store=True)

    # --- AI diagnosis seam (persist-only; inference stays in SomaFood) ---
    diagnosis_source = fields.Selection(
        [
            ("manual", "Manual"),
            ("ai", "Agente IA SFT"),
            ("mixed", "Manual + IA"),
        ],
        string="Diagnosis Source",
        default="manual",
    )
    ai_diagnosis = fields.Char("Diagnóstico IA (cause_label)")
    ai_confidence = fields.Float("Confianza IA (0–1)")
    ai_recommendation = fields.Text("Recomendación IA")
    ai_agent_ref = fields.Char("Referencia Agente IA")
    ai_raw = fields.Text("Respuesta IA (raw)")
    image = fields.Binary("Foto de síntomas", attachment=True)
    symptoms_text = fields.Text("Síntomas observados")

    @api.constrains("affected_trees")
    def _check_trees(self):
        for rec in self:
            if rec.affected_trees < 0:
                raise ValidationError(_("The affected-tree count cannot be negative."))

    @api.constrains("cause_type", "cause_code")
    def _check_cause_coherence(self):
        """``cause_code`` must belong to its ``cause_type`` catalog group."""
        for rec in self:
            allowed = {
                code for code, _label in CAUSE_CODE_GROUPS.get(rec.cause_type, ())
            }
            if rec.cause_code not in allowed:
                raise ValidationError(_(
                    "The cause code %(code)s does not belong to the cause "
                    "type %(type)s."
                ) % {"code": rec.cause_code, "type": rec.cause_type})

    @api.constrains("ai_confidence")
    def _check_ai_confidence(self):
        for rec in self:
            if not 0.0 <= rec.ai_confidence <= 1.0:
                raise ValidationError(_(
                    "The AI confidence must be between 0 and 1."
                ))

    def action_ai_payload(self):
        """Build the SFT AI request payload (one dict per record).

        Target endpoint: ``POST /api/v1/ai/plant-diagnosis``.  The photo is
        evidence only — Odoo stores the attachment and reports whether one
        exists; image recognition runs exclusively in the SomaFood AI agent.
        An optional ``tree_id`` context key scopes the diagnosis to one tree.
        """
        payloads = []
        for rec in self:
            crop = rec.crop_id
            plot = rec.plot_id
            partner = plot.partner_id
            region = ", ".join(
                part for part in (partner.city, partner.state_id.name) if part
            ) or None
            payload = {
                "image": bool(rec.image),
                "symptoms_text": rec.symptoms_text or "",
                "crop_type": crop.code or crop.name or None,
                "plot_ref": plot.id,
                "tree_id": self.env.context.get("tree_id"),
                "region": region,
            }
            if "altitude_m" in plot._fields:
                payload["altitude"] = plot.altitude_m
            payloads.append(payload)
        return payloads

    def action_record_ai_result(self, response):
        """Persist a diagnosis response from the SFT AI agent.

        ``response`` keys: ``cause_code`` (optional), ``cause_label``,
        ``confidence`` (0–1), ``recommendation``, ``agent_ref``, ``raw``.
        The field updates come from ``plan_ai_result``: a frozen ``cause_code``
        fills the manual catalog fields from the catalog lookup, an unknown
        code never touches them — the raw response is always kept.
        """
        for rec in self:
            rec.write(plan_ai_result(
                response, current_cause_code=rec.cause_code,
            ))
        return True
