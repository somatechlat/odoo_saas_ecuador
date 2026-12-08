# -*- coding: utf-8 -*-
"""Cacao post-harvest processing run — R5b (pod breaking → cut test).

One record = one wet-bean lot walked through the frozen post-harvest
stages of the shared process contract (SomaFood docs/29 §5 rows 12–15):

* ``cac_pod_breaking``     — pod storage & pod breaking (pod lot →
  wet-bean lot; documented 2–4 days max storage after harvest [S44]);
* ``cac_fermentation``     — boxes/heaps, turning schedule, temperature
  peak 45–50 °C, pH ≈ 3.5 → ≈ 4.5, 5–8 days [S40][S39][S47];
* ``cac_drying``           — sun / solar / artificial; moisture endpoint
  6–8 % (ISO 2451 ≤ 7.5 %), artificial ≤ 60 °C [S40][S45];
* ``cac_grading_cut_test`` — ISO 2292/2451 cut test (300 beans), grades
  I/II, bean count per 100 g.

All control parameters and the conformity arithmetic live in the pure
module ``l10n_ec_cacao/cacao_processing_rules.py`` (single source of
truth, testable without Odoo).  Measured data is stored AS MEASURED —
the assessment flags never rewrite a measurement.

Ecuadorian base:
  * MAGAP — BPA: registro de beneficio (fermentación/secado) por lote;
    trazabilidad cosecha → lote de grano seco → exportación.
  * ISO 2292:1980 (muestreo) + ISO 2451:2017 (especificación y cut test)
    — normas de comercio internacional aceptadas por compradores.
"""
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

from ..cacao_processing_rules import (
    PROCESSING_STAGE_KEYS,
    bean_size_class as rules_bean_size_class,
    cut_test_assessment,
    drying_assessment,
    fermentation_assessment,
    pod_storage_assessment,
)

DRYING_METHODS = [
    ("sun", "Secado al sol (plataforma/marquesina)"),
    ("solar", "Secador solar"),
    ("artificial", "Secado artificial (intercambiador de calor)"),
]

CUT_GRADES = [
    ("grade1", "Grado I (ISO 2451)"),
    ("grade2", "Grado II (ISO 2451)"),
    ("reject", "Debajo de estándar"),
]

BEAN_SIZE_CLASSES = [
    ("large", "Large (≤ 100 granos / 100 g)"),
    ("medium", "Medium (101–120 granos / 100 g)"),
    ("below_medium", "Debajo de Medium (> 120 granos / 100 g)"),
]


class L10nEcCacaoProcessing(models.Model):
    _name = "l10n_ec.cacao.processing"
    _description = "Cacao Post-Harvest Processing Run"
    _order = "pod_breaking_date desc, id desc"

    name = fields.Char(
        "Dry-Bean Lot Code", required=True, index=True,
        help="Lot identity of the output dry-bean lot (traceability "
             "anchor: harvest lots → this lot).",
    )
    plot_id = fields.Many2one(
        "l10n_ec.crop.plot", "Plot", required=True, ondelete="cascade",
    )
    crop_id = fields.Many2one(
        related="plot_id.crop_id", store=True, string="Crop",
    )
    company_id = fields.Many2one(related="plot_id.company_id", store=True)
    harvest_ids = fields.Many2many(
        "l10n_ec.cacao.harvest",
        "l10n_ec_cacao_processing_harvest_rel",
        "processing_id", "harvest_id",
        string="Input Harvests (pod lots)",
        help="Pod lots (mazorcas) feeding this run. All must belong to "
             "the same plot (lot traceability).",
    )

    # --- cac_pod_breaking ------------------------------------------------
    pod_breaking_date = fields.Date(
        "Pod Breaking Date", required=True, default=fields.Date.today,
        help="Date the pods were opened and wet beans extracted "
             "(stage cac_pod_breaking).",
    )
    pod_count = fields.Integer("Pods Opened")
    wet_bean_kg = fields.Float("Wet Beans (kg)")
    pod_storage_days = fields.Float(
        string="Pod Storage (days)", compute="_compute_pod_storage",
        help="Days from the latest harvest date to pod opening "
             "(documented ≤ 4 days [S44]).",
    )

    # --- cac_fermentation ------------------------------------------------
    box_ref = fields.Char(
        "Box / Heap Ref.",
        help="Fermentation box or heap identity (stage cac_fermentation).",
    )
    fermentation_start = fields.Datetime("Fermentation Start (load)")
    fermentation_end = fields.Datetime("Fermentation End")
    ph_start = fields.Float("pH Start (pulp)")
    ph_end = fields.Float("pH End")
    temp_peak_c = fields.Float("Temperature Peak (°C)")
    turn_ids = fields.One2many(
        "l10n_ec.cacao.fermentation.turn", "processing_id",
        string="Turning Log",
    )
    fermentation_days = fields.Float(
        string="Fermentation (days)", compute="_compute_durations",
    )

    # --- cac_drying ------------------------------------------------------
    drying_method = fields.Selection(
        DRYING_METHODS, string="Drying Method",
    )
    drying_start = fields.Date("Drying Start")
    drying_end = fields.Date("Drying End")
    turns_per_day = fields.Integer(
        "Turns / Day",
        help="Daily turning count during drying (documented 3–4× daily "
             "[S40]).",
    )
    max_bean_temp_c = fields.Float(
        "Max Bean Temp. (°C)",
        help="Highest bean temperature recorded (artificial drying: "
             "documented ≤ 60 °C [S40]).",
    )
    final_moisture_pct = fields.Float("Final Moisture (%)")
    drying_days = fields.Float(
        string="Drying (days)", compute="_compute_durations",
    )

    # --- cac_grading_cut_test -------------------------------------------
    cut_test_date = fields.Date("Cut-Test Date")
    cut_test_beans = fields.Integer(
        "Beans Examined", default=300,
        help="Beans cut lengthwise and examined (ISO 2451: 300 beans; "
             "FDA method: 100).",
    )
    def_mouldy = fields.Integer("Mouldy (mohoso)")
    def_slaty = fields.Integer("Slate (pizarroso)")
    def_insect = fields.Integer("Insect-damaged")
    def_germinated = fields.Integer("Germinated")
    def_flat = fields.Integer("Flat (plano)")
    def_broken = fields.Integer("Broken (partido)")
    def_smoky = fields.Integer("Smoky (ahumado)")
    cut_moisture_pct = fields.Float(
        "Cut-Test Moisture (%)",
        help="Moisture at grading (ISO 2451 ceiling ≤ 7.5 %).",
    )
    bean_count_100g = fields.Integer(
        "Beans / 100 g",
        help="Bean count grading (Large ≤ 100, Medium 101–120 [S39]).",
    )
    grade = fields.Selection(
        CUT_GRADES, string="Cut-Test Grade", compute="_compute_assessment",
    )
    bean_size_class = fields.Selection(
        BEAN_SIZE_CLASSES, string="Bean Size Class",
        compute="_compute_assessment",
    )

    # --- Output + assessments -------------------------------------------
    dry_bean_kg = fields.Float(
        "Dry Beans (kg)",
        help="Measured output weight after drying (mass balance: never "
             "above the wet-bean input).",
    )
    fermentation_conforms = fields.Boolean(
        string="Fermentation Conforms", compute="_compute_assessment",
        help="Documented parameters met (peak 45–50 °C, pH ≈ 3.5 → ≈ 4.5, "
             "5–8 days, turning schedule). Empty = not assessable yet.",
    )
    fermentation_issues = fields.Text(
        string="Fermentation Flags", compute="_compute_assessment",
    )
    drying_conforms = fields.Boolean(
        string="Drying Conforms", compute="_compute_assessment",
    )
    drying_issues = fields.Text(
        string="Drying Flags", compute="_compute_assessment",
    )
    pod_breaking_ok = fields.Boolean(
        string="Pod Breaking OK", compute="_compute_pod_storage",
    )
    stage_ids = fields.Many2many(
        "l10n_ec.crop.stage", string="Frozen Stages",
        compute="_compute_stage_ids",
        help="The four frozen shared stages this run executes "
             "(cac_pod_breaking → cac_fermentation → cac_drying → "
             "cac_grading_cut_test).",
    )
    notes = fields.Text("Notes")

    _sql_constraints = [
        ("lot_code_uniq", "unique(name)",
         "The dry-bean lot code must be unique."),
    ]

    @api.depends("harvest_ids", "pod_breaking_date")
    def _compute_pod_storage(self):
        for rec in self:
            dates = rec.harvest_ids.mapped("date")
            if dates and rec.pod_breaking_date:
                days = float((rec.pod_breaking_date - max(dates)).days)
            else:
                days = None
            rec.pod_storage_days = days if days is not None else 0.0
            rec.pod_breaking_ok = bool(
                pod_storage_assessment(days)["conforms"])

    @api.depends("fermentation_start", "fermentation_end",
                 "drying_start", "drying_end")
    def _compute_durations(self):
        for rec in self:
            if rec.fermentation_start and rec.fermentation_end:
                delta = rec.fermentation_end - rec.fermentation_start
                rec.fermentation_days = delta.total_seconds() / 86400.0
            else:
                rec.fermentation_days = 0.0
            if rec.drying_start and rec.drying_end:
                rec.drying_days = float(
                    (rec.drying_end - rec.drying_start).days)
            else:
                rec.drying_days = 0.0

    @api.depends("fermentation_start", "fermentation_end", "ph_start",
                 "ph_end", "temp_peak_c", "turn_ids",
                 "drying_method", "drying_start", "drying_end",
                 "final_moisture_pct", "max_bean_temp_c",
                 "cut_test_beans", "def_mouldy", "def_slaty", "def_insect",
                 "def_germinated", "def_flat", "cut_moisture_pct",
                 "bean_count_100g")
    def _compute_assessment(self):
        for rec in self:
            ferm = fermentation_assessment(
                temp_peak_c=rec.temp_peak_c or None,
                ph_start=rec.ph_start or None,
                ph_end=rec.ph_end or None,
                duration_days=rec.fermentation_days or None,
                load_time=rec.fermentation_start,
                turns=(rec.turn_ids.mapped("turn_datetime")
                       if rec.turn_ids else None),
            )
            rec.fermentation_conforms = bool(ferm["conforms"])
            rec.fermentation_issues = _join(ferm["issues"])

            dry = drying_assessment(
                method=rec.drying_method,
                duration_days=rec.drying_days or None,
                final_moisture_pct=rec.final_moisture_pct or None,
                max_temp_c=rec.max_bean_temp_c or None,
            )
            rec.drying_conforms = bool(dry["conforms"])
            rec.drying_issues = _join(dry["issues"])

            cut = cut_test_assessment(
                rec._cut_counts(),
                beans=rec.cut_test_beans,
                moisture_pct=rec.cut_moisture_pct or None,
            )
            rec.grade = cut["grade"]
            rec.bean_size_class = rules_bean_size_class(
                rec.bean_count_100g or None)

    def _cut_counts(self):
        self.ensure_one()
        return {
            "mouldy": self.def_mouldy,
            "slaty": self.def_slaty,
            "insect": self.def_insect,
            "germinated": self.def_germinated,
            "flat": self.def_flat,
            "broken": self.def_broken,
            "smoky": self.def_smoky,
        }

    @api.depends("crop_id")
    def _compute_stage_ids(self):
        stage_model = self.env["l10n_ec.crop.stage"].sudo()
        stages = stage_model.search(
            [("stage_key", "in", list(PROCESSING_STAGE_KEYS))])
        for rec in self:
            rec.stage_ids = stages

    @api.constrains("harvest_ids", "plot_id")
    def _check_harvest_plot(self):
        for rec in self:
            for harvest in rec.harvest_ids:
                if harvest.plot_id != rec.plot_id:
                    raise ValidationError(
                        _("Harvest %s belongs to plot %s — a processing "
                          "run only takes pod lots of its own plot (lot "
                          "traceability).")
                        % (harvest.display_name,
                           harvest.plot_id.display_name)
                    )

    @api.constrains("dry_bean_kg", "wet_bean_kg")
    def _check_mass_balance(self):
        for rec in self:
            if rec.dry_bean_kg and rec.wet_bean_kg \
                    and rec.dry_bean_kg > rec.wet_bean_kg:
                raise ValidationError(
                    _("Dry-bean output (%s kg) cannot exceed the wet-bean "
                      "input (%s kg) — drying removes water.")
                    % (rec.dry_bean_kg, rec.wet_bean_kg)
                )

    @api.constrains("ph_start", "ph_end")
    def _check_ph(self):
        for rec in self:
            for value, label in ((rec.ph_start, _("pH start")),
                                 (rec.ph_end, _("pH end"))):
                if value and not 0.0 <= value <= 14.0:
                    raise ValidationError(
                        _("%s must be within 0–14.") % label)

    @api.constrains("cut_test_beans", "def_mouldy", "def_slaty",
                    "def_insect", "def_germinated", "def_flat",
                    "def_broken", "def_smoky")
    def _check_cut_counts(self):
        for rec in self:
            counts = rec._cut_counts()
            for key, value in counts.items():
                if value < 0:
                    raise ValidationError(
                        _("Defect counts cannot be negative."))
            if rec.cut_test_beans < 1:
                raise ValidationError(
                    _("The cut test examines at least 1 bean (ISO 2451: "
                      "300 beans)."))
            if sum(counts.values()) > rec.cut_test_beans:
                raise ValidationError(
                    _("More defect marks (%d) than beans examined (%d) — "
                      "in the cut test each bean is classified once "
                      "(ISO 2451).")
                    % (sum(counts.values()), rec.cut_test_beans))

    @api.constrains("pod_count", "wet_bean_kg", "dry_bean_kg",
                    "temp_peak_c", "max_bean_temp_c", "turns_per_day")
    def _check_non_negative(self):
        for rec in self:
            if rec.pod_count < 0:
                raise ValidationError(
                    _("The pod count cannot be negative."))
            for value, label in (
                (rec.wet_bean_kg, _("wet-bean weight")),
                (rec.dry_bean_kg, _("dry-bean weight")),
                (rec.temp_peak_c, _("temperature peak")),
                (rec.max_bean_temp_c, _("max bean temperature")),
            ):
                if value < 0:
                    raise ValidationError(
                        _("%s cannot be negative.") % label)
            if rec.turns_per_day < 0:
                raise ValidationError(
                    _("Turns per day cannot be negative."))


def _join(issues):
    return "\n".join(issues) if issues else False
