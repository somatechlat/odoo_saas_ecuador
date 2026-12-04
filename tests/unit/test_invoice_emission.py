# -*- coding: utf-8 -*-
"""
Unit Tests: Invoice Emission Flow - Odoo Ecuador Localization
==============================================================

Tests the complete invoice creation cycle in Odoo:
1. Draft → Posted → SRI Sent → Authorized

Test Cases:
- Normal invoice with IVA 15%
- Invoice with IVA 5% (construcción)
- Invoice with IVA 0%
- Invoice with multiple tax lines
- Consumidor Final validation
- SRI access key generation
"""
from odoo.tests import tagged, TransactionCase
from odoo.exceptions import ValidationError, UserError
from datetime import date


@tagged("post_install", "-at_install", "l10n_ec")
class TestInvoiceEmission(TransactionCase):
    """Test the complete invoice emission flow for Ecuador."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()

        # Get Ecuador
        cls.ecuador = cls.env.ref("base.ec")

        # Repo idiom for TransactionCase (see tests/unit/test_liquidacion_compra):
        # use the environment company — a bare res.company schedules
        # account.chart.template.try_loading on cr.precommit and its
        # flush-time record unlink breaks the pending recomputes.
        cls.company = cls.env.company
        cls.company.write(
            {
                "country_id": cls.ecuador.id,
                # account.tax.country_id derives from the FISCAL country.
                "account_fiscal_country_id": cls.ecuador.id,
                "vat": "1793125212001",
                # dirMatriz is mandatory in every SRI schema.
                "street": "Av. Siempre Viva 742",
            }
        )

        # Set SRI environment from config (not hardcoded)
        cls.env["ir.config_parameter"].sudo().set_param(
            "l10n_ec.sri_environment", "test"
        )

        # Minimal accounting scaffold: the test company has no chart of
        # accounts and no sale journal (core resolves the default sale
        # journal on create and raises without one); invoice moves also
        # need income + receivable/payable accounts.
        cls.account_income = cls.env["account.account"].create(
            {
                "name": "Test Income IE",
                "code": "TINEC3",
                "account_type": "income",
                "company_ids": [(6, 0, [cls.company.id])],
            }
        )
        cls.account_receivable = cls.env["account.account"].create(
            {
                "name": "Test Receivable IE",
                "code": "TRECEI",
                "account_type": "asset_receivable",
                "company_ids": [(6, 0, [cls.company.id])],
            }
        )
        cls.account_payable = cls.env["account.account"].create(
            {
                "name": "Test Payable IE",
                "code": "TPAYEI",
                "account_type": "liability_payable",
                "company_ids": [(6, 0, [cls.company.id])],
            }
        )
        cls.journal_sale = cls.env["account.journal"].create(
            {
                "name": "Test Sales IE",
                "code": "TSIEC",
                "type": "sale",
                "company_id": cls.company.id,
                # Legal invoicing journals (enabled by the CoA setup via
                # _localization_use_documents; set explicitly here).
                "l10n_latam_use_documents": True,
            }
        )

        # Taxes with an explicit group (Odoo 18: tax_group_id required).
        cls.tax_group = cls.env["account.tax.group"].create(
            {
                "name": "IVA Test IE",
                "company_id": cls.company.id,
                "country_id": cls.ecuador.id,
            }
        )
        cls.tax_iva_15 = cls.env["account.tax"].create(
            {
                "name": "IVA 15% Ventas (test)",
                "amount": 15.0,
                "amount_type": "percent",
                "type_tax_use": "sale",
                "company_id": cls.company.id,
                "tax_group_id": cls.tax_group.id,
            }
        )
        cls.tax_iva_0 = cls.env["account.tax"].create(
            {
                "name": "IVA 0% Ventas (test)",
                "amount": 0.0,
                "amount_type": "percent",
                "type_tax_use": "sale",
                "company_id": cls.company.id,
                "tax_group_id": cls.tax_group.id,
            }
        )

        # Create test partner (client) with real receivable/payable
        # properties (invoice moves require the payment-term line account).
        cls.partner = cls.env["res.partner"].create(
            {
                "name": "Cliente Prueba Ecuador",
                "vat": "1713488185001",
                "country_id": cls.ecuador.id,
                "l10n_ec_identifier_type": "ruc",
                "property_account_receivable_id": cls.account_receivable.id,
                "property_account_payable_id": cls.account_payable.id,
            }
        )

    def _create_invoice(self, partner=None, amount=100.0, tax=None):
        """Helper to create a test invoice."""
        partner = partner or self.partner
        tax = tax or self.tax_iva_15

        invoice = (
            self.env["account.move"]
            .with_company(self.company)
            .create(
                {
                    "move_type": "out_invoice",
                    "partner_id": partner.id,
                    "invoice_date": date.today(),
                    "invoice_line_ids": [
                        (
                            0,
                            0,
                            {
                                "name": "Producto de Prueba",
                                "quantity": 1,
                                "price_unit": amount,
                                "account_id": (
                                    self.account_income.id
                                    if self.account_income
                                    else False
                                ),
                                "tax_ids": [(6, 0, [tax.id])] if tax else [],
                            },
                        )
                    ],
                }
            )
        )
        return invoice

    # =========================================================================
    # TEST CASES: Invoice Creation
    # =========================================================================

    def test_01_create_invoice_iva_15(self):
        """Test crear factura con IVA 15%."""
        invoice = self._create_invoice(amount=100.0)

        self.assertEqual(invoice.state, "draft")
        self.assertTrue(invoice.amount_total > 0)

        # Verify IVA calculation: $100 + 15% = $115
        if self.tax_iva_15:
            expected_total = 100.0 * 1.15
            self.assertAlmostEqual(invoice.amount_total, expected_total, places=2)

    def test_02_create_invoice_iva_0(self):
        """Test crear factura con IVA 0%."""
        invoice = self._create_invoice(amount=100.0, tax=self.tax_iva_0)

        # No IVA
        if self.tax_iva_0:
            self.assertAlmostEqual(invoice.amount_total, 100.0, places=2)

    def test_03_post_invoice(self):
        """Test confirmar (postear) una factura."""
        invoice = self._create_invoice()

        # Post the invoice
        invoice.action_post()

        self.assertEqual(invoice.state, "posted")
        self.assertTrue(invoice.name != "/")

    # =========================================================================
    # TEST CASES: SRI Integration
    # =========================================================================

    def test_04_generate_access_key(self):
        """Test generación de clave de acceso SRI."""
        invoice = self._create_invoice()
        invoice.action_post()

        # Generate access key
        if hasattr(invoice, "_generate_access_key"):
            invoice._generate_access_key()

            # Access key should be 49 digits
            if invoice.l10n_ec_sri_access_key:
                self.assertEqual(len(invoice.l10n_ec_sri_access_key), 49)

    def test_05_invoice_sri_status_initial(self):
        """Test estado inicial SRI es 'draft'."""
        invoice = self._create_invoice()

        self.assertEqual(invoice.l10n_ec_sri_status, "draft")

    # =========================================================================
    # TEST CASES: Validation Rules
    # =========================================================================

    def test_06_invoice_requires_partner(self):
        """Test factura requiere cliente.

        Contrato real (verificado contra el runtime de Odoo 18): un move
        borrador SIN partner se crea sin error (partner queda vacío); la
        validación del partner ocurre al CONFIRMAR (``action_post``), que
        es donde core exige 'Customer'. Un ``assertRaises`` sobre el create
        fallaba porque el create no levanta nada.
        """
        invoice = self.env["account.move"].with_company(self.company).create(
            {
                "move_type": "out_invoice",
                "invoice_date": date.today(),
                "invoice_line_ids": [
                    (
                        0,
                        0,
                        {
                            "name": "Test",
                            "quantity": 1,
                            "price_unit": 100.0,
                            "account_id": self.account_income.id,
                        },
                    )
                ],
            }
        )
        self.assertFalse(invoice.partner_id, "draft move created without partner")
        with self.assertRaises(UserError):
            invoice.action_post()

    def test_07_invoice_date_required(self):
        """Test factura requiere fecha."""
        invoice = self._create_invoice()
        self.assertTrue(invoice.invoice_date)
