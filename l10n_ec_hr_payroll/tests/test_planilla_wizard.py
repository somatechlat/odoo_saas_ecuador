# -*- coding: utf-8 -*-
"""ORM tests for the IESS planilla export wizard (PHASE D internal extract).

Row math (9.45 / 11.15 / 0.5 / 0.5 on the FULL remuneration — LSS art. 11,
no ceiling), cédula mod-10 row rejection, totals block, CSV round trip and
the honesty label on every artifact.
"""
from odoo.exceptions import ValidationError
from odoo.tests.common import TransactionCase

import base64

from .test_planilla_export import make_cedula

from odoo.addons.l10n_ec_hr_payroll.models import planilla_export

GOOD_CEDULA = make_cedula("171003406")
BAD_CEDULA = "1710034067"  # 10 digits, wrong mod-10 check digit


class TestPlanillaWizard(TransactionCase):

    def setUp(self):
        super().setUp()
        self.job = self.env["hr.job"].create({"name": "Operario"})
        self.employee = self.env["hr.employee"].create(
            {"name": "Ana Pérez", "identification_id": GOOD_CEDULA}
        )
        self.contract = self.env["hr.contract"].create(
            {
                "name": "Planilla Contract",
                "employee_id": self.employee.id,
                "wage": 800.0,
                "date_start": "2025-01-01",
                "job_id": self.job.id,
                "state": "open",
            }
        )

    def _payslip(self, employee=None, contract=None, **vals):
        values = {
            "employee_id": (employee or self.employee).id,
            "contract_id": (contract or self.contract).id,
            "date_start": "2026-01-01",
            "date_end": "2026-01-31",
            "state": "done",
        }
        values.update(vals)
        return self.env["l10n_ec.payslip"].create(values)

    def _wizard(self, **vals):
        values = {
            "date_start": "2026-01-01",
            "date_end": "2026-01-31",
        }
        values.update(vals)
        return self.env["l10n_ec.hr.payroll.planilla.wizard"].create(values)

    def test_row_math_full_remuneration(self):
        """9.45/11.15/0.5/0.5 over the stored contribution base."""
        payslip = self._payslip()
        wizard = self._wizard()
        wizard.action_compute()
        self.assertEqual(wizard.row_count, 1)
        (line,) = wizard.line_ids
        self.assertEqual(line.cedula, GOOD_CEDULA)
        self.assertEqual(line.apellidos_nombres, "Ana Pérez")
        self.assertEqual(line.cargo, "Operario")
        self.assertEqual(line.dias_trabajados, 30.0)
        base = payslip.iess_contribution_base  # FULL remuneration
        self.assertAlmostEqual(line.sueldo, base, places=2)
        self.assertAlmostEqual(line.aporte_personal, base * 0.0945, places=2)
        self.assertAlmostEqual(line.aporte_patronal, base * 0.1115, places=2)
        self.assertAlmostEqual(line.secap, base * 0.005, places=2)
        self.assertAlmostEqual(line.iece, base * 0.005, places=2)
        self.assertAlmostEqual(
            line.total_aporte,
            line.aporte_personal + line.aporte_patronal
            + line.secap + line.iece,
            places=2,
        )
        # Cross-check: same math as the payslip engine (calc library).
        self.assertAlmostEqual(line.aporte_personal,
                               payslip.iess_personal, places=2)
        self.assertAlmostEqual(line.aporte_patronal,
                               payslip.iess_employer, places=2)

    def test_no_ceiling_on_high_remuneration(self):
        """LSS art. 11: a base beyond 25×SBU is fully aportable."""
        self.contract.wage = 20000.0
        payslip = self._payslip()
        wizard = self._wizard()
        wizard.action_compute()
        (line,) = wizard.line_ids
        base = payslip.iess_contribution_base
        self.assertTrue(base > 25 * 482.0)
        self.assertAlmostEqual(line.aporte_personal, base * 0.0945, places=2)
        self.assertAlmostEqual(line.total_aporte, base * 0.216, places=2)

    def test_bad_cedula_rejects_rows(self):
        bad_employee = self.env["hr.employee"].create(
            {"name": "Sin Cédula", "identification_id": BAD_CEDULA}
        )
        bad_contract = self.env["hr.contract"].create(
            {
                "name": "Bad Contract",
                "employee_id": bad_employee.id,
                "wage": 600.0,
                "date_start": "2025-01-01",
                "state": "open",
            }
        )
        self._payslip(employee=bad_employee, contract=bad_contract)
        wizard = self._wizard()
        with self.assertRaises(ValidationError) as ctx:
            wizard.action_compute()
        self.assertIn("mod-10", str(ctx.exception))
        self.assertEqual(wizard.row_count, 0)

    def test_period_filter_and_totals_block(self):
        self._payslip()
        self._payslip(date_start="2026-02-01", date_end="2026-02-28")
        self._payslip(date_start="2026-03-01", date_end="2026-03-31")
        wizard = self._wizard()
        wizard.action_compute()
        self.assertEqual(wizard.row_count, 1)  # only January in range
        self.assertAlmostEqual(wizard.total_dias, 30.0, places=2)
        self.assertAlmostEqual(
            wizard.total_aporte_personal + wizard.total_aporte_patronal
            + wizard.total_secap + wizard.total_iece,
            wizard.total_aporte,
            places=2,
        )
        # Two payslips inside the range → totals sum both rows.
        wizard2 = self._wizard(date_end="2026-02-28")
        wizard2.action_compute()
        self.assertEqual(wizard2.row_count, 2)
        self.assertAlmostEqual(wizard2.total_sueldo,
                               wizard.total_sueldo * 2, places=2)
        self.assertAlmostEqual(wizard2.total_aporte,
                               wizard.total_aporte * 2, places=2)

    def test_csv_export_round_trip_and_honest_label(self):
        self._payslip()
        wizard = self._wizard()
        action = wizard.action_export()
        self.assertEqual(action["type"], "ir.actions.act_url")
        self.assertTrue(wizard.attachment_id)
        csv_text = base64.b64decode(wizard.attachment_id.datas).decode(
            planilla_export.CSV_ENCODING
        )
        self.assertIn("EXTRACTO INTERNO", csv_text)
        self.assertIn(
            "FORMATO OFICIAL IESS PENDIENTE DE VERIFICACIÓN (PHASE D)",
            csv_text,
        )
        parsed = planilla_export.parse_planilla_csv(csv_text)
        self.assertEqual(len(parsed["rows"]), 1)
        self.assertEqual(parsed["rows"][0]["cedula"], GOOD_CEDULA)
        self.assertEqual(parsed["totals"]["registros"], 1)
        self.assertAlmostEqual(parsed["totals"]["total_aporte"],
                               wizard.total_aporte, places=2)

    def test_export_planilla_for_mcp_bridge(self):
        """The RPC entry point returns rows/totals/csv + honesty label."""
        self._payslip()
        data = self.env["l10n_ec.hr.payroll.planilla.wizard"].export_planilla(
            "2026-01-01", "2026-01-31"
        )
        self.assertEqual(len(data["rows"]), 1)
        self.assertEqual(data["totals"]["registros"], 1)
        self.assertIn("EXTRACTO INTERNO", data["csv"])
        self.assertIn("PHASE D", data["disclaimer"])
        self.assertIn("PHASE D", data["format_note"])
        self.assertEqual(data["delimiter"], ";")
        self.assertEqual(data["encoding"], "utf-8")
        self.assertAlmostEqual(
            data["rows"][0]["aporte_personal"],
            data["rows"][0]["sueldo"] * 0.0945,
            places=2,
        )
