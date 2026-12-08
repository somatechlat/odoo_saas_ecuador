# -*- coding: utf-8 -*-
"""
Standalone tests: municipal taxes (COOTAD) — predial rate bands, alcabala
base (mayor valor) and quick-pay discount ladder.

PURE PYTHON (stdlib ``unittest`` only) — no Odoo runtime required.  The
tests exercise the REAL model logic in
``l10n_ec_municipal_tax/models/municipal_tax.py``: only the Odoo framework
glue (``odoo.models`` / ``odoo.fields`` / ``odoo.api``) is replaced by a
minimal import-time mock.  No business logic is duplicated or mirrored
here.

Covered:
* COOTAD Art. 512: quick-pay discount ladder by (month, fortnight):
  1st fortnight Jan-Jun = 10, 8, 6, 4, 3, 2%; 2nd fortnight Jan-Jun =
  9, 7, 5, 3, 2, 1%; from July = 10% surcharge.
* COOTAD Arts. 504/517: predial rate bands — urban 0.025%-0.5%,
  rural 0.025%-0.3%.
* COOTAD Art. 532: alcabala base = max(transfer_price, cadastral_value).
* COOTAD Art. 535: alcabala rate = 1%.
* Base/tax/total computation.

Run directly:
    python3 tests/unit/test_municipal_tax_standalone.py
or via pytest from the repo root:
    python3 -m pytest tests/unit/test_municipal_tax_standalone.py -q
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
_MODEL_PATH = os.path.join(
    _REPO_ROOT, "l10n_ec_municipal_tax", "models", "municipal_tax.py"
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
            return datetime.date.today()

        @staticmethod
        def context_today(record, timestamp=None):
            return datetime.date.today()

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
            "l10n_ec_municipal_tax_model", _MODEL_PATH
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

# A single Odoo tax liquidation is a 1-record recordset: iterable over itself.
TaxRecord = type(
    "TaxRecord",
    (MODEL.L10nEcMunicipalTax,),
    {"__iter__": lambda self: iter((self,))},
)


class FakeProperty:
    """l10n_ec.municipal.property record."""

    def __init__(self, cadastral_value=0.0, property_type="urban"):
        self.id = 1
        self.cadastral_value = cadastral_value
        self.property_type = property_type


class MunicipalTaxCase(unittest.TestCase):
    """Shared fixture: tax record factory."""

    def make_tax(
        self,
        tax_type="predial",
        base_amount=100000.0,
        transfer_price=0.0,
        property_id=None,
        tax_rate=0.1,
        discount=0.0,
        surcharge=0.0,
        validate=True,
    ):
        """Build a tax liquidation the way the ORM would after create()."""
        tax = TaxRecord()
        tax.company_id = None
        tax.period_year = 2026
        tax.period_month = 6
        tax.tax_type = tax_type
        tax.base_amount = base_amount
        tax.transfer_price = transfer_price
        tax.property_id = property_id
        tax.tax_rate = tax_rate
        tax.discount = discount
        tax.surcharge = surcharge
        self.recompute(tax)
        if validate:
            # @api.constrains fire at create() time.
            tax._check_rate()
            tax._check_base()
            tax._check_total_non_negative()
        return tax

    @staticmethod
    def recompute(tax):
        """Run the stored computes like the ORM would on create/write."""
        tax._compute_base_amount()
        tax._compute_tax_amount()
        tax._compute_total()


class TestQuickPayArt512(MunicipalTaxCase):
    """COOTAD Art. 512: descuento por pronto pago / recargo por mora."""

    # (month, day) -> expected percent for a 1000.0 tax amount.
    EXPECTED_DISCOUNTS = {
        (1, 1): 10.0, (1, 15): 10.0, (1, 16): 9.0, (1, 31): 9.0,
        (2, 1): 8.0, (2, 15): 8.0, (2, 16): 7.0, (2, 28): 7.0,
        (3, 15): 6.0, (3, 20): 5.0,
        (4, 15): 4.0, (4, 20): 3.0,
        (5, 15): 3.0, (5, 20): 2.0,
        (6, 15): 2.0, (6, 20): 1.0,
    }

    def test_full_discount_ladder(self):
        """Art. 512: 1ª quincena 10/8/6/4/3/2%; 2ª quincena 9/7/5/3/2/1%."""
        tax = self.make_tax(base_amount=100000.0, tax_rate=0.1)  # tax = 100
        for (month, day), expected in self.EXPECTED_DISCOUNTS.items():
            result = tax._l10n_ec_calc_quick_pay_discount(
                datetime.date(2026, month, day)
            )
            self.assertEqual(result["type"], "discount", (month, day))
            self.assertEqual(result["percent"], expected, (month, day))
            self.assertAlmostEqual(
                result["amount"], tax.tax_amount * expected / 100.0, (month, day)
            )

    def test_february_is_8_and_7(self):
        """Art. 512: febrero 8% (1ª quincena) / 7% (2ª quincena)."""
        tax = self.make_tax()
        first = tax._l10n_ec_calc_quick_pay_discount(datetime.date(2026, 2, 5))
        self.assertEqual(first["percent"], 8.0)
        second = tax._l10n_ec_calc_quick_pay_discount(datetime.date(2026, 2, 20))
        self.assertEqual(second["percent"], 7.0)

    def test_june_is_2_and_1(self):
        """Art. 512: junio 2% (1ª quincena) / 1% (2ª quincena)."""
        tax = self.make_tax()
        first = tax._l10n_ec_calc_quick_pay_discount(datetime.date(2026, 6, 15))
        self.assertEqual(first["percent"], 2.0)
        second = tax._l10n_ec_calc_quick_pay_discount(datetime.date(2026, 6, 20))
        self.assertEqual(second["percent"], 1.0)

    def test_surcharge_from_july(self):
        """Art. 512: desde julio recargo del 10%."""
        tax = self.make_tax(base_amount=100000.0, tax_rate=0.1)  # tax = 100
        for month in (7, 8, 9, 10, 11, 12):
            result = tax._l10n_ec_calc_quick_pay_discount(
                datetime.date(2026, month, 15)
            )
            self.assertEqual(result["type"], "surcharge", month)
            self.assertEqual(result["percent"], 10.0, month)
            self.assertAlmostEqual(result["amount"], 10.0, month)


class TestPredialRateBands(MunicipalTaxCase):
    """COOTAD Arts. 504/517: tarifa predial según zona."""

    def test_urban_band_art_504(self):
        """Urbano: 0.025% a 0.5% (Art. 504)."""
        prop = FakeProperty(100000.0, "urban")
        self.make_tax(property_id=prop, tax_rate=0.5)      # upper bound ok
        self.make_tax(property_id=prop, tax_rate=0.025)    # lower bound ok
        with self.assertRaises(ValidationError):
            self.make_tax(property_id=prop, tax_rate=0.6)
        with self.assertRaises(ValidationError):
            self.make_tax(property_id=prop, tax_rate=0.02)

    def test_rural_band_art_517(self):
        """Rural: 0.025% a 0.3% (Art. 517)."""
        prop = FakeProperty(100000.0, "rural")
        self.make_tax(property_id=prop, tax_rate=0.3)      # upper bound ok
        with self.assertRaises(ValidationError):
            self.make_tax(property_id=prop, tax_rate=0.4)
        with self.assertRaises(ValidationError):
            self.make_tax(property_id=prop, tax_rate=0.02)

    def test_rural_error_cites_art_517(self):
        prop = FakeProperty(100000.0, "rural")
        tax = self.make_tax(property_id=prop, tax_rate=0.3)
        tax.tax_rate = 0.4
        with self.assertRaises(ValidationError) as ctx:
            tax._check_rate()
        self.assertIn("517", str(ctx.exception))

    def test_no_property_defaults_to_urban_band(self):
        """Sin predio vinculado rige la banda urbana (Art. 504)."""
        self.make_tax(property_id=None, tax_rate=0.5)
        with self.assertRaises(ValidationError):
            self.make_tax(property_id=None, tax_rate=0.6)

    def test_alcabala_rate_must_be_one_percent(self):
        """COOTAD Art. 535: la alcabala es del 1%."""
        self.make_tax(tax_type="alcabala", tax_rate=1.0)
        with self.assertRaises(ValidationError):
            self.make_tax(tax_type="alcabala", tax_rate=2.0)

    def test_negative_rate_rejected(self):
        with self.assertRaises(ValidationError):
            self.make_tax(tax_type="icivi", tax_rate=-1.0)


class TestAlcabalaBaseArt532(MunicipalTaxCase):
    """COOTAD Art. 532: base = mayor valor entre transferencia y avalúo."""

    def test_cadastral_wins_when_higher(self):
        prop = FakeProperty(100000.0, "urban")
        tax = self.make_tax(
            tax_type="alcabala",
            tax_rate=1.0,
            transfer_price=50000.0,
            property_id=prop,
        )
        self.assertAlmostEqual(tax.base_amount, 100000.0)
        self.assertAlmostEqual(tax.tax_amount, 1000.0)

    def test_transfer_price_wins_when_higher(self):
        prop = FakeProperty(100000.0, "urban")
        tax = self.make_tax(
            tax_type="alcabala",
            tax_rate=1.0,
            transfer_price=150000.0,
            property_id=prop,
        )
        self.assertAlmostEqual(tax.base_amount, 150000.0)
        self.assertAlmostEqual(tax.tax_amount, 1500.0)

    def test_without_property_base_is_transfer_price(self):
        tax = self.make_tax(
            tax_type="alcabala",
            tax_rate=1.0,
            transfer_price=75000.0,
            property_id=None,
        )
        self.assertAlmostEqual(tax.base_amount, 75000.0)
        self.assertAlmostEqual(tax.tax_amount, 750.0)

    def test_base_follows_mayor_valor_on_change(self):
        prop = FakeProperty(100000.0, "urban")
        tax = self.make_tax(
            tax_type="alcabala",
            tax_rate=1.0,
            transfer_price=50000.0,
            property_id=prop,
        )
        self.assertAlmostEqual(tax.base_amount, 100000.0)
        tax.transfer_price = 200000.0
        tax._compute_base_amount()
        self.assertAlmostEqual(tax.base_amount, 200000.0)
        tax._compute_tax_amount()
        self.assertAlmostEqual(tax.tax_amount, 2000.0)

    def test_non_alcabala_base_stays_manual(self):
        """Predial/activos: la base se ingresa y se conserva."""
        tax = self.make_tax(tax_type="predial", base_amount=123456.0)
        self.assertAlmostEqual(tax.base_amount, 123456.0)


class TestTotals(MunicipalTaxCase):
    """Base imponible × tasa = impuesto; total = impuesto - dto + recargo."""

    def test_tax_amount(self):
        tax = self.make_tax(base_amount=100000.0, tax_rate=0.1)
        self.assertAlmostEqual(tax.tax_amount, 100.0)
        self.assertAlmostEqual(tax.total_amount, 100.0)

    def test_total_with_discount_and_surcharge(self):
        tax = self.make_tax(
            base_amount=100000.0, tax_rate=0.1, discount=5.0, surcharge=10.0
        )
        self.assertAlmostEqual(tax.total_amount, 105.0)

    def test_negative_base_rejected(self):
        tax = self.make_tax(base_amount=100000.0)
        tax.base_amount = -1000.0
        with self.assertRaises(ValidationError):
            tax._check_base()

    def test_negative_total_rejected(self):
        with self.assertRaises(ValidationError):
            self.make_tax(base_amount=100.0, tax_rate=0.1, discount=200.0)


if __name__ == "__main__":
    unittest.main()
