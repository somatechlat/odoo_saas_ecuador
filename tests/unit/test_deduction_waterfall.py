# -*- coding: utf-8 -*-
"""
Standalone tests: CT art. 107 deduction waterfall (audit finding F8).

PURE PYTHON (stdlib ``unittest`` only) — no Odoo runtime required.  The
tests exercise the REAL ``deduction_waterfall`` and the REAL payslip
methods (``_compute_net_wage``, ``_compute_deduction_split``,
``_check_deduction_waterfall``) in
``l10n_ec_hr_payroll/models/l10n_ec_payslip.py``: only the Odoo framework
glue is replaced by a minimal import-time mock and the ORM parameter store
by an in-memory fake.  No business logic is duplicated.

Covered (CT art. 107 — order of payment):
* priority: IESS personal + impuesto a la renta → pensiones alimenticias
  (derecho preferente, EXEMPT from the quota) → préstamo installments up
  to the BIESS quota cap (30% of the liquid salary) → other discounts.
* installments / discounts that do not fit the net are DEFERRED, never
  deducted — the net pay never goes below zero.
* confirmation is blocked while a deferral exists (block-or-defer gate):
  deferred installments must never be marked as paid without being
  withheld.

Run directly:
    python3 tests/unit/test_deduction_waterfall.py
or via pytest from the repo root:
    python3 -m pytest tests/unit/test_deduction_waterfall.py
"""
import datetime
import importlib.util
import os
import sys
import types
import unittest

_REPO_ROOT = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)
_MODELS_DIR = os.path.join(_REPO_ROOT, "l10n_ec_hr_payroll", "models")
_MODEL_FILE = os.path.join(_MODELS_DIR, "l10n_ec_payslip.py")

_PKG = "_test_pkg_wf_l10n_ec_hr_payroll"


# =========================================================================
# Odoo framework mock (import machinery only — no business logic)
# =========================================================================
def _load_model_module():
    """Import the real payslip file against a mocked Odoo framework.

    Same import-time mock technique as
    ``tests/unit/test_payslip_surcharge_standalone.py``: the fake ``odoo``
    package is installed in ``sys.modules`` ONLY while the model executes,
    then restored.
    """
    odoo_mod = types.ModuleType("odoo")
    exceptions_mod = types.ModuleType("odoo.exceptions")

    class UserError(Exception):
        pass

    class ValidationError(Exception):
        pass

    exceptions_mod.UserError = UserError
    exceptions_mod.ValidationError = ValidationError

    class _Field:
        """Field factory: records the definition, stores no data."""

        def __init__(self, *args, **kwargs):
            self.args = args
            self.kwargs = kwargs

        @staticmethod
        def today():
            return datetime.date.today()

        @staticmethod
        def to_date(value):
            if isinstance(value, datetime.date):
                return value
            return datetime.date.fromisoformat(str(value))

        @staticmethod
        def context_today(record, timestamp=None):
            return datetime.date.today()

        @staticmethod
        def context_timestamp(record, value):
            return value

    class _Model:
        """Base model stub."""

        def ensure_one(self):
            return self

    models_mod = types.SimpleNamespace(Model=_Model)
    fields_mod = types.SimpleNamespace(
        Binary=_Field,
        Boolean=_Field,
        Char=_Field,
        Date=_Field,
        Datetime=_Field,
        Float=_Field,
        Html=_Field,
        Integer=_Field,
        Many2one=_Field,
        Monetary=_Field,
        One2many=_Field,
        Selection=_Field,
        Text=_Field,
    )
    api_mod = types.SimpleNamespace(
        depends=lambda *fields_: (lambda func: func),
        constrains=lambda *fields_: (lambda func: func),
        model=lambda func: func,
        model_create_multi=lambda func: func,
    )

    odoo_mod.models = models_mod
    odoo_mod.fields = fields_mod
    odoo_mod.api = api_mod
    odoo_mod._ = lambda text: text

    saved = {
        name: sys.modules.get(name) for name in ("odoo", "odoo.exceptions")
    }
    sys.modules["odoo"] = odoo_mod
    sys.modules["odoo.exceptions"] = exceptions_mod

    pkg = types.ModuleType(_PKG)
    pkg.__path__ = [_MODELS_DIR]
    sys.modules[_PKG] = pkg
    try:
        spec = importlib.util.spec_from_file_location(
            "%s.l10n_ec_payslip" % _PKG, _MODEL_FILE
        )
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
    finally:
        for name, mod in saved.items():
            if mod is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = mod
    return module, UserError, ValidationError


MODEL, UserError, ValidationError = _load_model_module()
waterfall = MODEL.deduction_waterfall


class _FakeICP:
    """In-memory ir.config_parameter."""

    def __init__(self, params):
        self._params = dict(params)
        self.requested = []

    def sudo(self):
        return self

    def get_param(self, key):
        self.requested.append(key)
        return self._params.get(key)


_PAYROLL_PARAMS = {
    "l10n_ec.tope_descuento_decreto": "30",
}


class PayslipRecord(MODEL.L10nEcPayslip):
    """1-record recordset with fake ORM services."""

    def __iter__(self):
        return iter((self,))

    def __init__(self, **attrs):
        self.env = {"ir.config_parameter": _FakeICP(_PAYROLL_PARAMS)}
        self.total_income = 0.0
        self.total_benefits_cash = 0.0
        self.iess_personal = 0.0
        self.income_tax = 0.0
        self.pension_alimenticia = 0.0
        self.advances = 0.0
        self.net_wage = 0.0
        self.deduction_statutory_applied = 0.0
        self.pension_deduction_applied = 0.0
        self.pension_deduction_deferred = 0.0
        self.loan_deduction_applied = 0.0
        self.loan_deduction_deferred = 0.0
        self.other_deduction_applied = 0.0
        self.other_deduction_deferred = 0.0
        for name, value in attrs.items():
            setattr(self, name, value)


# =========================================================================
# Pure waterfall — priority order (CT art. 107)
# =========================================================================
class TestWaterfallPriority(unittest.TestCase):
    """IESS/renta → pensiones → préstamos → otros."""

    def test_statutory_is_paid_first(self):
        wf = waterfall(
            1000.0, iess_personal=94.5, income_tax=50.0,
            pension_alimenticia=600.0, loan_installments=200.0,
            other_deductions=100.0,
        )
        self.assertEqual(wf["iess_personal_applied"], 94.5)
        self.assertEqual(wf["income_tax_applied"], 50.0)
        self.assertEqual(wf["statutory_applied"], 144.5)

    def test_pension_before_loans_and_others(self):
        # 1000 − 144.5 statutory = 855.5; pension 600 → 255.5 left.
        wf = waterfall(
            1000.0, iess_personal=94.5, income_tax=50.0,
            pension_alimenticia=600.0, loan_installments=200.0,
            other_deductions=100.0,
        )
        self.assertEqual(wf["pension_applied"], 600.0)
        # Loans fit (200 ≤ quota 256.65 and ≤ 255.5 remaining).
        self.assertEqual(wf["loan_applied"], 200.0)
        self.assertEqual(wf["loan_deferred"], 0.0)
        # Other discounts get only the 55.5 left → 44.5 deferred.
        self.assertEqual(wf["other_applied"], 55.5)
        self.assertEqual(wf["other_deferred"], 44.5)
        self.assertEqual(wf["net_pay"], 0.0)

    def test_loans_before_other_discounts(self):
        # Quota room = 30% of liquid (1000) = 300: loans take it first.
        wf = waterfall(
            1000.0, loan_installments=250.0, other_deductions=150.0,
        )
        self.assertEqual(wf["loan_applied"], 250.0)
        self.assertEqual(wf["other_applied"], 50.0)   # quota room left = 50
        self.assertEqual(wf["other_deferred"], 100.0)
        self.assertEqual(wf["net_pay"], 700.0)  # 1000 − 250 − 50


class TestQuotaCap(unittest.TestCase):
    """Préstamos up to the 30% BIESS quota of the liquid salary."""

    def test_loans_capped_at_quota_and_deferred(self):
        wf = waterfall(1000.0, loan_installments=400.0)
        self.assertEqual(wf["liquid_salary"], 1000.0)
        self.assertEqual(wf["quota_limit"], 300.0)
        self.assertEqual(wf["loan_applied"], 300.0)
        self.assertEqual(wf["loan_deferred"], 100.0)
        self.assertEqual(wf["net_pay"], 700.0)  # 1000 − 300 applied

    def test_quota_on_liquid_after_statutory(self):
        # liquid = 1000 − 94.5 − 50 = 855.5 → quota 256.65.
        wf = waterfall(
            1000.0, iess_personal=94.5, income_tax=50.0,
            loan_installments=256.65,
        )
        self.assertEqual(wf["quota_limit"], 256.65)
        self.assertEqual(wf["loan_applied"], 256.65)
        self.assertEqual(wf["loan_deferred"], 0.0)

    def test_configurable_quota_pct(self):
        wf = waterfall(1000.0, loan_installments=400.0, quota_pct=25.0)
        self.assertEqual(wf["quota_limit"], 250.0)
        self.assertEqual(wf["loan_applied"], 250.0)
        self.assertEqual(wf["loan_deferred"], 150.0)

    def test_pension_is_exempt_from_quota(self):
        # Big alimony does NOT consume the credit quota: the loans still
        # get their 30% (CT art. 91: pensiones are preferent + exempt).
        wf = waterfall(
            1000.0, iess_personal=100.0, pension_alimenticia=500.0,
            loan_installments=250.0,
        )
        self.assertEqual(wf["pension_applied"], 500.0)
        self.assertEqual(wf["loan_applied"], 250.0)  # ≤ quota 270
        self.assertEqual(wf["net_pay"], 150.0)


class TestInsufficientNet(unittest.TestCase):
    """Installments are BLOCKED/DEFERRED when the net is insufficient."""

    def test_net_never_negative_loans_deferred(self):
        # Pension eats the pay: only 50 left of the 100 installment — the
        # installment is clamped to what the net can take (up-to-the-quota
        # semantics) and the excess is DEFERRED, never deducted.
        wf = waterfall(
            1000.0, iess_personal=100.0, pension_alimenticia=850.0,
            loan_installments=100.0,
        )
        self.assertEqual(wf["net_pay"], 0.0)
        self.assertEqual(wf["loan_applied"], 50.0)
        self.assertEqual(wf["loan_deferred"], 50.0)

    def test_all_buckets_deferred_when_pay_zero(self):
        wf = waterfall(
            0.0, iess_personal=10.0, income_tax=5.0,
            pension_alimenticia=20.0, loan_installments=30.0,
            other_deductions=40.0,
        )
        for key in (
            "iess_personal_deferred", "income_tax_deferred",
            "pension_deferred", "loan_deferred", "other_deferred",
        ):
            self.assertGreater(wf[key], 0.0)
        self.assertEqual(wf["iess_personal_deferred"], 10.0)
        self.assertEqual(wf["income_tax_deferred"], 5.0)
        self.assertEqual(wf["pension_deferred"], 20.0)
        self.assertEqual(wf["loan_deferred"], 30.0)
        self.assertEqual(wf["other_deferred"], 40.0)
        self.assertEqual(wf["net_pay"], 0.0)
        self.assertEqual(wf["total_applied"], 0.0)

    def test_pathological_statutory_is_clamped_and_reported(self):
        # A (data-error) income tax bigger than the pay: clamped to what
        # exists, the excess reported as deferred — never negative net.
        wf = waterfall(500.0, iess_personal=50.0, income_tax=600.0)
        self.assertEqual(wf["iess_personal_applied"], 50.0)
        self.assertEqual(wf["income_tax_applied"], 450.0)
        self.assertEqual(wf["income_tax_deferred"], 150.0)
        self.assertEqual(wf["net_pay"], 0.0)

    def test_invariants_hold(self):
        wf = waterfall(
            1234.56, iess_personal=116.67, income_tax=32.1,
            pension_alimenticia=400.0, loan_installments=371.35,
            other_deductions=310.25,
        )
        self.assertAlmostEqual(
            wf["total_applied"] + wf["net_pay"], 1234.56, places=2
        )
        self.assertAlmostEqual(
            wf["loan_applied"] + wf["loan_deferred"], 371.35, places=2
        )
        self.assertAlmostEqual(
            wf["other_applied"] + wf["other_deferred"], 310.25, places=2
        )
        self.assertGreaterEqual(wf["net_pay"], 0.0)


class TestInputValidation(unittest.TestCase):

    def test_negative_inputs_rejected(self):
        with self.assertRaises(ValueError):
            waterfall(-1.0)
        with self.assertRaises(ValueError):
            waterfall(1000.0, loan_installments=-5.0)
        with self.assertRaises(ValueError):
            waterfall(1000.0, pension_alimenticia=-5.0)
        with self.assertRaises(ValueError):
            waterfall(1000.0, quota_pct=-1.0)

    def test_everything_fits_has_no_deferrals(self):
        wf = waterfall(
            2000.0, iess_personal=189.0, income_tax=100.0,
            pension_alimenticia=200.0, loan_installments=100.0,
            other_deductions=50.0,
        )
        self.assertEqual(wf["loan_deferred"], 0.0)
        self.assertEqual(wf["other_deferred"], 0.0)
        self.assertEqual(wf["pension_deferred"], 0.0)
        self.assertAlmostEqual(
            wf["net_pay"],
            2000.0 - 189.0 - 100.0 - 200.0 - 100.0 - 50.0,
            places=2,
        )


# =========================================================================
# Real model wiring — net wage, split fields, confirmation gate
# =========================================================================
class TestPayslipWaterfallWiring(unittest.TestCase):

    def test_net_wage_uses_the_waterfall(self):
        rec = PayslipRecord(
            total_income=1000.0,
            iess_personal=94.5,
            income_tax=50.0,
            pension_alimenticia=600.0,
            advances=100.0,
            loan_deduction=200.0,
        )
        rec._compute_net_wage()
        # 1000 − 144.5 − 600 − 200 − 55.5 (other applied) = 0.0
        self.assertEqual(rec.net_wage, 0.0)

    def test_net_wage_never_negative(self):
        rec = PayslipRecord(
            total_income=1000.0,
            iess_personal=100.0,
            pension_alimenticia=950.0,
            advances=100.0,
        )
        rec._compute_net_wage()
        self.assertEqual(rec.net_wage, 0.0)

    def test_split_fields_record_applied_and_deferred(self):
        rec = PayslipRecord(
            total_income=1000.0,
            iess_personal=100.0,
            pension_alimenticia=850.0,
            advances=50.0,
            loan_deduction=100.0,
        )
        rec._compute_deduction_split()
        self.assertEqual(rec.deduction_statutory_applied, 100.0)
        self.assertEqual(rec.pension_deduction_applied, 850.0)
        # Only 50 of net left: the 100 installment is clamped to 50 and
        # the rest deferred; the other discounts do not fit at all.
        self.assertEqual(rec.loan_deduction_applied, 50.0)
        self.assertEqual(rec.loan_deduction_deferred, 50.0)
        self.assertEqual(rec.other_deduction_applied, 0.0)
        self.assertEqual(rec.other_deduction_deferred, 50.0)

    def test_quota_read_from_configuration(self):
        rec = PayslipRecord(total_income=1000.0, loan_deduction=400.0)
        wf = rec._deduction_waterfall()
        self.assertIn(
            "l10n_ec.tope_descuento_decreto",
            rec.env["ir.config_parameter"].requested,
        )
        self.assertEqual(wf["loan_applied"], 300.0)

    def test_confirm_gate_blocks_deferred_installments(self):
        rec = PayslipRecord(
            total_income=1000.0,
            iess_personal=100.0,
            pension_alimenticia=850.0,
            loan_deduction=100.0,
        )
        with self.assertRaises(UserError) as ctx:
            rec._check_deduction_waterfall()
        self.assertIn("CT art. 107", str(ctx.exception))
        self.assertIn("DIFERIDOS", str(ctx.exception))

    def test_confirm_gate_passes_when_everything_fits(self):
        rec = PayslipRecord(
            total_income=1000.0,
            iess_personal=94.5,
            loan_deduction=200.0,
        )
        rec._check_deduction_waterfall()  # must not raise

    def test_no_loans_module_no_loan_deduction(self):
        # l10n_ec_loans not installed: no loan_deduction attribute at all.
        rec = PayslipRecord(total_income=1000.0, advances=100.0)
        rec._compute_net_wage()
        self.assertEqual(rec.net_wage, 900.0)


# =========================================================================
# Real _create_account_move — journal entry credits APPLIED amounts and
# stays balanced (deferred deductions are not withheld: they flow to net)
# =========================================================================
class _FakeMove:

    def __init__(self, vals):
        self.id = 77
        self.name = "MOVE/2026/0001"
        self.vals = vals
        self.posted = False

    def action_post(self):
        self.posted = True


class _FakeMoveModel:

    def __init__(self):
        self.created = []

    def sudo(self):
        return self

    def create(self, vals):
        move = _FakeMove(vals)
        self.created.append(move)
        return move


class MovePayslipRecord(PayslipRecord):
    """Payslip with the journal-entry services faked (accounts, journal,
    account.move) so the REAL ``_create_account_move`` body runs."""

    def __init__(self, **attrs):
        super().__init__(**attrs)
        self.move_id = None
        self.name = "SLIP/2026/0001"
        self.date_end = datetime.date(2026, 1, 31)
        self.thirteenth = 0.0
        self.fourteenth = 0.0
        self.iess_employer_total = 0.0
        self.reserve_funds = 0.0
        self.total_benefits_cash = 0.0
        self._fields = {}
        self._written = {}
        self.contract_id = types.SimpleNamespace(
            company_id=types.SimpleNamespace(id=1, display_name="ACME"),
            l10n_ec_accumulate_13=True,
            l10n_ec_accumulate_14=True,
        )
        self.move_model = _FakeMoveModel()
        self.env["account.move"] = self.move_model
        self.account_keys = [
            "gasto_sueldos", "gasto_decimo_13", "gasto_decimo_14",
            "gasto_aporte_patronal", "gasto_fondos_reserva",
            "iess_aporte_personal", "iess_aporte_patronal",
            "iess_fondos_reserva", "impuesto_renta", "iess_prestamos",
            "otras_cuentas_por_cobrar", "decimo_13_por_pagar",
            "decimo_14_por_pagar", "sueldos_por_pagar",
        ]

    def write(self, vals):
        self._written.update(vals)
        return True

    def _resolve_payroll_accounts(self):
        return {
            key: types.SimpleNamespace(id=index + 1, display_name=key)
            for index, key in enumerate(self.account_keys)
        }

    def _get_payroll_journal(self):
        return types.SimpleNamespace(id=99, name="OD")

    # The caps validations have their own tests (test_deduction_caps.py);
    # here they are no-ops so action_confirm exercises the waterfall gate
    # and the journal entry in isolation.
    def _check_overtime_limits(self):
        return None

    def _check_deduction_limits(self):
        return None

    def _line(self, key):
        account = self._resolve_payroll_accounts()[key]
        for _cmd, _zero, vals in self.move_model.created[0].vals["line_ids"]:
            if vals["account_id"] == account.id:
                return vals
        return None


class TestAccountMoveAppliedAmounts(unittest.TestCase):
    """Only the APPLIED part of each deduction is credited as a liability."""

    def test_move_balanced_and_credits_applied_loans(self):
        rec = MovePayslipRecord(
            total_income=1000.0, iess_personal=94.5,
            advances=100.0,
        )
        rec._fields = {
            "loan_deduction_iess": object(), "loan_deduction_company": object(),
        }
        rec.loan_deduction = 400.0  # total installments (l10n_ec_loans)
        rec.loan_deduction_iess = 250.0
        rec.loan_deduction_company = 150.0
        rec._compute_net_wage()
        rec._create_account_move()
        self.assertEqual(len(rec.move_model.created), 1)
        move = rec.move_model.created[0]
        self.assertTrue(move.posted)
        lines = move.vals["line_ids"]
        total_debit = sum(v["debit"] for _c, _z, v in lines)
        total_credit = sum(v["credit"] for _c, _z, v in lines)
        self.assertAlmostEqual(total_debit, total_credit, places=2)
        self.assertAlmostEqual(total_debit, 1000.0, places=2)
        # Quota = 30% of liquid 905.50 = 271.65: applied pro-rata between
        # the IESS loan (250/400) and the company loan (150/400).
        self.assertAlmostEqual(rec._line("iess_prestamos")["credit"], 169.78, places=2)
        self.assertAlmostEqual(
            rec._line("otras_cuentas_por_cobrar")["credit"], 101.87, places=2
        )
        # Net pay flows to the wages-payable liability.
        self.assertAlmostEqual(
            rec._line("sueldos_por_pagar")["credit"], 633.85, places=2
        )
        self.assertEqual(rec._written.get("move_id"), 77)

    def test_move_pension_included_in_payable(self):
        rec = MovePayslipRecord(
            total_income=1000.0, iess_personal=94.5,
            pension_alimenticia=600.0, advances=50.0,
        )
        rec._compute_net_wage()
        rec._create_account_move()
        move = rec.move_model.created[0]
        total_debit = sum(v["debit"] for _c, _z, v in move.vals["line_ids"])
        total_credit = sum(v["credit"] for _c, _z, v in move.vals["line_ids"])
        self.assertAlmostEqual(total_debit, total_credit, places=2)
        # net 255.50 + pension 600 (withheld but payable to the beneficiary).
        self.assertAlmostEqual(
            rec._line("sueldos_por_pagar")["credit"], 855.50, places=2
        )
        self.assertAlmostEqual(
            rec._line("otras_cuentas_por_cobrar")["credit"], 50.0, places=2
        )

    def test_deferred_deductions_not_credited_but_move_balances(self):
        # Pension eats the net: advances 100 → 55.50 applied / 44.50
        # deferred.  The deferred part is NOT a liability (not withheld):
        # it stays in the worker's net pay, so the entry still balances.
        rec = MovePayslipRecord(
            total_income=1000.0, iess_personal=94.5,
            pension_alimenticia=850.0, advances=100.0,
        )
        rec._compute_net_wage()
        rec._compute_deduction_split()
        rec._create_account_move()
        move = rec.move_model.created[0]
        total_debit = sum(v["debit"] for _c, _z, v in move.vals["line_ids"])
        total_credit = sum(v["credit"] for _c, _z, v in move.vals["line_ids"])
        self.assertAlmostEqual(total_debit, total_credit, places=2)
        self.assertEqual(rec.other_deduction_applied, 55.50)
        self.assertEqual(rec.other_deduction_deferred, 44.50)
        self.assertAlmostEqual(
            rec._line("otras_cuentas_por_cobrar")["credit"], 55.50, places=2
        )


class TestConfirmGateOrdering(unittest.TestCase):
    """action_confirm must raise BEFORE creating the journal entry when a
    deduction is deferred (deferred installments never marked paid)."""

    def test_confirm_blocked_and_no_move_created(self):
        rec = MovePayslipRecord(
            total_income=1000.0, iess_personal=94.5,
            pension_alimenticia=850.0, advances=100.0,
        )
        with self.assertRaises(UserError) as ctx:
            rec.action_confirm()
        self.assertIn("CT art. 107", str(ctx.exception))
        self.assertEqual(rec.move_model.created, [])
        self.assertNotIn("state", rec._written)

    def test_confirm_creates_move_when_everything_fits(self):
        rec = MovePayslipRecord(total_income=1000.0, iess_personal=94.5)
        rec.action_confirm()
        self.assertEqual(len(rec.move_model.created), 1)
        self.assertEqual(rec._written.get("state"), "done")


if __name__ == "__main__":
    unittest.main()
