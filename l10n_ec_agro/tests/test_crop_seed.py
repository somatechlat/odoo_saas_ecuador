# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
#
# Copyright 2026 Somatech.dev
# License LGPL-3.0 or later (https://www.gnu.org/licenses/LGPL-3.0).
"""Espejo de códigos congelados — el camino de producción funciona SIN demo.

`stock.lot.l10n_ec_crop_type` es Many2one → `l10n_ec.agro.crop`, pero los
códigos congelados compartidos (banana/plantain/cacao/coffee) viven en
`l10n_ec.crop.catalog`.  data/crop_seed_data.xml refleja los códigos como
filas FK para que un lote pueda portarlos en una BD de producción (sin
datos demo).  Este test asegura el camino real: semilla presente, códigos
byte a byte, y creación de lote contra la fila sembrada.
"""
from odoo.tests import common, tagged

FROZEN_CODES = ("banana", "plantain", "cacao", "coffee")


@tagged("post_install", "-at_install")
class TestCropSeed(common.TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.crops = cls.env["l10n_ec.agro.crop"]

    def test_01_frozen_rows_seeded(self):
        for code in FROZEN_CODES:
            row = self.crops.search([("code", "=", code)], limit=1)
            self.assertTrue(
                row, "el código congelado %r no tiene fila FK sembrada" % code)

    def test_02_codes_match_frozen_registry(self):
        """Los códigos espejo son byte a byte los de l10n_ec.crop.catalog.

        `l10n_ec_crop_base` es dependencia dura de este módulo: el modelo
        SIEMPRE está instalado.  Un entorno sin él está roto — este test
        falla en voz alta, nunca se salta en silencio (y la comparación
        exige que el registro contenga los 4 códigos congelados: un loop
        vacío no prueba nada).
        """
        catalog = self.env["l10n_ec.crop.catalog"]
        rows = catalog.search([("code", "in", list(FROZEN_CODES))])
        self.assertEqual(
            {row.code for row in rows}, set(FROZEN_CODES),
            "l10n_ec.crop.catalog no contiene los códigos congelados "
            "byte a byte: %r" % sorted(FROZEN_CODES))
        for row in rows:
            mirror = self.crops.search([("code", "=", row.code)], limit=1)
            self.assertTrue(mirror, "sin espejo para %r" % row.code)
            self.assertEqual(mirror.name, row.name)

    def test_03_lot_carries_frozen_code_without_demo(self):
        """Camino de producción: lote contra la fila sembrada 'cacao'."""
        crop = self.crops.search([("code", "=", "cacao")], limit=1)
        self.assertTrue(crop)
        product = self.env["product.product"].create({
            "name": "Cacao en bruto (test siembra)",
            "type": "consu",
            "is_storable": True,
            "tracking": "lot",
        })
        lot = self.env["stock.lot"].create({
            "name": "LOTE-SIEMBRA-CACAO-001",
            "product_id": product.id,
            "company_id": self.env.company.id,
            "l10n_ec_crop_type": crop.id,
        })
        self.assertEqual(lot.l10n_ec_crop_type.code, "cacao")
