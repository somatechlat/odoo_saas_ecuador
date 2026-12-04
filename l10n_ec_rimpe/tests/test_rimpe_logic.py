# -*- coding: utf-8 -*-
from odoo.tests import TransactionCase, tagged
from odoo.exceptions import UserError, ValidationError

from odoo.addons.l10n_ec_rimpe.models.res_partner import (
    _RIMPE_CUOTA_FIJA,
    _RIMPE_EMPRENDEDOR,
)


@tagged("post_install", "-at_install", "l10n_ec_rimpe")
class TestRimpeLogic(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Partner = cls.env["res.partner"]
        cls.Move = cls.env["account.move"]

        cls.partner_popular = cls.Partner.create(
            {"name": "Tienda Popular", "l10n_ec_rimpe_type": "popular_business"}
        )

        cls.partner_entrepreneur = cls.Partner.create(
            {"name": "Startup Ecuador", "l10n_ec_rimpe_type": "entrepreneur"}
        )

        cls.partner_none = cls.Partner.create(
            {"name": "Empresa Grande", "l10n_ec_rimpe_type": "none"}
        )

    def test_rimpe_retention_codes(self):
        """SRI Tabla 19: 332 = Negocios Populares (0%), 343 = Emprendedores
        (1%). The codes 332B/343A are NOT RIMPE codes (332B = compra de
        bienes inmuebles, 343A = energía eléctrica)."""
        move = self.Move.new({})

        code_pop = move._get_rimpe_retention_code(self.partner_popular)
        self.assertEqual(code_pop, "332", "Negocio Popular must be code 332 (0%)")

        code_ent = move._get_rimpe_retention_code(self.partner_entrepreneur)
        self.assertEqual(code_ent, "343", "Emprendedor must be code 343 (1%)")

        code_none = move._get_rimpe_retention_code(self.partner_none)
        self.assertIsNone(code_none, "General Regime should return None")

    def test_rimpe_resolve_rents_codes(self):
        """The RIMPE regime status drives the IR retention code on vendor
        bills regardless of the line nature (332@0% / 343@1%)."""
        move = self.Move.new({})
        Tax = self.env["l10n_ec.withholding.tax"]

        tax_pop = move._l10n_ec_resolve_withholding_code(
            False, "renta", "goods", self.partner_popular
        )
        self.assertEqual(tax_pop.code, "332")
        self.assertAlmostEqual(tax_pop.percentage, 0.0)

        tax_ent = move._l10n_ec_resolve_withholding_code(
            False, "renta", "services", self.partner_entrepreneur
        )
        self.assertEqual(tax_ent.code, "343")
        self.assertAlmostEqual(tax_ent.percentage, 1.0)

        tax_none = move._l10n_ec_resolve_withholding_code(
            False, "renta", "goods", self.partner_none
        )
        self.assertTrue(tax_none, "General regime must fall back to the tariff")

    def test_rimpe_iva_not_retained_on_electronic_payment(self):
        """Emprendedores: no IVA retention when the payment is electronic
        (sri.gob.ec/es/rimpe)."""
        PaymentMethod = self.env["l10n_ec.payment.method"]
        method_20 = PaymentMethod.search([("code", "=", "20")], limit=1) or (
            PaymentMethod.create(
                {"code": "20", "name": "Otros con utilización del sistema financiero"}
            )
        )
        move_electronic = self.Move.create(
            {
                "move_type": "in_invoice",
                "partner_id": self.partner_entrepreneur.id,
                "l10n_ec_forma_pago": method_20.id,
            }
        )
        iva_tax = move_electronic._l10n_ec_resolve_withholding_code(
            False, "iva", "services", self.partner_entrepreneur
        )
        self.assertFalse(
            iva_tax,
            "No IVA retention on RIMPE Emprendedores paid electronically",
        )

        # l10n_ec_base defaults forma de pago on create (cash journal -> 01,
        # any other journal -> 20, itself an electronic medium), so the
        # non-electronic case must declare cash explicitly.
        method_01 = PaymentMethod.search([("code", "=", "01")], limit=1) or (
            PaymentMethod.create({"code": "01", "name": "Efectivo"})
        )
        move_cash = self.Move.create(
            {
                "move_type": "in_invoice",
                "partner_id": self.partner_entrepreneur.id,
                "l10n_ec_forma_pago": method_01.id,
            }
        )
        iva_tax_cash = move_cash._l10n_ec_resolve_withholding_code(
            False, "iva", "services", self.partner_entrepreneur
        )
        self.assertTrue(
            iva_tax_cash,
            "IVA retention applies when the payment is not electronic",
        )

    # ------------------------------------------------------------------
    # RIMPE tax tables (SRI, sri.gob.ec/es/rimpe)
    # ------------------------------------------------------------------
    def test_rimpe_cuota_fija_table(self):
        """Fixed annual fee up to USD 20.000 (Negocios Populares and
        Emprendedores up to 20.000)."""
        cases = [
            (0.0, 0.0),
            (2500.0, 0.0),
            (2500.01, 5.0),
            (5000.0, 5.0),
            (5000.01, 15.0),
            (10000.0, 15.0),
            (10000.01, 35.0),
            (15000.0, 35.0),
            (15000.01, 60.0),
            (20000.0, 60.0),
        ]
        for income, expected in cases:
            self.assertAlmostEqual(
                self.Partner._l10n_ec_rimpe_cuota_fija(income),
                expected,
                places=2,
                msg="cuota fija for income %s must be %s" % (income, expected),
            )

    def test_rimpe_emprendedor_progressive_table(self):
        """Progressive table over USD 20.000 up to 300.000: published
        'impuesto a la fracción básica + tipo marginal' (the top base
        2.797,52 is the figure published by the SRI)."""
        cases = [
            (20000.01, 60.0),        # base of the first bracket
            (35000.0, 210.0),        # 60 + 1% * 15.000
            (50000.0, 360.0),        # 60 + 1% * 30.000
            (62500.0, 516.25),       # 360 + 1,25% * 12.500
            (75000.0, 672.50),       # 360 + 1,25% * 25.000
            (87500.0, 860.0),        # 672,50 + 1,5% * 12.500
            (100000.0, 1047.50),     # 672,50 + 1,5% * 25.000
            (150000.0, 1922.50),     # 1.047,50 + 1,75% * 50.000
            (200000.0, 2797.50),     # 1.047,50 + 1,75% * 100.000
            # The SRI publishes 2.797,52 as the base of the LAST bracket:
            # a 2-cent step at the bracket edge, implemented verbatim.
            (200000.01, 2797.52),
            (250000.0, 3797.52),     # 2.797,52 + 2% * 50.000
            (300000.0, 4797.52),     # 2.797,52 + 2% * 100.000
        ]
        for income, expected in cases:
            self.assertAlmostEqual(
                self.Partner._l10n_ec_rimpe_emprendedor_tax(income),
                expected,
                places=2,
                msg="emprendedor tax for income %s must be %s"
                % (income, expected),
            )

    def test_rimpe_income_tax_dispatch(self):
        """l10n_ec_rimpe_income_tax routes by regime and income."""
        self.assertAlmostEqual(
            self.Partner.l10n_ec_rimpe_income_tax("popular_business", 7500.0),
            15.0,
        )
        self.assertAlmostEqual(
            self.Partner.l10n_ec_rimpe_income_tax("entrepreneur", 7500.0),
            15.0,
        )
        self.assertAlmostEqual(
            self.Partner.l10n_ec_rimpe_income_tax("entrepreneur", 65000.0),
            547.50,  # 360 + 1,25% * 15.000
        )
        with self.assertRaises(UserError):
            self.Partner.l10n_ec_rimpe_income_tax("entrepreneur", 400000.0)
        with self.assertRaises(UserError):
            self.Partner.l10n_ec_rimpe_income_tax("none", 1000.0)

    def test_rimpe_tables_stay_locked(self):
        """The published constants are legal data: lock them."""
        self.assertEqual(
            _RIMPE_CUOTA_FIJA,
            ((2500.0, 0.0), (5000.0, 5.0), (10000.0, 15.0),
             (15000.0, 35.0), (20000.0, 60.0)),
        )
        self.assertEqual(
            _RIMPE_EMPRENDEDOR,
            ((20000.0, 50000.0, 60.0, 1.0),
             (50000.0, 75000.0, 360.0, 1.25),
             (75000.0, 100000.0, 672.50, 1.5),
             (100000.0, 200000.0, 1047.50, 1.75),
             (200000.0, 300000.0, 2797.52, 2.0)),
        )

    def test_rimpe_excluded_activities(self):
        """Activities not subject to the RIMPE regime cannot be flagged as
        RIMPE taxpayers (SRI: 'Actividades no sujetas al RIMPE')."""
        with self.assertRaises(ValidationError):
            self.Partner.create(
                {
                    "name": "Constructora",
                    "l10n_ec_rimpe_type": "entrepreneur",
                    "l10n_ec_rimpe_excluded_activity": "construction",
                }
            )
        partner = self.Partner.create(
            {
                "name": "Taxi RIMPE",
                "l10n_ec_rimpe_type": "entrepreneur",
                "l10n_ec_rimpe_excluded_activity": "none",
            }
        )
        self.assertEqual(partner.l10n_ec_rimpe_type, "entrepreneur")
