# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
#
# Copyright 2026 Somatech.dev
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
"""
Legal rules for POS — Ecuadorian consumer law + SRI comprobantes.

PURE PYTHON (no Odoo imports in the rule functions).  Mirrors
mcp_server/rules.py so the POS enforces the same legal gates without a
cross-module import.  Keep both files in sync — tests in tests/unit/
validate the parity.

Regulatory basis (verified 2026):
  * Reglamento de Comprobantes de Venta (D.E. 430):
      Art. 15 — NC solo para anular operaciones, aceptar devoluciones,
                conceder descuentos o bonificaciones.
      Art. 16 — ND solo para intereses de mora, recuperar costos/gastos,
                cobro de tributos/recargos.
      Art. 25 — 9 requisitos de llenado para NC y ND.
  * Res. NAC-DGERCGC25-00000014 + NAC-DGERCGC25-00000017:
      CF facturas: NO anulables, NO NC (ene-2026).
      NC/ND anulables solo con aceptación receptor (5 días hábiles).
      Plazo 12 meses para NC ELIMINADO (ago-2025).
      Comercial negociable negociada: NO NC/ND.
      Comprobante que sustenta devolución de impuestos: NO NC.
  * Ley Orgánica de Defensa del Consumidor (Ley 21):
      Art. 11 — garantía obligatoria bienes duraderos.
      Art. 20 — vicios ocultos → rescisión/reposición/reducción precio.
      Art. 22 — reparación defectuosa: 90 días reclamo, 30 días reposición.
      Art. 31 — prescripción 12 meses (o garantía si es mayor).
      Art. 45 — derecho devolución/cambio 15 días (mismo estado).
      Art. 71 — reparación → reposición → devolución en 30 días.
"""
import datetime

CF_RUC = "9999999999999"
CONSUMER_RETURN_WINDOW_DAYS = 15
CONSUMER_WARRANTY_CLAIM_DAYS = 90
CONSUMER_REPAIR_MAX_DAYS = 30
CONSUMER_PRESCRIPTION_MONTHS = 12

NC_LEGAL_REASONS = {
    "annulment": "Anulación de operación",
    "return": "Aceptación de devolución",
    "discount": "Descuento o bonificación",
}

ND_LEGAL_REASONS = {
    "late_interest": "Cobro de intereses de mora",
    "cost_recovery": "Recuperación de costos y gastos",
    "tax_charge": "Cobro de tributos o recargos",
}

NC_ND_REQUIRED_FIELDS = [
    "buyer_name",
    "buyer_identification",
    "modified_doc",
    "reason",
    "modified_value",
    "ice_amount",
    "vat_amount",
    "total_amount",
    "emission_date",
]


def _is_cf(vat):
    if not vat:
        return False
    return str(vat).replace("-", "").replace(" ", "") == CF_RUC


def credit_note_ok(doc_type, issued_date, nc_reason, partner_vat=None,
                   is_negotiated=False, sustains_tax_refund=False,
                   today=None):
    """Validate nota de crédito legality (RCV Art. 15 + Res. 25-00000017)."""
    if nc_reason not in NC_LEGAL_REASONS:
        return {
            "allowed": False,
            "nc_legal_reason": None,
            "reason": (
                "El motivo '%s' no es válido para nota de crédito. "
                "Solo se permiten 3 casos (Reglamento de Comprobantes de "
                "Venta, Art. 15): (a) anular operación, (b) aceptar "
                "devolución, (c) conceder descuento o bonificación."
                % nc_reason),
        }
    if doc_type == "consumidor_final" or _is_cf(partner_vat):
        return {
            "allowed": False,
            "nc_legal_reason": None,
            "reason": (
                "Las facturas a consumidor final NO admiten nota de crédito "
                "(Res. NAC-DGERCGC25-00000017, vigente 01-ene-2026)."),
        }
    if is_negotiated:
        return {
            "allowed": False,
            "nc_legal_reason": None,
            "reason": (
                "Las facturas comerciales negociables negociadas NO admiten "
                "nota de crédito (RCV Art. 15)."),
        }
    if sustains_tax_refund:
        return {
            "allowed": False,
            "nc_legal_reason": None,
            "reason": (
                "Los comprobantes que sustentan devolución de impuestos NO "
                "admiten nota de crédito (Res. NAC-DGERCGC25-00000014)."),
        }
    return {
        "allowed": True,
        "nc_legal_reason": NC_LEGAL_REASONS[nc_reason],
        "reason": None,
    }


def debit_note_ok(doc_type, nd_reason, partner_vat=None,
                  is_negotiated=False):
    """Validate nota de débito legality (RCV Art. 16)."""
    if nd_reason not in ND_LEGAL_REASONS:
        return {
            "allowed": False,
            "nd_legal_reason": None,
            "reason": (
                "El motivo '%s' no es válido para nota de débito. "
                "Solo se permiten 3 casos (RCV Art. 16): (a) intereses de "
                "mora, (b) recuperar costos y gastos, (c) cobro de "
                "tributos o recargos." % nd_reason),
        }
    if doc_type == "consumidor_final" or _is_cf(partner_vat):
        return {
            "allowed": False,
            "nd_legal_reason": None,
            "reason": "CF facturas no admiten nota de débito.",
        }
    if is_negotiated:
        return {
            "allowed": False,
            "nd_legal_reason": None,
            "reason": (
                "Facturas comerciales negociables negociadas no admiten "
                "nota de débito (RCV Art. 16)."),
        }
    return {
        "allowed": True,
        "nd_legal_reason": ND_LEGAL_REASONS[nd_reason],
        "reason": None,
    }


def validate_nc_nd_fields(fields_dict):
    """Validate the 9 required fields of RCV Art. 25 for NC/ND."""
    missing = [
        f for f in NC_ND_REQUIRED_FIELDS
        if not fields_dict.get(f) and fields_dict.get(f) != 0.0
    ]
    return {"valid": not missing, "missing": missing}


def consumer_return_ok(purchase_date, return_date=None, product_state="same",
                       product_type="general"):
    """Ley 21 Art. 45: consumer return/exchange right (15 days)."""
    return_date = return_date or datetime.date.today()
    if isinstance(purchase_date, str):
        purchase_date = _parse(purchase_date)
    if isinstance(return_date, str):
        return_date = _parse(return_date)
    if purchase_date is None:
        return {"allowed": False, "reason": "fecha de compra no válida"}
    deadline = purchase_date + datetime.timedelta(
        days=CONSUMER_RETURN_WINDOW_DAYS
    )
    days_elapsed = (return_date - purchase_date).days
    if return_date > deadline:
        return {
            "allowed": False, "days_elapsed": days_elapsed,
            "deadline": deadline.isoformat(),
            "reason": (
                "Fuera del plazo de devolución de %d días (Ley 21, Art. 45). "
                "Pasaron %d días. Límite: %s."
                % (CONSUMER_RETURN_WINDOW_DAYS, days_elapsed,
                   deadline.isoformat())),
        }
    if product_state != "same":
        return {
            "allowed": False, "days_elapsed": days_elapsed,
            "deadline": deadline.isoformat(),
            "reason": (
                "El bien debe estar en el mismo estado en que se recibió "
                "(Ley 21, Art. 45)."),
        }
    if product_type == "perishable":
        return {
            "allowed": False, "days_elapsed": days_elapsed,
            "deadline": deadline.isoformat(),
            "reason": (
                "Bienes perecederos no admiten devolución por naturaleza "
                "(Ley 21, Art. 45)."),
        }
    return {
        "allowed": True, "days_elapsed": days_elapsed,
        "deadline": deadline.isoformat(), "reason": None,
    }


def warranty_claim_ok(purchase_date, claim_date=None, warranty_months=None):
    """Ley 21 Art. 11/22/31: warranty claim validity."""
    claim_date = claim_date or datetime.date.today()
    if isinstance(purchase_date, str):
        purchase_date = _parse(purchase_date)
    if isinstance(claim_date, str):
        claim_date = _parse(claim_date)
    if purchase_date is None:
        return {"allowed": False, "reason": "fecha de compra no válida"}
    # Ley 21 Art. 31: CALENDAR months from receipt (not 30-day blocks).
    prescription = _add_months(purchase_date, CONSUMER_PRESCRIPTION_MONTHS)
    warranty_deadline = None
    if warranty_months:
        warranty_deadline = _add_months(purchase_date, warranty_months)
    effective = max(prescription, warranty_deadline or prescription)
    if claim_date > effective:
        return {
            "allowed": False,
            "prescription_deadline": prescription.isoformat(),
            "warranty_deadline": (
                warranty_deadline.isoformat() if warranty_deadline else None),
            "reason": (
                "Acción prescrita (Ley 21, Art. 31): %d meses. Límite: %s."
                % (CONSUMER_PRESCRIPTION_MONTHS, effective.isoformat())),
        }
    return {
        "allowed": True,
        "prescription_deadline": prescription.isoformat(),
        "warranty_deadline": (
            warranty_deadline.isoformat() if warranty_deadline else None),
        "reason": None,
    }


def repair_replacement_ok(repair_date, claim_date=None):
    """Ley 21 Art. 22: defective repair → re-repair/replacement in 90 days."""
    claim_date = claim_date or datetime.date.today()
    if isinstance(repair_date, str):
        repair_date = _parse(repair_date)
    if isinstance(claim_date, str):
        claim_date = _parse(claim_date)
    if repair_date is None:
        return {"allowed": False, "reason": "fecha de reparación no válida"}
    deadline = repair_date + datetime.timedelta(
        days=CONSUMER_WARRANTY_CLAIM_DAYS
    )
    days_elapsed = (claim_date - repair_date).days
    if claim_date > deadline:
        return {
            "allowed": False, "days_elapsed": days_elapsed,
            "deadline": deadline.isoformat(),
            "reason": (
                "Fuera del plazo de %d días (Ley 21, Art. 22). Pasaron %d."
                % (CONSUMER_WARRANTY_CLAIM_DAYS, days_elapsed)),
        }
    return {
        "allowed": True, "days_elapsed": days_elapsed,
        "deadline": deadline.isoformat(),
        "replacement_max_days": CONSUMER_REPAIR_MAX_DAYS,
        "reason": None,
    }


def _parse(value):
    if not value:
        return None
    try:
        return datetime.datetime.strptime(str(value)[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def _add_months(start, months):
    """Return the date `months` calendar months after `start`.

    Clamped to month-end when the target month is shorter.  Ley 21 Art. 31
    deadlines are CALENDAR months — never 30-day blocks (12×30 = 360 days
    would wrongly expire a claim early).
    """
    year = start.year + (start.month - 1 + months) // 12
    month = (start.month - 1 + months) % 12 + 1
    day = start.day
    while True:
        try:
            return datetime.date(year, month, day)
        except ValueError:
            day -= 1
