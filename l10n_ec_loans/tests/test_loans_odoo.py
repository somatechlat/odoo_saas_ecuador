# -*- coding: utf-8 -*-
"""
Odoo tests: loan caps, interest rates and planilla import
=========================================================

Audit findings 9-12:
* Finding 9: deduction caps enforced at loan/installment level (hard
  stop on create-active and on activation) with the exact downstream
  function/parameters; preview of the resulting deduction.
* Finding 10: correct legal citations — no "art. 119 CT" for the caps.
* Finding 11: planilla import builds ONE loan with N real installments
  from quota rows and derives loan_type from the data (multi-quota
  fixture).
* Finding 12: no silent interest-rate fallback — activation requires an
  explicit rate (or explicit interest-free declaration) with a citation.
"""
import base64
import os

from odoo.tests import TransactionCase, tagged
from odoo.exceptions import UserError, ValidationError

_FIXTURE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "fixtures",
    "planilla_multi_cuota.csv",
)

# Valid test identifications (mod-10 verified) — match the CSV fixture.
CEDULA_ANA = "1710034065"
CEDULA_EMPLEADO = "1712163656"


@tagged("post_install", "-at_install", "l10n_ec_loans")
class TestLoanRatesAndCaps(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Employee = cls.env["hr.employee"]
        cls.Loan = cls.env["l10n_ec.loan"]
        cls.EmployeeAna = cls.Employee.create(
            {"name": "Ana Test", "identification_id": CEDULA_ANA}
        )
        cls.EmployeeLuis = cls.Employee.create(
            {"name": "Luis Test", "identification_id": CEDULA_EMPLEADO}
        )
        for employee, wage in ((cls.EmployeeAna, 1000.0), (cls.EmployeeLuis, 3000.0)):
            cls.env["hr.contract"].create(
                {
                    "name": "Contrato %s" % employee.name,
                    "employee_id": employee.id,
                    "wage": wage,
                    "date_start": "2026-01-01",
                }
            )

    def _loan_vals(self, employee, installments, **extra):
        values = {
            "name": "Préstamo test",
            "employee_id": employee.id,
            "loan_type": "iess_qui",
            "amount_total": 1200.0,
            "date_start": "2027-02-01",
            "annual_interest_rate": 11.0,
            "rate_source": "Tarifario BIESS nov-2026, quirografario 13-48m",
            "installment_ids": [
                (0, 0, {"date_due": due, "amount": amount})
                for due, amount in installments
            ],
        }
        values.update(extra)
        return values

    # ------------------------------------------------------------------
    # Finding 12: explicit rate, no silent fallback
    # ------------------------------------------------------------------
    def test_activation_requires_explicit_rate(self):
        loan = self.Loan.create(
            self._loan_vals(
                self.EmployeeAna,
                [("2027-03-01", 210.0)],
                annual_interest_rate=0.0,
            )
        )
        with self.assertRaises(ValidationError) as ctx:
            loan.action_activate()
        self.assertIn("TASA DE INTERÉS REQUERIDA", str(ctx.exception))

    def test_activation_requires_rate_source_citation(self):
        loan = self.Loan.create(
            self._loan_vals(
                self.EmployeeAna, [("2027-03-01", 210.0)], rate_source=False
            )
        )
        with self.assertRaises(ValidationError) as ctx:
            loan.action_activate()
        self.assertIn("FUENTE DE LA TASA", str(ctx.exception))

    def test_explicit_interest_free_is_accepted(self):
        loan = self.Loan.create(
            self._loan_vals(
                self.EmployeeAna,
                [("2027-03-01", 210.0)],
                annual_interest_rate=0.0,
                interest_free=True,
                rate_source="Política interna — anticipo sin intereses",
            )
        )
        loan.action_activate()
        self.assertEqual(loan.state, "active")

    def test_activation_requires_installments(self):
        loan = self.Loan.create(self._loan_vals(self.EmployeeAna, []))
        with self.assertRaises(ValidationError) as ctx:
            loan.action_activate()
        self.assertIn("no tiene cuotas", str(ctx.exception))

    def test_reference_rate_records_are_cited(self):
        Rate = self.env["l10n_ec.loan.rate"]
        records = Rate.search([])
        self.assertTrue(records, "reference rate records must load from data")
        for record in records:
            self.assertTrue(record.source, record.name)
        # Verified quirografario bands (Tarifario BIESS nov-2026).
        qui = {
            (r.term_from, r.term_to): r.annual_rate
            for r in records.filtered(lambda r: r.loan_type == "iess_qui"
                                      and "jubilados" not in (r.product_line or ""))
        }
        self.assertAlmostEqual(qui[(1, 6)], 6.50)
        self.assertAlmostEqual(qui[(7, 9)], 7.50)
        self.assertAlmostEqual(qui[(10, 12)], 8.50)
        self.assertAlmostEqual(qui[(13, 48)], 11.00)
        self.assertAlmostEqual(qui[(49, 60)], 12.99)

    # ------------------------------------------------------------------
    # Finding 9: cap enforcement at loan/installment level
    # ------------------------------------------------------------------
    def test_cap_hard_stop_on_create_active(self):
        # Wage 1000 → liquid ≈ 905.5 → 33.33% ≈ 301.8: a 500 quota exceeds.
        with self.assertRaises(ValidationError) as ctx:
            self.Loan.create(
                self._loan_vals(
                    self.EmployeeAna,
                    [("2027-03-01", 500.0)],
                    state="active",
                )
            )
        self.assertIn("LÍMITE DE DESCUENTOS EXCEDIDO", str(ctx.exception))

    def test_cap_hard_stop_on_activation(self):
        loan = self.Loan.create(
            self._loan_vals(self.EmployeeAna, [("2027-03-01", 500.0)])
        )
        with self.assertRaises(ValidationError):
            loan.action_activate()
        # Reduce the quota below the cap → activation succeeds.
        loan.installment_ids.write({"amount": 250.0})
        loan.action_activate()
        self.assertEqual(loan.state, "active")

    def test_other_active_loans_count_toward_the_cap(self):
        first = self.Loan.create(
            self._loan_vals(self.EmployeeAna, [("2027-03-01", 250.0)])
        )
        first.action_activate()
        second = self.Loan.create(
            self._loan_vals(self.EmployeeAna, [("2027-03-01", 250.0)])
        )
        # 250 + 250 = 500 of credits on liquid ≈ 905.5 exceeds 33.33%.
        with self.assertRaises(ValidationError) as ctx:
            second.action_activate()
        self.assertIn("03/2027", str(ctx.exception))

    def test_within_cap_passes(self):
        loan = self.Loan.create(
            self._loan_vals(
                self.EmployeeAna,
                [("2027-03-01", 250.0), ("2027-04-01", 250.0)],
            )
        )
        loan.action_activate()
        self.assertEqual(loan.state, "active")

    def test_preview_shows_resulting_deduction(self):
        loan = self.Loan.create(
            self._loan_vals(self.EmployeeAna, [("2027-03-01", 250.0)])
        )
        preview = loan.deduction_cap_preview
        self.assertIn("03/2027", preview)
        self.assertIn("OK", preview)
        heavy = self.Loan.create(
            self._loan_vals(self.EmployeeAna, [("2027-03-01", 500.0)])
        )
        self.assertIn("EXCEDE", heavy.deduction_cap_preview)

    def test_cap_constants_match_downstream(self):
        """The loan check must use the payroll parameters, not copies."""
        loan = self.Loan.create(
            self._loan_vals(self.EmployeeAna, [("2027-03-01", 250.0)])
        )
        params = loan._cap_params()
        ICP = self.env["ir.config_parameter"].sudo()
        self.assertAlmostEqual(
            params["l10n_ec.tope_descuento_porcentaje"],
            float(ICP.get_param("l10n_ec.tope_descuento_porcentaje")),
        )
        self.assertAlmostEqual(
            params["l10n_ec.tope_descuento_decreto"],
            float(ICP.get_param("l10n_ec.tope_descuento_decreto")),
        )

    def test_iess_estimate_full_remuneration_no_ceiling(self):
        """LSS art. 11: NO contribution ceiling in Ecuadorian law.

        The loan cap estimate must apply 9.45% to the FULL wage. With the
        fabricated (foreign) 25×SBU cap — 25 × 482 = 12,050 for 2026 — a
        20,000 wage would have contributed only 9.45% × 12,050 = 1,138.73;
        the correct amount is 9.45% × 20,000 = 1,890.00.
        """
        high = self.Employee.create(
            {"name": "High Wage Test", "identification_id": "0926132655"}
        )
        self.env["hr.contract"].create(
            {
                "name": "Contrato High Wage",
                "employee_id": high.id,
                "wage": 20000.0,
                "date_start": "2026-01-01",
            }
        )
        loan = self.Loan.create(self._loan_vals(high, [("2027-03-01", 1000.0)]))
        base = loan._month_deduction_base(2027, 3)
        self.assertAlmostEqual(base["non_credit_deductions"], 1890.0, places=2)
        self.assertAlmostEqual(base["liquid_salary"], 18110.0, places=2)
        self.assertIn("contrato", base["source"])


@tagged("post_install", "-at_install", "l10n_ec_loans")
class TestLoanImportWizard(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Employee = cls.env["hr.employee"]
        cls.Loan = cls.env["l10n_ec.loan"]
        cls.Wizard = cls.env["l10n_ec.loan.import.wizard"]
        cls.employee_ana = cls.Employee.create(
            {"name": "Ana Test", "identification_id": CEDULA_ANA}
        )
        cls.employee_luis = cls.Employee.create(
            {"name": "Luis Test", "identification_id": CEDULA_EMPLEADO}
        )
        for employee in (cls.employee_ana, cls.employee_luis):
            cls.env["hr.contract"].create(
                {
                    "name": "Contrato %s" % employee.name,
                    "employee_id": employee.id,
                    "wage": 3000.0,
                    "date_start": "2026-01-01",
                }
            )

    def _wizard(self, content, filename="planilla.csv"):
        return self.Wizard.create(
            {
                "file_data": base64.b64encode(content.encode("utf-8")),
                "filename": filename,
                "delimiter": ";",
            }
        )

    def test_multi_quota_rows_become_one_loan_with_n_installments(self):
        with open(_FIXTURE, encoding="utf-8") as fh:
            content = fh.read()
        self._wizard(content).action_import()

        ana_loans = self.Loan.search([("employee_id", "=", self.employee_ana.id)])
        luis_loans = self.Loan.search([("employee_id", "=", self.employee_luis.id)])
        self.assertEqual(len(ana_loans), 1, "6 quota rows must group into 1 loan")
        self.assertEqual(len(luis_loans), 1, "3 quota rows must group into 1 loan")

        self.assertEqual(len(ana_loans.installment_ids), 6)
        self.assertEqual(len(luis_loans.installment_ids), 3)
        self.assertAlmostEqual(
            sum(ana_loans.installment_ids.mapped("amount")), 1260.0
        )
        self.assertAlmostEqual(
            sum(luis_loans.installment_ids.mapped("amount")), 2100.0
        )
        self.assertEqual(
            sorted(ana_loans.installment_ids.mapped("date_due"))[0].isoformat(),
            "2027-03-01",
        )

    def test_loan_type_is_derived_from_data(self):
        with open(_FIXTURE, encoding="utf-8") as fh:
            content = fh.read()
        self._wizard(content).action_import()
        ana_loan = self.Loan.search([("employee_id", "=", self.employee_ana.id)])
        luis_loan = self.Loan.search([("employee_id", "=", self.employee_luis.id)])
        self.assertEqual(ana_loan.loan_type, "iess_qui")
        self.assertEqual(luis_loan.loan_type, "iess_hip")

    def test_rate_from_file_activates_with_source_citation(self):
        with open(_FIXTURE, encoding="utf-8") as fh:
            content = fh.read()
        self._wizard(content).action_import()
        ana_loan = self.Loan.search([("employee_id", "=", self.employee_ana.id)])
        self.assertAlmostEqual(ana_loan.annual_interest_rate, 11.0)
        self.assertEqual(ana_loan.state, "active")
        self.assertIn("Planilla importada", ana_loan.rate_source)

    def test_missing_rate_column_creates_draft_loans(self):
        content = (
            "cedula;tipo;monto_total;fecha_inicio;numero_cuotas;valor_cuota\n"
            "%s;company;400,00;01/02/2027;2;200,00\n" % CEDULA_ANA
        )
        self._wizard(content).action_import()
        loan = self.Loan.search([("employee_id", "=", self.employee_ana.id)])
        self.assertEqual(loan.state, "draft")
        self.assertEqual(loan.annual_interest_rate, 0.0)
        self.assertFalse(loan.interest_free)
        self.assertEqual(len(loan.installment_ids), 2)
        with self.assertRaises(ValidationError):
            loan.action_activate()

    def test_explicit_zero_rate_column_declares_interest_free(self):
        content = (
            "cedula;tipo;monto_total;fecha_inicio;numero_cuotas;valor_cuota;tasa_interes\n"
            "%s;anticipo;400,00;01/02/2027;2;200,00;0\n" % CEDULA_ANA
        )
        self._wizard(content).action_import()
        loan = self.Loan.search([("employee_id", "=", self.employee_ana.id)])
        self.assertTrue(loan.interest_free)
        self.assertEqual(loan.state, "active")

    def test_unknown_employee_aborts_the_whole_import(self):
        content = (
            "cedula;tipo;monto_total;fecha_inicio;numero_cuotas;valor_cuota;tasa_interes\n"
            "1710034066;company;400,00;01/02/2027;2;200,00;5\n"
        )
        with self.assertRaises(UserError) as ctx:
            self._wizard(content).action_import()
        self.assertIn("1710034066", str(ctx.exception))
        self.assertFalse(self.Loan.search([]), "no partial imports")

    def test_invalid_rows_abort_the_whole_import(self):
        content = (
            "cedula;tipo;monto_total;fecha_inicio;fecha_cuota;valor_cuota;tasa_interes\n"
            "%s;cuota_fantasma;400,00;01/02/2027;01/03/2027;200,00;5\n" % CEDULA_ANA
        )
        with self.assertRaises(UserError) as ctx:
            self._wizard(content).action_import()
        self.assertIn("Fila 2", str(ctx.exception))
        self.assertFalse(self.Loan.search([]), "no partial imports")
