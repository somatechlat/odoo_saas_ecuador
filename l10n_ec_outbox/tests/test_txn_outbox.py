# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
#
# Copyright 2026 Somatech.dev
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
"""Odoo integration tests for the transactional outbox (l10n_ec.txn.outbox).

Covered (frozen contract):
* ``enqueue`` idempotency — same (company, idem_key) NEVER duplicates;
* payload rejection — unknown/missing keys raise before any row exists;
* ``_mark_error`` retry arithmetic (backoff = 60 * 2**(attempts-1), dead at
  MAX_ATTEMPTS=5) and 2000-char error truncation;
* ``action_requeue`` resets a dead row;
* cron happy path: register_trace_event on a REAL lot (result_ref, one
  immutable event, client_ref = idem_key);
* handler idempotency: reprocessing the same key never creates a second
  event;
* unknown lot is rejected honestly ("lote desconocido");
* stale ``processing`` rows are reclaimed (crash safety);
* batch wrappers: one failing item NEVER rolls back the others;
* register_production_lot: crop_code resolution per l10n_ec.agro.crop
  (exact match wins, case-insensitive fallback, ambiguous/unknown are
  honest errors) and natural-key idempotency on the lot name;
* record_lab_analysis: frozen LAB analyte codes + strict THC boundary
  (exactly 1% is NOT conformant) surfaced into ``_mark_error``.
* claim semantics (``FOR UPDATE SKIP LOCKED``): rows already ``processing``
  or not yet due are never claimed; sequential runs execute a row exactly
  once; and a concurrent claimant on a second cursor gets an EMPTY claim
  while the first cursor's transaction holds the row lock.
"""
from datetime import timedelta

from odoo import api, fields
from odoo.exceptions import ValidationError
from odoo.tests import common, tagged

from ..outbox_contract import MAX_ATTEMPTS, backoff_seconds
from ..outbox_handlers import HANDLERS


@tagged("post_install", "-at_install")
class TestTxnOutbox(common.TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Outbox = cls.env["l10n_ec.txn.outbox"]
        cls.product = cls.env["product.product"].create({
            "name": "Producto outbox de prueba",
            "type": "consu",
            "is_storable": True,
            "tracking": "lot",
        })
        cls.lot = cls.env["stock.lot"].create({
            "name": "LOTE-OUTBOX-001",
            "product_id": cls.product.id,
            "company_id": cls.env.company.id,
        })
        cls.crop = cls.env["l10n_ec.agro.crop"].create({
            "name": "Cultivo outbox de prueba",
            "code": "TESTCROP",
        })
        cls.Event = cls.env["l10n_ec.agro.trace_event"]
        cls.Analysis = cls.env["l10n_ec.agro.analysis"]

    # ------------------------------------------------------------------
    # enqueue — fast, idempotent, append-only
    # ------------------------------------------------------------------
    def test_enqueue_idempotency(self):
        payload = {"stage": "harvest", "event_date": "2026-06-15",
                   "lot_id": self.lot.id}
        row, created = self.Outbox.enqueue(
            "register_trace_event", "idem-001", payload)
        self.assertTrue(created)
        row2, created2 = self.Outbox.enqueue(
            "register_trace_event", "idem-001", dict(payload))
        self.assertFalse(created2)
        self.assertEqual(row2, row)
        self.assertEqual(
            self.Outbox.search_count([("idem_key", "=", "idem-001")]), 1)

    def test_enqueue_accepts_json_string_payload(self):
        row, created = self.Outbox.enqueue(
            "register_trace_event", "idem-002",
            '{"stage": "harvest", "event_date": "2026-06-15"}')
        self.assertTrue(created)
        self.assertEqual(row.txn_type, "register_trace_event")

    def test_enqueue_rejects_payload_before_any_row(self):
        for bad_payload in (
            {"stage": "harvest"},                        # missing event_date
            {"stage": "harvest", "event_date": "2026-06-15",
             "rogue": 1},                                # unknown key
        ):
            with self.assertRaises(ValidationError):
                self.Outbox.enqueue(
                    "register_trace_event", "idem-bad", bad_payload)
        self.assertEqual(
            self.Outbox.search_count([("idem_key", "=", "idem-bad")]), 0)

    def test_enqueue_rejects_unknown_txn_type(self):
        with self.assertRaises(ValidationError):
            self.Outbox.enqueue(
                "register_magic", "idem-bad-type", {"x": 1})

    def test_enqueue_rejects_bad_idem_key(self):
        for bad_key in ("", "with space", "k" * 129, "hash#1"):
            with self.assertRaises(ValueError):
                self.Outbox.enqueue(
                    "register_trace_event", bad_key,
                    {"stage": "harvest", "event_date": "2026-06-15"})

    def test_enqueue_rejects_invalid_json_string(self):
        with self.assertRaises(ValidationError):
            self.Outbox.enqueue(
                "register_trace_event", "idem-bad-json", "{not json")

    # ------------------------------------------------------------------
    # state machine — _mark_error / action_requeue
    # ------------------------------------------------------------------
    def test_mark_error_backoff_arithmetic(self):
        row, _created = self.Outbox.enqueue(
            "register_trace_event", "idem-backoff",
            {"stage": "harvest", "event_date": "2026-06-15"})
        for attempts in range(1, MAX_ATTEMPTS):
            now = fields.Datetime.now()
            row._mark_error("fallo %d" % attempts)
            self.assertEqual(row.attempts, attempts)
            self.assertEqual(row.state, "pending")
            expected = now + timedelta(seconds=backoff_seconds(attempts))
            self.assertGreaterEqual(
                row.next_attempt_at, expected - timedelta(seconds=5))
            self.assertLessEqual(
                row.next_attempt_at, expected + timedelta(seconds=5))

    def test_mark_error_dead_at_max_attempts(self):
        row, _created = self.Outbox.enqueue(
            "register_trace_event", "idem-dead",
            {"stage": "harvest", "event_date": "2026-06-15"})
        for _attempt in range(MAX_ATTEMPTS):
            row._mark_error("fallo")
        self.assertEqual(row.attempts, MAX_ATTEMPTS)
        self.assertEqual(row.state, "dead")

    def test_mark_error_truncates_to_2000(self):
        row, _created = self.Outbox.enqueue(
            "register_trace_event", "idem-trunc",
            {"stage": "harvest", "event_date": "2026-06-15"})
        row._mark_error("x" * 5000)
        self.assertEqual(len(row.error), 2000)

    def test_action_requeue_resets_dead_row(self):
        row, _created = self.Outbox.enqueue(
            "register_trace_event", "idem-requeue",
            {"stage": "harvest", "event_date": "2026-06-15"})
        for _attempt in range(MAX_ATTEMPTS):
            row._mark_error("fallo")
        self.assertEqual(row.state, "dead")
        row.action_requeue()
        self.assertEqual(row.state, "pending")
        self.assertEqual(row.attempts, 0)
        self.assertLessEqual(row.next_attempt_at, fields.Datetime.now())

    # ------------------------------------------------------------------
    # cron — real handler execution on a real lot
    # ------------------------------------------------------------------
    def test_cron_happy_path_register_trace_event(self):
        row, _created = self.Outbox.enqueue(
            "register_trace_event", "idem-cron",
            {"stage": "harvest", "event_date": "2026-06-15",
             "lot_id": self.lot.id, "qty": 12.5})
        self.Outbox.cron_process_outbox()
        self.assertEqual(row.state, "done")
        self.assertTrue(row.processed_at)
        self.assertEqual(row.result_ref, "l10n_ec.agro.trace_event,%d"
                         % self._only_event("idem-cron").id)
        event = self._only_event("idem-cron")
        self.assertEqual(event.lot_id, self.lot)
        self.assertEqual(event.stage, "harvest")
        self.assertEqual(event.client_ref, "idem-cron")
        # a second worker run claims nothing (row is done)
        self.Outbox.cron_process_outbox()
        self.assertEqual(self._only_event("idem-cron"), event)

    def test_handler_idempotency_same_key_twice(self):
        """Reprocessing the same key NEVER creates a second event."""
        row, _created = self.Outbox.enqueue(
            "register_trace_event", "idem-twice",
            {"stage": "harvest", "event_date": "2026-06-15",
             "lot_id": self.lot.id})
        self.Outbox.cron_process_outbox()
        event = self._only_event("idem-twice")
        row.action_requeue()
        self.Outbox.cron_process_outbox()
        self.assertEqual(row.state, "done")
        self.assertEqual(self._only_event("idem-twice"), event)
        self.assertEqual(
            self.Event.search_count([("lot_id", "=", self.lot.id)]), 1)

    def test_unknown_lot_is_rejected_honestly(self):
        events_before = self.Event.search_count([])
        row, _created = self.Outbox.enqueue(
            "register_trace_event", "idem-nolot",
            {"stage": "harvest", "event_date": "2026-06-15",
             "lot_name": "LOTE-QUE-NO-EXISTE"})
        self.Outbox.cron_process_outbox()
        self.assertEqual(row.state, "pending")   # retry with backoff
        self.assertEqual(row.attempts, 1)
        self.assertIn("lote desconocido", row.error)
        self.assertEqual(self.Event.search_count([]), events_before)

    def test_lot_name_and_id_must_agree(self):
        row, _created = self.Outbox.enqueue(
            "register_trace_event", "idem-conflict",
            {"stage": "harvest", "event_date": "2026-06-15",
             "lot_id": self.lot.id, "lot_name": "OTRO-LOTE"})
        self.Outbox.cron_process_outbox()
        self.assertEqual(row.state, "pending")
        self.assertIn("se contradicen", row.error)

    def test_stale_processing_reclaim(self):
        stale, _created = self.Outbox.enqueue(
            "register_trace_event", "idem-stale",
            {"stage": "harvest", "event_date": "2026-06-15",
             "lot_id": self.lot.id})
        fresh, _created = self.Outbox.enqueue(
            "register_trace_event", "idem-fresh",
            {"stage": "storage", "event_date": "2026-06-15",
             "lot_id": self.lot.id})
        old = fields.Datetime.now() - timedelta(minutes=15)
        self.env.cr.execute(
            "UPDATE l10n_ec_txn_outbox SET state='processing', write_date=%s "
            "WHERE id=%s", (old, stale.id))
        fresh.write({"state": "processing"})
        stale.invalidate_recordset()
        fresh.invalidate_recordset()

        self.Outbox._reclaim_stale_processing()
        self.assertEqual(stale.state, "pending")   # crashed worker row back
        self.assertEqual(fresh.state, "processing")  # fresh one untouched

    def test_cron_processes_reclaimed_row(self):
        row, _created = self.Outbox.enqueue(
            "register_trace_event", "idem-stale-run",
            {"stage": "harvest", "event_date": "2026-06-15",
             "lot_id": self.lot.id})
        old = fields.Datetime.now() - timedelta(minutes=15)
        self.env.cr.execute(
            "UPDATE l10n_ec_txn_outbox SET state='processing', write_date=%s "
            "WHERE id=%s", (old, row.id))
        row.invalidate_recordset()
        self.Outbox.cron_process_outbox()
        self.assertEqual(row.state, "done")
        self._only_event("idem-stale-run")

    # ------------------------------------------------------------------
    # claim semantics — FOR UPDATE SKIP LOCKED (never claim the same row twice)
    # ------------------------------------------------------------------
    def test_claim_never_touches_processing_rows(self):
        """(a) a row already 'processing' is never claimed by a new run."""
        busy, _created = self.Outbox.enqueue(
            "register_trace_event", "claim-busy",
            {"stage": "harvest", "event_date": "2026-06-15"})
        idle, _created = self.Outbox.enqueue(
            "register_trace_event", "claim-idle",
            {"stage": "harvest", "event_date": "2026-06-15"})
        busy.write({"state": "processing"})
        calls = self._run_cron_with_counting_handler()
        self.assertEqual(calls, ["claim-idle"])
        self.assertEqual(busy.state, "processing")   # not claimed, not re-run
        self.assertEqual(busy.attempts, 0)
        self.assertEqual(idle.state, "done")

    def test_claim_never_touches_future_rows(self):
        """(b) next_attempt_at in the future is outside the claim window."""
        later, _created = self.Outbox.enqueue(
            "register_trace_event", "claim-later",
            {"stage": "harvest", "event_date": "2026-06-15"})
        later.write({
            "next_attempt_at": fields.Datetime.now() + timedelta(hours=1)})
        calls = self._run_cron_with_counting_handler()
        self.assertEqual(calls, [])
        self.assertEqual(later.state, "pending")
        self.assertEqual(later.attempts, 0)

    def test_two_sequential_runs_execute_row_exactly_once(self):
        """(c) the second run claims nothing: the first marked it 'done'."""
        row, _created = self.Outbox.enqueue(
            "register_trace_event", "claim-once",
            {"stage": "harvest", "event_date": "2026-06-15"})
        calls = self._run_cron_with_counting_handler()
        calls += self._run_cron_with_counting_handler()
        self.assertEqual(calls, ["claim-once"])
        self.assertEqual(row.state, "done")

    def test_claim_sees_unflushed_orm_writes(self):
        """Regression — the claim must flush pending ORM writes first.

        ``write()`` defers its UPDATE to a lazy flush; the claim is raw
        SQL.  Without ``env.flush_all()`` inside ``_claim_pending_rows``
        it would read stale rows: it would CLAIM a row whose
        ``next_attempt_at`` was just postponed (still due in the DB) and
        MISS a row whose ``state`` was just switched to ``processing``.
        Both assertions below are performed with deliberately NO explicit
        flush: the claim itself is the flush point under test.
        """
        future, _created = self.Outbox.enqueue(
            "register_trace_event", "flush-future",
            {"stage": "harvest", "event_date": "2026-06-15"})
        future.write({            # deliberately NO explicit flush
            "next_attempt_at": fields.Datetime.now() + timedelta(hours=1)})
        self.assertEqual(self.Outbox._claim_pending_rows().ids, [])
        self.assertEqual(future.state, "pending")
        self.assertEqual(future.attempts, 0)

        busy, _created = self.Outbox.enqueue(
            "register_trace_event", "flush-busy",
            {"stage": "harvest", "event_date": "2026-06-15"})
        busy.write({"state": "processing"})   # deliberately NO explicit flush
        self.assertEqual(self.Outbox._claim_pending_rows().ids, [])
        self.assertEqual(busy.state, "processing")
        self.assertEqual(busy.attempts, 0)

    def test_claim_sql_is_for_update_skip_locked(self):
        """(d) SQL-level race proof of the claim (two real cursors).

        Cursor A inserts and commits one due ``pending`` row, then claims
        it — its open transaction holds the row lock.  Cursor B, on a
        SEPARATE connection, runs the same claim and must get an empty
        set: ``FOR UPDATE SKIP LOCKED`` skips the locked row instead of
        handing it to a second worker.

        The fixture row is committed (visible outside the test
        transaction), so a final fresh cursor deletes and commits the
        cleanup: the TransactionCase rollback alone could not undo it.
        Both claim cursors are rolled back first, releasing the lock.
        """
        table = self.Outbox._table
        uid = self.env.uid
        company_id = self.env.company.id
        fixture_id = None
        cr_a = self.env.registry.cursor()
        try:
            cr_a.execute(
                """
                INSERT INTO {table} (
                    create_uid, create_date, write_uid, write_date,
                    idem_key, txn_type, payload, state, attempts,
                    next_attempt_at, received_at, company_id
                ) VALUES (
                    %s, (now() at time zone 'UTC'),
                    %s, (now() at time zone 'UTC'),
                    %s, 'register_trace_event', %s, 'pending', 0,
                    (now() at time zone 'UTC') - interval '1 minute',
                    (now() at time zone 'UTC'), %s
                ) RETURNING id
                """.format(table=table),
                (uid, uid, "claim-race-1",
                 '{"stage": "harvest", "event_date": "2026-06-15"}',
                 company_id),
            )
            fixture_id = cr_a.fetchone()[0]
            cr_a.commit()   # visible to other connections

            env_a = api.Environment(cr_a, uid, {})
            claimed_a = env_a["l10n_ec.txn.outbox"]._claim_pending_rows()
            self.assertEqual(claimed_a.ids, [fixture_id])

            cr_b = self.env.registry.cursor()
            try:
                env_b = api.Environment(cr_b, uid, {})
                claimed_b = env_b["l10n_ec.txn.outbox"]._claim_pending_rows()
                self.assertEqual(
                    claimed_b.ids, [],
                    "FOR UPDATE SKIP LOCKED debe saltar la fila reclamada "
                    "por la transacción abierta del cursor A")
            finally:
                cr_b.rollback()
                cr_b.close()
        finally:
            cr_a.rollback()   # releases the claim lock
            cr_a.close()
            # fixture row was committed: delete + commit for real cleanup
            cr_clean = self.env.registry.cursor()
            try:
                cr_clean.execute(
                    "DELETE FROM %s WHERE id = %%s" % table, (fixture_id,))
                cr_clean.commit()
            finally:
                cr_clean.close()

    # ------------------------------------------------------------------
    # batch wrappers — one failing item NEVER rolls back the others
    # ------------------------------------------------------------------
    def test_batch_partial_failure_keeps_good_items(self):
        row, _created = self.Outbox.enqueue(
            "record_trace_events", "idem-batch",
            [{"stage": "harvest", "event_date": "2026-06-15",
              "lot_id": self.lot.id},
             {"stage": "harvest", "event_date": "2026-06-15",
              "lot_name": "LOTE-QUE-NO-EXISTE"}])
        self.Outbox.cron_process_outbox()
        good = self._only_event("idem-batch#0")
        self.assertEqual(good.lot_id, self.lot)
        self.assertEqual(self.Event.search_count(
            [("client_ref", "like", "idem-batch#")]), 1)
        # the batch is retried only for the failed item
        self.assertEqual(row.state, "pending")
        self.assertEqual(row.attempts, 1)
        self.assertIn("elemento 1", row.error)
        self.assertIn("lote desconocido", row.error)
        self.assertIn("batch", row.result_ref or "")
        # retry: the good item deduplicates by client_ref
        row.write({"next_attempt_at": fields.Datetime.now()})
        self.Outbox.cron_process_outbox()
        self.assertEqual(self.Event.search_count(
            [("client_ref", "like", "idem-batch#")]), 1)

    def test_batch_all_good_marks_done(self):
        row, _created = self.Outbox.enqueue(
            "record_trace_events", "idem-batch-ok",
            [{"stage": "harvest", "event_date": "2026-06-15",
              "lot_id": self.lot.id},
             {"stage": "storage", "event_date": "2026-06-15",
              "lot_id": self.lot.id}])
        self.Outbox.cron_process_outbox()
        self.assertEqual(row.state, "done")
        self.assertIn("2 elementos", row.result_ref)
        self.assertEqual(self.Event.search_count(
            [("client_ref", "like", "idem-batch-ok#")]), 2)

    # ------------------------------------------------------------------
    # register_production_lot — crop resolution + natural idempotency
    # ------------------------------------------------------------------
    def test_register_production_lot_resolves_crop_case_insensitive(self):
        row, _created = self.Outbox.enqueue(
            "register_production_lot", "idem-lot",
            {"name": "LOTE-NEW-001", "product_id": self.product.id,
             "crop_code": "testcrop", "variety": "Typica"})
        self.Outbox.cron_process_outbox()
        self.assertEqual(row.state, "done")
        lot = self.env["stock.lot"].browse(
            int(row.result_ref.split(",")[1]))
        self.assertEqual(lot.name, "LOTE-NEW-001")
        self.assertEqual(lot.l10n_ec_crop_type, self.crop)  # case-insensitive
        self.assertEqual(lot.l10n_ec_variety, "Typica")

    def test_register_production_lot_natural_idempotency(self):
        payload = {"name": "LOTE-NEW-002", "product_id": self.product.id}
        self.Outbox.enqueue("register_production_lot", "idem-lot-a", payload)
        self.Outbox.cron_process_outbox()
        self.Outbox.enqueue("register_production_lot", "idem-lot-b",
                            dict(payload))
        self.Outbox.cron_process_outbox()
        self.assertEqual(
            self.env["stock.lot"].search_count([("name", "=", "LOTE-NEW-002")]),
            1)

    def test_register_production_lot_unknown_crop(self):
        row, _created = self.Outbox.enqueue(
            "register_production_lot", "idem-lot-badcrop",
            {"name": "LOTE-NEW-003", "product_id": self.product.id,
             "crop_code": "NO-EXISTE"})
        self.Outbox.cron_process_outbox()
        self.assertEqual(row.state, "pending")
        self.assertIn("cultivo desconocido", row.error)
        self.assertEqual(
            self.env["stock.lot"].search_count([("name", "=", "LOTE-NEW-003")]),
            0)

    def test_register_production_lot_ambiguous_crop(self):
        self.env["l10n_ec.agro.crop"].create({"name": "Dup uno",
                                              "code": "DupX"})
        self.env["l10n_ec.agro.crop"].create({"name": "Dup dos",
                                              "code": "DUPX"})
        row, _created = self.Outbox.enqueue(
            "register_production_lot", "idem-lot-ambcrop",
            {"name": "LOTE-NEW-004", "product_id": self.product.id,
             "crop_code": "dupx"})
        self.Outbox.cron_process_outbox()
        self.assertEqual(row.state, "pending")
        self.assertIn("código de cultivo ambiguo", row.error)

    def test_register_production_lot_unknown_product(self):
        row, _created = self.Outbox.enqueue(
            "register_production_lot", "idem-lot-badproduct",
            {"name": "LOTE-NEW-005", "product_name": "PRODUCTO FANTASMA"})
        self.Outbox.cron_process_outbox()
        self.assertEqual(row.state, "pending")
        self.assertIn("producto desconocido", row.error)

    # ------------------------------------------------------------------
    # record_lab_analysis — frozen LAB contract + strict THC boundary
    # ------------------------------------------------------------------
    def test_record_lab_analysis_happy_path(self):
        row, _created = self.Outbox.enqueue(
            "record_lab_analysis", "idem-lab",
            {"lot_id": self.lot.id, "analyte": "thc", "value": 0.5,
             "analysis_date": "2026-06-15"})
        self.Outbox.cron_process_outbox()
        self.assertEqual(row.state, "done")
        analysis = self.Analysis.browse(int(row.result_ref.split(",")[1]))
        self.assertEqual(analysis.analyte, "thc")
        self.assertEqual(analysis.client_ref, "idem-lab")
        self.assertEqual(analysis.limit, 1.0)   # documented legal default
        self.assertTrue(analysis.passed)
        # same key again -> NO second analysis
        row.action_requeue()
        self.Outbox.cron_process_outbox()
        self.assertEqual(self.Analysis.search_count(
            [("client_ref", "=", "idem-lab")]), 1)

    def test_record_lab_analysis_strict_thc_boundary(self):
        """Exactly 1% THC is NOT conformant (frozen LAB arithmetic)."""
        row, _created = self.Outbox.enqueue(
            "record_lab_analysis", "idem-lab-boundary",
            {"lot_id": self.lot.id, "analyte": "thc", "value": 1.0,
             "limit": 1.0, "analysis_date": "2026-06-15"})
        self.Outbox.cron_process_outbox()
        self.assertEqual(row.state, "pending")
        self.assertEqual(row.attempts, 1)
        self.assertIn("ValidationError", row.error)
        self.assertEqual(self.Analysis.search_count(
            [("client_ref", "=", "idem-lab-boundary")]), 0)

    def test_record_lab_analysis_unknown_analyte(self):
        row, _created = self.Outbox.enqueue(
            "record_lab_analysis", "idem-lab-unknown",
            {"lot_id": self.lot.id, "analyte": "marcianol", "value": 1.0,
             "analysis_date": "2026-06-15"})
        self.Outbox.cron_process_outbox()
        self.assertEqual(row.state, "pending")
        self.assertIn("analito desconocido", row.error)

    # ------------------------------------------------------------------
    # registry completeness
    # ------------------------------------------------------------------
    def test_handlers_registry_covers_all_txn_types(self):
        self.assertEqual(set(HANDLERS), {
            "register_trace_event", "record_trace_events",
            "record_lab_analysis", "record_lab_analyses",
            "register_production_lot"})

    # ------------------------------------------------------------------
    # helpers
    # ------------------------------------------------------------------
    def _run_cron_with_counting_handler(self, txn_type="register_trace_event"):
        """Run the worker with a counting handler swapped into HANDLERS.

        The registry entry is ALWAYS restored (finally).  Returns the
        idem_keys actually executed by the worker, in claim order.
        """
        calls = []

        def counting_handler(env, payload, row):
            calls.append(row.idem_key)
            return "test.counting,%d" % row.id

        original = HANDLERS[txn_type]
        HANDLERS[txn_type] = counting_handler
        try:
            self.Outbox.cron_process_outbox()
        finally:
            HANDLERS[txn_type] = original
        return calls

    def _only_event(self, client_ref):
        events = self.Event.search([("client_ref", "=", client_ref)])
        self.assertEqual(
            len(events), 1,
            "se esperaba exactamente un evento con client_ref=%s" % client_ref)
        return events
