# -*- coding: utf-8 -*-
"""
Standalone tests: Ecuadorian contract types — Código del Trabajo
arts. 15, 17, 21 (CT2, CT3, CT5).

PURE PYTHON (stdlib ``unittest`` only) — no Odoo runtime required.  The
tests exercise the REAL logic in
``l10n_ec_contract_types/models/hr_contract_ec.py`` and
``l10n_ec_contract_types/models/contract_type.py`` plus their pure rule
library ``contract_rules.py``: only the Odoo framework glue is replaced
by a minimal import-time mock.  No business logic is duplicated.

Covered:
* CT2 — Art. 17 CT: occasional contracts accumulate over the year
  (<= 30 days), not just per contract.
* CT3 — Art. 21 CT: the missing mandatory clauses (execution form,
  duration, sanctions) are fields AND validated.
* CT5 — Art. 15 CT: the 15% plantilla cap on simultaneous trial periods
  is enforced as a headcount check.

Run directly:
    python3 tests/unit/test_contract_rules_standalone.py
or via pytest from the repo root:
    python3 -m pytest tests/unit/test_contract_rules_standalone.py -q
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
_MODELS_DIR = os.path.join(_REPO_ROOT, "l10n_ec_contract_types", "models")
_RULES_FILE = os.path.join(_MODELS_DIR, "contract_rules.py")

_PKG = "_test_pkg_l10n_ec_contract_types"


# =========================================================================
# Odoo framework mock (import machinery only — no business logic)
# =========================================================================
def _load_model_modules():
    """Import the real model files against a mocked Odoo framework."""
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

    class _Model:
        """Base model stub."""

        def ensure_one(self):
            return self

        def search(self, domain, limit=None):
            return []

        def search_count(self, domain):
            return 0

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
    modules = {}
    try:
        for name in ("contract_rules", "contract_type", "hr_contract_ec"):
            spec = importlib.util.spec_from_file_location(
                "%s.%s" % (_PKG, name), os.path.join(_MODELS_DIR, name + ".py")
            )
            module = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = module
            spec.loader.exec_module(module)
            modules[name] = module
    finally:
        for name, mod in saved.items():
            if mod is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = mod
    return modules, UserError, ValidationError


def _load_rules_module():
    """Import the pure rule library (no Odoo imports)."""
    spec = importlib.util.spec_from_file_location(
        "contract_rules_standalone", _RULES_FILE
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


MODULES, UserError, ValidationError = _load_model_modules()
rules = _load_rules_module()
HrContract = MODULES["hr_contract_ec"].HrContract
ContractType = MODULES["contract_type"].L10nEcContractType


class _FakeRecordSet(list):
    def mapped(self, name):
        return [getattr(record, name) for record in self]


class ContractRecord(HrContract):
    """1-record recordset with fake ORM services."""

    def __iter__(self):
        return iter((self,))

    def __init__(self, prior_contracts=(), trial_count=0, active_employees=0):
        self._prior_contracts = list(prior_contracts)
        self._trial_count = trial_count
        self._active_employees = active_employees
        self.searched_domains = []

    def search(self, domain, limit=None):
        self.searched_domains.append(list(domain))
        return _FakeRecordSet(self._prior_contracts)

    def search_count(self, domain):
        self.searched_domains.append(list(domain))
        return self._trial_count


class TypeRecord(ContractType):
    def __iter__(self):
        return iter((self,))


class FakeEmployeeModel:
    def __init__(self, count):
        self._count = count
        self.domains = []

    def search_count(self, domain):
        self.domains.append(list(domain))
        return self._count


def _ctype(code="ocasional", max_days=30, is_trial=False, cap_pct=15.0):
    ctype = TypeRecord()
    ctype.id = 1
    ctype.name = code
    ctype.code = code
    ctype.max_duration_days = max_days
    ctype.is_trial = is_trial
    ctype.trial_max_days = 90
    ctype.trial_max_percent = cap_pct
    ctype.is_part_time = False
    return ctype


def _contract(start, end, ctype, **attrs):
    rec = ContractRecord(
        prior_contracts=attrs.pop("prior_contracts", ()),
        trial_count=attrs.pop("trial_count", 0),
        active_employees=attrs.pop("active_employees", 0),
    )
    rec.id = attrs.pop("id", 100)
    rec.name = "Contrato"
    rec.employee_id = types.SimpleNamespace(id=5, name="Juan")
    rec.company_id = types.SimpleNamespace(id=3)
    rec.l10n_ec_contract_type_id = ctype
    rec.date_start = start
    rec.date_end = end
    rec.l10n_ec_is_domestic = False
    for name, value in attrs.items():
        setattr(rec, name, value)
    return rec


# =========================================================================
# Pure rule library
# =========================================================================
class TestPureRules(unittest.TestCase):
    def test_accumulated_duration_days(self):
        self.assertEqual(rules.accumulated_duration_days(25, [25, 5]), 55)

    def test_exceeds_accumulated_limit_two_25_day_contracts(self):
        """CT2 — Art. 17 CT: 25 + 25 = 50 > 30."""
        self.assertTrue(rules.exceeds_accumulated_limit(25, [25], 30))

    def test_exceeds_accumulated_limit_at_limit_is_ok(self):
        self.assertFalse(rules.exceeds_accumulated_limit(25, [5], 30))

    def test_exceeds_accumulated_limit_single_31_days(self):
        self.assertTrue(rules.exceeds_accumulated_limit(31, [], 30))

    def test_missing_mandatory_clauses_all_present(self):
        values = {
            "l10n_ec_clause_nature": "Servicios",
            "l10n_ec_clause_execution_form": "Presencial",
            "l10n_ec_clause_salary_payment": "Mensual",
            "l10n_ec_clause_duration": "Indefinido",
            "l10n_ec_clause_workplace": "Quito",
            "l10n_ec_clause_schedule": "L-V",
            "l10n_ec_clause_sanctions": "Ley",
        }
        self.assertEqual(rules.missing_mandatory_clauses(values), [])

    def test_missing_mandatory_clauses_reports_art21_labels(self):
        """CT3 — Art. 21 CT: missing clause labels are reported."""
        missing = rules.missing_mandatory_clauses({})
        self.assertIn("Forma de ejecución del trabajo", missing)
        self.assertIn("Duración del contrato", missing)
        self.assertIn("Faltas y sanciones", missing)

    def test_trial_headcount_violation_at_cap(self):
        """CT5 — Art. 15 CT: 3 of 20 = 15% exactly is allowed."""
        self.assertIsNone(rules.trial_headcount_violation(3, 20, 15.0))

    def test_trial_headcount_violation_over_cap(self):
        message = rules.trial_headcount_violation(4, 20, 15.0)
        self.assertIsNotNone(message)
        self.assertIn("Art. 15", message)

    def test_trial_headcount_violation_single_worker(self):
        """1 of 6 workers = 16.7% > 15%."""
        self.assertIsNotNone(rules.trial_headcount_violation(1, 6, 15.0))
        self.assertIsNone(rules.trial_headcount_violation(1, 7, 15.0))


# =========================================================================
# CT2 — Art. 17 CT: occasional accumulation
# =========================================================================
class TestOccasionalAccumulation(unittest.TestCase):
    def _run(self, start, end, ctype, **attrs):
        rec = _contract(start, end, ctype, **attrs)
        rec._check_contract_type_duration()
        return rec

    def test_single_25_day_contract_ok(self):
        self._run(
            datetime.date(2026, 1, 1), datetime.date(2026, 1, 25),
            _ctype("ocasional", 30),
        )

    def test_single_31_day_contract_rejected(self):
        with self.assertRaises(ValidationError):
            self._run(
                datetime.date(2026, 1, 1), datetime.date(2026, 1, 31),
                _ctype("ocasional", 30),
            )

    def test_two_25_day_contracts_rejected(self):
        """CT2 — 25 + 25 = 50 days in one year > 30 (Art. 17 CT)."""
        prior = types.SimpleNamespace(
            date_start=datetime.date(2025, 3, 1),
            date_end=datetime.date(2025, 3, 25),
        )
        with self.assertRaises(ValidationError) as ctx:
            self._run(
                datetime.date(2026, 1, 1), datetime.date(2026, 1, 25),
                _ctype("ocasional", 30),
                prior_contracts=(prior,),
            )
        self.assertIn("Art. 17", str(ctx.exception))

    def test_25_plus_5_days_accepted(self):
        """30 accumulated days = at the limit, allowed."""
        prior = types.SimpleNamespace(
            date_start=datetime.date(2025, 10, 1),
            date_end=datetime.date(2025, 10, 5),
        )
        self._run(
            datetime.date(2026, 1, 1), datetime.date(2026, 1, 25),
            _ctype("ocasional", 30),
            prior_contracts=(prior,),
        )

    def test_prior_search_scoped_to_employee(self):
        rec = self._run(
            datetime.date(2026, 1, 1), datetime.date(2026, 1, 25),
            _ctype("ocasional", 30),
        )
        domains = rec.searched_domains
        self.assertTrue(domains)
        self.assertIn(("employee_id", "=", 5), domains[0])

    def test_eventual_accumulation_still_enforced(self):
        """Regression: eventual keeps its own 180/365 accumulation."""
        prior = types.SimpleNamespace(
            date_start=datetime.date(2025, 5, 1),
            date_end=datetime.date(2025, 7, 29),  # 90 días
        )
        with self.assertRaises(ValidationError):
            self._run(
                datetime.date(2026, 1, 1), datetime.date(2026, 4, 9),
                _ctype("eventual", 180),
                prior_contracts=(prior,),
            )


# =========================================================================
# CT3 — Art. 21 CT: mandatory clauses
# =========================================================================
class TestMandatoryClauses(unittest.TestCase):
    def _run(self, ctype, **clauses):
        rec = _contract(
            datetime.date(2026, 1, 1), None, ctype,
            l10n_ec_clause_nature=clauses.get("nature", "Servicios"),
            l10n_ec_clause_workplace=clauses.get("workplace", "Quito"),
            l10n_ec_clause_salary_payment=clauses.get("payment", "Mensual"),
            l10n_ec_clause_schedule=clauses.get("schedule", "L-V"),
            l10n_ec_clause_execution_form=clauses.get("execution_form"),
            l10n_ec_clause_duration=clauses.get("duration"),
            l10n_ec_clause_sanctions=clauses.get("sanctions"),
        )
        rec._check_mandatory_clauses()
        return rec

    def test_new_fields_exist_on_model(self):
        """CT3: the 3 missing Art. 21 clauses are real fields."""
        for name in (
            "l10n_ec_clause_execution_form",
            "l10n_ec_clause_duration",
            "l10n_ec_clause_sanctions",
        ):
            self.assertTrue(hasattr(HrContract, name), name)

    def test_missing_new_clauses_rejected(self):
        """CT3 — Art. 21 CT: the 3 new clauses are mandatory."""
        with self.assertRaises(ValidationError) as ctx:
            self._run(_ctype("indefinido", 0))
        message = str(ctx.exception)
        self.assertIn("Art. 21", message)
        self.assertIn("Forma de ejecución del trabajo", message)
        self.assertIn("Duración del contrato", message)
        self.assertIn("Faltas y sanciones", message)

    def test_all_clauses_accepted(self):
        self._run(
            _ctype("indefinido", 0),
            execution_form="Presencial",
            duration="Indefinido",
            sanctions="Régimen disciplinario interno",
        )

    def test_without_contract_type_skips_check(self):
        rec = _contract(datetime.date(2026, 1, 1), None, False)
        rec._check_mandatory_clauses()


# =========================================================================
# CT5 — Art. 15 CT: 15% plantilla cap
# =========================================================================
class TestTrialHeadcount(unittest.TestCase):
    def test_type_method_raises_over_cap(self):
        with self.assertRaises(ValidationError):
            _ctype("prueba", 90, is_trial=True)._l10n_ec_check_trial_headcount(
                4, 20
            )

    def test_type_method_allows_at_cap(self):
        _ctype("prueba", 90, is_trial=True)._l10n_ec_check_trial_headcount(3, 20)

    def test_constraint_rejects_over_cap(self):
        ctype = _ctype("prueba", 90, is_trial=True)
        rec = _contract(
            datetime.date(2026, 1, 1), datetime.date(2026, 3, 1), ctype,
            trial_count=4,
        )
        rec.env = {"hr.employee": FakeEmployeeModel(20)}
        with self.assertRaises(ValidationError) as ctx:
            rec._check_trial_headcount()
        self.assertIn("Art. 15", str(ctx.exception))

    def test_constraint_allows_under_cap(self):
        ctype = _ctype("prueba", 90, is_trial=True)
        rec = _contract(
            datetime.date(2026, 1, 1), datetime.date(2026, 3, 1), ctype,
            trial_count=2,
        )
        rec.env = {"hr.employee": FakeEmployeeModel(20)}
        rec._check_trial_headcount()

    def test_constraint_skips_non_trial(self):
        ctype = _ctype("indefinido", 0)
        rec = _contract(
            datetime.date(2026, 1, 1), None, ctype,
            trial_count=100,
        )
        rec.env = {"hr.employee": FakeEmployeeModel(1)}
        rec._check_trial_headcount()

    def test_constraint_counts_open_trial_contracts(self):
        ctype = _ctype("prueba", 90, is_trial=True)
        rec = _contract(
            datetime.date(2026, 1, 1), datetime.date(2026, 3, 1), ctype,
            trial_count=3,
        )
        rec.env = {"hr.employee": FakeEmployeeModel(20)}
        rec._check_trial_headcount()
        trial_domain = rec.searched_domains[0]
        self.assertIn(("l10n_ec_contract_type_id.is_trial", "=", True), trial_domain)
        self.assertIn(("state", "in", ("draft", "open")), trial_domain)


if __name__ == "__main__":
    unittest.main()
