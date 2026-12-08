# -*- coding: utf-8 -*-
"""
Tests para Préstamos a Empleados — BIESS / Internos.
"""
import datetime
from odoo.tests.common import TransactionCase
from odoo.exceptions import ValidationError


class TestEmployeeLoans(TransactionCase):
    """Tests para l10n_ec.employee.loan y l10n_ec.loan.installment."""

    def setUp(self):
        super().setUp()
        self.Loan = self.env["l10n_ec.employee.loan"]
        self.Installment = self.env["l10n_ec.loan.installment"]
        self.Employee = self.env["hr.employee"]
        self.employee = self.Employee.create({"name": "Juan Pérez"})

    def _make_loan(self, **kw):
        vals = {
            "employee_id": self.employee.id,
            "loan_type": "interno",
            "principal_amount": 10000.0,
            "annual_interest_rate": 10.0,
            "term_months": 12,
            "date_start": "2026-01-01",
        }
        vals.update(kw)
        return self.Loan.create(vals)

    # ==================================================================
    # Tests: creación y cálculo
    # ==================================================================
    def test_01_loan_created(self):
        """Préstamo se crea correctamente."""
        loan = self._make_loan()
        self.assertTrue(loan.id)
        self.assertEqual(loan.state, "draft")

    def test_02_monthly_payment_calculation(self):
        """Sistema francés: cuota mensual."""
        loan = self._make_loan(
            principal_amount=10000.0,
            annual_interest_rate=12.0,
            term_months=12,
        )
        # Cuota ≈ $888.49 (P=10000, r=1%/mes, n=12)
        self.assertAlmostEqual(loan.monthly_payment, 888.49, places=1)

    def test_03_zero_interest(self):
        """Sin interés: cuota = principal / meses."""
        loan = self._make_loan(
            principal_amount=12000.0,
            annual_interest_rate=0.0,
            term_months=12,
        )
        self.assertAlmostEqual(loan.monthly_payment, 1000.0)

    def test_04_total_interest(self):
        """Interés total = total - principal."""
        loan = self._make_loan(
            principal_amount=10000.0,
            annual_interest_rate=12.0,
            term_months=12,
        )
        self.assertAlmostEqual(
            loan.total_interest,
            loan.total_amount - 10000.0,
            places=2,
        )

    # ==================================================================
    # Tests: validaciones BIESS
    # ==================================================================
    def test_05_quirografario_max_term(self):
        """BIESS quirografario: máx 60 meses."""
        with self.assertRaises(ValidationError):
            self._make_loan(
                loan_type="quirografario_biess",
                annual_interest_rate=8.0,
                term_months=61,
            )

    def test_06_hipotecario_max_term(self):
        """BIESS hipotecario: máx 300 meses."""
        with self.assertRaises(ValidationError):
            self._make_loan(
                loan_type="hipotecario_biess",
                annual_interest_rate=5.0,
                term_months=301,
            )

    def test_07_quirografario_rate_range(self):
        """BIESS quirografario: 6.50-12.99%."""
        with self.assertRaises(ValidationError):
            self._make_loan(
                loan_type="quirografario_biess",
                annual_interest_rate=5.0,
                term_months=12,
            )
        with self.assertRaises(ValidationError):
            self._make_loan(
                loan_type="quirografario_biess",
                annual_interest_rate=15.0,
                term_months=12,
            )

    def test_08_hipotecario_rate_range(self):
        """BIESS hipotecario: 2.99-8.74%."""
        with self.assertRaises(ValidationError):
            self._make_loan(
                loan_type="hipotecario_biess",
                annual_interest_rate=1.0,
                term_months=12,
            )

    def test_09_negative_principal_rejected(self):
        """Principal positivo."""
        with self.assertRaises(ValidationError):
            self._make_loan(principal_amount=-1000.0)

    def test_10_quota_limit_30_percent(self):
        """BIESS: cuota ≤30% del salario neto."""
        loan = self._make_loan(
            loan_type="quirografario_biess",
            principal_amount=50000.0,
            annual_interest_rate=12.99,
            term_months=60,
        )
        # Cuota ≈ $1,120 → salario neto $3,000 → tope $900 → RECHAZADO
        with self.assertRaises(ValidationError):
            loan._check_quota_limit(3000.0)

    def test_11_quota_within_limit(self):
        """Cuota dentro del 30%."""
        loan = self._make_loan(
            loan_type="quirografario_biess",
            principal_amount=5000.0,
            annual_interest_rate=10.0,
            term_months=12,
        )
        # Cuota ≈ $440 → salario neto $2,000 → tope $600 → OK
        self.assertTrue(loan._check_quota_limit(2000.0))

    # ==================================================================
    # Tests: tabla de amortización
    # ==================================================================
    def test_12_generate_installments(self):
        """Generación de tabla de amortización."""
        loan = self._make_loan(
            principal_amount=10000.0,
            annual_interest_rate=12.0,
            term_months=12,
        )
        loan._l10n_ec_activate()
        self.assertEqual(loan.state, "active")
        self.assertEqual(len(loan.installment_ids), 12)

    def test_13_installment_balance_decreases(self):
        """Saldo insoluto decrece mes a mes."""
        loan = self._make_loan(
            principal_amount=10000.0,
            annual_interest_rate=12.0,
            term_months=12,
        )
        loan._l10n_ec_activate()
        installments = loan.installment_ids.sorted("sequence")
        balances = [i.remaining_balance for i in installments]
        for i in range(1, len(balances)):
            self.assertLessEqual(balances[i], balances[i - 1] + 0.01)
        self.assertAlmostEqual(balances[-1], 0.0, places=1)

    def test_14_installment_mark_paid(self):
        """Marcar cuota como pagada."""
        loan = self._make_loan(term_months=3)
        loan._l10n_ec_activate()
        first = loan.installment_ids.sorted("sequence")[0]
        first._l10n_ec_mark_paid()
        self.assertTrue(first.paid)
        self.assertTrue(first.paid_date)

    # ==================================================================
    # Tests: F-03 parámetros de configuración
    # ==================================================================
    def test_15_rate_bounds_read_from_params(self):
        """Los rangos BIESS se leen de los parámetros configurables."""
        ICP = self.env["ir.config_parameter"].sudo()
        ICP.set_param("l10n_ec.biess_quirografario_min_rate", "7.00")
        with self.assertRaises(ValidationError):
            self._make_loan(
                loan_type="quirografario_biess",
                annual_interest_rate=6.8,
                term_months=12,
            )

    def test_16_max_quota_percent_default_from_param(self):
        """El tope de cuota por defecto lee l10n_ec.biess_max_quota_percent."""
        ICP = self.env["ir.config_parameter"].sudo()
        ICP.set_param("l10n_ec.biess_max_quota_percent", "25.0")
        loan = self._make_loan()
        self.assertAlmostEqual(loan.max_quota_percent, 25.0)

    # ==================================================================
    # Tests: F-01 cron de vencimientos
    # ==================================================================
    def test_17_cron_settles_fully_paid_expired_loan(self):
        """Préstamo vencido con todas las cuotas pagadas se cierra."""
        loan = self._make_loan(date_start="2020-01-01", term_months=3)
        loan._l10n_ec_activate()
        for installment in loan.installment_ids:
            installment._l10n_ec_mark_paid()
        loan._l10n_ec_check_expirations()
        self.assertEqual(loan.state, "paid")

    def test_18_cron_alerts_overdue_installments(self):
        """Cuotas vencidas generan actividad para el responsable."""
        Activity = self.env["mail.activity"].sudo()
        loan = self._make_loan(date_start="2020-01-01", term_months=3)
        loan._l10n_ec_activate()
        loan._l10n_ec_check_expirations()
        self.assertEqual(loan.state, "active")
        model = self.env["ir.model"]._get("l10n_ec.employee.loan")
        activities = Activity.search([
            ("res_model_id", "=", model.id),
            ("res_id", "=", loan.id),
        ])
        self.assertTrue(activities)

    def test_19_settle_rejects_unpaid_installments(self):
        """No se puede cerrar con cuotas pendientes."""
        loan = self._make_loan(term_months=3)
        loan._l10n_ec_activate()
        with self.assertRaises(ValidationError):
            loan._l10n_ec_settle()

    # ==================================================================
    # Tests: tope BIESS 30% — auditoría (refuerzo del control de cuota)
    # ==================================================================
    def _make_contract(self, wage):
        return self.env["hr.contract"].create({
            "name": "Contrato %s" % self.employee.name,
            "employee_id": self.employee.id,
            "date_start": "2025-01-01",
            "wage": wage,
            "state": "open",
        })

    def test_20_biess_quota_percent_hard_cap(self):
        """BIESS: el tope de cuota no puede exceder el 30% (ni por API)."""
        with self.assertRaises(ValidationError):
            self._make_loan(
                loan_type="quirografario_biess",
                annual_interest_rate=8.0,
                max_quota_percent=31.0,
            )
        loan = self._make_loan(
            loan_type="quirografario_biess",
            annual_interest_rate=8.0,
            max_quota_percent=30.0,
        )
        with self.assertRaises(ValidationError):
            loan.write({"max_quota_percent": 90.0})

    def test_21_activate_enforces_quota_against_net_salary(self):
        """La activación verifica la cuota contra los haberes líquidos."""
        self._make_contract(2000.0)
        loan = self._make_loan(
            loan_type="quirografario_biess",
            principal_amount=50000.0,
            annual_interest_rate=12.99,
            term_months=60,
        )
        # Cuota ≈ $1,120 → tope 30% de $2,000 = $600 → RECHAZADO
        with self.assertRaises(ValidationError):
            loan._l10n_ec_activate()
        self.assertNotEqual(loan.state, "active")

    def test_22_activate_counts_other_active_loans(self):
        """Las cuotas de los demás préstamos activos consumen el tope."""
        self._make_contract(2000.0)
        first = self._make_loan(
            principal_amount=5000.0,
            annual_interest_rate=10.0,
            term_months=12,
        )
        first._l10n_ec_activate()  # cuota ≈ $440 ≤ tope $600
        second = self._make_loan(
            principal_amount=5000.0,
            annual_interest_rate=10.0,
            term_months=12,
        )
        # Cuota ≈ $440 + $440 activos = $880 > tope $600 → RECHAZADO
        with self.assertRaises(ValidationError):
            second._l10n_ec_activate()

    def test_23_biess_activation_requires_net_salary(self):
        """BIESS: sin haberes líquidos verificables no se activa."""
        loan = self._make_loan(
            loan_type="quirografario_biess",
            principal_amount=1000.0,
            annual_interest_rate=8.0,
            term_months=12,
        )
        with self.assertRaises(ValidationError):
            loan._l10n_ec_activate()

    def test_24_amortization_residual_absorbed_by_last_installment(self):
        """La última cuota absorbe el residuo: saldo final 0 y capital
        igual al saldo insoluto previo."""
        loan = self._make_loan(
            principal_amount=10000.0,
            annual_interest_rate=12.99,
            term_months=60,
        )
        loan._l10n_ec_activate()
        installments = loan.installment_ids.sorted("sequence")
        total_capital = round(sum(i.capital_amount for i in installments), 2)
        self.assertEqual(total_capital, 10000.0)
        self.assertEqual(installments[-1].remaining_balance, 0.0)
        self.assertAlmostEqual(
            installments[-1].capital_amount,
            installments[-2].remaining_balance,
            places=2,
        )
        for installment in installments:
            self.assertAlmostEqual(
                installment.total_payment,
                installment.capital_amount + installment.interest_amount,
                places=2,
            )
