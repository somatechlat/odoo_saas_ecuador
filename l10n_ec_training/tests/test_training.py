# -*- coding: utf-8 -*-
"""
Tests para Capacitación Laboral — CT Art. 42.2 + Ley Igualdad Salarial.
"""
from odoo.tests.common import TransactionCase
from odoo.exceptions import ValidationError


class TestTraining(TransactionCase):
    """Tests para l10n_ec.training."""

    def setUp(self):
        super().setUp()
        self.Training = self.env["l10n_ec.training"]
        self.Attendance = self.env["l10n_ec.training.attendance"]
        self.Employee = self.env["hr.employee"]
        self.emp1 = self.Employee.create({"name": "Ana López"})
        self.emp2 = self.Employee.create({"name": "Carlos Ruiz"})

    def _make_training(self, **kw):
        vals = {
            "name": "Capacitación General",
            "date_start": "2026-01-15",
            "duration_hours": 10.0,
            "training_type": "general",
        }
        vals.update(kw)
        return self.Training.create(vals)

    # ==================================================================
    # Tests: capacitación básica (CT Art. 42.2)
    # ==================================================================
    def test_01_create_training(self):
        """Capacitación básica se crea correctamente."""
        training = self._make_training()
        self.assertTrue(training.id)
        self.assertEqual(training.duration_hours, 10.0)
        self.assertEqual(training.state, "draft")

    def test_02_min_10_hours_required(self):
        """CT Art. 42.2: mínimo 10 horas anuales."""
        training = self._make_training(duration_hours=10.0)
        self.assertEqual(training.duration_hours, 10.0)

    def test_03_negative_hours_rejected(self):
        """Duración no puede ser negativa."""
        with self.assertRaises(ValidationError):
            self._make_training(duration_hours=-5.0)

    def test_04_end_before_start_rejected(self):
        """Fecha fin no puede ser anterior a inicio."""
        with self.assertRaises(ValidationError):
            self._make_training(
                date_start="2026-03-01",
                date_end="2026-01-01",
            )

    # ==================================================================
    # Tests: tipos de capacitación
    # ==================================================================
    def test_05_equal_pay_type(self):
        """Ley Igualdad Salarial: tipo igualdad salarial."""
        training = self._make_training(
            training_type="equal_pay",
            duration_hours=40.0,
        )
        self.assertEqual(training.training_type, "equal_pay")

    def test_06_safety_type(self):
        """Capacitación de seguridad laboral."""
        training = self._make_training(training_type="safety")
        self.assertEqual(training.training_type, "safety")

    # ==================================================================
    # Tests: asistencia
    # ==================================================================
    def test_07_attendance_recorded(self):
        """Asistencia registrada correctamente."""
        training = self._make_training()
        attendance = self.Attendance.create({
            "training_id": training.id,
            "employee_id": self.emp1.id,
            "hours_attended": 10.0,
        })
        self.assertEqual(attendance.hours_attended, 10.0)
        self.assertEqual(training.attendance_count, 1)

    def test_08_attendance_hours_cannot_exceed_training(self):
        """Horas asistidas no pueden exceder duración de capacitación."""
        training = self._make_training(duration_hours=10.0)
        with self.assertRaises(ValidationError):
            self.Attendance.create({
                "training_id": training.id,
                "employee_id": self.emp1.id,
                "hours_attended": 15.0,
            })

    def test_09_duplicate_attendance_rejected(self):
        """Empleado no puede estar duplicado en misma capacitación."""
        training = self._make_training()
        self.Attendance.create({
            "training_id": training.id,
            "employee_id": self.emp1.id,
            "hours_attended": 10.0,
        })
        with self.assertRaises(ValidationError):
            self.Attendance.create({
                "training_id": training.id,
                "employee_id": self.emp1.id,
                "hours_attended": 5.0,
            })

    # ==================================================================
    # Tests: reporte anual (CT Art. 42.2)
    # ==================================================================
    def test_10_annual_report(self):
        """Reporte anual genera resumen por empleado."""
        training = self._make_training()
        self.Attendance.create({
            "training_id": training.id,
            "employee_id": self.emp1.id,
            "hours_attended": 10.0,
        })
        report = training._l10n_ec_annual_training_report(year=2026)
        self.assertEqual(report["year"], 2026)
        self.assertEqual(report["total_trainings"], 1)
        self.assertIn(self.emp1.id, report["employees"])
        self.assertEqual(report["employees"][self.emp1.id]["total_hours"], 10.0)
        self.assertTrue(report["employees"][self.emp1.id]["meets_10h"])

    def test_11_equal_pay_report(self):
        """Reporte de igualdad salarial (40h)."""
        training = self._make_training(
            training_type="equal_pay",
            duration_hours=40.0,
        )
        self.Attendance.create({
            "training_id": training.id,
            "employee_id": self.emp1.id,
            "hours_attended": 40.0,
        })
        report = training._l10n_ec_annual_training_report(year=2026)
        self.assertTrue(report["employees"][self.emp1.id]["meets_40h_equal_pay"])

    def test_12_notify_mdt(self):
        """CT Art. 42.2: notificación al MDT."""
        training = self._make_training()
        training._l10n_ec_notify_mdt()
        self.assertTrue(training.notified_mdt)
        self.assertEqual(training.state, "reported")
