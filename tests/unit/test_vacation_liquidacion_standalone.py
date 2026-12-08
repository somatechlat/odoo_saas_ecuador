# -*- coding: utf-8 -*-
"""
Standalone tests: vacation ledger + liquidación wizard (CT arts. 69, 71,
72, 74, 75, 97.1).
============================================================

PURE PYTHON (stdlib ``unittest`` only) — no Odoo runtime required.  The
tests exercise the REAL logic in:

* ``l10n_ec_hr_payroll/wizard/l10n_ec_liquidacion_wizard.py``
* ``l10n_ec_vacation/models/vacation_ledger.py``
* ``l10n_ec_hr_payroll/models/l10n_ec_payroll_calc.py`` (pure)

Only the Odoo framework glue (``odoo.models`` / ``odoo.fields`` /
``odoo.api`` / ``odoo.tools``) is replaced by an import-time mock and the
ORM services the models touch (``ir.config_parameter``, ``l10n_ec.payslip``,
``l10n_ec.vacation.ledger``, ``hr.contract``, ``self.env.cr``) are provided
by in-memory fakes that record every call.  ``@api.constrains`` methods are
run on create exactly like the ORM does.  No business logic is duplicated
or mirrored here.

Covered (critical gaps C1, P7, P9, V2, V3, V4):

* C1 — a NEGATIVE vacation balance (excess days taken, CT art. 72) is
  preserved from the ledger and deducted from the total as worker debt —
  never masked by the accrual formula into a positive amount.
* P7 — fondos de reserva: pending provisions cover the WHOLE service from
  month 13 (CT arts. 196/197), not only the termination year.
* P9 — utilidades: individual share capped at 24 SBU (CT art. 97.1).
* V2 — CT art. 75: aging per accrual year; accrual BLOCKED (warned) once
  un-enjoyed days older than 3 years exist.
* V3 — CT art. 74: days aged past the limit are paid at ×2.
* V4 — CT art. 69: vacation-pay advance recorded per fraction and SETTLED
  when the fraction starts; unsettled advances deducted at liquidation.

Run directly:
    python3 tests/unit/test_vacation_liquidacion_standalone.py
or via pytest from the repo root:
    python3 -m pytest tests/unit/test_vacation_liquidacion_standalone.py -q
"""
import importlib.util
import logging
import os
import sys
import types
import unittest
from datetime import date

_REPO_ROOT = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)
_CALC_PATH = os.path.join(
    _REPO_ROOT, "l10n_ec_hr_payroll", "models", "l10n_ec_payroll_calc.py"
)
_WIZARD_PATH = os.path.join(
    _REPO_ROOT,
    "l10n_ec_hr_payroll",
    "wizard",
    "l10n_ec_liquidacion_wizard.py",
)
_LEDGER_PATH = os.path.join(
    _REPO_ROOT, "l10n_ec_vacation", "models", "vacation_ledger.py"
)


# =========================================================================
# Real modules against a mocked Odoo framework (import machinery only)
# =========================================================================
def _load_modules():
    """Import the real calc/wizard/ledger files against a mocked Odoo.

    The fake ``odoo`` package (and the synthetic ``l10n_ec_hr_payroll``
    package needed for the wizard's relative import) live in
    ``sys.modules`` ONLY while the model files execute, then restored.
    """
    # --- real pure calc library -------------------------------------
    calc_spec = importlib.util.spec_from_file_location(
        "l10n_ec_payroll_calc_standalone", _CALC_PATH
    )
    calc = importlib.util.module_from_spec(calc_spec)
    calc_spec.loader.exec_module(calc)

    # --- odoo framework mock ---------------------------------------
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

    class _DateField(_Field):
        @staticmethod
        def today():
            return date.today()

        @staticmethod
        def to_date(value):
            if isinstance(value, date):
                return value
            return date.fromisoformat(str(value))

    fields_mod = types.SimpleNamespace(
        Boolean=_Field,
        Char=_Field,
        Date=_DateField,
        Float=_Field,
        Integer=_Field,
        Many2one=_Field,
        Selection=_Field,
        Text=_Field,
    )

    class _Model:
        """Base model stub: create()/write() delegate to harness hooks."""

        def create(self, vals_list):
            vals_list = (
                vals_list if isinstance(vals_list, list) else [vals_list]
            )
            return self._orm_create(vals_list)

        def write(self, vals):
            for rec in self:
                for name, value in vals.items():
                    setattr(rec, name, value)
            return True

    models_mod = types.SimpleNamespace(Model=_Model, TransientModel=_Model)

    def _identity_deco(*args, **kwargs):
        if len(args) == 1 and callable(args[0]) and not kwargs:
            return args[0]
        return lambda func: func

    api_mod = types.SimpleNamespace(
        depends=_identity_deco,
        constrains=_identity_deco,
        model=_identity_deco,
        model_create_multi=_identity_deco,
        model_create_single=_identity_deco,
    )

    odoo_mod.models = models_mod
    odoo_mod.fields = fields_mod
    odoo_mod.api = api_mod
    odoo_mod._ = lambda text: text

    tools_mod = types.ModuleType("odoo.tools")
    translate_mod = types.ModuleType("odoo.tools.translate")
    translate_mod._ = lambda text: text
    tools_mod.translate = translate_mod

    addons_mod = types.ModuleType("odoo.addons")
    addon_pkg = types.ModuleType("odoo.addons.l10n_ec_hr_payroll")
    addon_models = types.ModuleType("odoo.addons.l10n_ec_hr_payroll.models")
    addon_models.l10n_ec_payroll_calc = calc

    # Synthetic l10n_ec_hr_payroll package (relative imports in the
    # wizard resolve through it).
    pkg_mod = types.ModuleType("l10n_ec_hr_payroll")
    pkg_mod.__path__ = []
    pkg_models = types.ModuleType("l10n_ec_hr_payroll.models")
    pkg_models.l10n_ec_payroll_calc = calc
    pkg_wizard = types.ModuleType("l10n_ec_hr_payroll.wizard")
    pkg_wizard.__path__ = []

    stub_names = (
        "odoo",
        "odoo.exceptions",
        "odoo.tools",
        "odoo.tools.translate",
        "odoo.addons",
        "odoo.addons.l10n_ec_hr_payroll",
        "odoo.addons.l10n_ec_hr_payroll.models",
        "l10n_ec_hr_payroll",
        "l10n_ec_hr_payroll.models",
        "l10n_ec_hr_payroll.wizard",
    )
    stub_modules = {
        "odoo": odoo_mod,
        "odoo.exceptions": exceptions_mod,
        "odoo.tools": tools_mod,
        "odoo.tools.translate": translate_mod,
        "odoo.addons": addons_mod,
        "odoo.addons.l10n_ec_hr_payroll": addon_pkg,
        "odoo.addons.l10n_ec_hr_payroll.models": addon_models,
        "l10n_ec_hr_payroll": pkg_mod,
        "l10n_ec_hr_payroll.models": pkg_models,
        "l10n_ec_hr_payroll.wizard": pkg_wizard,
    }
    saved = {name: sys.modules.get(name) for name in stub_names}
    sys.modules.update(stub_modules)
    try:
        ledger_spec = importlib.util.spec_from_file_location(
            "l10n_ec_vacation_ledger_standalone", _LEDGER_PATH
        )
        ledger_mod = importlib.util.module_from_spec(ledger_spec)
        ledger_spec.loader.exec_module(ledger_mod)

        wizard_spec = importlib.util.spec_from_file_location(
            "l10n_ec_hr_payroll.wizard.l10n_ec_liquidacion_wizard",
            _WIZARD_PATH,
        )
        wizard_mod = importlib.util.module_from_spec(wizard_spec)
        wizard_spec.loader.exec_module(wizard_mod)
    finally:
        for name, mod in saved.items():
            if mod is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = mod
    return calc, ledger_mod, wizard_mod, UserError, ValidationError


CALC, LEDGER_MOD, WIZARD_MOD, UserError, ValidationError = _load_modules()
LedgerModel = LEDGER_MOD.L10nEcVacationLedger
WizardModel = WIZARD_MOD.L10nEcLiquidacionWizard
LOGGER_NAME = LEDGER_MOD.__name__


# =========================================================================
# In-memory fakes for the ORM services the models use
# =========================================================================
class FakeRef:
    """Many2one-ish: has an id, truthy."""

    def __init__(self, id, name=""):
        self.id = id
        self.name = name or str(id)


def _match(entry, domain):
    """Minimal Odoo-domain matcher over plain objects."""
    for field, op, value in domain:
        attr = getattr(entry, field)
        if hasattr(attr, "id"):
            attr = attr.id
        if hasattr(value, "id"):
            value = value.id
        if attr is None:
            if op == "!=":
                continue
            return False
        if op == "=" and attr != value:
            return False
        if op == "!=" and attr == value:
            return False
        if op == ">" and not attr > value:
            return False
        if op == ">=" and not attr >= value:
            return False
        if op == "<" and not attr < value:
            return False
        if op == "<=" and not attr <= value:
            return False
    return True


class Recordset(list):
    """1-record == its own recordset (Odoo semantics); real model methods
    are bound from the REAL ledger class — no business logic duplicated."""

    def __init__(self, records, store=None):
        super().__init__(records)
        self.store = store

    def __getattr__(self, name):
        attr = getattr(LedgerModel, name, None)
        if callable(attr):
            return lambda *a, **kw: attr(self, *a, **kw)
        raise AttributeError(name)

    def sorted(self, key=None):
        return Recordset(sorted(self, key=key), self.store)

    def filtered(self, func):
        return Recordset([r for r in self if func(r)], self.store)

    def mapped(self, name):
        return [getattr(r, name) for r in self]

    def write(self, vals):
        for rec in self:
            for name, value in vals.items():
                setattr(rec, name, value)
        return True

    def search(self, domain, limit=None):
        return self.store.search(domain, limit=limit)


class EntryRecord:
    """A ledger record: plain attribute storage (real methods are called
    through Recordset binding)."""

    _next_id = 0

    _DEFAULTS = {
        "date": None,
        "description": "",
        "days_earned": 0.0,
        "days_taken": 0.0,
        "days_paid": 0.0,
        "days_paid_advance": 0.0,
        "vacation_pay_advance": 0.0,
        "advance_settled": False,
        "accrual_month": None,
        "accrual_year": 0,
        "fraction_start": None,
        "fraction_end": None,
        "termination_settlement": False,
        "employee_id": None,
        "contract_id": None,
        "balance": 0.0,
    }

    def __init__(self, vals):
        EntryRecord._next_id += 1
        self.id = EntryRecord._next_id
        for name, default in self._DEFAULTS.items():
            value = vals.get(name, default)
            # create() vals carry bare ids (like Odoo's ORM): wrap the
            # relational ones so rec.employee_id.id works.
            if name in ("employee_id", "contract_id") and value is not None \
                    and not hasattr(value, "id"):
                value = FakeRef(value)
            setattr(self, name, value)

    def __iter__(self):
        return iter((self,))


class LedgerStore:
    """In-memory ``l10n_ec.vacation.ledger`` table + ORM primitives."""

    def __init__(self):
        self.entries = []

    def _orm_create(self, vals_list):
        records = Recordset([], self)
        for vals in vals_list:
            records.append(EntryRecord(vals))
        # @api.constrains run on create exactly like the ORM — BEFORE the
        # rows are visible (a raise means nothing is stored, like a
        # rolled-back transaction).
        records._check_cash_compensation()
        records._check_fraction_range()
        records._check_accumulation_cap()
        records._check_advance_payment()
        self.entries.extend(records)
        return records

    def search(self, domain, limit=None):
        found = Recordset(
            [e for e in self.entries if _match(e, domain)], self
        )
        return Recordset(found[:limit], self) if limit else found


class LedgerHarness(LedgerModel):
    """The REAL ledger model wired to an in-memory store."""

    def __init__(self, store):
        self._store = store

    def search(self, domain, limit=None, order=None):
        return self._store.search(domain, limit=limit)

    def _orm_create(self, vals_list):
        return self._store._orm_create(vals_list)


class FakeICP:
    def __init__(self, params):
        self.params = dict(params)

    def sudo(self):
        return self

    def get_param(self, key, default=False):
        return self.params.get(key, default)


class FakePayslip:
    def __init__(self, employee, date_start, date_end, total_income=0.0,
                 thirteenth=0.0, fourteenth=0.0, days_worked=0.0,
                 state="done"):
        self.employee_id = employee
        self.date_start = date_start
        self.date_end = date_end
        self.total_income = total_income
        self.thirteenth = thirteenth
        self.fourteenth = fourteenth
        self.days_worked = days_worked
        self.state = state


class FakePayslipModel:
    def __init__(self, payslips):
        self.payslips = list(payslips)

    def search(self, domain, limit=None):
        return Recordset([p for p in self.payslips if _match(p, domain)])


class FakeContract:
    def __init__(self, id=1, employee=None, wage=800.0,
                 date_start=date(2020, 1, 1), state="open",
                 accumulate_reserve=True):
        self.id = id
        self.employee_id = employee
        self.wage = wage
        self.date_start = date_start
        self.state = state
        self.l10n_ec_accumulate_reserve = accumulate_reserve


class FakeContractModel:
    def __init__(self, contracts):
        self.contracts = list(contracts)

    def search(self, domain, limit=None):
        return [c for c in self.contracts if _match(c, domain)]


class FakeCR:
    """env.cr: returns one canned (income, expense) row per call."""

    def __init__(self, income=0.0, expense=0.0):
        self.income = income
        self.expense = expense
        self.row = None

    def execute(self, query, params=None):
        self.row = (self.income, self.expense)

    def fetchone(self):
        return self.row


class FakeEnv:
    def __init__(self, params, payslips=(), ledger_store=None, cr=None,
                 contracts=()):
        self.icp = FakeICP(params)
        self.payslip_model = FakePayslipModel(payslips)
        self.ledger_store = ledger_store
        self.cr = cr or FakeCR()
        self.company = FakeRef(1, "Company")
        self.models = {
            "ir.config_parameter": self.icp,
            "l10n_ec.payslip": self.payslip_model,
            "hr.contract": FakeContractModel(contracts),
        }
        if ledger_store is not None:
            self.models["l10n_ec.vacation.ledger"] = LedgerHarness(
                ledger_store
            )

    def __contains__(self, model_name):
        return model_name in self.models

    def __getitem__(self, model_name):
        return self.models[model_name]


DEFAULT_PARAMS = {
    "l10n_ec.sbu": "482",
    "l10n_ec.fondos_reserva": "8.33",
    "l10n_ec.fondos_reserva_meses": "13",
}


class WizardRecord(WizardModel):
    """A 1-record wizard recordset over the REAL model class."""

    def __iter__(self):
        return iter((self,))


def make_wizard(env, employee=None, contract=None, date_start=None,
                date_end=None, months_service=0, years_service=0):
    wiz = WizardRecord()
    wiz.env = env
    wiz.employee_id = employee
    wiz.contract_id = contract
    wiz.date_start = date_start
    wiz.date_end = date_end
    wiz.months_service = months_service
    wiz.years_service = years_service
    wiz.vacation_days = 0.0
    wiz.vacation_pay = 0.0
    wiz.vacation_debt = 0.0
    wiz.salary_proportional = 0.0
    wiz.decimo_13 = 0.0
    wiz.decimo_14 = 0.0
    wiz.fondos_reserva = 0.0
    wiz.utilidades = 0.0
    wiz.bonificacion_desahucio = 0.0
    wiz.indemnizacion = 0.0
    wiz.total_a_pagar = 0.0
    return wiz


class VacationCase(unittest.TestCase):
    """Shared fixture: employee, contract, ledger store + model."""

    def setUp(self):
        self.employee = FakeRef(7, "Vac Worker")
        self.contract = FakeContract(id=1, employee=self.employee)
        self.store = LedgerStore()
        self.model = LedgerHarness(self.store)
        self.model.env = FakeEnv(
            DEFAULT_PARAMS, ledger_store=self.store,
            contracts=[self.contract],
        )

    def add_entry(self, **vals):
        vals.setdefault("employee_id", self.employee)
        vals.setdefault("contract_id", self.contract)
        vals.setdefault("date", date(2026, 1, 1))
        vals.setdefault("description", "entry")
        return self.model.create(vals)[0]

    def wizard(self, env=None, months_service=64, years_service=5,
               date_end=date(2026, 6, 30)):
        env = env or FakeEnv(
            DEFAULT_PARAMS, ledger_store=self.store,
            contracts=[self.contract],
        )
        return make_wizard(
            env,
            employee=self.employee,
            contract=self.contract,
            date_start=date(2020, 1, 1),
            date_end=date_end,
            months_service=months_service,
            years_service=years_service,
        )


# =========================================================================
# C1 — negative vacation balance must never be masked into a payment
# =========================================================================
class TestNegativeBalanceC1(VacationCase):
    """C1 / CT art. 72: excess days taken are worker DEBT, not income."""

    def test_negative_ledger_balance_is_preserved(self):
        self.add_entry(days_earned=10.0, accrual_month=date(2025, 1, 1))
        self.add_entry(days_taken=15.0, date=date(2025, 6, 1))
        wiz = self.wizard()
        wiz._compute_vacation_days()
        # Balance = -5 — the formula fallback (positive) must NOT run.
        self.assertEqual(wiz.vacation_days, -5.0)

    def test_zero_ledger_balance_is_preserved(self):
        self.add_entry(days_earned=10.0, accrual_month=date(2025, 1, 1))
        self.add_entry(days_taken=10.0, date=date(2025, 6, 1))
        wiz = self.wizard()
        wiz._compute_vacation_days()
        self.assertEqual(wiz.vacation_days, 0.0)

    def test_empty_ledger_falls_back_to_formula(self):
        wiz = self.wizard(months_service=12, years_service=3)
        wiz._compute_vacation_days()
        self.assertEqual(wiz.vacation_days, 15.0)

    def test_no_ledger_module_falls_back_to_formula(self):
        env = FakeEnv(DEFAULT_PARAMS, ledger_store=None)
        wiz = self.wizard(env=env, months_service=6, years_service=0)
        wiz._compute_vacation_days()
        self.assertEqual(wiz.vacation_days, 7.5)

    def test_positive_ledger_balance_used_verbatim(self):
        self.add_entry(days_earned=20.0, accrual_month=date(2025, 1, 1))
        self.add_entry(days_taken=5.0, date=date(2025, 6, 1))
        wiz = self.wizard()
        wiz._compute_vacation_days()
        self.assertEqual(wiz.vacation_days, 15.0)

    def test_negative_balance_becomes_debt_not_pay(self):
        self.add_entry(days_earned=10.0, accrual_month=date(2025, 1, 1))
        self.add_entry(days_taken=15.0, date=date(2025, 6, 1))
        wiz = self.wizard()
        wiz._compute_vacation_days()
        wiz._compute_vacation_pay()
        self.assertEqual(wiz.vacation_pay, 0.0)
        # 5 excess days valued at the art. 71 rate: wage 800 → 800/30 × 5.
        self.assertAlmostEqual(wiz.vacation_debt, 133.33, places=2)

    def test_total_subtracts_the_debt(self):
        self.add_entry(days_earned=10.0, accrual_month=date(2025, 1, 1))
        self.add_entry(days_taken=15.0, date=date(2025, 6, 1))
        wiz = self.wizard()
        wiz._compute_vacation_days()
        wiz._compute_vacation_pay()
        wiz.salary_proportional = 400.0
        wiz._compute_total()
        expected = CALC._money(400.0 - wiz.vacation_debt)
        self.assertAlmostEqual(wiz.total_a_pagar, expected, places=2)
        self.assertTrue(wiz.total_a_pagar < 400.0)

    def test_vacaciones_pay_rejects_negative_days(self):
        # The debt path converts the negative balance BEFORE calling the
        # calc library, which must still reject negative days.
        with self.assertRaises(ValueError):
            CALC.vacaciones_pay(800.0, -5.0)


# =========================================================================
# P7 — fondos de reserva: all pending years, not just the last one
# =========================================================================
class TestFondosReservaP7(VacationCase):
    """CT arts. 196/197: provisions accrue monthly from month 13."""

    def _wiz_fondos(self, date_start, date_end, wage=800.0,
                    accumulate=True):
        self.contract.date_start = date_start
        self.contract.wage = wage
        self.contract.l10n_ec_accumulate_reserve = accumulate
        wiz = self.wizard(date_end=date_end)
        wiz._compute_fondos_reserva()
        return wiz

    def test_multi_year_acumulado_pays_every_pending_month(self):
        # 2020-01-01 → 2026-06-30: 77 months of service; provisions from
        # month 13 = 65 pending months × 8.33% × 800.
        wiz = self._wiz_fondos(date(2020, 1, 1), date(2026, 6, 30))
        self.assertAlmostEqual(wiz.fondos_reserva, 65 * 66.64, places=2)

    def test_no_calendar_year_clamp(self):
        # The old bug counted only the termination year (5 months = 333.20).
        # The multi-year figure must be MUCH larger than one year's provision.
        wiz = self._wiz_fondos(date(2020, 1, 1), date(2026, 6, 30))
        one_year = 12 * 66.64
        self.assertTrue(wiz.fondos_reserva > 2 * one_year)

    def test_not_eligible_before_month_13(self):
        wiz = self._wiz_fondos(date(2025, 7, 1), date(2026, 6, 30))
        self.assertEqual(wiz.fondos_reserva, 0.0)

    def test_exact_one_year_of_service_has_no_pending(self):
        # 12 completed months: right born, zero pending provisions.
        wiz = self._wiz_fondos(date(2025, 1, 1), date(2026, 1, 1))
        self.assertEqual(wiz.fondos_reserva, 0.0)

    def test_monthly_option_not_paid_at_liquidation(self):
        wiz = self._wiz_fondos(
            date(2020, 1, 1), date(2026, 6, 30), accumulate=False
        )
        self.assertEqual(wiz.fondos_reserva, 0.0)

    def test_thirteen_months_gives_one_provision(self):
        # Hire 2025-01-01, end 2026-02-15: 13 completed months → the month
        # 13 provision pending = 1 × 66.64.
        wiz = self._wiz_fondos(date(2025, 1, 1), date(2026, 2, 15))
        self.assertAlmostEqual(wiz.fondos_reserva, 66.64, places=2)


# =========================================================================
# P9 — utilidades: individual share capped at 24 SBU (CT art. 97.1)
# =========================================================================
class TestUtilidadesP9(VacationCase):
    def _wiz_utilidades(self, income, expense, employee_days, total_days):
        env = FakeEnv(
            DEFAULT_PARAMS,
            ledger_store=self.store,
            cr=FakeCR(income=income, expense=expense),
            payslips=[
                FakePayslip(
                    self.employee,
                    date(2025, 1, 1),
                    date(2025, 12, 31),
                    days_worked=employee_days,
                ),
                FakePayslip(
                    FakeRef(8, "Other"),
                    date(2025, 1, 1),
                    date(2025, 12, 31),
                    days_worked=total_days - employee_days,
                ),
            ],
            contracts=[self.contract],
        )
        wiz = self.wizard(env=env, date_end=date(2026, 3, 1))
        wiz._compute_utilidades()
        return wiz

    def test_share_capped_at_24_sbu(self):
        # Huge profit: raw share way above 24 × 482 = 11,568 → capped.
        wiz = self._wiz_utilidades(
            income=10_000_000.0, expense=0.0,
            employee_days=250, total_days=500,
        )
        self.assertAlmostEqual(wiz.utilidades, 11568.0, places=2)

    def test_share_under_cap_passes_through(self):
        # Net profit 200,000 → 10% pool 20,000; worker 250/500 → 10,000.
        wiz = self._wiz_utilidades(
            income=200_000.0, expense=0.0,
            employee_days=250, total_days=500,
        )
        self.assertAlmostEqual(wiz.utilidades, 10000.0, places=2)

    def test_no_profit_no_share(self):
        wiz = self._wiz_utilidades(
            income=0.0, expense=50_000.0,
            employee_days=250, total_days=500,
        )
        self.assertEqual(wiz.utilidades, 0.0)


# =========================================================================
# V2 — CT art. 75: aging per accrual year + accumulation cap
#
# NOTE: like the ORM, every create() runs the constraints. A FRESH
# accrual created while an aged balance exists is rejected (art. 75) — so
# scenarios with both build the fresh entry first and backdate the aged
# one (historical records stay insertable; the cap bars NEW accumulation).
# =========================================================================
class TestAgingV2(VacationCase):
    def test_aging_split_by_accrual_year(self):
        # 15 days accrued 2025 (fresh), 15 days accrued 2022 (aged), 5
        # taken → FIFO consumption hits the OLDEST first: aged 10, fresh 15.
        self.add_entry(days_earned=15.0, accrual_month=date(2025, 6, 1))
        self.add_entry(days_earned=15.0, accrual_month=date(2022, 3, 1))
        self.add_entry(days_taken=5.0, date=date(2025, 9, 1))
        entries = self.store.search([("employee_id", "=", self.employee.id)])
        fresh, aged = entries.vacation_aging(as_of=date(2026, 12, 7))
        self.assertAlmostEqual(fresh, 15.0)
        self.assertAlmostEqual(aged, 10.0)

    def test_aging_boundary_three_years(self):
        # Accrual exactly 3 years before as_of is still FRESH; one day
        # older is aged (art. 75 limit = 3 periods).
        self.add_entry(days_earned=2.0, accrual_month=date(2023, 12, 7))
        self.add_entry(days_earned=3.0, accrual_month=date(2023, 12, 6))
        entries = self.store.search([("employee_id", "=", self.employee.id)])
        fresh, aged = entries.vacation_aging(as_of=date(2026, 12, 7))
        self.assertAlmostEqual(fresh, 2.0)
        self.assertAlmostEqual(aged, 3.0)

    def test_consumption_is_fifo_oldest_first(self):
        self.add_entry(days_earned=10.0, accrual_month=date(2026, 1, 1))
        self.add_entry(days_earned=10.0, accrual_month=date(2022, 1, 1))
        self.add_entry(days_taken=10.0, date=date(2026, 6, 1))
        entries = self.store.search([("employee_id", "=", self.employee.id)])
        fresh, aged = entries.vacation_aging(as_of=date(2026, 12, 7))
        # All 10 consumed days come out of the aged accrual first.
        self.assertAlmostEqual(fresh, 10.0)
        self.assertAlmostEqual(aged, 0.0)

    def test_accrual_year_computed(self):
        entry = self.add_entry(
            days_earned=1.25, accrual_month=date(2024, 5, 1)
        )
        Recordset([entry], self.store)._compute_accrual_year()
        self.assertEqual(entry.accrual_year, 2024)
        entry2 = self.add_entry(
            days_taken=1.0, date=date(2025, 7, 3), accrual_month=None
        )
        Recordset([entry2], self.store)._compute_accrual_year()
        self.assertEqual(entry2.accrual_year, 2025)

    def test_monthly_accrual_blocked_when_aged_accumulation(self):
        self.add_entry(days_earned=30.0, accrual_month=date(2022, 1, 1))
        before = len(self.store.entries)
        with self.assertLogs(LOGGER_NAME, level="WARNING"):
            self.model.run_monthly_accrual(date(2026, 12, 7))
        self.assertEqual(
            len(self.store.entries), before,
            "CT art. 75: no new accrual while aged days exist",
        )

    def test_monthly_accrual_runs_without_aged_accumulation(self):
        self.contract.date_start = date(2025, 1, 1)  # <5 yrs → no seniority
        self.model.run_monthly_accrual(date(2026, 3, 15))
        entries = self.store.search([("contract_id", "=", 1)])
        self.assertEqual(len(entries), 1)
        self.assertAlmostEqual(entries[0].days_earned, 1.25)
        self.assertEqual(entries[0].accrual_month, date(2026, 3, 1))

    def test_monthly_accrual_is_idempotent(self):
        self.model.run_monthly_accrual(date(2026, 3, 15))
        self.model.run_monthly_accrual(date(2026, 3, 28))
        entries = self.store.search([("contract_id", "=", 1)])
        self.assertEqual(len(entries), 1)

    def test_accumulation_cap_rejects_new_accrual(self):
        self.add_entry(days_earned=30.0, accrual_month=date(2022, 1, 1))
        with self.assertRaises(ValidationError):
            self.add_entry(days_earned=1.25, accrual_month=date(2026, 12, 1))

    def test_accumulation_cap_allows_consumption_entries(self):
        self.add_entry(days_earned=30.0, accrual_month=date(2022, 1, 1))
        # Consumption is never blocked — it REDUCES the accumulation.
        self.add_entry(days_taken=5.0, date=date(2026, 12, 1))


# =========================================================================
# V3 — CT art. 74: 100% surcharge on aged, non-enjoyed days
# =========================================================================
class TestSurchargeV3(VacationCase):
    def test_aged_days_paid_double_at_liquidation(self):
        # 10 fresh + 10 aged days, wage 800 →
        # 800/30 × (10 + 2×10) = 26.6667 × 30 = 800.00.
        self.add_entry(days_earned=10.0, accrual_month=date(2025, 3, 1))
        self.add_entry(days_earned=10.0, accrual_month=date(2022, 3, 1))
        wiz = self.wizard()
        wiz._compute_vacation_days()
        wiz._compute_vacation_pay()
        self.assertAlmostEqual(wiz.vacation_days, 20.0)
        self.assertAlmostEqual(wiz.vacation_pay, 800.00, places=2)

    def test_no_surcharge_when_nothing_aged(self):
        self.add_entry(days_earned=10.0, accrual_month=date(2025, 3, 1))
        wiz = self.wizard()
        wiz._compute_vacation_days()
        wiz._compute_vacation_pay()
        self.assertAlmostEqual(wiz.vacation_pay, 266.67, places=2)

    def test_surcharge_never_exceeds_payable_days(self):
        # Manual vacation_days override (2) with aged ledger days (10):
        # only 2 days are payable and at most 2 can be surcharged.
        self.add_entry(days_earned=10.0, accrual_month=date(2022, 3, 1))
        wiz = self.wizard()
        wiz.vacation_days = 2.0
        wiz._compute_vacation_pay()
        self.assertAlmostEqual(
            wiz.vacation_pay, 2.0 * 800.0 / 30.0 * 2.0, places=2
        )


# =========================================================================
# V4 — CT art. 69: vacation-pay advance, settled when the fraction starts
# =========================================================================
class TestAdvanceV4(VacationCase):
    def test_advance_requires_fraction_start(self):
        with self.assertRaises(ValidationError):
            self.add_entry(days_paid_advance=5.0)
        self.add_entry(days_earned=15.0, accrual_month=date(2026, 1, 1))
        with self.assertRaises(ValidationError):
            self.add_entry(days_paid_advance=5.0)

    def test_advance_requires_accrued_balance(self):
        with self.assertRaises(ValidationError):
            self.add_entry(
                days_paid_advance=5.0, fraction_start=date(2026, 7, 1)
            )

    def test_advance_cannot_combine_with_cash_liquidation(self):
        self.add_entry(days_earned=15.0, accrual_month=date(2026, 1, 1))
        with self.assertRaises(ValidationError):
            self.add_entry(
                days_paid_advance=5.0,
                days_paid=5.0,
                fraction_start=date(2026, 7, 1),
                termination_settlement=True,
            )

    def test_advance_cannot_exceed_balance(self):
        self.add_entry(days_earned=3.0, accrual_month=date(2026, 1, 1))
        with self.assertRaises(ValidationError):
            self.add_entry(
                days_paid_advance=5.0, fraction_start=date(2026, 7, 1)
            )

    def test_advance_settled_when_fraction_starts(self):
        self.add_entry(days_earned=15.0, accrual_month=date(2026, 1, 1))
        advance = self.add_entry(
            days_paid_advance=5.0, fraction_start=date(2026, 7, 1)
        )
        self.assertFalse(advance.advance_settled)
        # Recording the taken fraction settles the advance (art. 69).
        self.add_entry(
            days_taken=5.0,
            date=date(2026, 7, 1),
            fraction_start=date(2026, 7, 1),
            fraction_end=date(2026, 7, 5),
        )
        self.assertTrue(advance.advance_settled)

    def test_settle_advances_by_reference_date(self):
        self.add_entry(days_earned=15.0, accrual_month=date(2026, 1, 1))
        advance = self.add_entry(
            days_paid_advance=5.0, fraction_start=date(2026, 7, 1)
        )
        settled = self.model.settle_advances(date(2026, 7, 15))
        self.assertIn(advance, settled)
        self.assertTrue(advance.advance_settled)
        # Idempotent: nothing left to settle.
        self.assertEqual(len(self.model.settle_advances(date(2026, 7, 15))), 0)

    def test_unsettled_advance_deducted_at_liquidation(self):
        self.add_entry(days_earned=15.0, accrual_month=date(2026, 1, 1))
        self.add_entry(
            days_paid_advance=5.0,
            vacation_pay_advance=100.0,
            fraction_start=date(2027, 1, 1),
        )
        wiz = self.wizard()
        wiz._compute_vacation_days()
        wiz._compute_vacation_pay()
        self.assertAlmostEqual(wiz.vacation_debt, 100.0, places=2)

    def test_advance_without_money_valued_at_settlement_rate(self):
        self.add_entry(days_earned=15.0, accrual_month=date(2026, 1, 1))
        self.add_entry(
            days_paid_advance=5.0, fraction_start=date(2027, 1, 1)
        )
        wiz = self.wizard()
        wiz._compute_vacation_days()
        wiz._compute_vacation_pay()
        # 5 days at wage/30 = 800/30 × 5.
        self.assertAlmostEqual(wiz.vacation_debt, 133.33, places=2)

    def test_settled_advance_not_deducted(self):
        self.add_entry(days_earned=15.0, accrual_month=date(2026, 1, 1))
        self.add_entry(
            days_paid_advance=5.0,
            vacation_pay_advance=100.0,
            fraction_start=date(2026, 7, 1),
            advance_settled=True,
        )
        wiz = self.wizard()
        wiz._compute_vacation_days()
        wiz._compute_vacation_pay()
        self.assertAlmostEqual(wiz.vacation_debt, 0.0, places=2)

    def test_advance_does_not_reduce_day_balance(self):
        # The advance is money, not days: the balance is untouched until
        # the days are actually taken.
        self.add_entry(days_earned=15.0, accrual_month=date(2026, 1, 1))
        self.add_entry(
            days_paid_advance=5.0, fraction_start=date(2026, 7, 1)
        )
        wiz = self.wizard()
        wiz._compute_vacation_days()
        self.assertAlmostEqual(wiz.vacation_days, 15.0)

    def test_cash_compensation_still_blocked_while_employed(self):
        # CT art. 72 unchanged: days_paid without a termination settlement
        # on an open contract is rejected.
        with self.assertRaises(ValidationError):
            self.add_entry(days_paid=5.0)


if __name__ == "__main__":
    unittest.main()
