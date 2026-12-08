# -*- coding: utf-8 -*-
"""
Tests para Tipos de Contrato — Código del Trabajo ecuatoriano.

Cada test verifica una validación legal específica con su artículo.
"""
import datetime
from odoo.tests.common import TransactionCase
from odoo.exceptions import ValidationError


class TestContractTypes(TransactionCase):
    """Tests para l10n_ec.hr.contract.type y validaciones en hr.contract."""

    def setUp(self):
        super().setUp()
        self.Type = self.env["l10n_ec.hr.contract.type"]
        self.Contract = self.env["hr.contract"]
        self.Employee = self.env["hr.employee"]

        # Empleado de prueba
        self.employee = self.Employee.create({
            "name": "Juan Pérez",
        })

        # Plantilla (Art. 15 CT): 20 trabajadores activos para que el tope
        # del 15% en prueba = 3 períodos simultáneos permita validar el
        # headcount con precisión.
        self.extra_employees = [
            self.Employee.create({"name": "Empleado %d" % i})
            for i in range(19)
        ]

        # Buscar tipos creados por data
        self.indefinido = self.Type.search([("code", "=", "indefinido")], limit=1)
        self.eventual = self.Type.search([("code", "=", "eventual")], limit=1)
        self.ocasional = self.Type.search([("code", "=", "ocasional")], limit=1)
        self.aprendizaje = self.Type.search([("code", "=", "aprendizaje")], limit=1)
        self.parcial = self.Type.search([("code", "=", "parcial")], limit=1)
        self.prueba = self.Type.search([("code", "=", "prueba")], limit=1)
        self.obra_giro = self.Type.search([("code", "=", "obra_giro")], limit=1)

    # ==================================================================
    # Tests: datos del catálogo
    # ==================================================================
    def test_01_catalog_has_10_types(self):
        """El catálogo debe tener los 10 tipos del Código del Trabajo."""
        types = self.Type.search([])
        self.assertGreaterEqual(
            len(types), 10,
            "Debe haber al menos 10 tipos de contrato (Arts. 14-17 CT)"
        )

    def test_02_eventual_has_35_percent_surcharge(self):
        """Art. 17 CT: eventual tiene recargo +35%."""
        self.assertEqual(self.eventual.surcharge_percent, 35.0)

    def test_03_ocasional_has_35_percent_surcharge(self):
        """Art. 17 CT: ocasional tiene recargo +35%."""
        self.assertEqual(self.ocasional.surcharge_percent, 35.0)

    def test_04_eventual_max_180_days(self):
        """Art. 17 CT: eventual máx 180 días."""
        self.assertEqual(self.eventual.max_duration_days, 180)

    def test_05_ocasional_max_30_days(self):
        """Art. 17 CT: ocasional máx 30 días."""
        self.assertEqual(self.ocasional.max_duration_days, 30)

    def test_06_aprendizaje_max_730_days(self):
        """Art. 14 c) CT: aprendizaje máx 2 años (730 días)."""
        self.assertEqual(self.aprendizaje.max_duration_days, 730)

    def test_07_prueba_requires_written_form(self):
        """Art. 19 CT: prueba requiere forma escrita."""
        self.assertTrue(self.prueba.requires_written_form)

    def test_08_eventual_requires_written_form(self):
        """Art. 19 CT: eventual requiere forma escrita."""
        self.assertTrue(self.eventual.requires_written_form)

    def test_09_indefinido_no_surcharge(self):
        """Indefinido no tiene recargo."""
        self.assertEqual(self.indefinido.surcharge_percent, 0.0)

    def test_10_obra_giro_has_bonificacion(self):
        """Art. 16.1 CT: obra dentro del giro tiene bonificación Art. 185."""
        self.assertEqual(self.obra_giro.severance_type, "art_188_plus_185")

    def test_11_parcial_proportional_benefits(self):
        """Art. 47 CT: jornada parcial tiene beneficios proporcionales."""
        self.assertTrue(self.parcial.proportional_benefits)

    def test_12_prueba_max_15_percent(self):
        """Art. 15 CT: tope 15% plantilla en prueba."""
        self.assertEqual(self.prueba.trial_max_percent, 15.0)

    # ==================================================================
    # Tests: validaciones en hr.contract
    # ==================================================================
    def _make_contract(self, ctype, date_start, date_end=None, **kw):
        vals = {
            "name": "Contrato Test",
            "employee_id": self.employee.id,
            "l10n_ec_contract_type_id": ctype.id,
            "date_start": date_start,
            "wage": 500.0,
            "l10n_ec_clause_nature": "Servicios generales",
            "l10n_ec_clause_execution_form": "Presencial",
            "l10n_ec_clause_workplace": "Quito",
            "l10n_ec_clause_salary_payment": "Mensual, transferencia",
            "l10n_ec_clause_duration": "Según tipo de contrato",
            "l10n_ec_clause_schedule": "L-V 8h",
            "l10n_ec_clause_sanctions": "Régimen disciplinario interno",
            "l10n_ec_has_written_contract": True,
        }
        if date_end:
            vals["date_end"] = date_end
        vals.update(kw)
        return self.Contract.create(vals)

    def test_20_eventual_duration_limit(self):
        """Art. 17 CT: eventual no puede exceder 180 días."""
        start = datetime.date(2026, 1, 1)
        end = datetime.date(2026, 7, 1)  # 182 días
        with self.assertRaises(ValidationError):
            self._make_contract(self.eventual, start, end)

    def test_21_eventual_within_limit(self):
        """Art. 17 CT: eventual dentro del límite es válido."""
        start = datetime.date(2026, 1, 1)
        end = datetime.date(2026, 6, 30)  # 181 días (180 + 1 inclusive)
        # 180 días exactos
        end = start + datetime.timedelta(days=179)
        contract = self._make_contract(self.eventual, start, end)
        self.assertTrue(contract.id)

    def test_22_ocasional_duration_limit(self):
        """Art. 17 CT: ocasional no puede exceder 30 días."""
        start = datetime.date(2026, 1, 1)
        end = datetime.date(2026, 2, 1)  # 32 días
        with self.assertRaises(ValidationError):
            self._make_contract(self.ocasional, start, end)

    def test_23_aprendizaje_duration_limit(self):
        """Art. 14 c) CT: aprendizaje no puede exceder 730 días."""
        start = datetime.date(2024, 1, 1)
        end = datetime.date(2026, 1, 1)  # 731 días
        with self.assertRaises(ValidationError):
            self._make_contract(self.aprendizaje, start, end)

    def test_24_trial_duration_limit(self):
        """Art. 15 CT: prueba no puede exceder 90 días."""
        start = datetime.date(2026, 1, 1)
        end = datetime.date(2026, 4, 1)  # 91 días
        with self.assertRaises(ValidationError):
            self._make_contract(self.prueba, start, end)

    def test_25_trial_domestic_limit(self):
        """Art. 15 CT: servicio doméstico máx 15 días."""
        start = datetime.date(2026, 1, 1)
        end = datetime.date(2026, 1, 20)  # 20 días
        with self.assertRaises(ValidationError):
            self._make_contract(
                self.prueba, start, end,
                l10n_ec_is_domestic=True,
            )

    def test_26_single_trial_only(self):
        """Art. 15 CT: un solo período de prueba."""
        start = datetime.date(2026, 1, 1)
        end = datetime.date(2026, 3, 1)
        self._make_contract(self.prueba, start, end)
        with self.assertRaises(ValidationError):
            self._make_contract(self.prueba, start, end)

    def test_27_part_time_hours_limit(self):
        """Art. 47 CT: jornada parcial máx 20 h/semana."""
        start = datetime.date(2026, 1, 1)
        with self.assertRaises(ValidationError):
            self._make_contract(
                self.parcial, start,
                l10n_ec_weekly_hours=25.0,
            )

    def test_28_part_time_hours_valid(self):
        """Art. 47 CT: jornada parcial ≤20 h es válida."""
        start = datetime.date(2026, 1, 1)
        contract = self._make_contract(
            self.parcial, start,
            l10n_ec_weekly_hours=20.0,
        )
        self.assertTrue(contract.id)

    def test_29_written_form_required(self):
        """Art. 19 CT: eventual requiere forma escrita."""
        start = datetime.date(2026, 1, 1)
        end = datetime.date(2026, 3, 1)
        with self.assertRaises(ValidationError):
            self.Contract.create({
                "name": "Sin Escrito",
                "employee_id": self.employee.id,
                "l10n_ec_contract_type_id": self.eventual.id,
                "date_start": start,
                "date_end": end,
                "wage": 500.0,
                "l10n_ec_clause_nature": "Servicios",
                "l10n_ec_clause_execution_form": "Presencial",
                "l10n_ec_clause_workplace": "Quito",
                "l10n_ec_clause_salary_payment": "Mensual",
                "l10n_ec_clause_duration": "3 meses",
                "l10n_ec_clause_schedule": "L-V",
                "l10n_ec_clause_sanctions": "Ley",
                "l10n_ec_has_written_contract": False,
            })

    def test_30_mandatory_clauses_required(self):
        """Art. 21 CT: cláusulas obligatorias."""
        start = datetime.date(2026, 1, 1)
        with self.assertRaises(ValidationError):
            self.Contract.create({
                "name": "Sin Cláusulas",
                "employee_id": self.employee.id,
                "l10n_ec_contract_type_id": self.indefinido.id,
                "date_start": start,
                "wage": 500.0,
                "l10n_ec_has_written_contract": True,
                # Missing all clauses
            })

    def test_31_art21_new_clauses_required(self):
        """Art. 21 CT: ejecución, duración y sanciones también obligatorias."""
        start = datetime.date(2026, 1, 1)
        with self.assertRaises(ValidationError):
            self.Contract.create({
                "name": "Cláusulas Viejas",
                "employee_id": self.employee.id,
                "l10n_ec_contract_type_id": self.indefinido.id,
                "date_start": start,
                "wage": 500.0,
                "l10n_ec_clause_nature": "Servicios",
                "l10n_ec_clause_workplace": "Quito",
                "l10n_ec_clause_salary_payment": "Mensual",
                "l10n_ec_clause_schedule": "L-V",
                "l10n_ec_has_written_contract": True,
                # Missing: execution form, duration, sanctions
            })

    def test_32_ocasional_accumulated_limit(self):
        """Art. 17 CT: 30 días/año acumulados, no por contrato."""
        self._make_contract(
            self.ocasional,
            datetime.date(2026, 1, 1), datetime.date(2026, 1, 25),
        )
        with self.assertRaises(ValidationError):
            self._make_contract(
                self.ocasional,
                datetime.date(2026, 6, 1), datetime.date(2026, 6, 25),
            )

    def test_33_ocasional_accumulated_within_limit(self):
        """Art. 17 CT: 25 + 5 días acumulados = 30, permitido."""
        self._make_contract(
            self.ocasional,
            datetime.date(2026, 1, 1), datetime.date(2026, 1, 25),
        )
        contract = self._make_contract(
            self.ocasional,
            datetime.date(2026, 6, 1), datetime.date(2026, 6, 5),
        )
        self.assertTrue(contract.id)

    # ==================================================================
    # Tests: métodos de negocio
    # ==================================================================
    def test_40_proportional_factor_full_time(self):
        """Tiempo completo: factor 1.0."""
        start = datetime.date(2026, 1, 1)
        contract = self._make_contract(self.indefinido, start)
        self.assertEqual(contract._l10n_ec_get_proportional_factor(), 1.0)

    def test_41_proportional_factor_part_time(self):
        """Jornada parcial 20h: factor 0.5."""
        start = datetime.date(2026, 1, 1)
        contract = self._make_contract(
            self.parcial, start,
            l10n_ec_weekly_hours=20.0,
        )
        self.assertAlmostEqual(
            contract._l10n_ec_get_proportional_factor(), 0.5
        )

    def test_42_obra_giro_detection(self):
        """Art. 16.1 CT: obra_giro detecta bonificación."""
        start = datetime.date(2026, 1, 1)
        contract = self._make_contract(self.obra_giro, start)
        self.assertTrue(contract._l10n_ec_is_obra_giro())

    def test_43_severance_type_default(self):
        """Indefinido: indemnización Art. 188."""
        start = datetime.date(2026, 1, 1)
        contract = self._make_contract(self.indefinido, start)
        self.assertEqual(contract._l10n_ec_get_severance_type(), "art_188")

    def test_44_duration_days_computed(self):
        """Duración del contrato calculada correctamente."""
        start = datetime.date(2026, 1, 1)
        end = datetime.date(2026, 1, 31)
        contract = self._make_contract(self.indefinido, start, end)
        self.assertEqual(contract.l10n_ec_contract_duration_days, 31)

    def test_45_code_unique_constraint(self):
        """Código de tipo debe ser único."""
        with self.assertRaises(ValidationError):
            self.Type.create({
                "name": "Duplicado",
                "code": "indefinido",
            })

    def test_46_surcharge_range(self):
        """Recargo debe estar entre 0% y 200%."""
        with self.assertRaises(ValidationError):
            self.Type.create({
                "name": "Invalido",
                "code": "test_invalid",
                "surcharge_percent": 300.0,
            })

    def test_47_trial_percent_limit(self):
        """Art. 15 CT: tope prueba máx 15%."""
        with self.assertRaises(ValidationError):
            self.Type.create({
                "name": "Prueba Invalida",
                "code": "test_trial_invalid",
                "is_trial": True,
                "trial_max_percent": 20.0,
            })

    def test_48_trial_headcount_cap(self):
        """Art. 15 CT: máx 15% de la plantilla simultáneamente a prueba.

        20 trabajadores activos → tope 3 períodos de prueba simultáneos.
        """
        start = datetime.date(2026, 1, 1)
        end = datetime.date(2026, 2, 1)
        for employee in self.extra_employees[:3]:
            contract = self._make_contract(
                self.prueba, start, end,
                employee_id=employee.id,
            )
            self.assertTrue(contract.id)
        with self.assertRaises(ValidationError):
            self._make_contract(
                self.prueba, start, end,
                employee_id=self.extra_employees[3].id,
            )
