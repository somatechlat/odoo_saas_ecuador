# -*- coding: utf-8 -*-
"""
Standalone tests: external audit engagement deadline (SCVS) —
Ley de Compañías Arts. 321-324.

PURE PYTHON (stdlib ``unittest`` only) — no Odoo runtime required.  The
tests exercise the REAL model logic in
``l10n_ec_company_financial/models/external_audit.py``: only the Odoo
framework glue (``odoo.models`` / ``odoo.fields`` / ``odoo.api``) is
replaced by a minimal import-time mock.  No business logic is duplicated
or mirrored here.

Covered (per Ley de Compañías arts. 321-324):
* Art. 321: the auditor must be engaged UP TO 90 days before the fiscal
  year end, i.e. the engagement date must be AT LEAST 90 days before the
  close (``days_before >= 90``).  Engaging later than that is illegal.
* Exactly 90 days of anticipation is valid; 89 days is not.
* An engagement dated after the close is invalid.
* Art. 321: SCVS notification within 30 days of the engagement.
* Art. 324: report delivery.

Run directly:
    python3 tests/unit/test_external_audit_standalone.py
or via pytest from the repo root:
    python3 -m pytest tests/unit/test_external_audit_standalone.py -q
"""
import importlib.util
import os
import sys
import types
import unittest
from datetime import date

_REPO_ROOT = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)
_MODEL_PATH = os.path.join(
    _REPO_ROOT, "l10n_ec_company_financial", "models", "external_audit.py"
)


# =========================================================================
# Odoo framework mock (import machinery only — no business logic)
# =========================================================================
def _load_model_module():
    """Import the real model file against a mocked Odoo framework.

    The fake ``odoo`` package is installed in ``sys.modules`` ONLY while
    the model file executes, then restored, so the rest of the test suite
    keeps seeing the real import state.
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

    class _DateField:
        """Field factory AND date API (fields.Date(...), fields.Date.today())."""

        def __init__(self, *args, **kwargs):
            self.args = args
            self.kwargs = kwargs

        @staticmethod
        def today():
            return date.today()

        @staticmethod
        def context_today(record, timestamp=None):
            return date.today()

    fields_mod = types.SimpleNamespace(
        Boolean=_Field,
        Char=_Field,
        Float=_Field,
        Integer=_Field,
        Many2one=_Field,
        Selection=_Field,
        Binary=_Field,
        Date=_DateField,
    )

    class _Model:
        """Base model stub: simple write(), ensure_one()."""

        def write(self, vals):
            for name, value in vals.items():
                setattr(self, name, value)
            return True

        def ensure_one(self):
            return self

    models_mod = types.SimpleNamespace(Model=_Model)
    api_mod = types.SimpleNamespace(
        depends=lambda *fields_: (lambda func: func),
        constrains=lambda *fields_: (lambda func: func),
        model=lambda func: func,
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
    try:
        spec = importlib.util.spec_from_file_location(
            "l10n_ec_company_financial_external_audit", _MODEL_PATH
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    finally:
        for name, mod in saved.items():
            if mod is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = mod
    return module, UserError, ValidationError


MODEL, UserError, ValidationError = _load_model_module()

# A single Odoo audit is a 1-record recordset: iterable over itself.
AuditRecord = type(
    "AuditRecord",
    (MODEL.L10nEcExternalAudit,),
    {"__iter__": lambda self: iter((self,))},
)


class AuditCase(unittest.TestCase):
    """Shared fixture: audit record factory."""

    def make_audit(
        self,
        engagement_date=date(2025, 6, 1),
        fiscal_year_end=date(2025, 12, 31),
        notification_date=None,
    ):
        """Build an audit record the way the ORM would after create()."""
        audit = AuditRecord()
        audit.company_id = None
        audit.period_year = 2025
        audit.auditor_name = "Auditor"
        audit.engagement_date = engagement_date
        audit.fiscal_year_end = fiscal_year_end
        audit.notification_date = notification_date
        audit.engagement_within_deadline = True
        audit.notification_within_deadline = True
        self.recompute(audit)
        return audit

    @staticmethod
    def recompute(audit):
        """Run the stored computes like the ORM would on create/write."""
        audit._compute_deadlines()


class TestArt321EngagementDeadline(AuditCase):
    """Art. 321: contratación hasta 90 días antes del cierre."""

    def test_engagement_213_days_before_close_is_valid(self):
        """2025-06-01 for a 2025-12-31 close: 213 days of anticipation."""
        audit = self.make_audit(
            engagement_date=date(2025, 6, 1),
            fiscal_year_end=date(2025, 12, 31),
        )
        self.assertTrue(audit.engagement_within_deadline)
        audit._check_engagement_deadline()  # must not raise

    def test_engagement_exactly_90_days_before_close_is_valid(self):
        """2025-10-02 for a 2025-12-31 close: exactly 90 days."""
        audit = self.make_audit(
            engagement_date=date(2025, 10, 2),
            fiscal_year_end=date(2025, 12, 31),
        )
        self.assertTrue(audit.engagement_within_deadline)
        audit._check_engagement_deadline()  # must not raise

    def test_engagement_89_days_before_close_is_invalid(self):
        """2025-10-03 for a 2025-12-31 close: only 89 days — too late."""
        audit = self.make_audit(
            engagement_date=date(2025, 10, 3),
            fiscal_year_end=date(2025, 12, 31),
        )
        self.assertFalse(audit.engagement_within_deadline)
        with self.assertRaises(ValidationError):
            audit._check_engagement_deadline()

    def test_engagement_december_is_invalid(self):
        """2025-12-01 for a 2025-12-31 close: 30 days — far too late."""
        audit = self.make_audit(
            engagement_date=date(2025, 12, 1),
            fiscal_year_end=date(2025, 12, 31),
        )
        self.assertFalse(audit.engagement_within_deadline)
        with self.assertRaises(ValidationError):
            audit._check_engagement_deadline()

    def test_engagement_after_close_is_invalid(self):
        """A contract dated after the close can never comply."""
        audit = self.make_audit(
            engagement_date=date(2026, 1, 15),
            fiscal_year_end=date(2025, 12, 31),
        )
        self.assertFalse(audit.engagement_within_deadline)
        with self.assertRaises(ValidationError):
            audit._check_engagement_deadline()

    def test_constraint_message_mentions_90_day_rule(self):
        """The error message must state the Art. 321 deadline."""
        audit = self.make_audit(
            engagement_date=date(2025, 12, 1),
            fiscal_year_end=date(2025, 12, 31),
        )
        with self.assertRaises(ValidationError) as ctx:
            audit._check_engagement_deadline()
        self.assertIn("90 días antes del cierre", str(ctx.exception))
        self.assertIn("30", str(ctx.exception))  # days of anticipation

    def test_missing_dates_default_to_compliant(self):
        """No engagement/close date yet: no violation to report."""
        audit = self.make_audit(
            engagement_date=None,
            fiscal_year_end=date(2025, 12, 31),
        )
        self.assertTrue(audit.engagement_within_deadline)
        audit._check_engagement_deadline()  # must not raise


class TestArt321Notification(AuditCase):
    """Art. 321: notificación a SCVS ≤30 días de la contratación."""

    def test_notification_within_30_days(self):
        audit = self.make_audit(notification_date=date(2025, 6, 15))
        self.assertTrue(audit.notification_within_deadline)
        audit._check_notification_deadline()  # must not raise

    def test_notification_exactly_30_days(self):
        audit = self.make_audit(notification_date=date(2025, 7, 1))
        self.assertTrue(audit.notification_within_deadline)
        audit._check_notification_deadline()  # must not raise

    def test_notification_after_30_days_rejected(self):
        audit = self.make_audit(notification_date=date(2025, 7, 15))
        self.assertFalse(audit.notification_within_deadline)
        with self.assertRaises(ValidationError):
            audit._check_notification_deadline()

    def test_notification_before_engagement_rejected(self):
        audit = self.make_audit(notification_date=date(2025, 5, 20))
        self.assertFalse(audit.notification_within_deadline)
        with self.assertRaises(ValidationError):
            audit._check_notification_deadline()


class TestArt324Workflow(AuditCase):
    """Arts. 321/324: SCVS notification state machine + report delivery."""

    def test_notify_scvs(self):
        audit = self.make_audit()
        audit._l10n_ec_notify_scvs()
        self.assertEqual(audit.state, "notified")
        self.assertEqual(audit.notification_date, date.today())

    def test_deliver_report(self):
        audit = self.make_audit()
        audit._l10n_ec_deliver_report()
        self.assertEqual(audit.state, "delivered")
        self.assertEqual(audit.report_delivery_date, date.today())


if __name__ == "__main__":
    unittest.main()
