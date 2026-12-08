# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
#
# Copyright 2026 Somatech.dev
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
"""Transactional outbox contract — pure Python (no Odoo imports).

Single source of truth for the ``l10n_ec.txn.outbox`` scale layer: every
high-volume write becomes a fast, idempotent, append-only ``enqueue`` that
is executed asynchronously by the worker (``cron_process_outbox``).

This module is pure Python so the Odoo model (``l10n_ec.txn.outbox``), the
handlers registry (``outbox_handlers``) and the MCP tools all validate
against the same frozen lists — the same shared-code pattern used for LAB
analyte codes (``l10n_ec_agro/lab_codes.py``) and crop codes.

Batch payload shape (frozen): the payload of a batch wrapper type is a
JSON **list** of item payloads, e.g.::

    validate_payload("record_trace_events",
                     [{"stage": "harvest", "event_date": "2026-06-15"}])

Each item is validated against its single-item type (see
``BATCH_ITEM_TYPES``) and errors report the item index.  For batch types
the ``TXN_TYPES`` entry is therefore empty: the wrapper payload is a list
and carries no keys of its own.

Contract rules (frozen 2026-12-08):
  * keys are exact — unknown keys are rejected loudly (never ignored);
  * required keys must carry a real value (``None`` / empty string is a
    missing value; ``0`` is a valid number);
  * idempotency keys are opaque caller strings: validated, never trimmed
    or rewritten ("never silently trim/guess");
  * NEW txn types / payload keys: propose first, agree with the peer
    before adding — same rule as crop codes, stage keys and LAB analytes.
"""
import json
import re

# --- Frozen txn types (v1 exactly these 5) --------------------------------
#: type key -> required payload keys.  Batch wrappers map to ``[]``: their
#: payload is a JSON list of item payloads (see ``BATCH_ITEM_TYPES``).
TXN_TYPES = {
    "register_trace_event": ["stage", "event_date"],
    "record_trace_events": [],
    "record_lab_analysis": ["analyte", "value", "analysis_date"],
    "record_lab_analyses": [],
    "register_production_lot": ["name"],
}

#: type key -> optional payload keys (everything else is "unknown").
TXN_OPTIONAL_KEYS = {
    "register_trace_event": [
        "lot_id", "lot_name", "qty", "partner_vat", "comprobante", "notes",
    ],
    "record_trace_events": [],
    "record_lab_analysis": [
        "lot_id", "lot_name", "unit", "limit", "loq", "panel",
        "lab_name", "lab_accreditation", "coa_ref",
    ],
    "record_lab_analyses": [],
    "register_production_lot": [
        "product_id", "product_name", "crop_code", "variety", "qty",
    ],
}

#: batch wrapper type -> single-item type whose keys validate each item.
BATCH_ITEM_TYPES = {
    "record_trace_events": "register_trace_event",
    "record_lab_analyses": "record_lab_analysis",
}

# --- Idempotency keys ------------------------------------------------------
#: Idempotency key: opaque caller string, unique per company.
IDEM_KEY_PATTERN = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")

# --- Frozen limits and retry policy ---------------------------------------
#: Max size of the serialized payload (JSON, UTF-8).
PAYLOAD_MAX_BYTES = 65536
#: Max items in a batch payload.
BATCH_MAX_ITEMS = 200
#: Attempts before a row is declared dead.
MAX_ATTEMPTS = 5
#: Base backoff: delay = BACKOFF_BASE_SECONDS * 2 ** (attempts - 1).
BACKOFF_BASE_SECONDS = 60
#: Rows claimed per worker run.
WORKER_BATCH = 20
#: ``processing`` rows untouched for this long are reclaimed to ``pending``
#: (crash safety: the worker died between claiming and finishing).
STALE_PROCESSING_MINUTES = 10

# --- Frozen states ---------------------------------------------------------
#: state key -> label.
STATES = {
    "pending": "Pendiente",
    "processing": "Procesando",
    "done": "Finalizado",
    "dead": "Muerto (reintentos agotados)",
}


def validate_idem_key(key):
    """Validate an idempotency key against :data:`IDEM_KEY_PATTERN`.

    Raises ``ValueError`` with a clear message (Spanish — user-facing style
    of the repo).  The key is NEVER trimmed or rewritten: a wrong key is a
    caller bug and must surface as one.
    """
    if not isinstance(key, str):
        raise ValueError(
            "idem_key inválida: debe ser una cadena (recibido %s)"
            % type(key).__name__
        )
    if not key:
        raise ValueError("idem_key inválida: vacía")
    if len(key) > 128:
        raise ValueError(
            "idem_key inválida: %d caracteres (máximo 128)" % len(key)
        )
    if not IDEM_KEY_PATTERN.match(key):
        raise ValueError(
            "idem_key inválida: solo se permiten letras, dígitos y los "
            "caracteres . _ : - (sin espacios ni otros símbolos)"
        )
    return key


def backoff_seconds(attempts):
    """Backoff delay for the next retry: ``BASE * 2 ** (attempts - 1)``.

    ``attempts`` is the row's attempt count AFTER the failure was recorded
    (first failure -> attempts=1 -> 60 s, then 120 s, 240 s, ...).
    """
    if attempts < 1:
        raise ValueError("attempts debe ser >= 1 (recibido %s)" % attempts)
    return BACKOFF_BASE_SECONDS * 2 ** (attempts - 1)


def payload_bytes(payload):
    """Canonical serialized size (UTF-8 bytes) used for PAYLOAD_MAX_BYTES."""
    return len(json.dumps(payload, ensure_ascii=False).encode("utf-8"))


def _check_mapping_keys(txn_type, payload, where):
    """Validate one payload mapping; return a list of error strings."""
    errors = []
    required = TXN_TYPES[txn_type]
    optional = TXN_OPTIONAL_KEYS[txn_type]
    allowed = set(required) | set(optional)
    if not isinstance(payload, dict):
        errors.append(
            "%s: el payload debe ser un objeto JSON con las claves %s"
            % (where, sorted(allowed))
        )
        return errors
    missing = [
        key for key in required
        if key not in payload
        or payload[key] is None
        or (isinstance(payload[key], str) and not payload[key].strip())
    ]
    unknown = sorted(set(payload) - allowed)
    if missing:
        errors.append(
            "%s: faltan claves requeridas: %s" % (where, sorted(missing))
        )
    if unknown:
        errors.append(
            "%s: claves desconocidas: %s (permitidas: %s)"
            % (where, unknown, sorted(allowed))
        )
    return errors


def validate_payload(txn_type, payload):
    """Validate ``payload`` for ``txn_type``; raise ``ValueError`` on any problem.

    * unknown ``txn_type`` -> ``ValueError`` listing the known types;
    * single-item types: payload must be a JSON object; ALL missing and
      unknown keys are listed in one honest error (never a partial guess);
    * batch types: payload must be a JSON list of 1..BATCH_MAX_ITEMS item
      payloads; each item is validated against its single-item type and
      errors report the item index;
    * every payload is bounded by PAYLOAD_MAX_BYTES (canonical JSON).
    """
    if txn_type not in TXN_TYPES:
        raise ValueError(
            "tipo de transacción desconocido: %r (conocidos: %s)"
            % (txn_type, sorted(TXN_TYPES))
        )
    if txn_type in BATCH_ITEM_TYPES:
        if not isinstance(payload, list):
            raise ValueError(
                "%s: el payload debe ser una lista JSON de payloads de %s"
                % (txn_type, BATCH_ITEM_TYPES[txn_type])
            )
        if not payload:
            raise ValueError(
                "%s: batch vacío (mínimo 1 elemento, máximo %d)"
                % (txn_type, BATCH_MAX_ITEMS)
            )
        if len(payload) > BATCH_MAX_ITEMS:
            raise ValueError(
                "%s: %d elementos superan BATCH_MAX_ITEMS (%d)"
                % (txn_type, len(payload), BATCH_MAX_ITEMS)
            )
        item_type = BATCH_ITEM_TYPES[txn_type]
        errors = []
        for index, item in enumerate(payload):
            errors.extend(
                _check_mapping_keys(item_type, item, "elemento %d" % index)
            )
    else:
        errors = _check_mapping_keys(txn_type, payload, txn_type)
    if payload_bytes(payload) > PAYLOAD_MAX_BYTES:
        errors.append(
            "%s: payload de %d bytes supera PAYLOAD_MAX_BYTES (%d)"
            % (txn_type, payload_bytes(payload), PAYLOAD_MAX_BYTES)
        )
    if errors:
        raise ValueError("; ".join(errors))
    return payload
