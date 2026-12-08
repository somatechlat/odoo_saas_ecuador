# -*- coding: utf-8 -*-
"""
Ecuador payroll — pure calculation library (NO Odoo imports).

Every legal number used by ``l10n_ec_hr_payroll`` / ``l10n_ec_loans`` /
``l10n_ec_sut`` lives here so it can be unit-tested standalone::

    python3 -m pytest tests/unit/test_payroll_calc_standalone.py

Legal sources — every figure below was re-verified against the primary
norm (Código del Trabajo, Ley de Seguridad Social, IESS/Biess rules) in
the 2026-12 legal review; the repo knowledge base (KB_*.md) is cited as
cross-reference only:

===============================  ==========================================
Function group                   Source
===============================  ==========================================
IESS rates 9.45/11.15/0.5/0.5    CT arts. 95, 103; LSS; KB_IESS_2026 §1-2
SBU 2026 = $482                  Acuerdo MDT-2025-195 (RO Supl. 187)
Contribution base                LSS art. 11: materia de aportación = the
                                 worker's FULL remuneration. There is NO
                                 contribution ceiling in Ecuadorian law —
                                 the former 25×SBU cap was fabricated
                                 (Argentine "remuneración máxima aportable"
                                 concept) and was REMOVED in the 2026-12
                                 legal convergence review. The only SBU
                                 multiples are the voluntary-affiliation
                                 caps (Res. C.D. 656, 300–600% SBU).
Overtime rates/topes (art. 55)   CT art. 55: hora = sueldo/240; +50%
                                 suplementaria, +100% extraordinaria,
                                 +25% nocturna; 4 h/día y 12 h/semana.
Art. 17 hour surcharge           CT art. 17: eventual/ocasional hour value
                                 +35% (art_17_surcharge_factor).
Deduction caps                   CT art. 91: remuneración inembargable
                                 salvo pensiones alimenticias (COEP);
                                 cuotas de crédito quirografario Biess.
                                 The 30% BIESS values are configurable
                                 administrative defaults (no single decree
                                 located fixing them).
Décimo 13 / 14                   CT arts. 111, 113 (113: Costa/Galápagos
                                 15-mar, Sierra/Amazonía 15-ago)
Fondos de reserva 8.33%          CT arts. 196/197: provisión mensual tras
                                 el primer año de servicio; 1/12 = 8.33%.
Liquidación components           CT arts. 185 (bonificación desahucio 25%
                                 última remuneración por año), 188
                                 (indemnización despido intempestivo).
                                 Cesantía moderna: cuenta individual IESS
                                 (LSS arts. 274+), NO schedule by age.
Vacaciones                       CT arts. 69 (15 días + 1/año desde el 6º),
                                 71 (1/24 de TODO lo percibido: horas
                                 ordinarias, suplementarias, extraordinarias
                                 y retribuciones accesorias normales),
                                 72 (irrenunciable), 73 (aviso 3 meses),
                                 74 (recargo 100% por lo no gozado fuera
                                 del límite de acumulación), 75 (la
                                 acumulación se limita a 3 períodos).
Utilidades                       CT art. 97.1: tope individual de la
                                 participación = 24 SBU.
Retención IR                     Res. NAC-DGERCGC25-00000043 (tabla 2026);
                                 proyección acumulada YTD (no mensual×12).
===============================  ==========================================
"""
from datetime import date, timedelta

__all__ = [
    "iess_contributions",
    "hour_rate",
    "overtime_amount",
    "art_17_surcharge_factor",
    "check_overtime_caps",
    "check_daily_overtime",
    "check_weekly_overtime",
    "check_deduction_caps",
    "income_tax_withholding_ytd",
    "easter_sunday",
    "ec_holidays",
    "bonificacion_desahucio",
    "indemnizacion_despido_intempestivo",
    "decimo_tercero_proporcional",
    "decimo_cuarto_proporcional",
    "decimo_cuarto_deadline",
    "decimo_cuarto_period",
    "normalize_decimo_cuarto_region",
    "fondos_reserva_amount",
    "vacaciones_pay",
    "vacaciones_seniority_days",
    "vacaciones_accrued_days",
    "VACATION_MAX_ACCUMULATION_YEARS",
    "VACATION_AGED_SURCHARGE_MULT",
    "UTILIDADES_MAX_SBU",
    "utilidades_individual_cap",
    "add_months",
    "months_of_service",
    "years_of_service",
    "days_inclusive",
    "ACCOUNT_CODES",
    "ACCOUNT_NAME_PATTERNS",
    "APORTE_PERSONAL_ACCOUNT_CODES",
]

MONEY_EPS = 1e-9


def _money(amount):
    """Round to cents (half away from zero for the magnitudes we handle)."""
    return float(round(amount + (1e-9 if amount >= 0 else -1e-9), 2))


# ===========================================================================
# 1. IESS CONTRIBUTIONS (LSS art. 11 — full remuneration, NO ceiling)
#    Employee 9.45% | Employer 11.15% + SECAP 0.5% + IECE 0.5% = 12.15%
#    Legal convergence review 2026-12: Ecuadorian law has NO contribution
#    ceiling (the former 25×SBU cap was fabricated — Argentine concept).
#    The only SBU multiples are the voluntary-affiliation caps (C.D. 656).
# ===========================================================================

def iess_contributions(
    gross_income,
    personal_pct,
    patronal_pct,
    secap_pct=0.0,
    iece_pct=0.0,
):
    """Compute every IESS contribution on the FULL remuneration.

    LSS art. 11: the materia de aportación is the worker's total
    remuneration — there is no ceiling::

        base      = gross_income
        personal  = base * 9.45%
        patronal  = base * 11.15%
        SECAP     = base * 0.5%
        IECE      = base * 0.5%
        employer  = base * 12.15%
    """
    if gross_income < 0:
        raise ValueError("Gross income cannot be negative")
    if personal_pct < 0 or patronal_pct < 0 or secap_pct < 0 or iece_pct < 0:
        raise ValueError("IESS contribution rates must be non-negative")
    base = float(gross_income)
    personal = _money(base * personal_pct / 100.0)
    patronal = _money(base * patronal_pct / 100.0)
    secap = _money(base * secap_pct / 100.0)
    icep = _money(base * iece_pct / 100.0)
    employer_total = _money(base * (patronal_pct + secap_pct + iece_pct) / 100.0)
    return {
        "base": base,
        "personal": personal,
        "patronal": patronal,
        "secap": secap,
        "iece": icep,
        "employee_total": personal,
        "employer_total": employer_total,
        "total_to_iess": _money(personal + employer_total),
    }


# ===========================================================================
# 2. OVERTIME (KB_MINISTERIO_TRABAJO_2026.md §6 / CT art. 55)
#    Hora = Sueldo mensual / 240 ($482 / 240 = $2.01)
#    Suplementaria +50% | Extraordinaria +100% | Nocturna +25%
#    Topes: 4 h suplementarias+extraordinarias por cada 24 h,
#           12 h suplementarias+extraordinarias por semana
# ===========================================================================

def hour_rate(monthly_wage):
    """KB §6: ``Hora = Sueldo mensual / 240`` (SBU 482 → $2.01/hora)."""
    if monthly_wage < 0:
        raise ValueError("Wage cannot be negative")
    return float(monthly_wage) / 240.0


def overtime_amount(hours, monthly_wage, recargo_pct):
    """Pay for ``hours`` at the ordinary hour rate plus ``recargo_pct``.

    ``recargo_pct`` is the legal surcharge: 50 (suplementaria),
    100 (extraordinaria) or 25 (nocturna).
    """
    if hours < 0:
        raise ValueError("Hours cannot be negative")
    return _money(hours * hour_rate(monthly_wage) * (1.0 + recargo_pct / 100.0))


def art_17_surcharge_factor(surcharge_pct):
    """CT art. 17: eventual/ocasional hour value surcharge factor.

    "Los valores horarios se incrementarán en el treinta y cinco por
    ciento (35%)": every hour-based amount — including the ordinary wage,
    which is hours × valor hora — is multiplied by
    ``1 + surcharge_pct / 100``.  ``surcharge_pct`` comes from the
    contract type (eventual/ocasional: 35).
    """
    surcharge_pct = float(surcharge_pct)
    if surcharge_pct < 0:
        raise ValueError("Surcharge percentage cannot be negative")
    return 1.0 + surcharge_pct / 100.0


def check_daily_overtime(day_hours, max_per_day=4.0, label=""):
    """CT art. 55: max 4 supplementary+extraordinary hours per 24h day."""
    if day_hours > max_per_day + MONEY_EPS:
        return (
            "%s: %.2f h de horas suplementarias/extraordinarias en un mismo "
            "día. El Código del Trabajo (art. 55) limita el trabajo en día "
            "consecutivo a 4 horas suplementarias y extraordinarias cada "
            "24 horas (máximo: %.0f h)."
            % (label or "Día", day_hours, max_per_day)
        )
    return None


def check_weekly_overtime(week_hours, max_per_week=12.0, label=""):
    """CT art. 55: max 12 supplementary+extraordinary hours per week."""
    if week_hours > max_per_week + MONEY_EPS:
        return (
            "%s: %.2f h de horas suplementarias/extraordinarias acumuladas. "
            "El Código del Trabajo (art. 55) limita el trabajo en semana "
            "consecutiva a 12 horas suplementarias y extraordinarias "
            "(máximo: %.0f h/semana)."
            % (label or "Semana", week_hours, max_per_week)
        )
    return None


def check_overtime_caps(total_hours, days, max_per_day=4.0, max_per_week=12.0):
    """Period-level (prorated) validation of both art. 55 caps.

    Without a daily timesheet the legal limits are prorated over the
    payslip period::

        daily  limit = max_per_day    x days
        weekly limit = max_per_week x days / 7

    Returns an error message (str) when exceeded, ``None`` otherwise.
    """
    if total_hours <= 0:
        return None
    days = float(days) if days and days > 0 else 1.0
    violations = []

    daily_avg = total_hours / days
    if daily_avg > max_per_day + MONEY_EPS:
        violations.append(
            "  - Promedio diario: %.2f h/día (máximo legal: %.0f horas "
            "suplementarias+extraordinarias por cada 24 horas)"
            % (daily_avg, max_per_day)
        )

    weekly_equiv = total_hours * 7.0 / days
    if weekly_equiv > max_per_week + MONEY_EPS:
        violations.append(
            "  - Promedio semanal: %.2f h/semana (máximo legal: %.0f horas "
            "suplementarias+extraordinarias por semana consecutiva)"
            % (weekly_equiv, max_per_week)
        )

    if not violations:
        return None
    return (
        "LÍMITE LEGAL DE HORAS EXTRAS EXCEDIDO (art. 55 Código del Trabajo)\n\n"
        + "\n".join(violations)
        + "\n\nHoras registradas en el periodo: %.2f sobre %d días.\n"
        "Reduzca las horas suplementarias/extraordinarias o divida el "
        "periodo antes de confirmar la planilla." % (total_hours, days)
    )


# ===========================================================================
# 3. DEDUCTION CAPS (CT art. 91 / COEP / Manual de Crédito Biess)
#    * CT art. 91: the remuneración is inembargable, except for pensiones
#      alimenticias (paid first, exempt from the caps).
#    * BIESS quota cap 30% of net salary (BIESS Manual de Crédito) —
#      payroll discount volumes (no single "Decreto" fixing those figures
#      was located in the 2026 legal review — see docs/legal_audit_2026.md).
# ===========================================================================

def check_deduction_caps(
    liquid_salary,
    total_deductions,
    credit_deductions,
    cap_pct=30.0,
    decreto_pct=30.0,
    priority_deductions=0.0,
):
    """Validate the monthly deduction caps.

    ``liquid_salary``   salario líquido = gross − IESS personal − income tax
    ``total_deductions`` every cap-countable deduction of the period
                        (préstamos, anticipos and other voluntary
                        deductions), *including* the priority amounts.
                        Statutory withholdings at source (IESS personal,
                        income tax) are legal obligations, NOT "descuentos"
                        — callers must exclude them from this figure.
    ``credit_deductions``loans/advances type deductions (assets & credit
                        cases governed by the BIESS 30% quota cap).
    ``priority_deductions`` pensiones alimenticias — legally priority,
                        deducted first and exempt from the caps.

    Returns a list of human-readable violations (empty list = compliant).
    """
    violations = []
    if liquid_salary <= MONEY_EPS:
        return violations

    countable = max(0.0, float(total_deductions) - float(priority_deductions))
    limit = float(liquid_salary) * float(cap_pct) / 100.0
    if countable > limit + MONEY_EPS:
        violations.append(
            "Descuentos sujetos a tope del periodo: $%.2f — exceden el tope "
            "del %.2f%% del salario líquido ($%.2f = $%.2f × %.2f%%).\n"
            "  Descuentos no prioritarios: $%.2f\n"
            "  Pensiones alimenticias (exentas, derecho preferente): $%.2f"
            % (
                countable,
                cap_pct,
                limit,
                liquid_salary,
                cap_pct,
                countable,
                priority_deductions,
            )
        )

    limit_decreto = float(liquid_salary) * float(decreto_pct) / 100.0
    if credit_deductions > limit_decreto + MONEY_EPS:
        violations.append(
            "Descuentos por bienes/créditos (préstamos y anticipos): $%.2f — "
            "exceden el tope del %.2f%% del salario líquido ($%.2f) aplicable "
            "en casos generales de bienes y créditos (Decreto)."
            % (credit_deductions, decreto_pct, limit_decreto)
        )
    return violations


# ===========================================================================
# 4. TERMINATION FIGURES (CT arts. 185 / 188)
#
#    The fabricated "auxilio de cesantía" schedule (CESANTIA_SCHEDULE,
#    25/50/75/100/110/120% by service bands) never existed in Ecuadorian
#    law and was DELETED in the 2026-12 foreign-law sweep ("no dead code
#    left"). The real régime:
#
#    * Cesantía: the worker's IESS individual account (LSS arts. 274+,
#      Fondo de Seguro de Desempleo, 2% personal / 1% employer — real law).
#    * Bonificación por desahucio (CT art. 185): 25% of the last monthly
#      remuneration per completed year of service.
#    * Indemnización por despido intempestivo (CT art. 188): 3 remuneraciones
#      up to 3 years of service; 1 remuneration per year beyond, capped at
#      25; a fraction of a year counts as a full year.
#
#    CT art. 192 is "cambio de ocupación" — it is NOT a severance formula
#    and must never be cited as one.
# ===========================================================================

def bonificacion_desahucio(last_monthly_wage, years_of_service):
    """CT art. 185 — bonificación por desahucio.

    25% of the last monthly remuneration for each year of service (also
    paid when the relationship ends by mutual agreement). Fractions of a
    year do not count for this bonificación ("por cada uno de los años de
    servicio prestados").
    """
    if last_monthly_wage < 0:
        raise ValueError("Wage cannot be negative")
    years = int(max(0.0, years_of_service))
    return _money(float(last_monthly_wage) * 0.25 * years)


def indemnizacion_despido_intempestivo(last_monthly_wage, years_of_service):
    """CT art. 188 — indemnización por despido intempestivo.

    * Up to 3 years of service: 3 monthly remunerations.
    * More than 3 years: 1 monthly remuneration per year of service,
      never exceeding 25 remunerations.
    * A fraction of a year counts as a full year ("La fracción de un año
      se considerará como año completo").
    * Base: the remuneration the worker was earning at dismissal
      (CNJ Res. 02-2025: the last/best remuneration).
    """
    if last_monthly_wage < 0:
        raise ValueError("Wage cannot be negative")
    if years_of_service <= 0:
        return 0.0
    # CT art. 188: "La fracción de un año se considerará como año completo."
    effective_years = int(years_of_service)
    if float(years_of_service) > effective_years:
        effective_years += 1
    if effective_years <= 3:
        remunerations = 3.0
    else:
        remunerations = float(min(effective_years, 25))
    return _money(float(last_monthly_wage) * remunerations)


# ===========================================================================
# 5. DÉCIMOS (KB_LABOR_SBU_DECIMOS.md)
# ===========================================================================

def decimo_tercero_proporcional(total_earnings, divisor=12.0):
    """Décimo 13 = (earnings of the period) ÷ 12 — KB §2.1."""
    if divisor <= 0:
        raise ValueError("Décimo 13 divisor must be positive")
    return _money(total_earnings / float(divisor))


def decimo_cuarto_proporcional(sbu, days_worked):
    """Décimo 14 = (SBU ÷ 360) × days worked — KB §3.4 ($482/360×150 = 200.83)."""
    if days_worked < 0:
        raise ValueError("Days cannot be negative")
    return _money(float(sbu) / 360.0 * float(days_worked))


def normalize_decimo_cuarto_region(value, default="sierra"):
    """Map a province/region label to the décimo cuarto payment region.

    * ``costa`` / ``insular`` (Costa & Galápagos) → ``costa`` (pago 15 marzo)
    * ``sierra`` / ``oriente`` (Sierra & Amazonía) → ``sierra`` (pago 15 agosto)

    Unknown/empty values fall back to ``default`` (Sierra/Amazonía).
    """
    if not value:
        return default
    raw = str(value).strip().lower()
    costa_aliases = {
        "costa", "costa/galapagos", "costa/galápagos", "galapagos",
        "galápagos", "guayas", "manabi", "manabí", "los rios", "los ríos",
        "el oro", "esmeraldas", "santo domingo", "santo domingo de los "
        "tsáchilas", "santo domingo de los tsachilas", "santa elena",
        "insular",
    }
    if raw in costa_aliases:
        return "costa"
    sierra_aliases = {"sierra", "oriente", "amazonia", "amazonía"}
    if raw in sierra_aliases:
        return "sierra"
    return default


def decimo_cuarto_deadline(payment_year, region="sierra"):
    """KB §3.1: Costa/Galápagos → 15 marzo; Sierra/Amazonía → 15 agosto."""
    if normalize_decimo_cuarto_region(region) == "costa":
        return date(int(payment_year), 3, 15)
    return date(int(payment_year), 8, 15)


def _is_leap(year):
    return year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)


def decimo_cuarto_period(payment_year, region="sierra"):
    """KB §3.2 calculation periods.

    * Costa & Galápagos: 1 mar (año anterior) → 28/29 feb (año de pago)
    * Sierra & Amazonía: 1 ago (año anterior) → 31 jul (año de pago)
    """
    payment_year = int(payment_year)
    if normalize_decimo_cuarto_region(region) == "costa":
        return date(payment_year - 1, 3, 1), date(
            payment_year, 2, 29 if _is_leap(payment_year) else 28
        )
    return date(payment_year - 1, 8, 1), date(payment_year, 7, 31)


def days_inclusive(start, end):
    """Inclusive day count (start and end counted)."""
    if end < start:
        return 0
    return (end - start).days + 1


# ===========================================================================
# 6. FONDOS DE RESERVA (CT arts. 196/197)
#    8.33% (1/12 of the aportable remuneration): the right is born after
#    the first year of continuous service and provisions accumulate monthly
#    from then on — i.e. the first monthly provision corresponds to month 13.
#    Administered by the IESS (deposited with the monthly planilla, not paid
#    as cash in the rol de pagos).
# ===========================================================================

def fondos_reserva_amount(
    gross_income,
    rate_pct,
    months_of_service,
    eligibility_months=13,
):
    """8.33% of the FULL remuneration, only from month 13 onwards.

    LSS art. 11: the materia de aportación is the worker's total
    remuneration — there is no contribution ceiling in Ecuadorian law, so
    no cap applies to this base either (CT arts. 196/197).
    """
    if months_of_service < eligibility_months:
        return 0.0
    base = max(0.0, float(gross_income))
    return _money(base * rate_pct / 100.0)


# ===========================================================================
# 7. VACACIONES (CT art. 69 / KB_LABOR_TERMINATION.md §3.3)
# ===========================================================================

# CT art. 69 (verbatim, Codificación 2005-017): "Todo trabajador tendrá
# derecho a gozar anualmente de un período ininterrumpido de quince días de
# descanso, incluidos los días no laborables.  Los trabajadores que hubieren
# prestado servicios por MÁS DE CINCO AÑOS en la misma empresa o al mismo
# empleador, tendrán derecho a gozar adicionalmente de un día de vacaciones
# por cada uno de los AÑOS EXCEDENTES [...] Los días de vacaciones
# adicionales por antigüedad no excederán de quince".
#
# Literal reading: the extra day is granted per EXCEEDING year after "más de
# cinco años" — 5 completed years = 15 days (0 extra), the first extra day is
# earned with the 6th completed year (16 days), extra capped at 15 days
# (total max 30).
VACATION_BASE_DAYS = 15.0
VACATION_SENIORITY_AFTER_YEARS = 5
VACATION_MAX_EXTRA_DAYS = 15.0

# CT art. 75: vacation accumulation is limited to 3 periods (years) — days
# accrued more than 3 years back that remain un-enjoyed are "aged" beyond
# the legal accumulation cap.
VACATION_MAX_ACCUMULATION_YEARS = 3
# CT art. 74: the vacation portion the worker could NOT enjoy (outside the
# art. 75 accumulation limit) is paid at termination with a 100% surcharge
# ("con un recargo del cien por ciento") → multiplier 2.
VACATION_AGED_SURCHARGE_MULT = 2.0


def vacaciones_pay(
    monthly_wage, unused_days, perceived_year=None, aged_days=0.0
):
    """Vacation pay per CT art. 71, with the CT art. 74 surcharge.

    The 15-day vacation period = 1/24 of **everything perceived** during
    a complete year (art. 71).  Therefore:

        pay for 15 days = perceived_year / 24
        pay for N days  = perceived_year / 24 × (N / 15)
                        = perceived_year / 360 × N
                        = monthly_wage / 30 × N   (when perceived_year omitted)

    Pass ``perceived_year`` (total perceived during the reference year:
    wages + horas suplementarias/extraordinarias + normal accessory pay)
    to use that legal base; when omitted the monthly wage is used.

    ``aged_days`` (CT art. 74): days aged past the art. 75 accumulation
    limit are paid with a 100% surcharge — they count DOUBLE
    (``VACATION_AGED_SURCHARGE_MULT = 2``) in the payable amount.

    Note: the old formula ``monthly / 24 × days`` overpaid by 25%
    (the 1/24 factor applies to the 15-day PERIOD, not per day).
    """
    if unused_days < 0:
        raise ValueError("Unused vacation days cannot be negative")
    if perceived_year is not None and perceived_year < 0:
        raise ValueError("Perceived income cannot be negative")
    if aged_days < 0 or aged_days > unused_days:
        raise ValueError("aged_days must be between 0 and unused_days")
    fresh_days = float(unused_days) - float(aged_days)
    payable_days = (
        fresh_days + VACATION_AGED_SURCHARGE_MULT * float(aged_days)
    )
    if perceived_year is not None:
        # Art. 71: perceived_year / 24 for 15 days → per-day = /360
        return _money(float(perceived_year) / 360.0 * payable_days)
    # Equivalent: monthly / 30 per day
    return _money(float(monthly_wage) / 30.0 * payable_days)


def vacaciones_seniority_days(
    completed_years,
    seniority_after_years=VACATION_SENIORITY_AFTER_YEARS,
    max_extra_days=VACATION_MAX_EXTRA_DAYS,
):
    """Extra vacation days for seniority — CT art. 69 (single source of truth).

    Art. 69 grants "+1 day for each EXCEEDING year" only to workers with
    MORE than five years of service ("por más de cinco años [...] por cada
    uno de los años excedentes").  Therefore 5 completed years → 0 extra
    days (15 total) and the first extra day is earned with the 6th
    completed year (16 total).  The extra never exceeds 15 days (30 total).

    Shared by :func:`vacaciones_accrued_days`, the liquidación wizard and
    the vacation ledger (``l10n_ec_vacation``) so every accrual applies the
    same boundary.
    """
    extra_years = float(completed_years) - float(seniority_after_years)
    return min(max(extra_years, 0.0), float(max_extra_days))


def vacaciones_accrued_days(
    months_worked,
    completed_years,
    base_days=VACATION_BASE_DAYS,
    seniority_after_years=VACATION_SENIORITY_AFTER_YEARS,
    max_extra_days=VACATION_MAX_EXTRA_DAYS,
):
    """Accrued vacation days at termination.

    * base: ``15 × (months worked ÷ 12)`` (KB_LABOR_TERMINATION §3.3)
    * seniority: +1 day per EXCEEDING year after year 5 (first extra day
      with the 6th completed year), capped at +15 (total never exceeds 30
      days, CT art. 69) — see :func:`vacaciones_seniority_days`.
    """
    months = min(max(0.0, months_worked), 12.0)
    base = base_days * months / 12.0
    extra = vacaciones_seniority_days(
        completed_years, seniority_after_years, max_extra_days
    )
    return min(base + extra, base_days + max_extra_days)


# ===========================================================================
# 7bis. UTILIDADES — individual share cap (CT art. 97.1)
# ===========================================================================

# CT art. 97: 10% of the net profit is distributed among the workers;
# art. 97 (1) limits the INDIVIDUAL share to 24 SBU ("El límite de la
# participación individual no excederá del equivalente a veinticuatro
# salarios básicos unificados del trabajador en general").
UTILIDADES_MAX_SBU = 24.0


def utilidades_individual_cap(sbu, max_sbu_multiple=UTILIDADES_MAX_SBU):
    """Individual cap on the utilidades share: ``24 × SBU`` (CT art. 97.1)."""
    if sbu < 0:
        raise ValueError("SBU cannot be negative")
    if max_sbu_multiple < 0:
        raise ValueError("SBU multiple cannot be negative")
    return _money(float(sbu) * float(max_sbu_multiple))


# ===========================================================================
# 8. SERVICE TIME
# ===========================================================================

def add_months(start_date, months):
    """Calendar-month arithmetic with day-of-month clamping.

    ``add_months(date(2020, 1, 31), 1) == date(2020, 2, 29)`` — the day is
    clamped to the target month's length.  Pure stdlib (no dateutil) so the
    library stays standalone-importable.
    """
    if not start_date:
        raise ValueError("start_date is required")
    months = int(months)
    total = start_date.month - 1 + months
    year = start_date.year + total // 12
    month = total % 12 + 1
    day = min(start_date.day, _monthrange(year, month))
    return date(year, month, day)


def _monthrange(year, month):
    """Number of days in ``year``/``month`` (leap-year aware)."""
    lengths = (
        31, 29 if _is_leap(year) else 28, 31, 30, 31, 30,
        31, 31, 30, 31, 30, 31,
    )
    return lengths[month - 1]


def months_of_service(start_date, end_date):
    """Completed months between two dates (0 when end <= start)."""
    if not start_date or not end_date or end_date <= start_date:
        return 0
    months = (end_date.year - start_date.year) * 12 + (
        end_date.month - start_date.month
    )
    if end_date.day < start_date.day:
        months -= 1
    return max(0, months)


def years_of_service(start_date, end_date):
    """Completed years of service (= completed months // 12)."""
    return months_of_service(start_date, end_date) // 12


# ===========================================================================
# 9. ACCOUNT CODES (chart of accounts lookup)
#
#    The loaded NEC chart (l10n_ec_base/models/template_ec.py) uses 6-digit
#    codes; the dead CSV (data/account.account.template.csv) and
#    docs/CUMPLIMIENTO_REGULATORIO.md §2.2 use dotted variants. Candidates
#    are tried in order AND validated against the account name so a wrong
#    account with the same numeric code can never be picked.
#
#    NOTE: there is NO "30% SRI / 70% IESS" split of the withheld IVA — the
#    "Decreto 745" split does not exist (2026-12 foreign-law sweep); the
#    IVA retenido goes íntegro to the SRI. ``ACCOUNT_CODES`` entries below
#    are used by payroll postings only.
# ===========================================================================

ACCOUNT_CODES = {
    # --- liabilities -----------------------------------------------------
    "iess_aporte_personal": ("2010301", "2.01.04.01", "2.01.06.01"),
    "iess_aporte_patronal": ("2010302", "2.01.04.02", "2.01.06.02"),
    "iess_fondos_reserva": ("2010306", "2.01.06.03", "2.01.04.04"),
    "iess_prestamos": ("2010303", "2.01.04.03"),
    "impuesto_renta": ("2010501", "2.01.03.04"),
    "sueldos_por_pagar": ("2010309", "2.01.05.01"),
    "decimo_13_por_pagar": ("2010304", "2.01.05.02"),
    "decimo_14_por_pagar": ("2010305", "2.01.05.03"),
    # --- assets (deductions of company loans/advances) --------------------
    "otras_cuentas_por_cobrar": ("1020103", "1.01.02.03"),
    # --- expenses ---------------------------------------------------------
    "gasto_sueldos": ("5020101", "5.02.01"),
    "gasto_aporte_patronal": ("5020104", "5.02.02"),
    "gasto_fondos_reserva": ("5020107", "5.02.06"),
    "gasto_decimo_13": ("5020105", "5.02.03"),
    "gasto_decimo_14": ("5020106", "5.02.04"),
}

ACCOUNT_NAME_PATTERNS = {
    "iess_aporte_personal": r"aporte\s+personal",
    "iess_aporte_patronal": r"aporte\s+patronal",
    "iess_fondos_reserva": r"fondos?\s+de\s+reserva",
    "iess_prestamos": r"(ie?ss\s+pr[eé]stamos|pr[eé]stamos?\s+iess)",
    "impuesto_renta": r"impuesto\s+a\s+la\s+renta",
    "sueldos_por_pagar": r"sueldos?\s+por\s+pagar",
    "decimo_13_por_pagar": r"d[eé]cimo\s+tercer\w*\s+.*por\s+pagar",
    "decimo_14_por_pagar": r"d[eé]cimo\s+cuarto\w*\s+.*por\s+pagar",
    "otras_cuentas_por_cobrar": r"otras\s+cuentas\s+por\s+cobrar",
    "gasto_sueldos": r"sueldos\s+y\s+salarios",
    "gasto_aporte_patronal": r"aporte\s+patronal",
    "gasto_fondos_reserva": r"fondos?\s+de\s+reserva",
    "gasto_decimo_13": r"d[eé]cimo\s+tercer",
    "gasto_decimo_14": r"d[eé]cimo\s+cuarto",
}

#: Canonical codes for the IESS "Aporte Personal por Pagar" account — the
#: account payroll posts to and the account the 70% IVA retention destined
#: to the IESS must use as well.
APORTE_PERSONAL_ACCOUNT_CODES = ACCOUNT_CODES["iess_aporte_personal"]


# ===========================================================================
# 10. INCOME TAX WITHHOLDING — cumulative YTD re-projection (M8)
#
#     Res. NAC-DGERCGC25-00000043 (tabla 2026). The monthly retention is
#     NOT the same monthly×12 projection every month: the annual projection
#     must be rebuilt from what has actually been perceived so far
#     (YTD gross / YTD IESS), the cumulative due tax computed and the tax
#     already withheld discounted. Pure function: callables are injected,
#     no Odoo imports.
# ===========================================================================

def income_tax_withholding_ytd(
    current_gross,
    current_iess,
    ytd_gross_before,
    ytd_iess_before,
    ytd_tax_withheld_before,
    months_elapsed,
    annual_tax_fn,
    rebate=0.0,
):
    """Cumulative income-tax withholding for the current payslip (M8).

    1. Annual projection = (YTD perceived incl. current ÷ months_elapsed)
       × 12 (not simply current × 12).
    2. Taxable base = projected gross − projected IESS personal (décimos
       and fondos de reserva are exempt).
    3. Annual due = progressive tax (``annual_tax_fn``) − rebate (family
       loads basket, art. 10 LIR).
    4. Cumulative due = annual × months_elapsed ÷ 12.
    5. Withholding = max(0, cumulative due − already withheld YTD).

    ``annual_tax_fn(taxable_annual_base) -> float`` is injected (wraps the
    ``l10n_ec.tax.table`` progressive brackets in Odoo, or any pure table
    in tests). Returns the amount to withhold this period (>= 0).
    """
    if months_elapsed <= 0:
        raise ValueError("months_elapsed must be positive")
    if months_elapsed > 12:
        months_elapsed = 12
    ytd_gross = float(ytd_gross_before) + float(current_gross)
    ytd_iess = float(ytd_iess_before) + float(current_iess)
    projected_gross = ytd_gross / float(months_elapsed) * 12.0
    projected_iess = ytd_iess / float(months_elapsed) * 12.0
    taxable_base = max(0.0, projected_gross - projected_iess)

    annual_tax = max(0.0, float(annual_tax_fn(taxable_base)) - float(rebate))
    cumulative_due = annual_tax * float(months_elapsed) / 12.0
    withholding = cumulative_due - float(ytd_tax_withheld_before)
    return _money(max(0.0, withholding))


# ===========================================================================
# 11. ECUADORIAN HOLIDAY CALENDAR (M7) — pure fallback for the
#     l10n_ec.holiday model data (data/l10n_ec_holiday_data.xml).
#
#     Catholic Easter (Anonymous Gregorian algorithm) drives the movable
#     holidays: Carnaval (−48/−47 days), Viernes Santo (−2 days), Domingo de
#     Resurrección. Fixed holidays: enero 1, mayo 1, mayo 24 (Battle of
#     Pichincha), agosto 10 (Primer Grito de Independencia), octubre 9
#     (Independencia de Guayaquil), noviembre 2-3 (Día de los Difuntos /
#     Independencia de Cuenca), diciembre 25.
# ===========================================================================

def easter_sunday(year):
    """Date of Easter Sunday (Gregorian computus)."""
    year = int(year)
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = ((h + l - 7 * m + 114) % 31) + 1
    return date(year, month, day)


def ec_holidays(year):
    """Official Ecuadorian national holidays (``date`` objects) for ``year``."""
    year = int(year)
    easter = easter_sunday(year)
    fixed = (
        (1, 1),    # Año Nuevo
        (5, 1),    # Día del Trabajo
        (5, 24),   # Batalla de Pichincha
        (8, 10),   # Primer Grito de Independencia
        (10, 9),   # Independencia de Guayaquil
        (11, 2),   # Día de los Difuntos
        (11, 3),   # Independencia de Cuenca
        (12, 25),  # Navidad
    )
    holidays = {date(year, month, day) for month, day in fixed}
    holidays.add(easter)                       # Domingo de Resurrección
    holidays.add(easter - timedelta(days=2))   # Viernes Santo
    holidays.add(easter - timedelta(days=48))  # Carnaval (lunes)
    holidays.add(easter - timedelta(days=47))  # Carnaval (martes)
    return holidays
