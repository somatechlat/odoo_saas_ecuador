# -*- coding: utf-8 -*-
"""
Unit Tests: currency consistency of the report extraction layer
===============================================================

INVARIANT: all report amounts must be in company currency (USD).

The statutory books, the ATS and every SRI tax form are filed in COMPANY
currency.  ``account.move`` stores a parallel set of fields in the INVOICE
currency (``price_subtotal``, ``price_total``, ``price_unit``,
``amount_total``, ``amount_untaxed``, ``amount_tax``...); reading any of
them in the extraction layer corrupts every report for a foreign-currency
invoice.  The company-currency counterparts are ``balance`` / ``debit`` /
``credit`` / ``tax_base_amount`` on ``account.move.line`` and
``amount_*_signed`` on ``account.move``.

PURE PYTHON (stdlib ``ast`` + ``unittest`` only) - no Odoo runtime needed:

* the extraction module (``l10n_ec_report_common.py``) is audited
  statically: no function may read an invoice-currency ORM field;
* the pure extraction helpers are EXECUTED against fake ORM records whose
  invoice-currency values intentionally disagree with their company-
  currency values (a EUR invoice in a USD company): the extracted rows must
  carry the company-currency amounts only;
* ``report_lib.py`` must stay ORM agnostic (plain-dict math), so it can
  never reintroduce a currency leak on its own.

Run directly:
    python3 tests/unit/test_currency_consistency.py
or via unittest/pytest from the repo root.
"""
import ast
import os
import sys
import types
import unittest

_REPO_ROOT = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)
_MODULE_DIR = os.path.join(_REPO_ROOT, "l10n_ec_reports")
if _MODULE_DIR not in sys.path:
    sys.path.insert(0, _MODULE_DIR)

import report_lib as lib  # noqa: E402

_EXTRACTOR_PATH = os.path.join(
    _REPO_ROOT, "l10n_ec_reports", "models", "l10n_ec_report_common.py"
)
_REPORT_LIB_PATH = os.path.join(_REPO_ROOT, "l10n_ec_reports", "report_lib.py")

# ---------------------------------------------------------------------------
# Currency dictionaries of the Odoo ORM (Odoo 18 field semantics)
# ---------------------------------------------------------------------------
# Stored in the INVOICE currency: reading these corrupts foreign-currency
# invoices.  Exact attribute names (so ``amount_total`` does NOT match
# ``amount_total_signed``, which is company currency).
INVOICE_CURRENCY_FIELDS = frozenset({
    "price_unit",
    "price_subtotal",
    "price_total",
    "price_average",
    "amount_untaxed",
    "amount_tax",
    "amount_total",
    "amount_residual",
    "amount_residual_currency",
    "amount_currency",
})

# Stored in the COMPANY currency (``company_currency_id``): safe to report.
COMPANY_CURRENCY_FIELDS = frozenset({
    "balance",
    "debit",
    "credit",
    "tax_base_amount",
    "amount_untaxed_signed",
    "amount_tax_signed",
    "amount_total_signed",
    "amount_residual_signed",
    # retention models (account.retention.line / l10n_ec.retention.line):
    # their currency_id is the COMPANY currency by model definition.
    "base",
    "base_amount",
    "amount",
})


def _attribute_names(tree):
    """Every ``obj.attr`` attribute name read anywhere in an AST."""
    return {
        node.attr for node in ast.walk(tree)
        if isinstance(node, ast.Attribute)
    }


def _functions_by_name(tree):
    return {
        node.name: node for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef)
    }


def _load_extractor_model(*names):
    """Compile named methods of ``l10n.ec.report.common`` onto a fake model.

    The extractor module cannot be imported without the Odoo runtime, so its
    PURE helpers are lifted out of the source AST (``@api.model`` decorator
    stripped) and executed against duck-typed fake records.  The functions
    are bound as real methods (they keep their ``self`` parameter), so this
    exercises the real shipped code, not a copy of it.
    """
    with open(_EXTRACTOR_PATH, encoding="utf-8") as handle:
        tree = ast.parse(handle.read(), filename=_EXTRACTOR_PATH)
    funcs = _functions_by_name(tree)
    module = ast.Module(body=[], type_ignores=[])
    for name in names:
        node = funcs[name]
        node.decorator_list = []
        module.body.append(node)
    ast.fix_missing_locations(module)
    namespace = {"lib": lib, "env": _FakeEnv()}
    exec(compile(module, _EXTRACTOR_PATH, "exec"), namespace)  # noqa: S102
    body = {name: namespace[name] for name in names}
    body["env"] = _FakeEnv()
    return type("_FakeReportCommon", (object,), body)


class _FakeEnv(object):
    """``self.env`` stand-in: no retention/DAU models installed."""

    def __contains__(self, _model):
        return False


def _fake_line(balance, price_subtotal, taxes=()):
    """account.move.line fake: ``balance`` USD vs ``price_subtotal`` EUR."""
    return types.SimpleNamespace(
        balance=balance,
        price_subtotal=price_subtotal,
        tax_ids=list(taxes),
        tax_line_id=False,
    )


def _fake_tax_line(balance, group="IVA 15%"):
    line = _fake_line(balance, balance)
    line.tax_line_id = types.SimpleNamespace(
        tax_group_id=types.SimpleNamespace(name=group),
        name=group,
        l10n_ec_ice_category_id=False,
    )
    return line


def _fake_tax(name="IVA 15%", amount=15.0, amount_type="percent"):
    return types.SimpleNamespace(
        tax_group_id=types.SimpleNamespace(name=name),
        name=name,
        amount=amount,
        amount_type=amount_type,
    )


def _fake_invoice(move_type="out_invoice", lines=(), tax_lines=(),
                  amount_total=0.0, amount_total_signed=0.0):
    return types.SimpleNamespace(
        id=1,
        move_type=move_type,
        state="posted",
        partner_id=types.SimpleNamespace(
            l10n_ec_identifier_type="04",
            country_id=types.SimpleNamespace(code="EC"),
            vat="1792088887001",
            name="CLIENTE EJEMPLO S.A.",
        ),
        l10n_latam_document_type_id=types.SimpleNamespace(
            code="01", name="FACTURA"
        ),
        l10n_ec_sri_access_key="",
        l10n_latam_document_number="001-001-000000001",
        name="INV/2026/0001",
        invoice_date=None,
        date=None,
        invoice_line_ids=list(lines),
        line_ids=list(tax_lines),
        l10n_ec_sustento_code="01",
        l10n_ec_sri_status="draft",
        l10n_ec_forma_pago=False,
        journal_id=types.SimpleNamespace(type="sale"),
        company_id=types.SimpleNamespace(id=1),
        amount_total=amount_total,
        amount_total_signed=amount_total_signed,
    )


class TestExtractionIsCompanyCurrency(unittest.TestCase):
    """Static audit: every extraction function reads company-currency fields."""

    @classmethod
    def setUpClass(cls):
        with open(_EXTRACTOR_PATH, encoding="utf-8") as handle:
            cls.extractor_source = handle.read()
        cls.extractor_tree = ast.parse(
            cls.extractor_source, filename=_EXTRACTOR_PATH
        )
        with open(_REPORT_LIB_PATH, encoding="utf-8") as handle:
            cls.report_lib_source = handle.read()

    def test_no_invoice_currency_field_anywhere_in_extractor(self):
        """Not a single ``price_*`` / ``amount_total`` style read may survive.

        The historical bug mixed ``line.price_subtotal`` (INVOICE currency)
        with ``line.balance`` (COMPANY currency) inside one row, corrupting
        books, ATS and tax forms on foreign-currency invoices.
        """
        offenders = sorted(
            _attribute_names(self.extractor_tree) & INVOICE_CURRENCY_FIELDS
        )
        self.assertEqual(
            offenders,
            [],
            "invoice-currency ORM fields found in the extraction layer: %s. "
            "All report amounts must be in company currency (USD): use "
            "'balance'/'debit'/'credit'/'tax_base_amount' on account.move."
            "line and 'amount_*_signed' on account.move." % offenders,
        )

    def test_every_function_is_currency_safe(self):
        """Per-function audit: extraction helpers stay in company currency."""
        for name, node in _functions_by_name(self.extractor_tree).items():
            offenders = sorted(
                _attribute_names(node) & INVOICE_CURRENCY_FIELDS
            )
            self.assertEqual(
                offenders,
                [],
                "function %s() reads invoice-currency fields: %s" % (
                    name, offenders,
                ),
            )

    def test_extractor_uses_company_currency_fields(self):
        """Guard against a silent revert to invoice-currency fields."""
        used = _attribute_names(self.extractor_tree)
        for field in ("balance", "debit", "credit", "amount_total_signed"):
            self.assertIn(
                field,
                used,
                "expected the extractor to read company-currency field "
                "'%s'" % field,
            )
        # The invoice total must come from the signed (company currency)
        # variant, never the bare invoice-currency one.
        self.assertIn("amount_total_signed", used)
        self.assertNotIn("amount_total", used)

    def test_report_lib_is_orm_agnostic(self):
        """report_lib only does plain-dict math: it cannot leak currencies."""
        tree = ast.parse(self.report_lib_source, filename=_REPORT_LIB_PATH)
        offenders = sorted(
            _attribute_names(tree) & INVOICE_CURRENCY_FIELDS
        )
        self.assertEqual(offenders, [], "report_lib reads ORM fields: %s" % offenders)
        self.assertNotIn("import odoo", self.report_lib_source)

    def test_currency_invariant_is_documented(self):
        """Both layers must state the invariant (docs and code stay in sync)."""
        for path, source in (
            (_EXTRACTOR_PATH, self.extractor_source),
            (_REPORT_LIB_PATH, self.report_lib_source),
        ):
            self.assertIn(
                "company currency",
                source.lower(),
                "%s must document the currency invariant" % path,
            )


class TestForeignCurrencyInvoice(unittest.TestCase):
    """Execute the shipped extraction helpers on a EUR invoice (USD company).

    The fake records carry BOTH currencies with deliberately different
    values: ``price_subtotal``/``amount_total`` in EUR (invoice currency)
    vs ``balance``/``amount_total_signed`` in USD (company currency).  Any
    regression to an invoice-currency field is caught by the value swap.
    """

    EUR_TO_USD = 1.08  # only the fake values matter, not a real rate

    @classmethod
    def setUpClass(cls):
        model = _load_extractor_model(
            "_invoice_line_base_company", "_extract_invoice_row"
        )
        instance = model()
        cls.base_of = instance._invoice_line_base_company
        cls.extract = instance._extract_invoice_row

    def test_foreign_vendor_bill_extracts_company_currency_only(self):
        # 1000 EUR @15% -> company ledger: 1080 USD base, 162 USD IVA,
        # 1242 USD total.  The EUR values (1000 / 150 / 1150) must NOT win.
        inv = _fake_invoice(
            move_type="in_invoice",
            lines=[_fake_line(1080.0, 1000.0, taxes=[_fake_tax()])],
            tax_lines=[_fake_tax_line(-162.0)],
            amount_total=1150.0,        # EUR  (INVOICE currency)
            amount_total_signed=-1242.0,  # USD (COMPANY currency)
        )
        row = self.extract(inv)

        self.assertEqual(row["lines"][0]["base"], 1080.0)
        self.assertEqual(row["tax_lines"][0]["balance"], 162.0)
        self.assertEqual(row["total"], 1242.0)

        self.assertNotEqual(row["lines"][0]["base"], 1000.0)
        self.assertNotEqual(row["total"], 1150.0)

    def test_foreign_currency_row_reaches_report_lib_consistently(self):
        """End to end: book math stays coherent in ONE currency (USD)."""
        inv = _fake_invoice(
            move_type="in_invoice",
            lines=[_fake_line(1080.0, 1000.0, taxes=[_fake_tax()])],
            tax_lines=[_fake_tax_line(-162.0)],
            amount_total=1150.0,
            amount_total_signed=-1242.0,
        )
        row = lib.invoice_report_row(self.extract(inv))
        self.assertEqual(row["base_15"], 1080.0)
        self.assertEqual(row["iva"], 162.0)
        self.assertEqual(row["total"], 1242.0)
        # base + IVA == total in company currency: mixing currencies here
        # is exactly the corruption the invariant forbids.
        self.assertAlmostEqual(row["base_total"] + row["iva"], row["total"], places=2)

    def test_same_currency_invoice_is_unchanged(self):
        """Regression: the common USD-in-USD case keeps its historical row."""
        inv = _fake_invoice(
            move_type="out_invoice",
            lines=[_fake_line(-100.0, 100.0, taxes=[_fake_tax()])],
            tax_lines=[_fake_tax_line(-15.0)],
            amount_total=115.0,
            amount_total_signed=115.0,
        )
        row = self.extract(inv)
        self.assertEqual(row["lines"][0]["base"], 100.0)
        self.assertEqual(row["tax_lines"][0]["balance"], 15.0)
        self.assertEqual(row["total"], 115.0)

    def test_signed_total_is_taken_as_positive_raw_amount(self):
        """``amount_total_signed`` flips sign per move type; the raw
        contract stores POSITIVE totals (refund sign is applied later by
        ``lib.invoice_sign``), so the extraction takes the absolute value."""
        for signed in (1242.0, -1242.0):
            inv = _fake_invoice(
                move_type="out_invoice",
                lines=[_fake_line(-1080.0, 1000.0)],
                amount_total=1150.0,
                amount_total_signed=signed,
            )
            self.assertEqual(self.extract(inv)["total"], 1242.0)


class TestLineBaseSignConvention(unittest.TestCase):
    """``_invoice_line_base_company`` sign handling per move type."""

    @classmethod
    def setUpClass(cls):
        instance = _load_extractor_model("_invoice_line_base_company")()
        cls.base_of = instance._invoice_line_base_company

    def _base(self, balance, move_type):
        return self.base_of(_fake_line(balance, 0.0), _fake_invoice(move_type=move_type))

    def test_normal_lines_stay_positive_in_all_move_types(self):
        # out_invoice/in_refund lines are credits (negative balance);
        # in_invoice/out_refund lines are debits (positive balance).
        for move_type, balance in (
            ("out_invoice", -100.0),
            ("in_invoice", 100.0),
            ("out_refund", 100.0),
            ("in_refund", -100.0),
        ):
            self.assertEqual(self._base(balance, move_type), 100.0, move_type)

    def test_negative_lines_keep_their_sign(self):
        """A line moving against its move's direction is a negative base."""
        self.assertEqual(self._base(50.0, "out_invoice"), -50.0)
        self.assertEqual(self._base(-50.0, "in_invoice"), -50.0)

    def test_zero_line(self):
        self.assertEqual(self._base(0.0, "out_invoice"), 0.0)


if __name__ == "__main__":
    unittest.main()
