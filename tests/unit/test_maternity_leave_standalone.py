# -*- coding: utf-8 -*-
"""
Standalone tests: maternity/paternity leave — Código del Trabajo
arts. 152-154 (M1, M2, M3).

PURE PYTHON (stdlib ``unittest`` only) — no Odoo runtime required.  The
tests exercise the REAL logic in
``l10n_ec_maternity_leave/models/maternity_leave.py`` and its pure
calculation library ``maternity_calc.py``: only the Odoo framework glue
(``odoo.models`` / ``odoo.fields`` / ``odoo.api``) is replaced by a
minimal import-time mock.  No business logic is duplicated or mirrored.

Covered:
* M2 — Art. 152 CT: maternity 84 days + 5 (cesarean/multiple birth)
  + 8 (premature birth).
* M3 — Art. 152 CT: paternity = 15 *business* days ("días hábiles"):
  Sundays and ``l10n_ec.holiday`` dates are NOT counted.
* M1 — paternity is 15 days cited to Art. 152 CT everywhere (no stale
  "10 días" and no Art. 153 citations left).

Run directly:
    python3 tests/unit/test_maternity_leave_standalone.py
or via pytest from the repo root:
    python3 -m pytest tests/unit/test_maternity_leave_standalone.py -q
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
_MODELS_DIR = os.path.join(_REPO_ROOT, "l10n_ec_maternity_leave", "models")
_MODEL_FILE = os.path.join(_MODELS_DIR, "maternity_leave.py")
_CALC_FILE = os.path.join(_MODELS_DIR, "maternity_calc.py")
_MANIFEST = os.path.join(_REPO_ROOT, "l10n_ec_maternity_leave", "__manifest__.py")
_PAYROLL_XML = os.path.join(
    _REPO_ROOT, "l10n_ec_hr_payroll", "data", "l10n_ec_payroll_data.xml"
)

_PKG = "_test_pkg_l10n_ec_maternity_leave"


# =========================================================================
# Odoo framework mock (import machinery only — no business logic)
# =========================================================================
def _load_model_module():
    """Import the real model file against a mocked Odoo framework.

    The model imports its pure sibling ``maternity_calc`` relatively, so
    the file is loaded as a member of a synthetic package whose
    ``__path__`` is the real models directory.  The fake ``odoo`` package
    is installed in ``sys.modules`` ONLY while the model executes, then
    restored.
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

    class _Model:
        """Base model stub: records super() calls."""

        def ensure_one(self):
            return self

        def create(self, vals_list):
            self._super_create_vals = list(vals_list)
            records = [types.SimpleNamespace(**vals) for vals in vals_list]
            self._super_create_result = records
            return records

        def write(self, vals):
            for name, value in vals.items():
                setattr(self, name, value)
            return True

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
            "%s.maternity_leave" % _PKG, _MODEL_FILE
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
    return module, ValidationError


def _load_calc_module():
    """Import the pure calculation library (no Odoo imports)."""
    spec = importlib.util.spec_from_file_location(
        "maternity_calc_standalone", _CALC_FILE
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


MODEL, ValidationError = _load_model_module()
calc = _load_calc_module()


# A single leave record is a 1-record recordset: iterable over itself.
LeaveRecord = type(
    "LeaveRecord",
    (MODEL.L10nEcMaternityLeave,),
    {"__iter__": lambda self: iter((self,))},
)


class _FakeRecordSet(list):
    def mapped(self, name):
        return [getattr(record, name) for record in self]


class _FakeHolidayModel:
    """In-memory l10n_ec.holiday: records every search domain."""

    def __init__(self, dates=()):
        self._dates = list(dates)
        self.domains = []

    def search(self, domain):
        self.domains.append(list(domain))
        return _FakeRecordSet(
            types.SimpleNamespace(date=day) for day in self._dates
        )


# =========================================================================
# Pure calculation library — Art. 152 CT (M2, M3)
# =========================================================================
class TestLegalDays(unittest.TestCase):
    """M2 — Art. 152 CT: maternity extensions +5 (cesarean/multiple),
    +8 (premature)."""

    def test_maternity_base_84_days(self):
        self.assertEqual(calc.legal_days("maternity"), 84)

    def test_maternity_cesarean_or_multiple_plus_5(self):
        self.assertEqual(
            calc.legal_days("maternity", is_cesarean_or_multiple=True), 89
        )

    def test_maternity_premature_plus_8(self):
        self.assertEqual(calc.legal_days("maternity", is_premature=True), 92)

    def test_maternity_both_extensions(self):
        self.assertEqual(
            calc.legal_days(
                "maternity", is_cesarean_or_multiple=True, is_premature=True
            ),
            97,
        )

    def test_paternity_15_days_ignores_maternity_extensions(self):
        self.assertEqual(
            calc.legal_days(
                "paternity", is_cesarean_or_multiple=True, is_premature=True
            ),
            15,
        )

    def test_adoption_56_days(self):
        self.assertEqual(calc.legal_days("adoption"), 56)

    def test_extension_150_days(self):
        self.assertEqual(calc.legal_days("extension"), 150)

    def test_unknown_type_zero(self):
        self.assertEqual(calc.legal_days("bogus"), 0)


class TestPaternityBusinessDays(unittest.TestCase):
    """M3 — Art. 152 CT: paternity = 15 días hábiles.  Sundays and
    l10n_ec.holiday dates are not counted (2026-01-05 is a Monday)."""

    def test_paternity_end_skips_sundays(self):
        # Mon 2026-01-05 + 15 business days (Mon-Sat) -> Wed 2026-01-21.
        self.assertEqual(
            calc.leave_end_date("paternity", datetime.date(2026, 1, 5)),
            datetime.date(2026, 1, 21),
        )

    def test_paternity_end_is_not_calendar_days(self):
        # The old calendar-day math gave 2026-01-19 (+14 calendar days).
        self.assertNotEqual(
            calc.leave_end_date("paternity", datetime.date(2026, 1, 5)),
            datetime.date(2026, 1, 19),
        )

    def test_paternity_end_skips_holidays(self):
        end = calc.leave_end_date(
            "paternity",
            datetime.date(2026, 1, 5),
            holidays=(datetime.date(2026, 1, 13),),
        )
        self.assertEqual(end, datetime.date(2026, 1, 22))

    def test_paternity_start_on_sunday_counts_next_business_day(self):
        # Sun 2026-01-04 does not count; the 15th business day is 2026-01-21.
        self.assertEqual(
            calc.leave_end_date("paternity", datetime.date(2026, 1, 4)),
            datetime.date(2026, 1, 21),
        )

    def test_maternity_end_uses_calendar_days(self):
        self.assertEqual(
            calc.leave_end_date("maternity", datetime.date(2026, 1, 5)),
            datetime.date(2026, 3, 29),  # +83 días
        )

    def test_maternity_end_with_extensions(self):
        end = calc.leave_end_date(
            "maternity",
            datetime.date(2026, 1, 5),
            is_cesarean_or_multiple=True,
            is_premature=True,
        )
        self.assertEqual(end, datetime.date(2026, 4, 11))  # +96 días

    def test_add_business_days_rejects_non_positive(self):
        with self.assertRaises(ValueError):
            calc.add_business_days(datetime.date(2026, 1, 5), 0)


# =========================================================================
# Real model logic — compute + create (M2, M3)
# =========================================================================
class TestModelComputeAndCreate(unittest.TestCase):
    def test_compute_legal_days_with_extensions(self):
        """M2: _compute_legal_days adds both Art. 152 extensions."""
        rec = LeaveRecord()
        rec.leave_type = "maternity"
        rec.is_cesarean_or_multiple = True
        rec.is_premature = True
        rec._compute_legal_days()
        self.assertEqual(rec.legal_days, 97)

    def test_compute_legal_days_paternity(self):
        rec = LeaveRecord()
        rec.leave_type = "paternity"
        rec.is_cesarean_or_multiple = False
        rec.is_premature = False
        rec._compute_legal_days()
        self.assertEqual(rec.legal_days, 15)

    def test_create_maternity_date_end_with_extensions(self):
        """M2: date_end = start + 97 - 1 days with both extensions."""
        rec = LeaveRecord()
        rec.env = {}
        vals = {
            "leave_type": "maternity",
            "date_start": "2026-01-05",
            "is_cesarean_or_multiple": True,
            "is_premature": True,
        }
        rec.create([vals])
        self.assertEqual(
            vals["date_end"], datetime.date(2026, 1, 5) + datetime.timedelta(days=96)
        )

    def test_create_paternity_uses_business_days(self):
        """M3: date_end = 15th business day, Sundays/holidays skipped."""
        holiday_model = _FakeHolidayModel()
        rec = LeaveRecord()
        rec.env = {"l10n_ec.holiday": holiday_model}
        vals = {"leave_type": "paternity", "date_start": "2026-01-05"}
        rec.create([vals])
        self.assertEqual(vals["date_end"], datetime.date(2026, 1, 21))
        self.assertTrue(holiday_model.domains, "holidays must be queried")

    def test_create_paternity_skips_seeded_holiday(self):
        holiday_model = _FakeHolidayModel([datetime.date(2026, 1, 13)])
        rec = LeaveRecord()
        rec.env = {"l10n_ec.holiday": holiday_model}
        vals = {"leave_type": "paternity", "date_start": "2026-01-05"}
        rec.create([vals])
        self.assertEqual(vals["date_end"], datetime.date(2026, 1, 22))

    def test_create_keeps_explicit_date_end(self):
        rec = LeaveRecord()
        rec.env = {}
        vals = {
            "leave_type": "maternity",
            "date_start": "2026-01-05",
            "date_end": datetime.date(2026, 2, 1),
        }
        rec.create([vals])
        self.assertEqual(vals["date_end"], datetime.date(2026, 2, 1))


# =========================================================================
# Citations (M1): paternity = 15 días (Art. 152), no stale "10 días"
# =========================================================================
def _read(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


class TestCitations(unittest.TestCase):
    def test_model_source_has_no_stale_10_days(self):
        self.assertNotIn("10 días", _read(_MODEL_FILE))

    def test_model_source_cites_art_152_for_paternity(self):
        source = _read(_MODEL_FILE)
        self.assertIn("Paternidad (Art. 152)", source)
        self.assertIn("15 días hábiles", source)
        self.assertNotIn("Art. 153", source)

    def test_manifest_paternity_15_days(self):
        source = _read(_MANIFEST)
        self.assertIn("15 días", source)
        self.assertNotIn("10 días", source)
        self.assertNotIn("Art. 153", source)

    def test_payroll_data_paternity_comment(self):
        source = _read(_PAYROLL_XML)
        self.assertIn("Paternidad: 15 días (Art. 152)", source)
        self.assertNotIn("10 días", source)


if __name__ == "__main__":
    unittest.main()
