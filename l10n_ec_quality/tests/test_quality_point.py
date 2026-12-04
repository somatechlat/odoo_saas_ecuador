# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
#
# Copyright 2026 Somatech.dev
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
"""Puntos de control de calidad.

El campo ``trigger`` es DECLARATIVO (documentación de dónde debe
ejecutarse el control: recepción, entrega, inicio/fin de producción).
Este módulo no crea controles automáticamente al confirmar/validar
transferencias u órdenes de producción: los controles se registran
manualmente. Estos tests fijan ese comportamiento documentado.
"""
from odoo.tests import common, tagged


@tagged("post_install", "-at_install")
class TestQualityPoint(common.TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.product = cls.env["product.product"].create(
            {"name": "Producto Punto de Control", "type": "consu", "is_storable": True}
        )
        cls.picking_type_in = cls.env.ref("stock.picking_type_in")
        cls.point = cls.env["l10n_ec.quality.point"].create(
            {
                "name": "Control de recepción",
                "trigger": "receipt",
                "check_type": "bpm",
                "product_ids": [(6, 0, cls.product.ids)],
                "picking_type_ids": [(6, 0, cls.picking_type_in.ids)],
            }
        )

    def test_all_trigger_values_are_declarative(self):
        for trigger in ("receipt", "delivery", "production_start", "production_end"):
            point = self.env["l10n_ec.quality.point"].create(
                {
                    "name": "Punto %s" % trigger,
                    "trigger": trigger,
                    "check_type": "visual",
                }
            )
            self.assertEqual(point.trigger, trigger)

    def test_check_count(self):
        self.assertEqual(self.point.check_count, 0)
        self.env["l10n_ec.quality.check"].create(
            {
                "product_id": self.product.id,
                "point_id": self.point.id,
                "check_type": "bpm",
            }
        )
        self.assertEqual(self.point.check_count, 1)

    def test_receipt_flow_creates_no_checks_automatically(self):
        """Comportamiento documentado en el manifiesto: el disparador es
        declarativo; confirmar y validar una recepción NO crea controles."""
        picking = self.env["stock.picking"].create(
            {
                "picking_type_id": self.picking_type_in.id,
                "location_id": self.env.ref("stock.stock_location_suppliers").id,
                "location_dest_id": self.env.ref("stock.stock_location_stock").id,
                "move_ids": [
                    (
                        0,
                        0,
                        {
                            "name": self.product.name,
                            "product_id": self.product.id,
                            "product_uom": self.product.uom_id.id,
                            "product_uom_qty": 1.0,
                            "quantity": 1.0,
                            "location_id": self.env.ref(
                                "stock.stock_location_suppliers"
                            ).id,
                            "location_dest_id": self.env.ref(
                                "stock.stock_location_stock"
                            ).id,
                        },
                    )
                ],
            }
        )
        picking.action_confirm()
        picking.button_validate()
        self.assertEqual(
            self.env["l10n_ec.quality.check"].search_count([]),
            0,
            "El disparador declarativo no debe crear controles automáticos",
        )
