# -*- coding: utf-8 -*-
"""
Standalone tests: Art. 17 CT +35% surcharge applied to payslip pay (CT4).

PURE PYTHON (stdlib ``unittest`` only) — no Odoo runtime required.  The
tests exercise the REAL ``_compute_totals`` in
``l10n_ec_hr_payroll/models/l10n_ec_payslip.py`` and the pure library
``l10n_ec_payroll_calc.py``: only the Odoo framework glue is replaced by
a minimal import-time mock and the ORM parameter store by an in-memory
fake.  No business logic is duplicated.

Covered (CT4 — Art. 17 CT):
* eventual/ocasional contracts: the hour base is multiplied by
  (1 + surcharge_pct/100) — e.g. +35% — before computing pay.
* contracts without a surcharge are untouched.

Run directly:
    python3 tests/unit/test_payslip_surcharge_standalone.py
or via pytest from the repo root:
    python3 -m pytest tests/unit/test_payslip_surcharge_standalone.py -q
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
_CALC_FILE = os.path.join(_MODELS_DIR, "l10n_ec_payroll_calc.py")

_PKG = "_test_pkg_l10n_ec_hr_payroll"


# =========================================================================
# Odoo framework mock (import machinery only — no business logic)
# =========================================================================
def _load_model_module():
    """Import the real payslip file against a mocked Odoo framework.

    ``l10n_ec_payslip`` imports its pure sibling ``l10n_ec_payroll_calc``
    relatively, so the file is loaded as a member of a synthetic package
    whose ``__path__`` is the real models directory.  The fake ``odoo``
    package is installed in ``sys.modules`` ONLY while the model
    executes, then restored.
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


def _load_calc_module():
    """Import the pure payroll calculation library (no Odoo imports)."""
    spec = importlib.util.spec_from_file_location(
        "l10n_ec_payroll_calc_standalone", _CALC_FILE
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


MODEL, UserError, ValidationError = _load_model_module()
calc = _load_calc_module()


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
    "l10n_ec.horas_suplementarias_recargo": "50",
    "l10n_ec.horas_extraordinarias_recargo": "100",
    "l10n_ec.trabajo_nocturno_recargo": "25",
}


class PayslipRecord(MODEL.L10nEcPayslip):
    """1-record recordset with fake ORM services."""

    def __iter__(self):
        return iter((self,))

    def __init__(self, surcharge_pct=0.0, **attrs):
        self.env = {"ir.config_parameter": _FakeICP(_PAYROLL_PARAMS)}
        self.contract_id = types.SimpleNamespace(
            l10n_ec_contract_surcharge_pct=surcharge_pct
        )
        self.wage = 1000.0
        self.overtime_hours = 0.0
        self.supplementary_hours = 0.0
        self.night_hours = 0.0
        self.commission = 0.0
        self.bonus = 0.0
        for name, value in attrs.items():
            setattr(self, name, value)


# =========================================================================
# Pure library — Art. 17 CT surcharge factor
# =========================================================================
class TestArt17SurchargeFactor(unittest.TestCase):
    def test_factor_35_percent(self):
        self.assertAlmostEqual(calc.art_17_surcharge_factor(35.0), 1.35)

    def test_factor_zero(self):
        self.assertAlmostEqual(calc.art_17_surcharge_factor(0.0), 1.0)

    def test_negative_surcharge_rejected(self):
        with self.assertRaises(ValueError):
            calc.art_17_surcharge_factor(-1.0)


# =========================================================================
# Real model logic — _compute_totals applies the surcharge (CT4)
# =========================================================================
class TestPayslipSurchargeApplied(unittest.TestCase):
    def test_total_income_with_35_percent_surcharge(self):
        """CT4 — Art. 17 CT: wage $1000 → base $1350 with +35%."""
        rec = PayslipRecord(surcharge_pct=35.0)
        rec._compute_totals()
        self.assertAlmostEqual(rec.total_income, 1350.0, places=2)

    def test_total_income_without_surcharge(self):
        rec = PayslipRecord(surcharge_pct=0.0)
        rec._compute_totals()
        self.assertAlmostEqual(rec.total_income, 1000.0, places=2)

    def test_overtime_uses_surcharged_hour_base(self):
        """CT4: 10 suplementary hours on the surcharged hour base."""
        rec = PayslipRecord(surcharge_pct=35.0, overtime_hours=10.0)
        rec._compute_totals()
        # hour base = 1000/240 × 1.35 = 5.625; +50% → 8.4375/h × 10 = 84.38
        self.assertAlmostEqual(rec.total_income, 1350.0 + 84.38, places=2)

    def test_contract_without_surcharge_field_defaults_zero(self):
        rec = PayslipRecord()
        rec.contract_id = types.SimpleNamespace()  # no surcharge attribute
        rec._compute_totals()
        self.assertAlmostEqual(rec.total_income, 1000.0, places=2)

    def test_params_read_from_configuration(self):
        rec = PayslipRecord(surcharge_pct=35.0)
        rec._compute_totals()
        self.assertIn(
            "l10n_ec.horas_suplementarias_recargo",
            rec.env["ir.config_parameter"].requested,
        )


if __name__ == "__main__":
    unittest.main()
