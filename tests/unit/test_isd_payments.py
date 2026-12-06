# -*- coding: utf-8 -*-
"""
Standalone tests: ISD (Impuesto a la Salida de Divisas) on payments —
LRTI arts. 155-162.

PURE PYTHON (stdlib ``unittest`` only) — no Odoo runtime required.  The
tests exercise the REAL model logic in
``l10n_ec_withholding/models/account_payment_isd.py``: only the Odoo
framework glue (``odoo.models`` / ``odoo.fields`` / ``odoo.api``) is
replaced by a minimal import-time mock, and the ORM services the model
touches (``ir.config_parameter``, ``l10n_ec.withholding.tax``,
``account.retention``) are provided by in-memory fakes that record every
call.  No business logic is duplicated or mirrored here.

Covered (per LRTI arts. 155-162):
* ISD = 5% of the payment amount for foreign payments (art. 162 rate)
* ISD = 0 for domestic payments (no salida de divisas)
* ISD = 0 for exempt cases (art. 159), which must be documented
* ISD rate configurable via ir.config_parameter (default 5%)
* Auto-retention creation on action_post with an ISD line (SRI type 6)

Run directly:
    python3 tests/unit/test_isd_payments.py
or via pytest from the repo root:
    python3 -m pytest tests/unit/test_isd_payments.py -q
"""
import importlib.util
import os
import sys
import types
import unittest
import xml.etree.ElementTree as ET
from datetime import date

_REPO_ROOT = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)
_MODEL_PATH = os.path.join(
    _REPO_ROOT, "l10n_ec_withholding", "models", "account_payment_isd.py"
)
_RETENTION_CODES_XML = os.path.join(
    _REPO_ROOT, "l10n_ec_withholding", "data", "retention_codes_2026.xml"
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
        Monetary=_Field,
        Selection=_Field,
        Text=_Field,
        Date=_DateField,
    )

    class _Model:
        """Base model stub: records super() calls, simple write()."""

        def action_post(self):
            self._super_action_post_calls = (
                getattr(self, "_super_action_post_calls", 0) + 1
            )
            return True

        def write(self, vals):
            for name, value in vals.items():
                setattr(self, name, value)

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
            "l10n_ec_withholding_account_payment_isd", _MODEL_PATH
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

# A single Odoo payment is a 1-record recordset: iterable over itself.
PaymentRecord = type(
    "PaymentRecord",
    (MODEL.AccountPaymentISD,),
    {"__iter__": lambda self: iter((self,))},
)


# =========================================================================
# In-memory fakes for the ORM services the model uses
# =========================================================================
class FakeICP:
    """ir.config_parameter."""

    def __init__(self, params=None):
        self.params = dict(params or {})

    def sudo(self):
        return self

    def get_param(self, key, default=False):
        return self.params.get(key, default)

    def set_param(self, key, value):
        self.params[key] = value


class FakeTax:
    def __init__(self, id, code, type_, percentage):
        self.id = id
        self.code = code
        self.type = type_
        self.percentage = percentage


class FakeTaxModel:
    """l10n_ec.withholding.tax: equality-domain search over canned rows."""

    def __init__(self, taxes):
        self.taxes = list(taxes)
        self.search_calls = []

    def search(self, domain, limit=None):
        self.search_calls.append(domain)
        found = [
            tax
            for tax in self.taxes
            if all(getattr(tax, field) == value for field, _op, value in domain)
        ]
        if limit:
            found = found[:limit]
        return found[0] if found else None


class FakeRetention:
    def __init__(self, id):
        self.id = id


class FakeRetentionModel:
    """account.retention: records create() calls."""

    def __init__(self):
        self.created = []
        self.retentions = []

    def create(self, vals):
        retention = FakeRetention(len(self.created) + 1)
        self.retentions.append(retention)
        self.created.append(vals)
        return retention


class FakeEnv:
    def __init__(self, params=None, taxes=None):
        self.icp = FakeICP(params)
        self.tax_model = FakeTaxModel(
            taxes if taxes is not None else SHIPPED_ISD_TAXES
        )
        self.retention_model = FakeRetentionModel()

    def __getitem__(self, model_name):
        return {
            "ir.config_parameter": self.icp,
            "l10n_ec.withholding.tax": self.tax_model,
            "account.retention": self.retention_model,
        }[model_name]


# l10n_ec_withholding/data/retention_codes_2026.xml ISD codes.
SHIPPED_ISD_TAXES = [
    FakeTax(1, "isd_5", "isd", 5.0),
    FakeTax(2, "isd_2_5", "isd", 2.5),
    FakeTax(3, "isd_0", "isd", 0.0),
]


class FakeCountry:
    def __init__(self, code):
        self.code = code


class FakeCurrency:
    def __init__(self, name):
        self.name = name


class FakePartner:
    def __init__(self, name, country=None):
        self.id = hash(name) % 1000
        self.name = name
        self.country_id = country
        self.commercial_partner_id = self


class FakeCompany:
    def __init__(self, currency):
        self.id = 1
        self.currency_id = currency


USD = FakeCurrency("USD")
EUR = FakeCurrency("EUR")
EC = FakeCountry("EC")
US = FakeCountry("US")


# =========================================================================
# Tests
# =========================================================================
class ISDPaymentCase(unittest.TestCase):
    """Shared fixture: fake env + payment factory."""

    def setUp(self):
        self.env = FakeEnv()
        self.company = FakeCompany(USD)
        self._next_id = 100

    def make_payment(
        self,
        partner=None,
        currency=USD,
        amount=10000.0,
        payment_type="outbound",
        exemption_reason="none",
        exemption_note=None,
        rate=0.0,
        payment_date=None,
    ):
        """Build a payment the way the ORM would after create()."""
        payment = PaymentRecord()
        payment.env = self.env
        self._next_id += 1
        payment.id = self._next_id
        payment.partner_id = partner
        payment.currency_id = currency
        payment.company_id = self.company
        payment.amount = amount
        payment.payment_type = payment_type
        payment.date = payment_date or date(2026, 12, 6)
        payment.l10n_ec_isd_exemption_reason = exemption_reason
        payment.l10n_ec_isd_exemption_note = exemption_note
        # 0.0 = rate not set: the model falls back to the configured rate.
        payment.l10n_ec_isd_rate = rate
        payment.l10n_ec_isd_withheld = False
        payment.l10n_ec_isd_retention_id = False
        self.recompute(payment)
        return payment

    @staticmethod
    def recompute(payment):
        """Run the stored computes like the ORM would on create/write."""
        payment._compute_l10n_ec_isd_applicable()
        payment._compute_l10n_ec_isd_amount()

    @staticmethod
    def foreign_partner():
        return FakePartner("ACME Inc. (US)", US)

    @staticmethod
    def domestic_partner():
        return FakePartner("Compañía Ecuatoriana S.A.", EC)


class TestISDCalculation(ISDPaymentCase):
    """ISD = payment amount x rate / 100 (LRTI art. 162: 5%)."""

    def test_foreign_payment_isd_5_percent(self):
        """Payment to a non-resident: ISD = 5% of the amount."""
        payment = self.make_payment(
            partner=self.foreign_partner(), amount=10000.0
        )
        self.assertTrue(payment.l10n_ec_isd_applicable)
        self.assertAlmostEqual(payment.l10n_ec_isd_amount, 500.0, places=2)

    def test_foreign_currency_payment_isd(self):
        """Payment in foreign currency is a salida de divisas too."""
        payment = self.make_payment(
            partner=self.domestic_partner(), currency=EUR, amount=2000.0
        )
        self.assertTrue(payment.l10n_ec_isd_applicable)
        self.assertAlmostEqual(payment.l10n_ec_isd_amount, 100.0, places=2)

    def test_domestic_payment_zero(self):
        """EC partner + company currency: no ISD."""
        payment = self.make_payment(
            partner=self.domestic_partner(), amount=10000.0
        )
        self.assertFalse(payment.l10n_ec_isd_applicable)
        self.assertEqual(payment.l10n_ec_isd_amount, 0.0)

    def test_unknown_partner_country_domestic_zero(self):
        """Partner without country + company currency: not a salida."""
        payment = self.make_payment(
            partner=FakePartner("Sin país"), amount=10000.0
        )
        self.assertFalse(payment.l10n_ec_isd_applicable)
        self.assertEqual(payment.l10n_ec_isd_amount, 0.0)

    def test_inbound_receipt_not_taxed(self):
        """Art. 155 taxes the SALIDA de divisas, never the entrada."""
        payment = self.make_payment(
            partner=self.foreign_partner(),
            amount=10000.0,
            payment_type="inbound",
        )
        self.assertFalse(payment.l10n_ec_isd_applicable)
        self.assertEqual(payment.l10n_ec_isd_amount, 0.0)

    def test_isd_rounding(self):
        """ISD rounds to 2 decimal places (3333.33 x 5% = 166.67)."""
        payment = self.make_payment(
            partner=self.foreign_partner(), amount=3333.33
        )
        self.assertAlmostEqual(payment.l10n_ec_isd_amount, 166.67, places=2)

    def test_zero_amount_payment(self):
        payment = self.make_payment(partner=self.foreign_partner(), amount=0.0)
        self.assertEqual(payment.l10n_ec_isd_amount, 0.0)


class TestISDExemptions(ISDPaymentCase):
    """Exemptions (LRTI art. 159): ISD = 0 when documented."""

    EXEMPT_REASONS = ("exempt_import", "treaty", "other")

    def test_exempt_reason_zeroes_isd(self):
        """Any exemption reason sets ISD to 0."""
        for reason in self.EXEMPT_REASONS:
            payment = self.make_payment(
                partner=self.foreign_partner(),
                amount=10000.0,
                exemption_reason=reason,
                exemption_note="Justificación legal (LRTI art. 159).",
            )
            self.assertTrue(payment.l10n_ec_isd_applicable, reason)
            self.assertEqual(
                payment.l10n_ec_isd_amount, 0.0,
                "reason %s should zero the ISD" % reason,
            )

    def test_none_reason_applies_full_isd(self):
        """'none' (no exemption): ISD at the full rate."""
        payment = self.make_payment(
            partner=self.foreign_partner(), amount=10000.0
        )
        self.assertEqual(payment.l10n_ec_isd_exemption_reason, "none")
        self.assertAlmostEqual(payment.l10n_ec_isd_amount, 500.0, places=2)

    def test_exemption_requires_documentation(self):
        """An undocumented exemption is rejected (LRTI art. 159)."""
        payment = self.make_payment(
            partner=self.foreign_partner(),
            amount=10000.0,
            exemption_reason="exempt_import",
            exemption_note=None,
        )
        with self.assertRaises(ValidationError):
            payment._check_isd_exemption_note()

    def test_exemption_with_note_passes(self):
        payment = self.make_payment(
            partner=self.foreign_partner(),
            amount=10000.0,
            exemption_reason="treaty",
            exemption_note="Convenio para evitar la doble imposición, art. 23.",
        )
        payment._check_isd_exemption_note()  # must not raise

    def test_no_note_needed_without_exemption(self):
        payment = self.make_payment(partner=self.foreign_partner())
        payment._check_isd_exemption_note()  # must not raise


class TestISDRateConfiguration(ISDPaymentCase):
    """Rate comes from ir.config_parameter 'l10n_ec.isd_rate'."""

    def test_rate_parameter_key(self):
        self.assertEqual(MODEL.ISD_RATE_PARAM, "l10n_ec.isd_rate")
        self.assertEqual(MODEL.DEFAULT_ISD_RATE, 5.0)

    def test_default_rate_is_5_percent(self):
        """No parameter configured: 5% (LRTI art. 162)."""
        payment = self.make_payment(
            partner=self.foreign_partner(), amount=10000.0
        )
        self.assertAlmostEqual(payment.l10n_ec_isd_amount, 500.0, places=2)

    def test_rate_configurable_via_config_parameter(self):
        """A different configured rate changes the computed ISD."""
        self.env.icp.set_param(MODEL.ISD_RATE_PARAM, "2.5")
        payment = self.make_payment(
            partner=self.foreign_partner(), amount=10000.0
        )
        self.assertAlmostEqual(payment.l10n_ec_isd_amount, 250.0, places=2)

    def test_rate_zero_parameter(self):
        """A 0% configured rate (tarifa 0%) yields no ISD."""
        self.env.icp.set_param(MODEL.ISD_RATE_PARAM, "0")
        payment = self.make_payment(
            partner=self.foreign_partner(), amount=10000.0
        )
        self.assertEqual(payment.l10n_ec_isd_amount, 0.0)

    def test_per_payment_rate_override(self):
        """The payment rate (e.g. 2.5% sectoral, 2026) wins over config."""
        payment = self.make_payment(
            partner=self.foreign_partner(), amount=10000.0, rate=2.5
        )
        self.assertAlmostEqual(payment.l10n_ec_isd_amount, 250.0, places=2)

    def test_invalid_rate_raises_user_error(self):
        """A malformed parameter is a config error, never a silent default."""
        self.env.icp.set_param(MODEL.ISD_RATE_PARAM, "cinco")
        with self.assertRaises(UserError):
            self.make_payment(
                partner=self.foreign_partner(), amount=10000.0
            )

    def test_negative_rate_raises_user_error(self):
        self.env.icp.set_param(MODEL.ISD_RATE_PARAM, "-1")
        with self.assertRaises(UserError):
            self.make_payment(partner=self.foreign_partner(), amount=100.0)


class TestISDAutoRetention(ISDPaymentCase):
    """action_post auto-creates the ISD retention (SRI tax type 6)."""

    def test_action_post_creates_isd_retention(self):
        payment = self.make_payment(
            partner=self.foreign_partner(), amount=10000.0
        )
        payment.action_post()
        self.assertEqual(len(self.env.retention_model.created), 1)
        vals = self.env.retention_model.created[0]
        self.assertEqual(vals["company_id"], self.company.id)
        self.assertEqual(vals["partner_id"], payment.partner_id.id)
        self.assertEqual(vals["origin_payment_id"], payment.id)
        self.assertEqual(vals["date"], date(2026, 12, 6))
        command, _command, line = vals["retention_line_ids"][0]
        self.assertEqual((command, _command), (0, 0))
        self.assertEqual(line["tax_type"], "6")  # ISD per SRI
        self.assertEqual(line["tax_id"], SHIPPED_ISD_TAXES[0].id)  # isd_5
        self.assertEqual(line["base"], 10000.0)
        self.assertTrue(payment.l10n_ec_isd_withheld)
        self.assertEqual(
            payment.l10n_ec_isd_retention_id,
            self.env.retention_model.retentions[0].id,
        )

    def test_action_post_calls_super(self):
        """The core payment post still runs."""
        payment = self.make_payment(partner=self.foreign_partner())
        payment.action_post()
        self.assertEqual(payment._super_action_post_calls, 1)

    def test_no_duplicate_retention_on_repost(self):
        payment = self.make_payment(partner=self.foreign_partner())
        payment.action_post()
        payment.action_post()
        self.assertEqual(len(self.env.retention_model.created), 1)

    def test_domestic_payment_no_retention(self):
        payment = self.make_payment(partner=self.domestic_partner())
        payment.action_post()
        self.assertEqual(self.env.retention_model.created, [])
        self.assertFalse(payment.l10n_ec_isd_withheld)

    def test_exempt_payment_no_retention(self):
        payment = self.make_payment(
            partner=self.foreign_partner(),
            exemption_reason="exempt_import",
            exemption_note="Importación de combustibles (art. 159 LRTI).",
        )
        payment.action_post()
        self.assertEqual(self.env.retention_model.created, [])

    def test_retention_uses_rate_specific_tax_code(self):
        """Configured 2.5% must retain with isd_2_5, not isd_5."""
        self.env.icp.set_param(MODEL.ISD_RATE_PARAM, "2.5")
        payment = self.make_payment(
            partner=self.foreign_partner(), amount=10000.0
        )
        payment.action_post()
        line = self.env.retention_model.created[0]["retention_line_ids"][0][2]
        self.assertEqual(line["tax_id"], SHIPPED_ISD_TAXES[1].id)  # isd_2_5
        self.assertEqual(line["base"], 10000.0)
        self.assertAlmostEqual(payment.l10n_ec_isd_amount, 250.0, places=2)

    def test_custom_rate_finds_matching_tax_code(self):
        """A non-shipped rate resolves by percentage."""
        self.env = FakeEnv(
            taxes=SHIPPED_ISD_TAXES + [FakeTax(9, "isd_3_custom", "isd", 3.0)]
        )
        payment = self.make_payment(
            partner=self.foreign_partner(), amount=10000.0, rate=3.0
        )
        payment.action_post()
        line = self.env.retention_model.created[0]["retention_line_ids"][0][2]
        self.assertEqual(line["tax_id"], 9)
        self.assertAlmostEqual(payment.l10n_ec_isd_amount, 300.0, places=2)

    def test_rate_without_tax_code_raises(self):
        """A rate with no ISD code is a configuration error."""
        payment = self.make_payment(
            partner=self.foreign_partner(), amount=10000.0, rate=7.0
        )
        with self.assertRaises(UserError):
            payment.action_post()
        self.assertEqual(self.env.retention_model.created, [])


class TestISDModelContract(ISDPaymentCase):
    """Field/model contract required for the account.payment extension."""

    def test_inherits_account_payment(self):
        self.assertEqual(MODEL.AccountPaymentISD._inherit, "account.payment")

    def test_required_fields_exist(self):
        for field_name in (
            "l10n_ec_isd_amount",
            "l10n_ec_isd_applicable",
            "l10n_ec_isd_withheld",
            "l10n_ec_isd_exemption_reason",
            "l10n_ec_isd_rate",
        ):
            self.assertTrue(
                hasattr(MODEL.AccountPaymentISD, field_name),
                "missing field %s" % field_name,
            )

    def test_exemption_selection_keys(self):
        selection = MODEL.AccountPaymentISD.l10n_ec_isd_exemption_reason.args[0]
        self.assertEqual(
            {key for key, _label in selection},
            {"none", "exempt_import", "treaty", "other"},
        )

    def test_shipped_isd_codes_in_retention_codes_xml(self):
        """Model rate map and data/retention_codes_2026.xml agree."""
        root = ET.parse(_RETENTION_CODES_XML).getroot()
        shipped = {}
        for record in root.iter("record"):
            if record.get("model") != "l10n_ec.withholding.tax":
                continue
            values = {
                field.get("name"): (field.text or "").strip()
                for field in record.findall("field")
            }
            if values.get("type") == "isd":
                shipped[values["code"]] = float(values["percentage"])
        expected = {
            code: rate for rate, code in MODEL._ISD_TAX_CODE_BY_RATE.items()
        }
        self.assertEqual(shipped, expected)


if __name__ == "__main__":
    unittest.main()
