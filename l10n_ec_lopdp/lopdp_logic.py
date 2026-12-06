# -*- coding: utf-8 -*-
"""Lógica pura LOPDP — Ley Orgánica de Protección de Datos Personales
(LOPDP, R.O. 459 de 26-V-2021).

Módulo 100% stdlib, sin runtime de Odoo: es la ÚNICA implementación de la
aritmética y del ciclo de vida del consentimiento LOPDP.  Los modelos Odoo de
``l10n_ec_lopdp`` importan estas funciones y la suite standalone
``tests/unit/test_lopdp_standalone.py`` las ejercita directamente, de modo que
la matemática de la ley tiene una sola fuente de verdad.

Referencias legales:
* Arts. 8-9 — consentimiento: libre, informado, específico, inequívoco y
  revocable; el responsable del tratamiento debe poder demostrar que el
  titular lo otorgó (evidencia de obtención).
* Arts. 15-18 — derechos ARCO: acceso, rectificación, cancelación y
  oposición.
* Art. 32 — plazo de atención de solicitudes: quince (15) días contados desde
  la recepción de la solicitud.
* Arts. 45-46 — retención: los datos personales se conservan mientras dure la
  finalidad del tratamiento y, como máximo, siete (7) años desde la última
  actividad del titular.
"""
import ipaddress
from datetime import date, datetime, timedelta

# Art. 32: plazo legal (máximo) de atención de una solicitud ARCO, en días
# contados desde su recepción.
LOPDP_ARCO_DEADLINE_DAYS = 15

# Arts. 45-46: retención máxima de datos personales, en años, contados desde
# la última actividad del titular.
LOPDP_RETENTION_YEARS = 7

# Art. 8: el consentimiento se otorga de forma específica para cada
# finalidad del tratamiento.
CONSENT_PURPOSES = ("marketing", "analytics", "third_party", "employment", "other")

# Arts. 15-18: derechos ARCO.
ARCO_REQUEST_TYPES = ("access", "rectification", "cancellation", "opposition")

# Ciclo de vida de una solicitud ARCO.
ARCO_STATUSES = ("draft", "in_progress", "completed", "rejected")

# Estados derivados del consentimiento de un titular.
CONSENT_STATUSES = ("granted", "revoked", "none")


def arco_deadline(requested_date, days=LOPDP_ARCO_DEADLINE_DAYS):
    """Fecha límite de respuesta a una solicitud ARCO (art. 32).

    ``deadline = recepción + días``.  El plazo legal es de 15 días
    (``LOPDP_ARCO_DEADLINE_DAYS``); un plazo interno solo puede ser más
    estricto (1..15 días), nunca mayor que el máximo legal.

    :param requested_date: fecha/hora de recepción (``date``/``datetime``)
        o ``None`` si aún no fue recibida (resultado ``None``).
    :param days: plazo en días (por defecto el legal).
    """
    if not 1 <= days <= LOPDP_ARCO_DEADLINE_DAYS:
        raise ValueError(
            "arco_deadline: el plazo debe estar entre 1 y %d días (art. 32)"
            % LOPDP_ARCO_DEADLINE_DAYS
        )
    if requested_date is None:
        return None
    return requested_date + timedelta(days=days)


def add_years(when, years):
    """Suma ``years`` años calendario conservando la hora del día.

    El 29 de febrero en un año no bisiesto se ajusta al último día válido
    del mes (28 de febrero).
    """
    if years < 0:
        raise ValueError("add_years: years no puede ser negativo")
    try:
        return when.replace(year=when.year + years)
    except ValueError:
        # 29-feb hacia un año no bisiesto: cierre de febrero.
        return when.replace(year=when.year + years, month=2, day=28)


def data_retention_date(last_activity, years=LOPDP_RETENTION_YEARS):
    """Fecha de retención máxima de los datos de un titular (arts. 45-46).

    ``retención = última actividad + años``; por defecto 7 años
    (``LOPDP_RETENTION_YEARS``).  Conserva el tipo de ``last_activity``
    (``date`` → ``date``, ``datetime`` → ``datetime``); ``None`` → ``None``.
    """
    if last_activity is None:
        return None
    return add_years(last_activity, years)


def apply_consent_action(state, action, now):
    """Ciclo de vida del consentimiento (arts. 8-9): otorgar → revocar.

    :param state: mapping con las claves ``granted`` (bool), ``granted_date``
        y ``revoked_date`` (``datetime`` o ``None``).
    :param action: ``'grant'`` (otorgar/re-otorgar) o ``'revoke'`` (revocar).
    :param now: instante del evento (``datetime``).
    :returns: dict nuevo con el estado resultante
        (``granted``, ``granted_date``, ``revoked_date``).

    Transiciones:
    * ``grant`` sobre consentimiento no vigente → vigente:
      ``granted_date = now`` y ``revoked_date = None``.  Re-otorgar tras una
      revocatoria es un consentimiento nuevo, con nueva fecha.
    * ``grant`` sobre consentimiento ya vigente → idempotente: se conserva la
      fecha original (evidencia del otorgamiento, art. 9).
    * ``revoke`` sobre consentimiento vigente → revocado:
      ``revoked_date = now`` y ``granted_date`` se conserva como evidencia
      histórica.
    * ``revoke`` sobre consentimiento ya revocado → idempotente; sobre un
      consentimiento nunca otorgado registra la revocatoria con fecha
      ``now``.
    """
    if action not in ("grant", "revoke"):
        raise ValueError(
            "apply_consent_action: acción desconocida %r (use 'grant' o 'revoke')"
            % (action,)
        )
    granted = bool(state.get("granted"))
    granted_date = state.get("granted_date")
    revoked_date = state.get("revoked_date")
    if action == "grant":
        if granted and not revoked_date:
            # Ya vigente: idempotente, conserva la fecha del otorgamiento.
            return {
                "granted": True,
                "granted_date": granted_date,
                "revoked_date": None,
            }
        return {"granted": True, "granted_date": now, "revoked_date": None}
    # revoke
    if revoked_date:
        # Ya revocado: idempotente, conserva la fecha de la revocatoria.
        return {
            "granted": False,
            "granted_date": granted_date,
            "revoked_date": revoked_date,
        }
    return {"granted": False, "granted_date": granted_date, "revoked_date": now}


def consent_status(consents):
    """Estado del consentimiento de un titular, derivado de sus registros.

    :param consents: iterable de pares ``(granted, revoked_date)`` o de
        objetos con esos atributos.
    :returns:

    * ``'granted'``: existe al menos un consentimiento vigente (otorgado y no
      revocado) para alguna finalidad;
    * ``'revoked'``: hay registros de consentimiento pero ninguno vigente
      (revocados o denegados);
    * ``'none'``: el titular no tiene registros de consentimiento.
    """
    entries = []
    for item in consents:
        if isinstance(item, (tuple, list)):
            granted, revoked_date = item
        else:
            granted, revoked_date = item.granted, item.revoked_date
        entries.append((bool(granted), revoked_date))
    if not entries:
        return "none"
    if any(granted and not revoked_date for granted, revoked_date in entries):
        return "granted"
    return "revoked"


def is_valid_ip(value):
    """True si ``value`` es una dirección IPv4/IPv6 válida.

    La IP de origen forma parte de la evidencia de obtención del
    consentimiento (art. 9).
    """
    if not value:
        return False
    try:
        ipaddress.ip_address(value)
    except ValueError:
        return False
    return True


__all__ = [
    "LOPDP_ARCO_DEADLINE_DAYS",
    "LOPDP_RETENTION_YEARS",
    "CONSENT_PURPOSES",
    "ARCO_REQUEST_TYPES",
    "ARCO_STATUSES",
    "CONSENT_STATUSES",
    "arco_deadline",
    "add_years",
    "data_retention_date",
    "apply_consent_action",
    "consent_status",
    "is_valid_ip",
]
