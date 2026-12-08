# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
#
# Copyright 2026 Somatech.dev
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
"""Standalone tests for the transactional outbox contract (outbox_contract).

Runs WITHOUT Odoo:

    python3 l10n_ec_outbox/tests/test_outbox_contract_standalone.py

Freezes the scale-layer contract shared by the Odoo model
(``l10n_ec.txn.outbox``), the handlers registry and the MCP tools: the 5
txn types and their exact keys, idempotency keys (opaque, never trimmed),
payload limits, batch shape (JSON list + item indexes in errors), the
retry arithmetic and the state machine.  Also locks the cross-contract
imports (``l10n_ec_agro/lab_codes.py``) and checks that every shipped
model file parses (AST).
"""
import ast
import json
import os
import sys
import unittest

_HERE = os.path.dirname(os.path.abspath(__file__))
_OUTBOX = os.path.dirname(_HERE)
_REPO = os.path.dirname(_OUTBOX)
for _p in (_OUTBOX, os.path.join(_REPO, "l10n_ec_agro")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import outbox_contract as C  # noqa: E402
import lab_codes as L  # noqa: E402


class TestFrozenConstants(unittest.TestCase):
    """The contract is FROZEN: these values must never drift silently."""

    def test_txn_types_frozen(self):
        self.assertEqual(
            set(C.TXN_TYPES),
            {
                "register_trace_event",
                "record_trace_events",
                "record_lab_analysis",
                "record_lab_analyses",
                "register_production_lot",
            },
        )

    def test_required_keys_frozen(self):
        self.assertEqual(
            C.TXN_TYPES["register_trace_event"], ["stage", "event_date"])
        self.assertEqual(
            C.TXN_TYPES["record_trace_events"], [])
        self.assertEqual(
            C.TXN_TYPES["record_lab_analysis"],
            ["analyte", "value", "analysis_date"])
        self.assertEqual(
            C.TXN_TYPES["record_lab_analyses"], [])
        self.assertEqual(
            C.TXN_TYPES["register_production_lot"], ["name"])

    def test_optional_keys_frozen(self):
        self.assertEqual(
            sorted(C.TXN_OPTIONAL_KEYS["register_trace_event"]),
            ["comprobante", "lot_id", "lot_name", "notes", "partner_vat", "qty"])
        self.assertEqual(
            sorted(C.TXN_OPTIONAL_KEYS["record_lab_analysis"]),
            ["coa_ref", "lab_accreditation", "lab_name", "limit", "loq",
             "lot_id", "lot_name", "panel", "unit"])
        self.assertEqual(
            sorted(C.TXN_OPTIONAL_KEYS["register_production_lot"]),
            ["crop_code", "product_id", "product_name", "qty", "variety"])

    def test_batch_item_types_frozen(self):
        self.assertEqual(
            C.BATCH_ITEM_TYPES,
            {
                "record_trace_events": "register_trace_event",
                "record_lab_analyses": "record_lab_analysis",
            })

    def test_limits_frozen(self):
        self.assertEqual(C.PAYLOAD_MAX_BYTES, 65536)
        self.assertEqual(C.BATCH_MAX_ITEMS, 200)
        self.assertEqual(C.MAX_ATTEMPTS, 5)
        self.assertEqual(C.BACKOFF_BASE_SECONDS, 60)
        self.assertEqual(C.WORKER_BATCH, 20)

    def test_states_frozen(self):
        self.assertEqual(
            set(C.STATES), {"pending", "processing", "done", "dead"})

    def test_idem_key_pattern_frozen(self):
        self.assertEqual(C.IDEM_KEY_PATTERN.pattern,
                         r"^[A-Za-z0-9._:-]{1,128}$")


class TestIdemKey(unittest.TestCase):
    def test_accepts_frozen_charset(self):
        for key in (
            "a",
            "invoice-2026-0001",
            "mcp:tool.register_trace_event:1",
            "lot.LOTE-001_v2",
            "X" * 128,
        ):
            self.assertEqual(C.validate_idem_key(key), key, key)

    def test_rejects_empty_and_non_string(self):
        for bad in ("", None, 42, b"bytes", ["k"]):
            with self.assertRaises(ValueError):
                C.validate_idem_key(bad)

    def test_rejects_over_128_chars(self):
        with self.assertRaises(ValueError) as ctx:
            C.validate_idem_key("k" * 129)
        self.assertIn("128", str(ctx.exception))
        C.validate_idem_key("k" * 128)  # exact limit is fine

    def test_rejects_spaces_and_symbols(self):
        for bad in (" leading", "trailing ", "has space", "hash#1",
                    "slash/1", "quote'1", "tab\t1", "ñandú"):
            with self.assertRaises(ValueError):
                C.validate_idem_key(bad)

    def test_never_trims(self):
        """A wrong key is a caller bug: no silent trim/rewrite, ever."""
        with self.assertRaises(ValueError):
            C.validate_idem_key("  spaced-key  ")
        key = "exact.key-1"
        self.assertIs(C.validate_idem_key(key), key)


class TestValidatePayloadSingle(unittest.TestCase):
    def test_minimal_valid_payloads(self):
        C.validate_payload(
            "register_trace_event",
            {"stage": "harvest", "event_date": "2026-06-15"})
        C.validate_payload(
            "record_lab_analysis",
            {"analyte": "thc", "value": 0.5, "analysis_date": "2026-06-15"})
        C.validate_payload("register_production_lot", {"name": "LOTE-001"})

    def test_full_valid_payload(self):
        C.validate_payload("register_trace_event", {
            "stage": "harvest", "event_date": "2026-06-15",
            "lot_id": 7, "lot_name": "LOTE-001", "qty": 12.5,
            "partner_vat": "1790012345001", "comprobante": "001001...",
            "notes": "cosecha manual"})

    def test_zero_is_a_valid_value(self):
        C.validate_payload("record_lab_analysis", {
            "analyte": "thc", "value": 0, "analysis_date": "2026-06-15"})

    def test_unknown_txn_type(self):
        with self.assertRaises(ValueError) as ctx:
            C.validate_payload("register_magic", {"x": 1})
        self.assertIn("register_magic", str(ctx.exception))

    def test_missing_keys_all_listed(self):
        with self.assertRaises(ValueError) as ctx:
            C.validate_payload("record_lab_analysis", {"analyte": "thc"})
        message = str(ctx.exception)
        self.assertIn("value", message)
        self.assertIn("analysis_date", message)
        self.assertIn("faltan claves requeridas", message)

    def test_unknown_keys_all_listed(self):
        with self.assertRaises(ValueError) as ctx:
            C.validate_payload("register_production_lot", {
                "name": "L", "bogus": 1, "another": 2})
        message = str(ctx.exception)
        self.assertIn("bogus", message)
        self.assertIn("another", message)
        self.assertIn("claves desconocidas", message)

    def test_missing_and_unknown_reported_together(self):
        with self.assertRaises(ValueError) as ctx:
            C.validate_payload("register_trace_event", {"stage": "harvest",
                                                        "nope": 1})
        message = str(ctx.exception)
        self.assertIn("event_date", message)   # missing
        self.assertIn("nope", message)         # unknown
        self.assertIn("stage", message)        # allowed list shown

    def test_none_and_blank_required_values_are_missing(self):
        for bad in ({"stage": "harvest", "event_date": None},
                    {"stage": "harvest", "event_date": "   "}):
            with self.assertRaises(ValueError):
                C.validate_payload("register_trace_event", bad)

    def test_non_object_payload_rejected(self):
        with self.assertRaises(ValueError):
            C.validate_payload("register_trace_event", "not-a-dict")
        with self.assertRaises(ValueError):
            C.validate_payload("register_trace_event", None)

    def test_payload_max_bytes_enforced(self):
        big = {"stage": "harvest", "event_date": "2026-06-15",
               "notes": "x" * C.PAYLOAD_MAX_BYTES}
        with self.assertRaises(ValueError) as ctx:
            C.validate_payload("register_trace_event", big)
        self.assertIn("PAYLOAD_MAX_BYTES", str(ctx.exception))


class TestValidatePayloadBatch(unittest.TestCase):
    ITEM = {"stage": "harvest", "event_date": "2026-06-15"}

    def test_batch_payload_is_a_json_list(self):
        C.validate_payload("record_trace_events", [self.ITEM, self.ITEM])
        C.validate_payload("record_lab_analyses", [
            {"analyte": "thc", "value": 0.5, "analysis_date": "2026-06-15"}])

    def test_non_list_rejected(self):
        with self.assertRaises(ValueError):
            C.validate_payload("record_trace_events", self.ITEM)

    def test_empty_batch_rejected(self):
        with self.assertRaises(ValueError) as ctx:
            C.validate_payload("record_trace_events", [])
        self.assertIn("batch vacío", str(ctx.exception))

    def test_batch_max_items_enforced(self):
        C.validate_payload(
            "record_trace_events", [self.ITEM] * C.BATCH_MAX_ITEMS)
        with self.assertRaises(ValueError) as ctx:
            C.validate_payload(
                "record_trace_events", [self.ITEM] * (C.BATCH_MAX_ITEMS + 1))
        self.assertIn("BATCH_MAX_ITEMS", str(ctx.exception))

    def test_item_errors_report_item_index(self):
        batch = [dict(self.ITEM),
                 {"stage": "harvest"},                      # missing event_date
                 dict(self.ITEM, rogue=1),                  # unknown key
                 dict(self.ITEM)]
        with self.assertRaises(ValueError) as ctx:
            C.validate_payload("record_trace_events", batch)
        message = str(ctx.exception)
        self.assertIn("elemento 1", message)
        self.assertIn("event_date", message)
        self.assertIn("elemento 2", message)
        self.assertIn("rogue", message)
        self.assertNotIn("elemento 0", message)
        self.assertNotIn("elemento 3", message)

    def test_every_bad_item_index_listed(self):
        batch = [{"bad": 1}, {"worse": 2}]
        with self.assertRaises(ValueError) as ctx:
            C.validate_payload("record_trace_events", batch)
        message = str(ctx.exception)
        self.assertIn("elemento 0", message)
        self.assertIn("elemento 1", message)

    def test_batch_items_validated_against_single_item_type(self):
        """record_lab_analyses items carry LAB keys, not trace-event keys."""
        with self.assertRaises(ValueError) as ctx:
            C.validate_payload("record_lab_analyses", [self.ITEM])
        self.assertIn("analyte", str(ctx.exception))


class TestBackoffAndStates(unittest.TestCase):
    def test_backoff_arithmetic(self):
        # delay = BACKOFF_BASE_SECONDS * 2 ** (attempts - 1)
        self.assertEqual(C.backoff_seconds(1), 60)
        self.assertEqual(C.backoff_seconds(2), 120)
        self.assertEqual(C.backoff_seconds(3), 240)
        self.assertEqual(C.backoff_seconds(4), 480)
        for attempts in range(1, C.MAX_ATTEMPTS):
            self.assertEqual(
                C.backoff_seconds(attempts),
                C.BACKOFF_BASE_SECONDS * 2 ** (attempts - 1))

    def test_backoff_rejects_zero_attempts(self):
        for attempts in (0, -1):
            with self.assertRaises(ValueError):
                C.backoff_seconds(attempts)

    def test_state_machine_transitions_documented(self):
        # pending -> processing -> done | pending (retry) | dead
        self.assertIn("pending", C.STATES)
        self.assertIn("processing", C.STATES)
        self.assertIn("done", C.STATES)
        self.assertIn("dead", C.STATES)

    def test_payload_bytes_utf8(self):
        payload = {"a": "ñ"}
        self.assertEqual(
            C.payload_bytes(payload),
            len(json.dumps(payload, ensure_ascii=False).encode("utf-8")))


class TestCrossContractLabCodes(unittest.TestCase):
    """record_lab_analysis speaks the frozen LAB contract (lab_codes)."""

    def test_lab_keys_frozen(self):
        self.assertEqual(C.TXN_TYPES["record_lab_analysis"],
                         ["analyte", "value", "analysis_date"])

    def test_every_frozen_analyte_round_trips(self):
        for code in L.ANALYTE_CODES:
            self.assertEqual(L.normalize_analyte(code), code)
            self.assertEqual(L.normalize_analyte(code.upper()), code)

    def test_unknown_analyte_is_never_guessed(self):
        self.assertIsNone(L.normalize_analyte("thc-x"))
        self.assertIsNone(L.normalize_analyte("marcianol"))
        self.assertIsNone(L.normalize_analyte(None))

    def test_thc_strict_boundary(self):
        self.assertTrue(L.is_strict_max("thc"))
        self.assertFalse(L.value_conforms("thc", 1.0, 1.0))  # 1% exacto NO
        self.assertTrue(L.value_conforms("thc", 0.999, 1.0))

    def test_every_analyte_maps_to_frozen_panel(self):
        for code in L.ANALYTE_CODES:
            self.assertIn(L.panel_for(code), L.PANELS, code)


class TestModelFilesParse(unittest.TestCase):
    """Every shipped Python file parses and the model declares the fields."""

    PY_FILES = [
        os.path.join(_OUTBOX, "outbox_contract.py"),
        os.path.join(_OUTBOX, "outbox_handlers.py"),
        os.path.join(_OUTBOX, "__init__.py"),
        os.path.join(_OUTBOX, "__manifest__.py"),
        os.path.join(_OUTBOX, "models", "__init__.py"),
        os.path.join(_OUTBOX, "models", "txn_outbox.py"),
        os.path.join(_OUTBOX, "tests", "__init__.py"),
        os.path.join(_OUTBOX, "tests", "test_outbox_contract_standalone.py"),
        os.path.join(_OUTBOX, "tests", "test_txn_outbox.py"),
        os.path.join(_REPO, "l10n_ec_agro", "models",
                     "l10n_ec_agro_trace_event.py"),
        os.path.join(_REPO, "l10n_ec_agro", "models",
                     "l10n_ec_agro_analysis.py"),
    ]

    def test_all_files_parse(self):
        for path in self.PY_FILES:
            with open(path, encoding="utf-8") as handle:
                source = handle.read()
            ast.parse(source, filename=path)  # raises SyntaxError on problems

    def test_model_declares_frozen_fields(self):
        path = os.path.join(_OUTBOX, "models", "txn_outbox.py")
        with open(path, encoding="utf-8") as handle:
            tree = ast.parse(handle.read(), filename=path)
        assigned = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        assigned.add(target.id)
        for field in ("idem_key", "txn_type", "payload", "state", "attempts",
                      "next_attempt_at", "result_ref", "error", "received_at",
                      "processed_at", "company_id"):
            self.assertIn(field, assigned, field)

    FROZEN_HELP = (
        "Idempotency key from the caller (MCP/outbox). Retries with the "
        "same key never create a second event."
    )

    def test_agro_models_carry_client_ref_and_unique(self):
        for name in ("l10n_ec_agro_trace_event.py",
                     "l10n_ec_agro_analysis.py"):
            path = os.path.join(_REPO, "l10n_ec_agro", "models", name)
            with open(path, encoding="utf-8") as handle:
                source = handle.read()
            tree = ast.parse(source, filename=path)
            self.assertIn("client_ref = fields.Char(", source, name)
            self.assertIn("unique(company_id, client_ref)", source, name)
            # The help string is frozen VERBATIM (source may split it across
            # literals — compare the joined constants).
            constants = {
                node.value for node in ast.walk(tree)
                if isinstance(node, ast.Constant)
                and isinstance(node.value, str)
            }
            self.assertIn(self.FROZEN_HELP, constants, name)


if __name__ == "__main__":
    unittest.main(verbosity=2)
