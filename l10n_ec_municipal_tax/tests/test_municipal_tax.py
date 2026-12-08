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
            "tax_rate": 0.1,
        }
        # La alcabala tiene base derivada (Art. 532: mayor valor); la base
        # manual solo aplica a los demás tipos de impuesto.
        if kw.get("tax_type") != "alcabala" and "base_amount" not in kw:
            vals["base_amount"] = 100000.0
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

    def test_07_alcabala_mayor_valor(self):
        """COOTAD Art. 532: base = mayor valor entre transferencia y avalúo."""
        prop = self._make_property(cadastral_value=100000.0)
        # Avalúo catastral (100k) > valor de transferencia (50k): manda el avalúo.
        tax = self._make_tax(
            tax_type="alcabala",
            tax_rate=1.0,
            transfer_price=50000.0,
            property_id=prop.id,
        )
        self.assertAlmostEqual(tax.base_amount, 100000.0)
        self.assertAlmostEqual(tax.tax_amount, 1000.0)
        # Valor de transferencia (150k) > avalúo (100k): manda la transferencia.
        tax2 = self._make_tax(
            tax_type="alcabala",
            tax_rate=1.0,
            transfer_price=150000.0,
            property_id=prop.id,
        )
        self.assertAlmostEqual(tax2.base_amount, 150000.0)
        self.assertAlmostEqual(tax2.tax_amount, 1500.0)

    def test_07b_alcabala_base_recomputed_on_transfer_change(self):
        """Art. 532: la base sigue al mayor valor al cambiar los datos."""
        prop = self._make_property(cadastral_value=100000.0)
        tax = self._make_tax(
            tax_type="alcabala",
            tax_rate=1.0,
            transfer_price=50000.0,
            property_id=prop.id,
        )
        self.assertAlmostEqual(tax.base_amount, 100000.0)
        tax.transfer_price = 200000.0
        self.assertAlmostEqual(tax.base_amount, 200000.0)
        self.assertAlmostEqual(tax.tax_amount, 2000.0)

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
        """Art. 512: enero 10% (1ª quincena) / 9% (2ª quincena)."""
        tax = self._make_tax(base_amount=100000.0, tax_rate=0.1)
        result = tax._l10n_ec_calc_quick_pay_discount(datetime.date(2026, 1, 15))
        self.assertEqual(result["type"], "discount")
        self.assertEqual(result["percent"], 10.0)
        self.assertAlmostEqual(result["amount"], 10.0)
        result2 = tax._l10n_ec_calc_quick_pay_discount(datetime.date(2026, 1, 20))
        self.assertEqual(result2["percent"], 9.0)

    def test_12_quick_pay_discount_feb(self):
        """Art. 512: febrero 8% (1ª quincena) / 7% (2ª quincena)."""
        tax = self._make_tax(base_amount=100000.0, tax_rate=0.1)
        first = tax._l10n_ec_calc_quick_pay_discount(datetime.date(2026, 2, 5))
        self.assertEqual(first["type"], "discount")
        self.assertEqual(first["percent"], 8.0)
        second = tax._l10n_ec_calc_quick_pay_discount(datetime.date(2026, 2, 20))
        self.assertEqual(second["type"], "discount")
        self.assertEqual(second["percent"], 7.0)

    def test_13_quick_pay_discount_jun(self):
        """Art. 512: junio 2% (1ª quincena) / 1% (2ª quincena)."""
        tax = self._make_tax(base_amount=100000.0, tax_rate=0.1)
        first = tax._l10n_ec_calc_quick_pay_discount(datetime.date(2026, 6, 15))
        self.assertEqual(first["type"], "discount")
        self.assertEqual(first["percent"], 2.0)
        second = tax._l10n_ec_calc_quick_pay_discount(datetime.date(2026, 6, 20))
        self.assertEqual(second["type"], "discount")
        self.assertEqual(second["percent"], 1.0)

    def test_14_quick_pay_surcharge_jul(self):
        """Art. 512: desde julio recargo 10%."""
        tax = self._make_tax(base_amount=100000.0, tax_rate=0.1)
        result = tax._l10n_ec_calc_quick_pay_discount(datetime.date(2026, 7, 15))
        self.assertEqual(result["type"], "surcharge")
        self.assertEqual(result["percent"], 10.0)
        self.assertAlmostEqual(result["amount"], 10.0)

    # ==================================================================
    # Tests: tarifa predial (Arts. 504/517 COOTAD)
    # ==================================================================
    def test_15_predial_rate_bands_urban(self):
        """Art. 504: predio urbano 0.025%-0.5%."""
        prop = self._make_property(property_code="CATASTRO-URB", property_type="urban")
        self._make_tax(property_id=prop.id, tax_rate=0.5)
        with self.assertRaises(ValidationError):
            self._make_tax(property_id=prop.id, tax_rate=0.6)
        with self.assertRaises(ValidationError):
            self._make_tax(property_id=prop.id, tax_rate=0.02)

    def test_16_predial_rate_bands_rural(self):
        """Art. 517: predio rural 0.025%-0.3%."""
        prop = self._make_property(property_code="CATASTRO-RUR", property_type="rural")
        self._make_tax(property_id=prop.id, tax_rate=0.3)
        with self.assertRaises(ValidationError):
            self._make_tax(property_id=prop.id, tax_rate=0.4)

    # ==================================================================
    # Tests: estados
    # ==================================================================
    def test_17_confirm_tax(self):
        """Confirmar liquidación."""
        tax = self._make_tax()
        tax._l10n_ec_confirm()
        self.assertEqual(tax.state, "confirmed")

    def test_18_mark_paid(self):
        """Marcar como pagado."""
        tax = self._make_tax()
        tax._l10n_ec_mark_paid()
        self.assertEqual(tax.state, "paid")
        self.assertTrue(tax.payment_date)
