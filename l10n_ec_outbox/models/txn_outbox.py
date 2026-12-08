# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
#
# Copyright 2026 Somatech.dev
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
"""Transactional outbox — fast idempotent enqueue, async worker execution.

Every high-volume write becomes an append-only ``enqueue`` (lookup-first
per ``(company_id, idem_key)``) executed asynchronously by the cron
``l10n_ec_outbox: process transaction outbox``.  The payload schema, the
retry arithmetic and the state machine are frozen in ``outbox_contract``;
the real writes live in ``outbox_handlers``.

Worker protocol (frozen contract + documented detail):
* each run reclaims ``processing`` rows untouched for
  STALE_PROCESSING_MINUTES (crash safety), then atomically claims up to
  WORKER_BATCH pending rows ordered by id with ``FOR UPDATE SKIP LOCKED``
  — concurrent workers (max_cron_threads > 1 or several app nodes on the
  same DB) never claim the same row twice;
* each row is marked ``processing`` (and its stale error cleared) inside
  its own savepoint and the handler runs inside that savepoint — one bad
  row never poisons the batch and a failed create rolls back cleanly;
* success -> ``_mark_done``; any error -> ``_mark_error`` (attempts+=1,
  backoff = BACKOFF_BASE_SECONDS * 2**(attempts-1), dead at MAX_ATTEMPTS);
* a batch handler that completed with per-item failures reports the
  summary in ``error`` and returns its combined ``result_ref``: the
  worker keeps the refs and applies ``_mark_error`` with the summary so
  only the failed items are retried (the created ones deduplicate by
  their ``client_ref``).
"""
import json
from datetime import timedelta

from psycopg2 import errors as pg_errors

from odoo import api, fields, models
from odoo.exceptions import ValidationError

from ..outbox_contract import (
    MAX_ATTEMPTS,
    STATES,
    STALE_PROCESSING_MINUTES,
    TXN_TYPES,
    WORKER_BATCH,
    backoff_seconds,
    validate_idem_key,
    validate_payload,
)
from ..outbox_handlers import ERROR_MAX_CHARS, HANDLERS

TXN_TYPE_SELECTION = [(key, key) for key in TXN_TYPES]


class OutboxDuplicateError(ValidationError):
    """Raised by ``create`` on a ``(company_id, idem_key)`` unique violation.

    Callers can translate it to "duplicate": ``enqueue`` itself never
    raises it (it returns the existing row with ``created=False``).
    """


class L10nEcTxnOutbox(models.Model):
    _name = "l10n_ec.txn.outbox"
    _description = "Outbox transaccional"
    _order = "id"

    idem_key = fields.Char(
        string="Idempotency key",
        required=True,
        index=True,
        help="Unique per company — a retried enqueue returns the existing "
             "row, NEVER a second one.",
    )
    txn_type = fields.Selection(
        selection=TXN_TYPE_SELECTION,
        string="Transaction type",
        required=True,
    )
    payload = fields.Text(
        string="Payload (JSON)",
        required=True,
        help="Validated against outbox_contract.validate_payload on create "
             "and write; it is the append-only receipt of the request.",
    )
    state = fields.Selection(
        selection=list(STATES.items()),
        string="State",
        default="pending",
        index=True,
    )
    attempts = fields.Integer(string="Attempts", default=0)
    next_attempt_at = fields.Datetime(
        string="Next attempt at", default=fields.Datetime.now, index=True
    )
    result_ref = fields.Char(
        string="Result reference",
        help='Reference of the created record, e.g. "l10n_ec.agro.trace_event,42".',
    )
    error = fields.Text(
        string="Last error", help="Last error, truncated to 2000 characters."
    )
    received_at = fields.Datetime(
        string="Received at", default=fields.Datetime.now
    )
    processed_at = fields.Datetime(string="Processed at")
    company_id = fields.Many2one(
        "res.company",
        string="Company",
        required=True,
        default=lambda self: self.env.company,
    )

    _sql_constraints = [
        (
            "company_idem_key_uniq",
            "unique(company_id, idem_key)",
            "Ya existe una transacción outbox con esta idem_key para la "
            "empresa (la clave de idempotencia es única por empresa).",
        ),
    ]

    # ------------------------------------------------------------------
    # payload validation (create/write) — json.loads + validate_payload
    # ------------------------------------------------------------------
    @api.model
    def _check_idem_key(self, key):
        try:
            validate_idem_key(key)
        except ValueError as exc:
            raise ValidationError(str(exc))

    @api.model
    def _validated_payload_json(self, txn_type, payload_text):
        """Parse + validate one payload; return its canonical JSON string.

        Raises ``ValidationError`` on any problem; a dict/list is accepted
        and serialized so the Text column ALWAYS stores real JSON (never a
        Python ``str(dict)``).
        """
        if isinstance(payload_text, str):
            try:
                payload = json.loads(payload_text)
            except ValueError as exc:
                raise ValidationError("payload no es JSON válido: %s" % exc)
        else:
            payload = payload_text
        try:
            validate_payload(txn_type, payload)
        except ValueError as exc:
            raise ValidationError(str(exc))
        return json.dumps(payload, ensure_ascii=False)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if "idem_key" in vals:
                self._check_idem_key(vals["idem_key"])
            if "payload" in vals and vals.get("txn_type"):
                vals["payload"] = self._validated_payload_json(
                    vals["txn_type"], vals["payload"]
                )
        try:
            return super().create(vals_list)
        except pg_errors.UniqueViolation as exc:
            raise OutboxDuplicateError(
                "ya existe una transacción outbox con esta idem_key para la "
                "empresa (duplicate)"
            ) from exc

    def write(self, vals):
        if "idem_key" in vals:
            self._check_idem_key(vals["idem_key"])
        if "payload" in vals and "txn_type" in vals:
            vals["payload"] = self._validated_payload_json(
                vals["txn_type"], vals["payload"]
            )
        elif "payload" in vals:
            for txn_type in set(self.mapped("txn_type")):
                vals["payload"] = self._validated_payload_json(
                    txn_type, vals["payload"]
                )
        elif "txn_type" in vals:
            for row in self:
                self._validated_payload_json(vals["txn_type"], row.payload)
        return super().write(vals)

    # ------------------------------------------------------------------
    # enqueue — the fast, idempotent, append-only entry point
    # ------------------------------------------------------------------
    @api.model
    def enqueue(self, txn_type, idem_key, payload):
        """Enqueue ``payload`` for async execution; never raises on duplicates.

        Lookup-first on ``(company_id, idem_key)`` (company = the caller's
        current company): a retried enqueue returns the existing row with
        ``created=False`` — NEVER a second row.  A lost create race (the
        unique constraint) is translated the same way.

        ``payload`` may be a dict/list (serialized to JSON) or a JSON
        string.  Invalid keys/types raise ``ValidationError`` before any
        row is created.  Returns ``(record, created_bool)``; over JSON-RPC
        the recordset serializes as its repr — remote callers can re-read
        the row by ``(company_id, idem_key)``.

        Requires write access (manager group): regular users only read
        the outbox (see security/ir.model.access.csv).
        """
        validate_idem_key(idem_key)
        if not isinstance(payload, str):
            payload = json.dumps(payload, ensure_ascii=False)
        company = self.env.company
        domain = [
            ("company_id", "=", company.id),
            ("idem_key", "=", idem_key),
        ]
        existing = self.search(domain, limit=1)
        if existing:
            return existing, False
        try:
            with self.env.cr.savepoint():
                record = self.create({
                    "txn_type": txn_type,
                    "idem_key": idem_key,
                    "payload": payload,
                    "company_id": company.id,
                })
            return record, True
        except OutboxDuplicateError:
            existing = self.search(domain, limit=1)
            if existing:
                return existing, False
            raise

    # ------------------------------------------------------------------
    # state machine
    # ------------------------------------------------------------------
    def action_requeue(self):
        """Dead/failed -> pending: attempts reset, next attempt now."""
        for row in self:
            row.write({
                "state": "pending",
                "attempts": 0,
                "next_attempt_at": fields.Datetime.now(),
            })
        return True

    def _mark_done(self, result_ref):
        self.ensure_one()
        self.write({
            "state": "done",
            "processed_at": fields.Datetime.now(),
            "result_ref": result_ref,
        })

    def _mark_error(self, message):
        """Record a failure: attempts+=1, backoff or dead at MAX_ATTEMPTS."""
        self.ensure_one()
        attempts = self.attempts + 1
        vals = {
            "attempts": attempts,
            "error": str(message)[:ERROR_MAX_CHARS],
        }
        if attempts >= MAX_ATTEMPTS:
            vals["state"] = "dead"
        else:
            vals["state"] = "pending"
            vals["next_attempt_at"] = (
                fields.Datetime.now() + timedelta(seconds=backoff_seconds(attempts))
            )
        self.write(vals)

    # ------------------------------------------------------------------
    # worker (cron)
    # ------------------------------------------------------------------
    def _reclaim_stale_processing(self):
        """processing rows untouched for STALE_PROCESSING_MINUTES -> pending.

        Crash safety: the worker died between claiming and finishing.
        """
        cutoff = fields.Datetime.now() - timedelta(minutes=STALE_PROCESSING_MINUTES)
        stale = self.search([
            ("state", "=", "processing"),
            ("write_date", "<", cutoff),
        ])
        if stale:
            stale.write({
                "state": "pending",
                "next_attempt_at": fields.Datetime.now(),
            })
        return stale

    def _claim_pending_rows(self):
        """Atomically claim due ``pending`` rows: ``FOR UPDATE SKIP LOCKED``.

        The claim is one SQL statement in the caller's transaction: the
        returned rows are locked until that transaction ends (commit /
        rollback), and any concurrent claimant SKIPs them instead of
        selecting them again — so two workers never execute the same row
        and no attempt is burned by a double execution.  Ordering and the
        cap match the frozen contract (``id``, WORKER_BATCH rows).

        Flush contract: the claim is RAW SQL, so every pending ORM write
        must reach the DB first or this SELECT reads stale rows (Odoo
        defers ``write()`` UPDATEs to a lazy flush).  In particular the
        reclaim's ``state``/``next_attempt_at`` writes and any caller's
        ``next_attempt_at`` postponement would be invisible without this
        single ``flush_all()`` — which also covers ``cron_process_outbox``
        (it reclaims first; this flush lands those writes).
        """
        self.env.flush_all()
        self.env.cr.execute(
            """
            SELECT id
              FROM %s
             WHERE state = 'pending'
               AND next_attempt_at <= %%s
             ORDER BY id
             FOR UPDATE SKIP LOCKED
             LIMIT %%s
            """ % self._table,
            (fields.Datetime.now(), WORKER_BATCH),
        )
        return self.browse([row[0] for row in self.env.cr.fetchall()])

    @api.model
    def cron_process_outbox(self):
        """Claim and execute due rows (one savepoint per row)."""
        self._reclaim_stale_processing()
        rows = self._claim_pending_rows()
        for row in rows:
            try:
                with self.env.cr.savepoint():
                    row.write({"state": "processing", "error": False})
                    payload = json.loads(row.payload)
                    handler = HANDLERS.get(row.txn_type)
                    if handler is None:
                        raise ValueError(
                            "sin handler para el tipo %r" % row.txn_type
                        )
                    result_ref = handler(self.env, payload, row)
                    if row.error:
                        # batch with per-item failures: keep the combined
                        # refs, retry only the failed items (backoff/dead).
                        row.write({"result_ref": result_ref})
                        row._mark_error(row.error)
                    else:
                        row._mark_done(result_ref)
            except Exception as exc:  # noqa: BLE001 — a bad row never poisons the batch
                row._mark_error("%s: %s" % (type(exc).__name__, exc))
        return True
