# -*- coding: utf-8 -*-
"""
Tests para Licencias de Maternidad/Paternidad — Código del Trabajo ecuatoriano.

Cada test verifica una validación legal específica con su artículo.
"""
import datetime
from odoo.tests.common import TransactionCase
from odoo.exceptions import ValidationError


class TestMaternityLeave(TransactionCase):
    """Tests para l10n_ec.maternity.leave."""

    def setUp(self):
        super().setUp()
        self.Leave = self.env["l10n_ec.maternity.leave"]
        self.Employee = self.env["hr.employee"]
        self.female = self.Employee.create({"name": "Ana López", "gender": "female"})
        self.male = self.Employee.create({"name": "Carlos Ruiz", "gender": "male"})

    def _make_leave(self, employee, leave_type, date_start, **kw):
        vals = {
            "employee_id": employee.id,
            "leave_type": leave_type,
            "date_start": date_start,
        }
        vals.update(kw)
        return self.Leave.create(vals)

    # ==================================================================
    # Tests: duración legal (Arts. 152-154 CT)
    # ==================================================================
    def test_01_maternity_84_days(self):
        """Art. 152 CT: maternidad = 84 días (12 semanas)."""
        leave = self._make_leave(
            self.female, "maternity", "2026-01-01"
        )
        self.assertEqual(leave.legal_days, 84)

    def test_02_paternity_15_days(self):
        """Art. 152 CT: paternidad = 15 días hábiles."""
        leave = self._make_leave(
            self.male, "paternity", "2026-01-01"
        )
        self.assertEqual(leave.legal_days, 15)

    def test_03_adoption_56_days(self):
        """Art. 152.3 CT: adopción = 56 días (8 semanas)."""
        leave = self._make_leave(
            self.female, "adoption", "2026-01-01"
        )
        self.assertEqual(leave.legal_days, 56)

    def test_04_extension_max_150_days(self):
        """Art. 154 CT: ampliación máx 150 días (5 meses)."""
        leave = self._make_leave(
            self.female, "extension", "2026-01-01"
        )
        self.assertEqual(leave.legal_days, 150)

    def test_05_maternity_date_end_computed(self):
        """Fecha fin = inicio + 84 días - 1."""
        leave = self._make_leave(
            self.female, "maternity", "2026-01-01"
        )
        expected_end = datetime.date(2026, 1, 1) + datetime.timedelta(days=83)
        self.assertEqual(leave.date_end, expected_end)

    # ==================================================================
    # Tests: ampliaciones de maternidad (Art. 152 CT)
    # ==================================================================
    def test_05a_maternity_cesarean_or_multiple_extension(self):
        """Art. 152 CT: parto cesáreo/múltiple = +5 días (84 → 89)."""
        leave = self._make_leave(
            self.female, "maternity", "2026-01-01",
            is_cesarean_or_multiple=True,
        )
        self.assertEqual(leave.legal_days, 89)
        expected_end = datetime.date(2026, 1, 1) + datetime.timedelta(days=88)
        self.assertEqual(leave.date_end, expected_end)

    def test_05b_maternity_premature_extension(self):
        """Art. 152 CT: parto prematuro = +8 días (84 → 92)."""
        leave = self._make_leave(
            self.female, "maternity", "2026-01-01",
            is_premature=True,
        )
        self.assertEqual(leave.legal_days, 92)
        expected_end = datetime.date(2026, 1, 1) + datetime.timedelta(days=91)
        self.assertEqual(leave.date_end, expected_end)

    def test_05c_maternity_both_extensions(self):
        """Art. 152 CT: ambas ampliaciones = 84 + 5 + 8 = 97 días."""
        leave = self._make_leave(
            self.female, "maternity", "2026-01-01",
            is_cesarean_or_multiple=True,
            is_premature=True,
        )
        self.assertEqual(leave.legal_days, 97)
        expected_end = datetime.date(2026, 1, 1) + datetime.timedelta(days=96)
        self.assertEqual(leave.date_end, expected_end)

    # ==================================================================
    # Tests: paternidad 15 días hábiles (Art. 152 CT)
    # ==================================================================
    def test_05d_paternity_date_end_business_days(self):
        """Art. 152 CT: 15 días hábiles — domingos y festivos no cuentan.

        Lunes 2026-01-05 + 15 días hábiles (sin festivos en la ventana
        del calendario sembrado) = miércoles 2026-01-21.
        """
        leave = self._make_leave(
            self.male, "paternity", "2026-01-05"
        )
        self.assertEqual(leave.date_end, datetime.date(2026, 1, 21))

    def test_05e_paternity_skips_holidays(self):
        """Art. 152 CT: los festivos nacionales no se computan."""
        self.env["l10n_ec.holiday"].create({
            "name": "Festivo de prueba",
            "date": datetime.date(2026, 1, 13),
        })
        leave = self._make_leave(
            self.male, "paternity", "2026-01-05"
        )
        self.assertEqual(leave.date_end, datetime.date(2026, 1, 22))

    # ==================================================================
    # Tests: protección contra despido (Art. 155 CT)
    # ==================================================================
    def test_06_protection_12_months(self):
        """Art. 155 CT: protección hasta 12 meses post-nacimiento."""
        leave = self._make_leave(
            self.female, "maternity", "2026-01-01",
            expected_birth_date="2026-03-01",
        )
        expected_end = datetime.date(2026, 3, 1) + datetime.timedelta(days=365)
        self.assertEqual(leave.protection_end, expected_end)

    def test_07_protection_active_during_period(self):
        """Art. 155 CT: despido durante protección = indemnización triple."""
        leave = self._make_leave(
            self.female, "maternity", "2026-01-01",
            expected_birth_date="2026-03-01",
        )
        result = leave._l10n_ec_check_protection(
            datetime.date(2026, 6, 1)
        )
        self.assertTrue(result["protected"])
        self.assertEqual(result["multiplier"], 3)

    def test_08_protection_expired(self):
        """Art. 155 CT: despido después de protección = normal."""
        leave = self._make_leave(
            self.female, "maternity", "2026-01-01",
            expected_birth_date="2026-03-01",
        )
        result = leave._l10n_ec_check_protection(
            datetime.date(2027, 3, 15)
        )
        self.assertFalse(result["protected"])

    # ==================================================================
    # Tests: validaciones
    # ==================================================================
    def test_09_paternity_only_male(self):
        """Art. 152 CT: paternidad solo para varones."""
        with self.assertRaises(ValidationError):
            self._make_leave(
                self.female, "paternity", "2026-01-01"
            )

    def test_10_maternity_only_female(self):
        """Art. 152 CT: maternidad solo para mujeres."""
        with self.assertRaises(ValidationError):
            self._make_leave(
                self.male, "maternity", "2026-01-01"
            )

    def test_11_extension_max_150_days_validation(self):
        """Art. 154 CT: ampliación no puede exceder 150 días."""
        start = datetime.date(2026, 1, 1)
        end = start + datetime.timedelta(days=151)  # 152 días
        with self.assertRaises(ValidationError):
            self._make_leave(
                self.female, "extension", start,
                date_end=end,
            )

    # ==================================================================
    # Tests: resumen
    # ==================================================================
    def test_12_summary(self):
        """Resumen de licencia correcto."""
        leave = self._make_leave(
            self.female, "maternity", "2026-01-01"
        )
        summary = leave._l10n_ec_get_leave_summary()
        self.assertEqual(summary["legal_days"], 84)
        self.assertEqual(summary["type"], "Maternidad (Art. 152)")
