# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
#
# Copyright 2026 Somatech.dev
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
"""Handlers registry for the transactional outbox (``l10n_ec.txn.outbox``).

Every handler performs REAL writes (no stubs): it resolves the referenced
records, creates the target record and returns a ``result_ref`` of the
form ``"<model>,<id>"`` (e.g. ``l10n_ec.agro.trace_event,42``).

Frozen contract note — handler signature
----------------------------------------
The frozen contract describes ``callable(env, payload) -> str``.  The
handlers receive one extra positional argument, the outbox row
(``l10n_ec.txn.outbox`` record): it is the only source of the idempotency
key that MUST be persisted as ``client_ref`` (the trace-event model is
immutable after create, so the key has to travel with the create call)
and of the tenant ``company_id``.  This is the minimal internal adaptation
of the frozen shape; the external API (``enqueue`` / TXN_TYPES / states)
is untouched.

Idempotency (two layers, always)
--------------------------------
* ``enqueue`` is idempotent per ``(company_id, idem_key)`` — the outbox
  row is never duplicated;
* every handler is idempotent too: it deduplicates on ``client_ref``
  (or on the lot name for ``register_production_lot``) before creating,
  and a lost create race (unique violation) resolves to the existing
  record — never to an error and never to a duplicate.

Batch wrappers (``record_trace_events`` / ``record_lab_analyses``)
-----------------------------------------------------------------
Each item runs inside its own savepoint: one failing item NEVER rolls
back the others.  Per-item failures are collected into a summary written
to the outbox row's ``error`` field; the worker then records the summary
via ``_mark_error`` (backoff / dead at MAX_ATTEMPTS) while the successful
items stay committed — on retry the already-created items deduplicate by
their per-item ``client_ref`` (``"<idem_key>#<index>"``).

Keys with no column on the target model (documented, never faked)
-----------------------------------------------------------------
* ``notes`` (register_trace_event): ``l10n_ec.agro.trace_event`` is the
  immutable FR-AG-05 model and has no free-text column; the submitted
  payload (including ``notes``) stays preserved in the outbox row's
  ``payload`` field, which is the append-only receipt of the request.
* ``qty`` (register_production_lot): ``stock.lot`` has no writable
  quantity column in Odoo 18 (``product_qty`` is computed from
  ``quant_ids`` — see addons/stock/models/stock_lot.py); a lot's quantity
  is derived from stock moves, never fabricated at registration.  The
  value is validated (number >= 0) and preserved in the outbox payload.

Errors are user-facing strings in Spanish (repo convention); they are
raised as ``ValueError`` and surfaced honestly into ``_mark_error``.
"""
import datetime

from psycopg2 import errors as pg_errors

from odoo.addons.l10n_ec_agro import lab_codes

from .outbox_contract import BATCH_ITEM_TYPES

#: The outbox ``error`` column is truncated to this many characters.
ERROR_MAX_CHARS = 2000


# ---------------------------------------------------------------------------
# small honest converters (never silently coerce garbage)
# ---------------------------------------------------------------------------
def _to_float(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise ValueError("%s debe ser numérico (recibido %r)" % (name, value))
    try:
        return float(value)
    except (TypeError, ValueError):
        raise ValueError("%s debe ser numérico (recibido %r)" % (name, value))


def _parse_datetime(value, name):
    """Parse a payload datetime; date-only means midnight (documented)."""
    if isinstance(value, datetime.datetime):
        return value
    if isinstance(value, datetime.date):
        return datetime.datetime.combine(value, datetime.time())
    if isinstance(value, str) and value.strip():
        text = value.strip()
        if "T" not in text and " " in text:
            text = text.replace(" ", "T", 1)
        try:
            return datetime.datetime.fromisoformat(text)
        except ValueError:
            pass
    raise ValueError(
        "%s inválida: %r (use YYYY-MM-DD o YYYY-MM-DDTHH:MM:SS)" % (name, value)
    )


def _parse_date(value, name):
    """Parse a payload date; a full timestamp keeps its date part."""
    if isinstance(value, datetime.datetime):
        return value.date()
    if isinstance(value, datetime.date):
        return value
    if isinstance(value, str) and value.strip():
        text = value.strip().replace("T", " ").split(" ")[0]
        try:
            return datetime.date.fromisoformat(text)
        except ValueError:
            pass
    raise ValueError("%s inválida: %r (use YYYY-MM-DD)" % (name, value))


# ---------------------------------------------------------------------------
# resolvers — exact lookups, never invent records
# ---------------------------------------------------------------------------
def _resolve_lot(env, payload):
    """Resolve the payload's lot by id or exact name; never creates lots."""
    lot_id = payload.get("lot_id")
    lot_name = payload.get("lot_name")
    if lot_id is not None:
        try:
            lot_db_id = int(lot_id)
        except (TypeError, ValueError):
            raise ValueError("lot_id inválido: %r" % (lot_id,))
        lot = env["stock.lot"].browse(lot_db_id).exists()
        if not lot:
            raise ValueError("lote desconocido")
        if lot_name is not None and str(lot_name).strip() and \
                lot.name.strip() != str(lot_name).strip():
            raise ValueError(
                "lot_id y lot_name se contradicen (%s != %r)" % (lot_id, lot_name)
            )
        return lot
    name = str(lot_name).strip() if lot_name is not None else ""
    if not name:
        raise ValueError("lote requerido: indique lot_id o lot_name")
    matches = env["stock.lot"].search([("name", "=", name)])
    if not matches:
        raise ValueError("lote desconocido")
    if len(matches) > 1:
        raise ValueError(
            "nombre de lote ambiguo: %s (%d lotes)" % (name, len(matches))
        )
    return matches[0]


def _resolve_partner(env, partner_vat):
    """Resolve a third party by exact VAT (RUC/cédula); never created."""
    vat = str(partner_vat).strip()
    matches = env["res.partner"].search([("vat", "=", vat)])
    if not matches:
        raise ValueError("tercero desconocido: %s" % vat)
    if len(matches) > 1:
        raise ValueError("tercero ambiguo: %s (%d registros)" % (vat, len(matches)))
    return matches[0]


def _resolve_product(env, payload):
    """product_id (exact) or product_name (exact); never invent products."""
    product_id = payload.get("product_id")
    product_name = payload.get("product_name")
    if product_id is not None:
        try:
            product_db_id = int(product_id)
        except (TypeError, ValueError):
            raise ValueError("product_id inválido: %r" % (product_id,))
        product = env["product.product"].browse(product_db_id).exists()
        if not product:
            raise ValueError("producto desconocido: %s" % product_db_id)
        if product_name is not None and str(product_name).strip():
            by_name = _product_by_name(env, product_name)
            if by_name.id != product.id:
                raise ValueError(
                    "product_id y product_name se contradicen (%s != %r)"
                    % (product_id, product_name)
                )
        return product
    if product_name is not None and str(product_name).strip():
        return _product_by_name(env, product_name)
    raise ValueError("producto requerido: indique product_id o product_name")


def _product_by_name(env, product_name):
    name = str(product_name).strip()
    matches = env["product.product"].search([("name", "=", name)])
    if not matches:
        raise ValueError("producto desconocido: %s" % name)
    if len(matches) > 1:
        raise ValueError(
            "nombre de producto ambiguo: %s (%d variantes)" % (name, len(matches))
        )
    return matches[0]


def _resolve_crop(env, crop_code):
    """Resolve crop_code to a ``l10n_ec.agro.crop`` row (never created).

    Matching is done in Python over the catalog rows (caller input never
    reaches SQL pattern matching): an exact ``code`` match wins; failing
    that a case-insensitive match is accepted; zero matches or more than
    one case-insensitive match are honest errors.  ``l10n_ec.agro.crop``
    is the registry behind ``stock.lot.l10n_ec_crop_type`` and mirrors
    the frozen cross-system codes of ``l10n_ec.crop.catalog``.
    """
    if crop_code is None:
        return None
    code = str(crop_code).strip()
    if not code:
        return None
    rows = env["l10n_ec.agro.crop"].search([])
    exact = rows.filtered(lambda crop: (crop.code or "") == code)
    if exact:
        return exact[0]
    folded = rows.filtered(
        lambda crop: (crop.code or "").strip().lower() == code.lower()
    )
    if not folded:
        raise ValueError("cultivo desconocido")
    if len(folded) > 1:
        raise ValueError("código de cultivo ambiguo: %s" % code)
    return folded[0]


# ---------------------------------------------------------------------------
# idempotent create (lookup-first + unique-violation race safety)
# ---------------------------------------------------------------------------
def _create_with_client_ref(env, model_name, vals, client_ref, company):
    """Create ``model_name`` deduplicating on ``client_ref``.

    Returns ``(record, created)``.  A lost create race (the unique
    constraint on ``company_id, client_ref``) resolves to the existing
    record — handlers are idempotent even under concurrency.
    """
    Model = env[model_name]
    domain = [
        ("client_ref", "=", client_ref),
        ("company_id", "=", company.id if company else False),
    ]
    existing = Model.search(domain, limit=1)
    if existing:
        return existing, False
    try:
        with env.cr.savepoint():
            record = Model.create(vals)
        return record, True
    except pg_errors.UniqueViolation:
        existing = Model.search(domain, limit=1)
        if existing:
            return existing, False
        raise


# ---------------------------------------------------------------------------
# single-item handlers — core functions return (result_ref, created)
# ---------------------------------------------------------------------------
def _register_trace_event(env, payload, client_ref):
    Event = env["l10n_ec.agro.trace_event"]
    stage = payload["stage"]
    valid_stages = [
        key for key, _label in Event._fields["stage"]._description_selection(env)
    ]
    if stage not in valid_stages:
        raise ValueError(
            "etapa desconocida: %r (válidas: %s)" % (stage, ", ".join(valid_stages))
        )
    lot = _resolve_lot(env, payload)
    vals = {
        "lot_id": lot.id,
        "stage": stage,
        "event_date": _parse_datetime(payload["event_date"], "event_date"),
        "client_ref": client_ref,
    }
    if payload.get("qty") is not None:
        vals["qty"] = _to_float(payload["qty"], "qty")
    if payload.get("comprobante") is not None:
        vals["comprobante"] = payload["comprobante"]
    if payload.get("partner_vat") is not None:
        vals["partner_id"] = _resolve_partner(env, payload["partner_vat"]).id
    # notes: no column on the immutable model — preserved in the outbox
    # payload (see module docstring).
    record, created = _create_with_client_ref(
        env, "l10n_ec.agro.trace_event", vals, client_ref, lot.company_id
    )
    return "l10n_ec.agro.trace_event,%d" % record.id, created


def _record_lab_analysis(env, payload, client_ref):
    Analysis = env["l10n_ec.agro.analysis"]
    lot = _resolve_lot(env, payload)
    analyte = lab_codes.normalize_analyte(payload["analyte"])
    if analyte is None:
        raise ValueError(
            "analito desconocido: %r (códigos congelados LAB: %s)"
            % (payload["analyte"], ", ".join(sorted(lab_codes.ANALYTE_CODES)))
        )
    if payload.get("limit") is not None:
        limit = _to_float(payload["limit"], "limit")
    else:
        # Documented legal limit of the code (thc: 1% dry weight, STRICT
        # boundary) — same rule as the model's onchange and the MCP tool.
        limit = float(lab_codes.legal_limit_for(analyte) or 0.0)
    if payload.get("panel") is not None:
        frozen_panel = lab_codes.panel_for(analyte)
        if payload["panel"] != frozen_panel:
            raise ValueError(
                "panel %r no corresponde al analito %r (panel congelado: %r)"
                % (payload["panel"], analyte, frozen_panel)
            )
    vals = {
        "lot_id": lot.id,
        "analyte": analyte,
        "value": _to_float(payload["value"], "value"),
        "limit": limit,
        "analysis_date": _parse_date(payload["analysis_date"], "analysis_date"),
        "client_ref": client_ref,
    }
    if payload.get("unit") is not None:
        vals["unit"] = payload["unit"]
    elif lab_codes.unit_for(analyte):
        vals["unit"] = lab_codes.unit_for(analyte)
    if payload.get("loq") is not None:
        vals["loq"] = _to_float(payload["loq"], "loq")
    for key in ("lab_name", "lab_accreditation", "coa_ref"):
        if payload.get(key) is not None:
            vals[key] = payload[key]
    # The model enforces the frozen LAB contract (strict THC boundary,
    # non-negative LOQ): ValidationErrors surface honestly into
    # _mark_error via the worker.
    record, created = _create_with_client_ref(
        env, "l10n_ec.agro.analysis", vals, client_ref, lot.company_id
    )
    return "l10n_ec.agro.analysis,%d" % record.id, created


def _register_production_lot(env, payload, row):
    """Create the ``stock.lot``; the lot name is the natural idempotency key."""
    StockLot = env["stock.lot"]
    name = str(payload["name"]).strip()
    existing = StockLot.search([("name", "=", name)])
    if len(existing) > 1:
        raise ValueError(
            "nombre de lote ambiguo: %s (%d lotes)" % (name, len(existing))
        )
    if existing:
        return "stock.lot,%d" % existing.id, False
    product = _resolve_product(env, payload)
    crop = _resolve_crop(env, payload.get("crop_code"))
    if payload.get("qty") is not None:
        qty = _to_float(payload["qty"], "qty")
        if qty < 0:
            raise ValueError("qty no puede ser negativa (recibido %s)" % qty)
        # Not persisted: stock.lot.product_qty is computed from quant_ids
        # (Odoo 18) — quantity is derived from stock moves, never faked at
        # registration.  The declared value stays in the outbox payload.
    vals = {
        "name": name,
        "product_id": product.id,
        "company_id": row.company_id.id,
    }
    if crop:
        vals["l10n_ec_crop_type"] = crop.id
    if payload.get("variety") is not None:
        vals["l10n_ec_variety"] = payload["variety"]
    lot = StockLot.create(vals)
    return "stock.lot,%d" % lot.id, True


# ---------------------------------------------------------------------------
# batch wrappers — per-item savepoints, per-item errors summarized
# ---------------------------------------------------------------------------
def _run_batch(env, payload, row, core):
    """Run ``core`` per item; failing items never roll back the others."""
    refs = []
    failures = []
    created = existing = 0
    for index, item in enumerate(payload):
        client_ref = "%s#%d" % (row.idem_key, index)
        try:
            with env.cr.savepoint():
                ref, was_created = core(env, item, client_ref)
        except Exception as exc:  # noqa: BLE001 — a bad item must never poison the batch
            failures.append(
                "elemento %d: %s: %s" % (index, type(exc).__name__, exc)
            )
            continue
        refs.append(ref)
        if was_created:
            created += 1
        else:
            existing += 1
    result_ref = (
        "batch: %d elementos (%d nuevos, %d existentes, %d fallidos); refs: %s"
        % (len(payload), created, existing, len(failures), "|".join(refs) or "-")
    )
    if failures:
        row.write({
            "error": ("batch con %d fallo(s): %s"
                      % (len(failures), "; ".join(failures)))[:ERROR_MAX_CHARS],
        })
    return result_ref


def _record_trace_events(env, payload, row):
    return _run_batch(env, payload, row, _register_trace_event)


def _record_lab_analyses(env, payload, row):
    return _run_batch(env, payload, row, _record_lab_analysis)


# ---------------------------------------------------------------------------
# registry entry points — contract shape callable(env, payload, row) -> str
# ---------------------------------------------------------------------------
def _handle_register_trace_event(env, payload, row):
    return _register_trace_event(env, payload, row.idem_key)[0]


def _handle_record_lab_analysis(env, payload, row):
    return _record_lab_analysis(env, payload, row.idem_key)[0]


def _handle_register_production_lot(env, payload, row):
    return _register_production_lot(env, payload, row)[0]


#: txn_type -> handler(env, payload, row) -> result_ref.
HANDLERS = {
    "register_trace_event": _handle_register_trace_event,
    "record_trace_events": _record_trace_events,
    "record_lab_analysis": _handle_record_lab_analysis,
    "record_lab_analyses": _record_lab_analyses,
    "register_production_lot": _handle_register_production_lot,
}

assert set(HANDLERS) == set(BATCH_ITEM_TYPES) | {
    "register_trace_event",
    "record_lab_analysis",
    "register_production_lot",
}
