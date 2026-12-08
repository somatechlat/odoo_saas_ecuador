# -*- coding: utf-8 -*-
"""
Pure legal rules for Ecuadorian contract types — Código del Trabajo
arts. 15, 17 and 21.

Pure calculation library (NO Odoo imports) so every legal rule can be
unit-tested standalone::

    python3 -m pytest tests/unit/test_contract_rules_standalone.py

Legal sources (2026-12 legal convergence review):

===============================  ==========================================
Rule                             Source
===============================  ==========================================
Accumulated duration limits      CT art. 17: eventual <= 180 days per 365
                                 days; ocasional <= 30 days per year —
                                 the accumulation is per worker over the
                                 reference window, NOT per contract.
Mandatory clauses                CT art. 21: nature of the service,
                                 execution form, payment, duration,
                                 workplace, workday and sanctions are
                                 mandatory contract clauses.
Trial plantilla cap              CT art. 15: no more than 15% of the
                                 plantilla may be simultaneously on trial.
===============================  ==========================================
"""

__all__ = [
    "ART_17_WINDOW_DAYS",
    "accumulated_duration_days",
    "exceeds_accumulated_limit",
    "MANDATORY_CLAUSES_ART_21",
    "missing_mandatory_clauses",
    "trial_headcount_violation",
]


# ===========================================================================
# 1. ACCUMULATED DURATION LIMITS (CT art. 17)
#    Eventual: <= 180 days in a 365-day window.  Ocasional: <= 30 days in
#    one year.  The limit is checked on the TOTAL accumulated by the same
#    worker in the window — two 25-day occasional contracts in one year
#    total 50 days and are illegal even though each one is <= 30 days.
# ===========================================================================

#: Reference window for the art. 17 accumulation (days).
ART_17_WINDOW_DAYS = 365


def accumulated_duration_days(current_days, prior_days=()):
    """Total days accumulated by the worker in the reference window.

    ``current_days`` is the duration of the contract being validated and
    ``prior_days`` the durations of the prior contracts of the same type
    started inside the window.
    """
    total = int(current_days)
    for days in prior_days:
        total += int(days)
    return total


def exceeds_accumulated_limit(current_days, prior_days, max_days):
    """True when the accumulated duration exceeds the legal maximum.

    ``max_days <= 0`` means "no limit" and never triggers.
    """
    if int(max_days) <= 0:
        return False
    return accumulated_duration_days(current_days, prior_days) > int(max_days)


# ===========================================================================
# 2. MANDATORY CLAUSES (CT art. 21)
#    Every contract must contain these clauses; ``l10n_ec_clause_other``
#    ("otras estipulaciones") is optional.
# ===========================================================================

#: (field name, label) of the mandatory art. 21 clauses.
MANDATORY_CLAUSES_ART_21 = (
    ("l10n_ec_clause_nature", "Naturaleza del servicio"),
    ("l10n_ec_clause_execution_form", "Forma de ejecución del trabajo"),
    ("l10n_ec_clause_salary_payment", "Forma y lugar de pago"),
    ("l10n_ec_clause_duration", "Duración del contrato"),
    ("l10n_ec_clause_workplace", "Lugar de prestación del servicio"),
    ("l10n_ec_clause_schedule", "Jornada de trabajo"),
    ("l10n_ec_clause_sanctions", "Faltas y sanciones"),
)


def missing_mandatory_clauses(clause_values):
    """Labels of the mandatory art. 21 clauses that are missing.

    ``clause_values`` maps the clause field name to its value; a clause is
    missing when its value is empty.
    """
    return [
        label
        for field_name, label in MANDATORY_CLAUSES_ART_21
        if not clause_values.get(field_name)
    ]


# ===========================================================================
# 3. TRIAL-PERIOD PLANTILLA CAP (CT art. 15)
#    "El período de prueba no podrá exceder del quince por ciento (15%) del
#    total de trabajadores de la empresa": simultaneous trial contracts are
#    capped at 15% of the active workforce.
# ===========================================================================

#: CT art. 15 statutory cap (percent of the plantilla).
TRIAL_CAP_PERCENT = 15.0


def trial_headcount_violation(trial_count, active_employees, cap_pct=None):
    """CT art. 15: enforce the plantilla cap for simultaneous trials.

    Returns an error message when ``trial_count`` exceeds
    ``cap_pct%`` of ``active_employees``; ``None`` when compliant.
    """
    if cap_pct is None:
        cap_pct = TRIAL_CAP_PERCENT
    cap_pct = float(cap_pct)
    if cap_pct < 0 or cap_pct > 100:
        raise ValueError("cap_pct must be between 0 and 100")
    trial_count = int(trial_count)
    active_employees = int(active_employees)
    if active_employees < 0:
        raise ValueError("active_employees cannot be negative")
    if trial_count < 0:
        raise ValueError("trial_count cannot be negative")
    limit = active_employees * cap_pct / 100.0
    if trial_count <= limit + 1e-9:
        return None
    actual_pct = (
        100.0 * trial_count / active_employees if active_employees else 100.0
    )
    return (
        "Art. 15 CT: máximo el %.1f%% de la plantilla puede estar "
        "simultáneamente a prueba.  Períodos de prueba vigentes: %d de %d "
        "trabajadores activos (%.1f%%).  Reduzca los contratos de prueba "
        "simultáneos."
        % (cap_pct, trial_count, active_employees, actual_pct)
    )
