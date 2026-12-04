# -*- coding: utf-8 -*-
"""Pure-python utilidades distribution + SUT row validation.

Stdlib only — no Odoo runtime required. Shared by
``l10n_ec_sut/wizard/sut_report_wizard.py`` and the standalone unit tests.

Legal basis (texts verified 2026-12-04 against vigente.ec consolidations
and the Código del Trabajo published by the TCE/SRI):

* **CT art. 97** — the employer recognises 15% of the *utilidades
  líquidas*: 10% split among all workers proportional to days worked,
  5% proportional to family loads (spouse/conviviente, children < 18,
  disabled children of any age). When NO worker has family loads, the 5%
  is distributed among all workers proportionally to time worked.
* **CT art. 97.1** — the individual share cannot exceed 24 SBU of the
  general unified basic salary; the excess goes to the IESS régimen de
  prestaciones solidarias.
* **CT art. 104** — the calculation takes as base the income-tax
  declarations/determinations: the distribution base is the profit AFTER
  the income-tax provision (not pre-tax).
* **CT art. 105** — individual shares are paid within 15 days counted
  from the liquidación, which must be made by March 31 of each year.
* **CT art. 106 (final paragraph)** — unclaimed amounts must be
  deposited with the Ministry of Labor within 30 days after the payment
  deadline, under penalty of double surcharge.
* **Acuerdo MDT-2023-140, art. 16** ("Del 5% de las utilidades") — the
  family-load accreditation window runs until March 31.
* **Acuerdo MDT-2020-079** — procedure/registration (Salarios en Línea).
"""
from datetime import date, timedelta

# -------------------------------------------------------------------------
# Identification validation (cédula mod-10 / RUC mod-11) — SUT rows must
# carry valid employer/worker registry identifiers.
# -------------------------------------------------------------------------

def _only_digits(value):
    return "".join(ch for ch in (value or "") if ch.isdigit())


def is_cedula(value):
    """Ecuadorian natural-person ID: 10 digits, mod-10 check digit."""
    digits = _only_digits(value)
    if len(digits) != 10:
        return False
    province = int(digits[:2])
    if province < 1 or province > 24:
        return False
    if int(digits[2]) >= 6:  # third digit < 6 for natural persons
        return False
    coefficients = (2, 1, 2, 1, 2, 1, 2, 1, 2)
    total = 0
    for digit, coeff in zip(digits[:9], coefficients):
        product = int(digit) * coeff
        if product > 9:
            product -= 9
        total += product
    check = (10 - total % 10) % 10
    return check == int(digits[9])


def is_ruc(value):
    """Ecuadorian taxpayer ID (RUC): 13 digits, mod-11 check digit.

    * Natural person: 10-digit cédula + "001".
    * Legal entity (third digit 9): mod-11 weights 4,3,2,7,6,5,4,3,2.
    * Public sector (third digit 6): mod-11 weights 3,2,7,6,5,4,3,2 and
      final segment 001.
    """
    digits = _only_digits(value)
    if len(digits) != 13:
        return False
    if digits.endswith("001") and int(digits[2]) < 6:
        return is_cedula(digits[:10])
    third = int(digits[2])
    if third == 9:
        weights = (4, 3, 2, 7, 6, 5, 4, 3, 2)
        body, check_digit = digits[:9], int(digits[9])
    elif third == 6:
        if not digits.endswith("001"):
            return False
        weights = (3, 2, 7, 6, 5, 4, 3, 2)
        body, check_digit = digits[:8], int(digits[8])
    else:
        return False
    total = sum(int(d) * w for d, w in zip(body, weights))
    check = 11 - total % 11
    if check == 10:
        check = 0
    elif check == 11:
        check = 1
    return check == check_digit


def validate_identification(value):
    """Return 'cedula', 'ruc' or None for an invalid identifier."""
    if is_cedula(value):
        return "cedula"
    if is_ruc(value):
        return "ruc"
    return None


# -------------------------------------------------------------------------
# Utilidades distribution (CT arts. 97, 97.1, 104)
# -------------------------------------------------------------------------

SBU_2026 = 482.0
INDIVIDUAL_CAP_SBU = 24  # CT art. 97.1


def distributable_profit(profit_before_tax, income_tax):
    """15% of the AFTER-tax profit (CT arts. 97 + 104)."""
    if profit_before_tax < 0 or income_tax < 0:
        raise ValueError("profit and income tax must be non-negative")
    liquid = max(0.0, float(profit_before_tax) - float(income_tax))
    return liquid * 0.15


def build_distribution(workers, profit_before_tax, income_tax, sbu=SBU_2026):
    """Compute the art. 97 distribution with art. 97.1 cap handling.

    ``workers``: iterable of dicts ``{identification, name, days, cargas}``.
    Returns a dict with ``rows`` (one per worker, capped amounts),
    ``totals``, ``redistributed_5pct`` (True when nobody has family
    loads), ``excess_to_iess`` (art. 97.1 excess) and ``warnings``.

    Conservation invariant: sum(worker totals) + excess_to_iess equals
    the distributable 15%.
    """
    workers = [dict(w) for w in workers]
    for worker in workers:
        worker.setdefault("identification", "")
        worker.setdefault("name", "")
        worker["days"] = float(worker.get("days") or 0.0)
        worker["cargas"] = float(worker.get("cargas") or 0.0)

    distributable = distributable_profit(profit_before_tax, income_tax)
    equal_portion = distributable * (10.0 / 15.0)  # 10% of the liquid profit
    cargas_portion = distributable * (5.0 / 15.0)  # 5% of the liquid profit

    total_days = sum(w["days"] for w in workers)
    total_days_cargas = sum(w["days"] * w["cargas"] for w in workers)
    redistributed = total_days_cargas <= 0

    cap = INDIVIDUAL_CAP_SBU * float(sbu)  # CT art. 97.1: 24 SBU
    excess_to_iess = 0.0
    rows = []
    for worker in workers:
        if total_days > 0:
            utilidad_10 = (worker["days"] / total_days) * equal_portion
        else:
            utilidad_10 = 0.0

        if redistributed:
            # CT art. 97: with no family loads anywhere, the 5% is split
            # among ALL workers proportionally to time worked.
            utilidad_5 = (
                (worker["days"] / total_days) * cargas_portion
                if total_days > 0
                else 0.0
            )
        else:
            factor = worker["days"] * worker["cargas"]
            utilidad_5 = (factor / total_days_cargas) * cargas_portion if factor else 0.0

        total = utilidad_10 + utilidad_5
        capped = min(total, cap)
        excess = total - capped
        excess_to_iess += excess
        rows.append(
            {
                "identification": worker["identification"],
                "name": worker["name"],
                "days": worker["days"],
                "cargas": worker["cargas"],
                "utilidad_10": utilidad_10,
                "utilidad_5": utilidad_5,
                "total": total,
                "capped_total": capped,
                "excess": excess,
            }
        )

    warnings = []
    if redistributed and workers:
        warnings.append(
            "ART. 97 CT: ninguna persona trabajadora tiene cargas familiares "
            "acreditadas; el 5% se redistribuyó entre todas las personas "
            "trabajadoras en proporción al tiempo trabajado."
        )
    if excess_to_iess > 0:
        warnings.append(
            "ART. 97.1 CT: se aplicó el tope individual de 24 SBU "
            "(USD %.2f). El excedente de USD %.2f se destina al IESS, "
            "régimen de prestaciones solidarias." % (cap, excess_to_iess)
        )

    return {
        "profit_before_tax": float(profit_before_tax),
        "income_tax": float(income_tax),
        "liquid_profit": max(0.0, float(profit_before_tax) - float(income_tax)),
        "distributable": distributable,
        "equal_portion": equal_portion,
        "cargas_portion": cargas_portion,
        "cap_per_worker": cap,
        "redistributed_5pct": redistributed,
        "excess_to_iess": excess_to_iess,
        "rows": rows,
        "warnings": warnings,
    }


# -------------------------------------------------------------------------
# Deadlines (CT arts. 105 / 106 + SUT filing)
# -------------------------------------------------------------------------

def utilidades_deadlines(fiscal_year):
    """Key dates for the utilidades of ``fiscal_year`` (CT arts. 105-106)."""
    fiscal_year = int(fiscal_year)
    liquidation_limit = date(fiscal_year + 1, 3, 31)  # art. 105
    payment_deadline = liquidation_limit + timedelta(days=15)  # art. 105
    deposit_deadline = payment_deadline + timedelta(days=30)  # art. 106
    return {
        "liquidation_limit": liquidation_limit,
        "payment_deadline": payment_deadline,
        "deposit_deadline": deposit_deadline,
        "filing_limit": date(fiscal_year + 1, 4, 15),
    }


def check_utilidades_dates(fiscal_year, liquidation_date=None, filing_date=None):
    """Return a list of legal-date violations (empty = compliant).

    - Liquidación must be made by March 31 (CT art. 105).
    - Registration/filing (Salarios en Línea) must be made by April 15.
    """
    deadlines = utilidades_deadlines(fiscal_year)
    violations = []
    if liquidation_date and liquidation_date > deadlines["liquidation_limit"]:
        violations.append(
            "Liquidación de utilidades fuera de plazo: %s (art. 105 CT — "
            "debe realizarse hasta el %s)."
            % (liquidation_date, deadlines["liquidation_limit"])
        )
    if filing_date and filing_date > deadlines["filing_limit"]:
        violations.append(
            "Registro/declaración en Salarios en Línea fuera de plazo: %s "
            "(fecha límite %s; arts. 628-629 CT sancionan la legalización "
            "fuera del cronograma)."
            % (filing_date, deadlines["filing_limit"])
        )
    return violations


def exclusion_warning(worker_count, years_operation):
    """Art. 98 CT exclusion check (small company / short operation).

    Returns a warning string or None. The exclusion threshold cited by
    the legal audit 2026 (<= 3 permanent workers AND < 2 years of
    operation) is reported as a *warning*, not enforced silently: the
    consolidated text of art. 98 CT in force at 2026-12-04 (reform in
    force since 2026-04-09) regulates the exclusion for sobresueldos, so
    the size/age exclusion must be confirmed with the Dirección Regional
    del Trabajo before relying on it.
    """
    if worker_count is None or years_operation is None:
        return None
    if worker_count <= 0 or years_operation < 0:
        raise ValueError("worker_count must be > 0 and years_operation >= 0")
    if worker_count <= 3 and years_operation < 2:
        return (
            "ART. 98 CT (citado en la auditoría legal 2026): empresa con %d "
            "persona(s) trabajadora(s) y %.1f año(s) de funcionamiento — "
            "podría estar exonerada del reparto de utilidades. Verifique el "
            "sustento vigente con la Dirección Regional del Trabajo antes de "
            "omitir el reparto (el texto consolidado del art. 98 al 04-dic-2026 "
            "regula la exclusión por sobresueldos)."
            % (worker_count, years_operation)
        )
    return None


# -------------------------------------------------------------------------
# Row validation for the generated extracts
# -------------------------------------------------------------------------

def validate_report_rows(rows):
    """Validate extract rows: identification mod-10/mod-11 + amounts.

    ``rows``: iterable of dicts with ``identification`` and ``amounts``
    (iterable of floats). Returns the list of human-readable errors.
    No row is ever silently dropped.
    """
    errors = []
    for index, row in enumerate(rows, start=1):
        ident = row.get("identification") or ""
        kind = validate_identification(ident)
        if kind is None:
            errors.append(
                "Fila %d: identificación %r inválida (cédula mod-10 / RUC "
                "mod-11 no verifican)." % (index, ident)
            )
        for amount in row.get("amounts", ()):
            if amount is None or amount < 0:
                errors.append(
                    "Fila %d (%s): monto negativo o vacío: %r."
                    % (index, ident, amount)
                )
    return errors


REPORT_DISCLAIMER = (
    "EXTRACTO INTERNO — SIN FORMATO OFICIAL MDT VIGENTE. El Ministerio del "
    "Trabajo no publica un layout/columnario oficial para este reporte; "
    "esta planilla es un extracto de cumplimiento para carga manual en "
    "Salarios en Línea (trámite MT-044-03-10)."
)
