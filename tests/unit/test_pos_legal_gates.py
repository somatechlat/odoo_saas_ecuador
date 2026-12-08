# -*- coding: utf-8 -*-
"""
Static regression tests: POS SRI legal gates (F7-F10, F22, F12-F13)
==================================================================

Run directly:
    python3 tests/unit/test_pos_legal_gates.py

Pure-stdlib AST/XML checks on `l10n_ec_pos` — no Odoo runtime needed.
They lock the 2026 SRI legal gates:

* F12/F13: NC/ND access keys embed codDoc 04/05 and consume their own SRI
  sequences; nothing generates a key at create() time (that burned the
  factura sequence 01 on every voucher and produced key/doc mismatches the
  SRI rejects).
* F7: NC causes limited to the 3 RCV Art. 15 causes; ND causes limited to
  the 3 RCV Art. 16 causes; exchanges credit as 'return' (there is no
  'exchange' NC cause).
* F8: price adjustments run the SAME NC legal gate as credit notes
  (CF facturas can NEVER receive a NC — Res. NAC-DGERCGC25-00000017).
* F10: RCV Art. 25 filling fields are validated BEFORE signing NC/ND.
* F22: CF refunds use the internal mechanism (payment reversal + stock
  return, no SRI voucher) — tax NC is impossible for CF.
"""
import ast
import os
import unittest

_REPO_ROOT = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_POS_ORDER_PY = os.path.join(
    _REPO_ROOT, "l10n_ec_pos", "models", "pos_order.py")
_POS_SRI_XML = os.path.join(
    _REPO_ROOT, "l10n_ec_pos", "data", "pos_sri_data.xml")

with open(_POS_ORDER_PY, encoding="utf-8") as fh:
    SOURCE = fh.read()
TREE = ast.parse(SOURCE)


def _pos_order_class():
    for node in TREE.body:
        if isinstance(node, ast.ClassDef) and node.name == "PosOrder":
            return node
    raise AssertionError("class PosOrder not found in pos_order.py")


def _method(name):
    for item in _pos_order_class().body:
        if isinstance(item, ast.FunctionDef) and item.name == name:
            return item
    raise AssertionError("pos.order method %s not found" % name)


def _methods():
    return {item.name: item for item in _pos_order_class().body
            if isinstance(item, ast.FunctionDef)}


def _calls(method):
    """[(attr_or_name, node)] for every Call inside the method."""
    out = []
    for node in ast.walk(method):
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Attribute):
                out.append((node.func.attr, node))
            elif isinstance(node.func, ast.Name):
                out.append((node.func.id, node))
    return out


def _called_names(method):
    return [name for name, _ in _calls(method)]


def _const_args(call_node):
    """String constants passed positionally or by keyword to a call."""
    consts = [a.value for a in call_node.args
              if isinstance(a, ast.Constant)]
    consts += [kw.value.value for kw in call_node.keywords
               if isinstance(kw.value, ast.Constant)]
    return [c for c in consts if isinstance(c, str)]


def _calls_with_const(method, attr):
    return [consts for name, node in _calls(method) if name == attr
            for consts in [_const_args(node)]]


def _string_literals(method):
    return [n.value for n in ast.walk(method)
            if isinstance(n, ast.Constant) and isinstance(n.value, str)]


def _selection_keys(field_name):
    for item in _pos_order_class().body:
        if not isinstance(item, ast.Assign):
            continue
        for target in item.targets:
            name = getattr(target, "id", None)
            if name != field_name:
                continue
            call = item.value
            if not isinstance(call, ast.Call):
                break
            options = call.args[0]
            keys = set()
            for opt in options.elts:
                keys.add(opt.elts[0].value)
            return keys
    raise AssertionError("field %s not found" % field_name)


class TestAccessKeyDocType(unittest.TestCase):
    """F12/F13: NC/ND never consume the factura (01) sequence."""

    def test_create_never_generates_access_key(self):
        methods = _methods()
        if "create" in methods:
            names = _called_names(methods["create"])
            self.assertNotIn("_generate_pos_access_key", names)
            self.assertNotIn("_l10n_ec_ensure_access_key", names)

    def test_access_key_generated_only_via_ensure_helper(self):
        for name, method in _methods().items():
            if name == "_l10n_ec_ensure_access_key":
                continue
            self.assertNotIn(
                "_generate_pos_access_key", _called_names(method),
                "%s must generate keys via _l10n_ec_ensure_access_key" % name)

    def test_factura_builder_uses_coddoc_01(self):
        consts = _calls_with_const(
            _method("_l10n_ec_build_comprobante_xml"),
            "_l10n_ec_ensure_access_key")
        self.assertTrue(consts, "factura builder must ensure the key")
        self.assertIn("01", consts[0])

    def test_credit_note_builder_uses_coddoc_04(self):
        consts = _calls_with_const(
            _method("_l10n_ec_build_credit_note_xml"),
            "_l10n_ec_ensure_access_key")
        self.assertTrue(consts, "NC builder must ensure the key")
        self.assertIn("04", consts[0])

    def test_debit_note_builder_uses_coddoc_05(self):
        consts = _calls_with_const(
            _method("_l10n_ec_build_debit_note_xml"),
            "_l10n_ec_ensure_access_key")
        self.assertTrue(consts, "ND builder must ensure the key")
        self.assertIn("05", consts[0])

    def test_transmit_dispatches_by_voucher_kind(self):
        names = _called_names(_method("action_l10n_ec_transmit"))
        for expected in ("_l10n_ec_build_comprobante_xml",
                         "_l10n_ec_build_credit_note_xml",
                         "_l10n_ec_build_debit_note_xml"):
            self.assertIn(expected, names)


class TestNcNdCauses(unittest.TestCase):
    """F7: only the legal RCV Art. 15/16 causes exist."""

    def test_nc_selection_only_legal_causes(self):
        self.assertEqual(_selection_keys("l10n_ec_nc_type"),
                         {"annulment", "return", "discount"})

    def test_nd_selection_only_legal_causes(self):
        self.assertEqual(_selection_keys("l10n_ec_nd_type"),
                         {"late_interest", "cost_recovery", "tax_charge"})

    def test_exchange_credits_as_return(self):
        consts = _calls_with_const(
            _method("action_l10n_ec_exchange"),
            "action_l10n_ec_create_credit_note")
        self.assertTrue(consts, "exchange must create a NC")
        self.assertIn("return", consts[0])
        for call_consts in consts:
            self.assertNotIn("exchange", call_consts)

    def test_debit_note_stores_nd_cause_not_nc_cause(self):
        method = _method("action_l10n_ec_create_debit_note")
        literals = _string_literals(method)
        self.assertIn("l10n_ec_nd_type", literals)
        self.assertNotIn("other", literals)


class TestNcLegalGate(unittest.TestCase):
    """F8: every NC path goes through the shared legal gate."""

    def test_credit_note_uses_shared_gate(self):
        names = _called_names(_method("action_l10n_ec_create_credit_note"))
        self.assertIn("_l10n_ec_nc_legal_gate", names)

    def test_price_adjustment_uses_shared_gate(self):
        consts = _calls_with_const(
            _method("action_l10n_ec_price_adjustment"),
            "_l10n_ec_nc_legal_gate")
        self.assertTrue(consts,
                        "price adjustment must run the NC legal gate")
        self.assertIn("discount", consts[0])

    def test_gate_calls_credit_note_ok(self):
        names = _called_names(_method("_l10n_ec_nc_legal_gate"))
        self.assertIn("credit_note_ok", names)


class TestArt25Validation(unittest.TestCase):
    """F10: RCV Art. 25 fields validated before signing NC/ND."""

    def _assert_gate_before_signing(self, method_name):
        method = _method(method_name)
        gate_lines = [node.lineno for name, node in _calls(method)
                      if name == "_l10n_ec_nc_nd_art25_gate"]
        sign_lines = [node.lineno for name, node in _calls(method)
                      if name == "sign_xml"]
        self.assertTrue(gate_lines,
                        "%s must validate RCV Art. 25 fields" % method_name)
        self.assertTrue(sign_lines,
                        "%s must sign the voucher" % method_name)
        self.assertLess(min(gate_lines), min(sign_lines),
                        "%s must validate Art. 25 BEFORE signing"
                        % method_name)

    def test_credit_note_gate_before_signing(self):
        self._assert_gate_before_signing("action_l10n_ec_create_credit_note")

    def test_debit_note_gate_before_signing(self):
        self._assert_gate_before_signing("action_l10n_ec_create_debit_note")

    def test_price_adjustment_gate_before_signing(self):
        self._assert_gate_before_signing("action_l10n_ec_price_adjustment")

    def test_gate_calls_validate_nc_nd_fields(self):
        names = _called_names(_method("_l10n_ec_nc_nd_art25_gate"))
        self.assertIn("validate_nc_nd_fields", names)

    def test_gate_builds_the_nine_art25_fields(self):
        method = _method("_l10n_ec_nc_nd_art25_values")
        literals = set(_string_literals(method))
        for field in ("buyer_name", "buyer_identification", "modified_doc",
                      "reason", "modified_value", "ice_amount", "vat_amount",
                      "total_amount", "emission_date"):
            self.assertIn(field, literals)


class TestCfInternalRefund(unittest.TestCase):
    """F22: CF refunds use the internal mechanism — no tax NC is possible."""

    def test_cf_refund_action_exists(self):
        self.assertIn("action_l10n_ec_cf_refund", _methods())

    def test_cf_refund_reverses_payment_and_returns_stock(self):
        names = _called_names(_method("action_l10n_ec_cf_refund"))
        self.assertIn("action_pos_order_paid", names)
        self.assertIn("_create_order_picking", names)
        literals = _string_literals(_method("action_l10n_ec_cf_refund"))
        self.assertIn("pos.payment", literals)     # payment reversal
        self.assertIn("l10n_ec_internal_refund", literals)

    def test_internal_refunds_never_transmitted(self):
        transmit = ast.get_source_segment(
            SOURCE, _method("action_l10n_ec_transmit"))
        self.assertIn("l10n_ec_internal_refund", transmit)
        self.assertIn(
            "l10n_ec_internal_refund",
            _string_literals(_method("_l10n_ec_cron_transmit_pending")))

    def test_no_stale_cf_can_receive_nc_claim(self):
        self.assertNotIn("CAN receive NC", SOURCE)
        self.assertNotIn("Emit a nota de crédito is also forbidden", SOURCE)


class TestXmlBuyerIdentification(unittest.TestCase):
    """F10: NC/ND templates fall back to the generic CF RUC — an empty
    identificacionComprador is rejected by the SRI."""

    def test_all_identificacion_comprador_have_cf_fallback(self):
        with open(_POS_SRI_XML, encoding="utf-8") as fh:
            xml_lines = [line for line in fh
                         if "identificacionComprador" in line
                         and "tipoIdentificacion" not in line]
        self.assertTrue(xml_lines)
        for line in xml_lines:
            self.assertIn("or '9999999999999'", line,
                          "missing CF RUC fallback: %s" % line.strip())


if __name__ == "__main__":
    unittest.main()
