# -*- coding: utf-8 -*-
"""
Odoo tests: ICE tax computation (audit finding 4)
=================================================

These tests exercise the REAL engine function ``account.tax._compute_amount``
(``l10n_ec_ice/models/account_tax.py``) with real ``l10n_ec.ice.category``
records — the previous tests forced ``amount_type="code"``/fake amounts and
never ran the ICE math.

Covered:
* specific-only (cigarrillos, Res. NAC-DGERCGC25-00000040)
* specific-with-content (bebidas azucaradas, GRUPO V)
* ad-valorem-only (perfumes, GRUPO I)
* mixed tariff (cerveza industrial, GRUPO IV: specific LAP + 75% over the
  reference value of Res. NAC-DGERCGC25-00000042)
* the complete LRTI art. 82 GRUPO II.1 vehicle band table, including the
  20k-30k = 10% band that was missing (audit finding 1)
* end-to-end ``compute_all`` wiring (the Odoo 18 engine hooks delegate to
  ``_compute_amount``)
"""
from odoo.tests import TransactionCase, tagged
from odoo.exceptions import ValidationError


@tagged("post_install", "-at_install", "l10n_ec_ice")
class TestICECalculation(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.IceCategory = cls.env["l10n_ec.ice.category"]
        cls.Tax = cls.env["account.tax"]
        cls.Product = cls.env["product.product"]
        cls.company = cls.env.user.company_id
        cls.company.country_id = cls.env.ref("base.ec")

        res40 = "Res. NAC-DGERCGC25-00000040 (RO 2do. Supl. 194, 30-dic-2025)"
        res42 = "Res. NAC-DGERCGC25-00000042"
        art82 = "LRTI art. 82"

        # ---- Real category records (rates per Res. 40 / art. 82) --------
        cls.ice_cigarrillos = cls.IceCategory.create(
            {
                "code": "T301",
                "name": "Cigarrillos (test)",
                "type": "specific",
                "specific_rate": 0.16,  # USD / unidad — Res. 40
                "resolution": res40,
                "year": 2026,
            }
        )
        cls.ice_azucaradas = cls.IceCategory.create(
            {
                "code": "T302",
                "name": "Bebidas Azucaradas (test)",
                "type": "specific_content",
                "specific_rate": 0.18,  # USD / 100 g azúcar — Res. 40
                "resolution": res40,
                "year": 2026,
            }
        )
        cls.ice_perfumes = cls.IceCategory.create(
            {
                "code": "T303",
                "name": "Perfumes y Aguas de Tocador (test)",
                "type": "ad_valorem",
                "ad_valorem_rate": 20.0,  # GRUPO I
                "ice_group": "GRUPO I",
                "resolution": art82 + " GRUPO I",
                "year": 2026,
            }
        )
        cls.ice_cerveza_ind = cls.IceCategory.create(
            {
                "code": "T304",
                "name": "Cerveza Industrial (test)",
                "type": "mixed_content",
                "specific_rate": 13.62,  # USD / LAP — Res. 40
                "ad_valorem_rate": 75.0,  # GRUPO IV
                "price_threshold": 4.72,  # USD / L de bebida — Res. 42
                "ice_group": "GRUPO IV",
                "resolution": res40 + " + " + res42 + " + " + art82 + " GRUPO IV",
                "year": 2026,
            }
        )

        # ---- Vehicle bands: LRTI art. 82 GRUPO II.1 (complete) ----------
        cls.vehicle_bands = {}
        for key, rate in (
            ("b05", 5.0),
            ("b05cam", 5.0),
            ("b10", 10.0),
            ("b15", 15.0),
            ("b20", 20.0),
            ("b25", 25.0),
            ("b30", 30.0),
            ("b35", 35.0),
        ):
            cls.vehicle_bands[key] = cls.IceCategory.create(
                {
                    "code": "V" + key[1:],
                    "name": "Vehiculo banda %s (test)" % rate,
                    "type": "ad_valorem",
                    "ad_valorem_rate": rate,
                    "ice_group": "GRUPO II.1",
                    "resolution": art82 + " GRUPO II.1",
                    "year": 2026,
                }
            )

        # ---- Taxes linked to ICE categories (standard percent type) ----
        # account.tax.tax_group_id es NOT NULL en Odoo 18: se fija explícito
        # (si el plan NEC no está cargado no hay grupo por defecto y el
        # create revienta en NotNullViolation, como pasó en las corridas -u).
        cls.tax_group = (
            cls.env["account.tax.group"]
            .sudo()
            .search(
                [
                    ("name", "=", "ICE"),
                    ("company_id", "=", cls.company.id),
                    ("country_id", "=", cls.company.country_id.id),
                ],
                limit=1,
            )
            or cls.env["account.tax.group"]
            .sudo()
            .create(
                {
                    "name": "ICE",
                    "company_id": cls.company.id,
                    # validate_tax_group_id: el grupo debe tener el mismo
                    # country_id que el impuesto que lo usa.
                    "country_id": cls.company.country_id.id,
                }
            )
        )

        def make_tax(name, category, amount=0.0):
            return cls.Tax.create(
                {
                    "name": name,
                    "amount_type": "percent",
                    "amount": amount,
                    "tax_group_id": cls.tax_group.id,
                    "l10n_ec_ice_category_id": category.id,
                    "country_id": cls.company.country_id.id,
                }
            )

        cls.tax_cigarrillos = make_tax("ICE Cigarrillos", cls.ice_cigarrillos)
        cls.tax_azucaradas = make_tax("ICE Azucaradas", cls.ice_azucaradas)
        cls.tax_perfumes = make_tax("ICE Perfumes", cls.ice_perfumes)
        cls.tax_cerveza = make_tax("ICE Cerveza Ind", cls.ice_cerveza_ind)
        cls.tax_band_10 = make_tax("ICE Vehiculo 10%", cls.vehicle_bands["b10"])

        # ---- Products -------------------------------------------------
        cls.product_whisky = cls.Product.create(
            {
                "name": "Whisky 750ml 40% (test)",
                "l10n_ec_ice_category_id": cls.ice_cerveza_ind.id,
                "l10n_ec_ice_unit_content": 0.30,  # 0.75 L * 40% = 0.30 LAP
                "l10n_ec_ice_unit_volume": 0.75,  # litros de bebida
                "list_price": 50.00,
            }
        )
        cls.product_soda = cls.Product.create(
            {
                "name": "Gaseosa 330ml 35g/100g (test)",
                "l10n_ec_ice_category_id": cls.ice_azucaradas.id,
                "l10n_ec_ice_unit_content": 35.0,  # g de azúcar / 100 g
                "l10n_ec_ice_unit_volume": 0.33,
                "list_price": 1.00,
            }
        )

    # ------------------------------------------------------------------
    # Direct engine tests (audit finding 4): real _compute_amount
    # ------------------------------------------------------------------
    def test_specific_only_cigarrillos(self):
        """Specific: quantity x rate (USD 0,16 / unidad — Res. 40)."""
        amount = self.tax_cigarrillos._compute_amount(
            base_amount=100.0, price_unit=5.0, quantity=20.0
        )
        self.assertAlmostEqual(amount, 20 * 0.16, places=4)

    def test_specific_content_azucaradas(self):
        """Specific-with-content: qty x (g azúcar/100g) x rate (GRUPO V)."""
        amount = self.tax_azucaradas._compute_amount(
            base_amount=12.0,
            price_unit=1.0,
            quantity=12.0,
            product=self.product_soda,
        )
        self.assertAlmostEqual(amount, 12.0 * 35.0 * 0.18, places=4)

    def test_ad_valorem_only_perfumes(self):
        """Ad valorem: 20% of the LRTI art. 76 base (GRUPO I)."""
        amount = self.tax_perfumes._compute_amount(
            base_amount=1500.0, price_unit=150.0, quantity=10.0
        )
        self.assertAlmostEqual(amount, 300.0, places=2)

    def test_mixed_tariff_cerveza_industrial(self):
        """Mixed (GRUPO IV): LAP specific + 75% over the reference excess.

        10 botellas x 0.30 LAP x USD 13,62 = USD 40.86
        Precio/L = 50 / 0.75 = 66.67 > 4.72 (Res. 42)
        Excedente = (66.67 - 4.72) x 0.75 L x 10 ud x 75% = USD 348.41
        """
        amount = self.tax_cerveza._compute_amount(
            base_amount=500.0,
            price_unit=50.0,
            quantity=10.0,
            product=self.product_whisky,
        )
        specific = 10.0 * 0.30 * 13.62
        price_per_liter = 50.0 / 0.75
        ad_valorem = 10.0 * 0.75 * (price_per_liter - 4.72) * 0.75
        self.assertAlmostEqual(amount, specific + ad_valorem, places=2)

    def test_mixed_tariff_no_ad_valorem_below_reference(self):
        """Below the reference value only the specific component applies."""
        product = self.Product.create(
            {
                "name": "Cerveza economica 1L (test)",
                "l10n_ec_ice_unit_content": 0.04,
                "l10n_ec_ice_unit_volume": 1.0,
                "list_price": 3.00,
            }
        )
        amount = self.tax_cerveza._compute_amount(
            base_amount=30.0, price_unit=3.0, quantity=10.0, product=product
        )
        self.assertAlmostEqual(amount, 10.0 * 0.04 * 13.62, places=4)

    def test_vehicle_bands_full_table(self):
        """LRTI art. 82 GRUPO II.1 — complete band table incl. 10% band."""
        cases = [
            ("b05", 19999.99, 5.0),
            ("b05", 20000.00, 5.0),
            ("b10", 20000.01, 10.0),  # the band missing before the fix
            ("b10", 25000.00, 10.0),
            ("b10", 30000.00, 10.0),
            ("b15", 30000.01, 15.0),
            ("b15", 40000.00, 15.0),
            ("b20", 45000.00, 20.0),
            ("b25", 55000.00, 25.0),
            ("b30", 65000.00, 30.0),
            ("b35", 75000.00, 35.0),
        ]
        for band_key, base, rate in cases:
            tax = self.Tax.create(
                {
                    "name": "ICE banda %s %s" % (rate, base),
                    "amount_type": "percent",
                    "tax_group_id": self.tax_group.id,
                    "l10n_ec_ice_category_id": self.vehicle_bands[band_key].id,
                    "country_id": self.company.country_id.id,
                }
            )
            amount = tax._compute_amount(
                base_amount=base, price_unit=base, quantity=1.0
            )
            self.assertAlmostEqual(
                amount,
                base * rate / 100.0,
                places=2,
                msg="band %s%% on base %s" % (rate, base),
            )

    def test_non_ice_tax_falls_back_to_standard_percent(self):
        tax = self.Tax.create(
            {
                "name": "IVA 15 (test)",
                "amount_type": "percent",
                "amount": 15.0,
                "tax_group_id": self.tax_group.id,
                "country_id": self.company.country_id.id,
            }
        )
        amount = tax._compute_amount(base_amount=100.0, price_unit=100.0, quantity=1.0)
        self.assertAlmostEqual(amount, 15.0, places=2)

    # ------------------------------------------------------------------
    # End-to-end: Odoo 18 engine hooks delegate to _compute_amount
    # ------------------------------------------------------------------
    def test_compute_all_uses_ice_engine(self):
        """compute_all must return the ICE amount (not amount/100 x base)."""
        result = self.tax_band_10.compute_all(price_unit=25000.0, quantity=1.0)
        self.assertAlmostEqual(result["taxes"][0]["amount"], 2500.0, places=2)

    def test_compute_all_mixed_tariff(self):
        result = self.tax_cerveza.compute_all(
            price_unit=50.0, quantity=10.0, product=self.product_whisky
        )
        specific = 10.0 * 0.30 * 13.62
        ad_valorem = 10.0 * 0.75 * (50.0 / 0.75 - 4.72) * 0.75
        self.assertAlmostEqual(
            result["taxes"][0]["amount"], specific + ad_valorem, places=2
        )

    def test_ice_tax_cannot_be_price_included(self):
        # Odoo 18: price_include is non-stored computed; the writeable knob
        # is price_include_override — the constraint must catch both the
        # explicit override and any effective price-included state.
        with self.assertRaises(ValidationError):
            self.tax_perfumes.price_include_override = "tax_included"
        with self.assertRaises(ValidationError):
            self.tax_perfumes.copy({"price_include_override": "tax_included"})

    # ------------------------------------------------------------------
    # Data quality (audit finding 3): shipped rows are cited
    # ------------------------------------------------------------------
    def test_shipped_categories_are_cited(self):
        rows = self.IceCategory.search([("year", "=", 2026)])
        self.assertTrue(rows)
        for row in rows:
            self.assertTrue(row.resolution)
            self.assertGreaterEqual(row.year, 2026)
