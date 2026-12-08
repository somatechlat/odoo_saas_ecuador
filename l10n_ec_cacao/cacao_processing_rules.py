# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
#
# Copyright 2026 Somatech.dev
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
"""Cacao POST-HARVEST processing rules — pure Python (no Odoo imports).

Single source of truth for the documented control parameters of the
post-harvest chain (R5b: pod breaking → fermentation → drying → cut test),
wired to the frozen shared stage keys (SomaFood docs/29 §5 rows 12–15):

* ``cac_pod_breaking``   — pod storage & pod breaking
* ``cac_fermentation``   — fermentation (boxes/heaps, turning schedule)
* ``cac_drying``         — drying (sun / solar / artificial)
* ``cac_grading_cut_test`` — grading & cut test (ISO 2292/2451)

Documented parameters (sources: SomaFood docs/29 rows 12–15 citing
[S39][S40][S41][S44][S45][S47]; ISO 2292:1980 sampling of cocoa beans;
ISO 2451:2017 cocoa beans — specification and cut test):

POD BREAKING (row 12 [S44][S39])
  * pod storage 2–4 days max before opening (beyond 4 days degrades
    quality — short storage promotes pre-fermentation);
  * conversion ≈ 25–45 beans/pod (reported, not judged).

FERMENTATION (row 13 [S40][S39][S41][S47])
  * temperature peak 45–50 °C;
  * pH trajectory ≈ 3.5 (pulp) → ≈ 4.5 (endpoint);
  * turning schedule: first turn at 24–48 h, then every 2–3 days
    (Forastero turns e.g. at 48 & 96 h [S47]);
  * duration 5–7 days typical (Forastero/Trinitario); 2–3 days Criollo;
    > 120 h risks over-fermentation [S39].  PROJECT CONFORMITY WINDOW:
    5–8 days (R5b spec) — a lot outside the window is FLAGGED, never
    rejected or "corrected"; fine-flavour short ferments and the real
    outcome stay in the record (reality wins over the flag).

DRYING (row 14 [S40][S39][S41][S45])
  * moisture endpoint 6–8 % (UWI) — ≤ 7.5 % for the ISO 2451 spec;
  * artificial dryers ≤ 60 °C bean temperature (UWI; ICCO ≤ 65 °C),
    heat-exchanger type only (no direct-fire smoke → PAH/odour);
  * sun drying 5–10 days typical (6–10 d ICCO; 5–7 d fine flavour).

CUT TEST (row 15, ISO 2451:2017) — 300 beans cut lengthwise (FDA method:
100 beans), defect percentages over the beans examined:
  * Grade I  : mouldy ≤ 3 %, slaty ≤ 3 %, combined (insect + germinated
    + flat) ≤ 3 %;
  * Grade II : mouldy ≤ 4 %, slaty ≤ 8 %, combined ≤ 6 %;
  * otherwise BELOW STANDARD (reject);
  * moisture ≤ 7.5 % (ISO 2451) and bean count grading: Large ≤ 100
    beans/100 g, Medium 101–120 beans/100 g.

Assessment functions return dicts with ``conforms`` (True / False / None
= cannot assess: required measurement missing), ``checks`` (per-check
result: True / False / None) and ``issues`` (human-readable, honest —
they state the measured value against the documented target).  A flag is
NEVER a silent "fix": measured data is stored as measured.

NEW parameters: propose first, agree with the peer (SomaFood docs/29)
before adding — same rule as crop codes, stage keys and LAB analytes.
"""
from datetime import datetime

# --- Frozen shared stage keys covered by this module ---------------------
STAGE_POD_BREAKING = "cac_pod_breaking"
STAGE_FERMENTATION = "cac_fermentation"
STAGE_DRYING = "cac_drying"
STAGE_CUT_TEST = "cac_grading_cut_test"

#: Post-harvest stages of one processing run, in process order.
PROCESSING_STAGE_KEYS = (
    STAGE_POD_BREAKING,
    STAGE_FERMENTATION,
    STAGE_DRYING,
    STAGE_CUT_TEST,
)

# --- POD BREAKING --------------------------------------------------------
#: Max days between harvest and pod opening ([S44]: 2–4 days max).
POD_STORAGE_DAYS_MAX = 4
#: Documented beans-per-pod conversion (reported context, [S44]).
BEANS_PER_POD_RANGE = (25, 45)

# --- FERMENTATION --------------------------------------------------------
#: Documented temperature peak window (°C, [S40][S39]).
FERMENTATION_TEMP_PEAK_RANGE = (45.0, 50.0)
#: Documented pH trajectory (pulp ≈ 3.5 → endpoint ≈ 4.5, [S40][S39]).
FERMENTATION_PH_START_TARGET = 3.5
FERMENTATION_PH_END_TARGET = 4.5
#: PROJECT tolerance around the documented "≈" pH targets (± 0.3 pH).
#: The literature states ≈; the project fixes an explicit window so the
#: assessment is reproducible.  Documented as a project rule, not law.
FERMENTATION_PH_TOLERANCE = 0.3
#: PROJECT conformity window for fermentation duration (R5b spec).
#: docs/29: 5–7 d typical (Forastero/Trinitario), 2–3 d Criollo,
#: > 120 h (5 d) risks over-fermentation.  Flag only — never a rejection.
FERMENTATION_DAYS_RANGE = (5.0, 8.0)
#: Turning schedule ([S47]): first turn 24–48 h after loading, then
#: every 2–3 days (max 72 h between turns).
TURN_FIRST_HOURS_RANGE = (24.0, 48.0)
TURN_MAX_GAP_HOURS = 72.0

# --- DRYING --------------------------------------------------------------
#: Moisture endpoint band (%, UWI, [S40][S39]).
DRYING_MOISTURE_RANGE = (6.0, 8.0)
#: ISO 2451 specification ceiling (%, [S45]).
ISO2451_MOISTURE_MAX = 7.5
#: Max bean temperature in artificial dryers (°C, UWI; ICCO ≤ 65 °C).
DRYING_TEMP_MAX = 60.0
#: Sun-drying duration band (days, [S40][S41]).
DRYING_SUN_DAYS_RANGE = (5.0, 10.0)

# --- CUT TEST (ISO 2451:2017) -------------------------------------------
#: Beans examined in the standard cut test (FDA method: 100).
CUT_TEST_BEANS_ISO = 300
CUT_TEST_BEANS_FDA = 100
#: Grade defect ceilings as (mouldy %, slaty %, combined %).
#: combined = insect-damaged + germinated + flat.
GRADE_LIMITS = {
    "grade1": (3.0, 3.0, 3.0),
    "grade2": (4.0, 8.0, 6.0),
}
#: Bean-count grading (beans per 100 g, [S39]).
BEAN_COUNT_LARGE_MAX = 100
BEAN_COUNT_MEDIUM_MAX = 120


def pct(count, total):
    """Defect percentage over the beans examined (None if not examined)."""
    if not total or total <= 0:
        return None
    return round(100.0 * float(count or 0) / float(total), 3)


def _check_range(value, lo, hi, label, unit=""):
    """Build a check result + issue line for one documented range."""
    if value is None:
        return None, "%s: no measurement recorded (documented %s–%s%s)" % (
            label, lo, hi, unit)
    ok = float(lo) <= float(value) <= float(hi)
    issue = None if ok else (
        "%s %s%s outside documented %s–%s%s"
        % (label, value, unit, lo, hi, unit)
    )
    return ok, issue


def pod_storage_assessment(storage_days=None):
    """Pod storage & breaking (``cac_pod_breaking``, [S44]).

    Harvested pods may be stored 2–4 days max before opening; breaking
    must happen within 2–4 days of harvest.  ``storage_days`` = days from
    the latest harvest date to pod opening.
    """
    checks = {"storage_days_max": None}
    issues = []
    if storage_days is None:
        issues.append(
            "pod storage: no harvest dates to measure against "
            "(documented ≤ %d days)" % POD_STORAGE_DAYS_MAX)
    else:
        ok = 0 <= float(storage_days) <= POD_STORAGE_DAYS_MAX
        checks["storage_days_max"] = ok
        if not ok:
            issues.append(
                "pod storage %s days outside documented 0–%d days "
                "([S44]: > 4 days degrades quality)"
                % (storage_days, POD_STORAGE_DAYS_MAX))
    conforms = _all(checks)
    return {"conforms": conforms, "checks": checks, "issues": issues}


def fermentation_assessment(temp_peak_c=None, ph_start=None, ph_end=None,
                            duration_days=None, load_time=None, turns=None):
    """Fermentation conformity (``cac_fermentation``, [S40][S39][S47]).

    ``turns``: optional list of turn datetimes (``datetime`` or ISO
    strings) judged against ``load_time`` (the moment the wet beans
    entered the box/heap) per the documented turning schedule (first
    turn 24–48 h, then every ≤ 72 h).  ``None`` = not recorded → check
    unknown; ``[]`` = recorded as "no turns".
    """
    checks = {
        "temp_peak_45_50": None,
        "ph_start_target": None,
        "ph_end_target": None,
        "ph_trajectory": None,
        "duration_5_8_days": None,
        "turn_schedule": None,
    }
    issues = []

    ok, issue = _check_range(
        temp_peak_c, FERMENTATION_TEMP_PEAK_RANGE[0],
        FERMENTATION_TEMP_PEAK_RANGE[1], "fermentation peak temperature",
        " °C")
    checks["temp_peak_45_50"] = ok
    if issue:
        issues.append(issue)

    for key, value, target in (
        ("ph_start_target", ph_start, FERMENTATION_PH_START_TARGET),
        ("ph_end_target", ph_end, FERMENTATION_PH_END_TARGET),
    ):
        if value is None:
            issues.append(
                "%s: no measurement recorded (documented ≈ %s ± %s)"
                % ("pH start" if key.startswith("ph_start") else "pH end",
                   target, FERMENTATION_PH_TOLERANCE))
        else:
            within = abs(float(value) - target) <= FERMENTATION_PH_TOLERANCE
            checks[key] = within
            if not within:
                issues.append(
                    "%s %s outside documented ≈ %s ± %s"
                    % ("pH start" if key.startswith("ph_start") else "pH end",
                       value, target, FERMENTATION_PH_TOLERANCE))

    if ph_start is not None and ph_end is not None:
        rising = float(ph_end) > float(ph_start)
        checks["ph_trajectory"] = rising
        if not rising:
            issues.append(
                "pH trajectory %s → %s is not the documented rising "
                "trajectory (≈ 3.5 → ≈ 4.5)" % (ph_start, ph_end))

    ok, issue = _check_range(
        duration_days, FERMENTATION_DAYS_RANGE[0], FERMENTATION_DAYS_RANGE[1],
        "fermentation duration", " days")
    checks["duration_5_8_days"] = ok
    if issue:
        issues.append(issue)

    if turns is not None:
        ok, turn_issues = turn_schedule_from_load(load_time, turns)
        checks["turn_schedule"] = ok
        issues.extend(turn_issues)

    return {"conforms": _all(checks), "checks": checks, "issues": issues}


def turn_schedule_from_load(load_time, turns):
    """Judge the turning schedule against the fermentation load time.

    ``load_time``: ``datetime`` (or ISO string) the wet beans entered the
    box/heap.  ``turns``: iterable of turn timestamps.  Returns
    ``(ok, issues)`` — documented [S47]: first turn 24–48 h after load,
    then every 2–3 days (≤ 72 h).
    """
    issues = []
    load = _as_datetime(load_time)
    stamps = sorted(
        t for t in (_as_datetime(x) for x in (turns or [])) if t is not None)
    if load is None:
        return None, ["turning schedule: no load time to measure against"]
    if not stamps:
        issues.append(
            "turning schedule: no turns recorded (documented: first turn "
            "24–48 h after load, then every 2–3 days)")
        return False, issues
    ok = True
    first_hours = (stamps[0] - load).total_seconds() / 3600.0
    if not (TURN_FIRST_HOURS_RANGE[0] <= first_hours
            <= TURN_FIRST_HOURS_RANGE[1]):
        ok = False
        issues.append(
            "first turn at %.1f h after load outside documented 24–48 h "
            "[S47]" % first_hours)
    if first_hours < 0:
        ok = False
        issues.append("first turn precedes the fermentation load time")
    for prev, cur in zip(stamps, stamps[1:]):
        gap_h = (cur - prev).total_seconds() / 3600.0
        if gap_h > TURN_MAX_GAP_HOURS:
            ok = False
            issues.append(
                "turning schedule: %.1f h between turns exceeds the "
                "documented 2–3 days (≤ %.0f h)" % (gap_h, TURN_MAX_GAP_HOURS))
    return ok, issues


def drying_assessment(method=None, duration_days=None,
                      final_moisture_pct=None, max_temp_c=None):
    """Drying conformity (``cac_drying``, [S40][S39][S41][S45]).

    ``method``: ``sun`` / ``solar`` / ``artificial``.  Checks:
    moisture endpoint 6–8 % (with the ISO 2451 ≤ 7.5 % ceiling reported
    as its own check), artificial bean temperature ≤ 60 °C, sun-drying
    duration 5–10 days.
    """
    checks = {
        "moisture_6_8": None,
        "iso2451_moisture_max": None,
        "temp_max_60": None,
        "sun_duration_5_10": None,
    }
    issues = []

    ok, issue = _check_range(
        final_moisture_pct, DRYING_MOISTURE_RANGE[0], DRYING_MOISTURE_RANGE[1],
        "final moisture", " %")
    checks["moisture_6_8"] = ok
    if issue:
        issues.append(issue)
    if final_moisture_pct is not None:
        iso_ok = float(final_moisture_pct) <= ISO2451_MOISTURE_MAX
        checks["iso2451_moisture_max"] = iso_ok
        if not iso_ok:
            issues.append(
                "final moisture %s %% exceeds the ISO 2451 ceiling of %s %%"
                % (final_moisture_pct, ISO2451_MOISTURE_MAX))

    if method == "artificial":
        if max_temp_c is None:
            checks["temp_max_60"] = None
            issues.append(
                "artificial drying: no bean temperature recorded "
                "(documented ≤ %s °C, heat-exchanger dryers only)"
                % DRYING_TEMP_MAX)
        else:
            ok = 0.0 <= float(max_temp_c) <= DRYING_TEMP_MAX
            checks["temp_max_60"] = ok
            if not ok:
                issues.append(
                    "artificial drying bean temperature %s °C exceeds the "
                    "documented %s °C ceiling (UWI; direct-fire smoke → "
                    "PAH/odour contamination)" % (max_temp_c, DRYING_TEMP_MAX))

    if method == "sun":
        ok, issue = _check_range(
            duration_days, DRYING_SUN_DAYS_RANGE[0], DRYING_SUN_DAYS_RANGE[1],
            "sun drying duration", " days")
        checks["sun_duration_5_10"] = ok
        if issue:
            issues.append(issue)

    return {"conforms": _all(checks), "checks": checks, "issues": issues}


def cut_test_grade(counts, beans=CUT_TEST_BEANS_ISO):
    """ISO 2451:2017 cut-test grade over the beans examined.

    ``counts``: dict with keys ``mouldy``, ``slaty``, ``insect``,
    ``germinated``, ``flat`` (missing keys count as 0).  ``broken`` /
    ``smoky`` are recorded but not part of the producing-country grade.
    Returns ``grade1`` / ``grade2`` / ``reject``.
    """
    if not beans or beans <= 0:
        return None
    mouldy = pct(counts.get("mouldy"), beans)
    slaty = pct(counts.get("slaty"), beans)
    combined = pct(
        (counts.get("insect") or 0) + (counts.get("germinated") or 0)
        + (counts.get("flat") or 0), beans)
    for grade, (m_lim, s_lim, c_lim) in (("grade1", GRADE_LIMITS["grade1"]),
                                         ("grade2", GRADE_LIMITS["grade2"])):
        if mouldy <= m_lim and slaty <= s_lim and combined <= c_lim:
            return grade
    return "reject"


def cut_test_assessment(counts, beans=CUT_TEST_BEANS_ISO,
                        moisture_pct=None):
    """Full cut-test assessment: grade + ISO moisture ceiling + issues."""
    checks = {"grade": None, "iso2451_moisture_max": None}
    issues = []
    if not beans or beans <= 0:
        return {"conforms": None, "grade": None,
                "checks": checks,
                "issues": ["cut test: no beans examined (ISO 2292 sampling "
                           "→ ISO 2451 cut test on %d beans)"
                           % CUT_TEST_BEANS_ISO]}
    total_defects = sum(
        int(counts.get(k) or 0)
        for k in ("mouldy", "slaty", "insect", "germinated", "flat",
                  "broken", "smoky"))
    if total_defects > int(beans):
        return {"conforms": False, "grade": "reject", "checks": checks,
                "issues": ["cut test: %d defect marks over %d beans examined"
                           % (total_defects, beans)]}
    grade = cut_test_grade(counts, beans)
    checks["grade"] = grade in ("grade1", "grade2")
    if grade == "reject":
        issues.append(
            "cut test below the producing-country grades (ISO 2451: "
            "Grade I <= 3/3/3 %%, Grade II <= 4/8/6 %% for mouldy/slaty/"
            "combined) — mouldy %s %%, slaty %s %%, combined %s %%"
            % (pct(counts.get("mouldy"), beans),
               pct(counts.get("slaty"), beans),
               pct((counts.get("insect") or 0)
                   + (counts.get("germinated") or 0)
                   + (counts.get("flat") or 0), beans)))
    if moisture_pct is not None:
        iso_ok = float(moisture_pct) <= ISO2451_MOISTURE_MAX
        checks["iso2451_moisture_max"] = iso_ok
        if not iso_ok:
            issues.append(
                "cut-test moisture %s %% exceeds the ISO 2451 ceiling of "
                "%s %%" % (moisture_pct, ISO2451_MOISTURE_MAX))
    return {"conforms": _all(checks), "grade": grade,
            "checks": checks, "issues": issues}


def bean_size_class(count_100g):
    """Bean count per 100 g → documented size class ([S39]).

    ``large`` ≤ 100 beans/100 g; ``medium`` 101–120; ``below_medium``
    beyond the documented classes (> 120) — a project label, not a
    documented grade.
    """
    if count_100g is None or int(count_100g) <= 0:
        return None
    n = int(count_100g)
    if n <= BEAN_COUNT_LARGE_MAX:
        return "large"
    if n <= BEAN_COUNT_MEDIUM_MAX:
        return "medium"
    return "below_medium"


def _all(checks):
    """True when every assessed check passed; None when nothing assessed.

    Not-applicable checks (``None`` — e.g. dryer temperature under sun
    drying) neither pass nor fail; conformity is judged over the checks
    that had real measurements.
    """
    values = [v for v in checks.values() if v is not None]
    if not values:
        return None
    return all(v is True for v in values)


def _as_datetime(value):
    if isinstance(value, datetime):
        return value
    if isinstance(value, str) and value.strip():
        try:
            return datetime.fromisoformat(value.strip())
        except ValueError:
            return None
    return None
