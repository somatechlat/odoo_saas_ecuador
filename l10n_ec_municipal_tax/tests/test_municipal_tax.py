# -*- coding: utf-8 -*-
"""
Tests para Impuestos Municipales — COOTAD.
"""
import datetime
from odoo.tests.common import TransactionCase
from odoo.exceptions import ValidationError


class TestMunicipalTax(TransactionCase):
    """Tests para l10n_ec.municipal.tax y l10n_ec.municipal.property."""

    def setUp(self):
        super().setUp()
        self.Property = self.env["l10n_ec.municipal.property"]
        self.Tax = self.env["l10n_ec.municipal.tax"]
        self.company = self.env.company

    def _make_property(self, **kw):
        vals = {
            "name": "Terreno Agrícola",
            "property_code": "CATASTRO-001",
            "company_id": self.company.id,
            "municipality": "GAD Quito",
            "cadastral_value": 100000.0,
            "property_type": "urban",
        }
        vals.update(kw)
        return self.Property.create(vals)

    def _make_tax(self, **kw):
        vals = {
            "company_id": self.company.id,
            "period_year": 2026,
            "period_month": 6,
            "tax_type": "predial",
            "base_amount": 100000.0,
            "tax_rate": 0.1,
        }
        vals.update(kw)
        return self.Tax.create(vals)

    # ==================================================================
    # Tests: predios (Arts. 493-526 COOTAD)
    # ==================================================================
    def test_01_property_created(self):
        """Predio se crea correctamente."""
        prop = self._make_property()
        self.assertTrue(prop.id)
        self.assertEqual(prop.cadastral_value, 100000.0)

    def test_02_taxable_value_with_exemption(self):
        """Art. 83 Ley Discapacidades: 50% exención predial."""
        prop = self._make_property(exemption_percent=50.0)
        self.assertEqual(prop.taxable_value, 50000.0)

    def test_03_exemption_range_validated(self):
        """Exención debe estar entre 0% y 100%."""
        with self.assertRaises(ValidationError):
            self._make_property(exemption_percent=150.0)

    def test_04_negative_cadastral_rejected(self):
        """Avalúo catastral no puede ser negativo."""
        with self.assertRaises(ValidationError):
            self._make_property(cadastral_value=-5000.0)

    # ==================================================================
    # Tests: impuestos (COOTAD)
    # ==================================================================
    def test_05_predial_calculation(self):
        """Impuesto predial = base × tasa."""
        tax = self._make_tax(base_amount=100000.0, tax_rate=0.1)
        self.assertAlmostEqual(tax.tax_amount, 100.0)
        self.assertAlmostEqual(tax.total_amount, 100.0)

    def test_06_alcabala_must_be_1_percent(self):
        """COOTAD Art. 535: alcabala = 1%."""
        tax = self._make_tax(tax_type="alcabala", tax_rate=1.0)
        self.assertEqual(tax.tax_rate, 1.0)
        with self.assertRaises(ValidationError):
            self._make_tax(tax_type="alcabala", tax_rate=2.0)

    def test_07_alcabala_calculation(self):
        """Alcabala 1% sobre mayor valor."""
        tax = self._make_tax(
            tax_type="alcabala",
            base_amount=50000.0,
            tax_rate=1.0,
        )
        self.assertAlmostEqual(tax.tax_amount, 500.0)

    def test_08_negative_base_rejected(self):
        """Base imponible no puede ser negativa."""
        with self.assertRaises(ValidationError):
            self._make_tax(base_amount=-1000.0)

    def test_09_total_with_discount_surcharge(self):
        """Total = impuesto - descuento + recargo."""
        tax = self._make_tax(
            base_amount=100000.0,
            tax_rate=0.1,
            discount=5.0,
            surcharge=10.0,
        )
        self.assertAlmostEqual(tax.total_amount, 105.0)

    def test_10_negative_total_rejected(self):
        """Total no puede ser negativo."""
        with self.assertRaises(ValidationError):
            self._make_tax(
                base_amount=100.0,
                tax_rate=0.1,
                discount=200.0,
            )

    # ==================================================================
    # Tests: pronto pago (Art. 512 COOTAD)
    # ==================================================================
    def test_11_quick_pay_discount_jan(self):
        """Art. 512: enero tiene descuento máximo."""
        tax = self._make_tax(base_amount=100000.0, tax_rate=0.1)
        result = tax._l10n_ec_calc_quick_pay_discount(datetime.date(2026, 1, 15))
        self.assertEqual(result["type"], "discount")
        self.assertEqual(result["percent"], 10.0)

    def test_12_quick_pay_surcharge_jul(self):
        """Art. 512: julio tiene recargo 10%."""
        tax = self._make_tax(base_amount=100000.0, tax_rate=0.1)
        result = tax._l10n_ec_calc_quick_pay_discount(datetime.date(2026, 7, 15))
        self.assertEqual(result["type"], "surcharge")
        self.assertEqual(result["percent"], 10.0)

    # ==================================================================
    # Tests: estados
    # ==================================================================
    def test_13_confirm_tax(self):
        """Confirmar liquidación."""
        tax = self._make_tax()
        tax._l10n_ec_confirm()
        self.assertEqual(tax.state, "confirmed")

    def test_14_mark_paid(self):
        """Marcar como pagado."""
        tax = self._make_tax()
        tax._l10n_ec_mark_paid()
        self.assertEqual(tax.state, "paid")
        self.assertTrue(tax.payment_date)
