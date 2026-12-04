# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
#
# Copyright 2026 Somatech.dev
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
"""Controles de calidad: secuencia de referencia y auto-rechazo por
medición fuera del rango mínimo/máximo del punto de control.

Comportamiento exigido (regresión del refactor que eliminó la escritura
dentro de ``@api.constrains``): una medida fuera de rango deja el control
en estado "fail" con el motivo de rechazo correspondiente.
"""
import re

from odoo.exceptions import ValidationError
from odoo.tests import common, tagged


@tagged("post_install", "-at_install")
class TestQualityCheck(common.TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.product = cls.env["product.product"].create(
            {"name": "Producto Control de Calidad"}
        )
        cls.point = cls.env["l10n_ec.quality.point"].create(
            {
                "name": "Punto de medición",
                "trigger": "receipt",
                "check_type": "measure",
                "measure_min": 10.0,
                "measure_max": 20.0,
            }
        )

    def _create_check(self, **vals):
        values = {
            "product_id": self.product.id,
            "check_type": "measure",
            "point_id": self.point.id,
        }
        values.update(vals)
        return self.env["l10n_ec.quality.check"].create(values)

    # ------------------------------------------------------------------
    # Secuencia de referencia
    # ------------------------------------------------------------------
    def test_sequence_record_exists(self):
        sequence = self.env.ref("l10n_ec_quality.seq_l10n_ec_quality_check")
        self.assertEqual(sequence.code, "l10n_ec.quality.check")

    def test_create_generates_sequential_name(self):
        check1 = self._create_check(measure_value=15.0)
        check2 = self._create_check(measure_value=15.0)
        self.assertNotEqual(check1.name, "New")
        self.assertRegex(check1.name, r"^IC/\d{4}/\d+$")
        self.assertNotEqual(check1.name, check2.name)

    def test_explicit_name_is_kept(self):
        check = self._create_check(name="IC-MANUAL", measure_value=15.0)
        self.assertEqual(check.name, "IC-MANUAL")

    # ------------------------------------------------------------------
    # Auto-rechazo por medición fuera de rango
    # ------------------------------------------------------------------
    def test_measure_below_min_fails(self):
        check = self._create_check(measure_value=5.0)
        self.assertEqual(check.quality_state, "fail")
        self.assertIn("por debajo del mínimo", check.failure_reason)
        self.assertIn("5.00", check.failure_reason)
        self.assertIn("10.00", check.failure_reason)

    def test_measure_above_max_fails(self):
        check = self._create_check(measure_value=25.0)
        self.assertEqual(check.quality_state, "fail")
        self.assertIn("por encima del máximo", check.failure_reason)
        self.assertIn("25.00", check.failure_reason)
        self.assertIn("20.00", check.failure_reason)

    def test_measure_at_boundaries_stays_pending(self):
        """Los límites mínimo/máximo son inclusivos: en rango no se rechaza."""
        below_or_equal = self._create_check(measure_value=10.0)
        above_or_equal = self._create_check(measure_value=20.0)
        inside = self._create_check(measure_value=15.0)
        for check in (below_or_equal, above_or_equal, inside):
            self.assertEqual(check.quality_state, "none")
            self.assertFalse(check.failure_reason)

    def test_default_measure_zero_fails_when_min_positive(self):
        """Sin valor medido el campo vale 0.0: fuera de rango ⇒ rechazado.

        El contrato 'medida fuera de mínimo/máximo ⇒ fail' aplica desde la
        creación (antes lo aseguraba el @api.constrains; ahora create/write).
        """
        check = self._create_check()
        self.assertEqual(check.quality_state, "fail")

    def test_write_measure_below_min_fails(self):
        check = self._create_check(measure_value=15.0)
        self.assertEqual(check.quality_state, "none")
        check.write({"measure_value": 3.0})
        self.assertEqual(check.quality_state, "fail")
        self.assertIn("por debajo del mínimo", check.failure_reason)

    def test_write_measure_in_range_keeps_state(self):
        check = self._create_check(measure_value=15.0)
        check.action_pass()
        check.write({"measure_value": 18.0, "notes": "re-medido"})
        self.assertEqual(check.quality_state, "pass")

    def test_unrelated_write_does_not_recheck_measurement(self):
        """El auto-rechazo solo se dispara con medidas/punto/tipo de control;
        escribir otros campos (p. ej. aprobar) no re-evalúa el rango."""
        check = self._create_check(measure_value=15.0)
        check.action_pass()
        check.write({"notes": "observación"})
        self.assertEqual(check.quality_state, "pass")

    def test_non_measure_check_ignores_range(self):
        point = self.env["l10n_ec.quality.point"].create(
            {
                "name": "Punto visual",
                "trigger": "receipt",
                "check_type": "visual",
                "measure_min": 10.0,
                "measure_max": 20.0,
            }
        )
        check = self._create_check(
            check_type="visual", point_id=point.id, measure_value=5.0
        )
        self.assertEqual(check.quality_state, "none")

    # ------------------------------------------------------------------
    # Acciones manuales
    # ------------------------------------------------------------------
    def test_action_fail_requires_reason(self):
        check = self._create_check(measure_value=15.0)
        with self.assertRaises(ValidationError):
            check.action_fail()
        self.assertEqual(check.quality_state, "none")
        check.write({"failure_reason": "Empaque dañado"})
        check.action_fail()
        self.assertEqual(check.quality_state, "fail")
