# -*- coding: utf-8 -*-
"""
Tests para Superintendencia de Compañías — Ley de Compañías.
"""
import datetime
from odoo.tests.common import TransactionCase
from odoo.exceptions import ValidationError


class TestCompanyFinancial(TransactionCase):
    """Tests para l10n_ec.financial.report y l10n_ec.external.audit."""

    def setUp(self):
        super().setUp()
        self.Report = self.env["l10n_ec.financial.report"]
        self.Audit = self.env["l10n_ec.external.audit"]
        self.company = self.env.company

    # ==================================================================
    # Tests: informe anual SCVS
    # ==================================================================
    def test_01_report_created(self):
        """Informe se crea con fecha límite 30 abril."""
        report = self.Report.create({
            "company_id": self.company.id,
            "period_year": 2025,
        })
        self.assertTrue(report.id)
        self.assertEqual(report.deadline_date, datetime.date(2026, 4, 30))

    def test_02_completeness_incomplete(self):
        """Documentos incompletos detectados."""
        report = self.Report.create({
            "company_id": self.company.id,
            "period_year": 2025,
        })
        check = report._l10n_ec_check_completeness()
        self.assertFalse(check["complete"])
        self.assertIn("Balance General", check["missing"])

    def test_03_completeness_complete(self):
        """Todos los documentos presentes."""
        report = self.Report.create({
            "company_id": self.company.id,
            "period_year": 2025,
            "balance_sheet": True,
            "income_statement": True,
            "cash_flow": True,
            "equity_changes": True,
            "notes": True,
            "annex": True,
            "management_report": True,
            "shareholders_list": True,
        })
        check = report._l10n_ec_check_completeness()
        self.assertTrue(check["complete"])

    def test_04_submit_report(self):
        """Presentación ante SCVS."""
        report = self.Report.create({
            "company_id": self.company.id,
            "period_year": 2025,
        })
        report._l10n_ec_submit()
        self.assertEqual(report.state, "submitted")
        self.assertTrue(report.submission_date)

    # ==================================================================
    # Tests: auditoría externa (Arts. 318-324)
    # ==================================================================
    def test_05_audit_created(self):
        """Auditoría se crea correctamente."""
        audit = self.Audit.create({
            "company_id": self.company.id,
            "period_year": 2025,
            "auditor_name": "Auditor Ejemplo",
            "engagement_date": "2025-06-01",
            "fiscal_year_end": "2025-12-31",
        })
        self.assertTrue(audit.id)
        self.assertTrue(audit.engagement_within_deadline)

    def test_06_audit_engagement_within_90_days(self):
        """Art. 321: contratación hasta 90 días antes del cierre."""
        # 2025-06-01 -> cierre 2025-12-31: 213 días de anticipación (>= 90).
        audit = self.Audit.create({
            "company_id": self.company.id,
            "period_year": 2025,
            "auditor_name": "Auditor",
            "engagement_date": "2025-06-01",
            "fiscal_year_end": "2025-12-31",
        })
        self.assertTrue(audit.engagement_within_deadline)

    def test_06b_audit_engagement_exactly_90_days(self):
        """Art. 321: contratación exactamente 90 días antes es válida."""
        # 2025-10-02 -> cierre 2025-12-31: exactamente 90 días.
        audit = self.Audit.create({
            "company_id": self.company.id,
            "period_year": 2025,
            "auditor_name": "Auditor",
            "engagement_date": "2025-10-02",
            "fiscal_year_end": "2025-12-31",
        })
        self.assertTrue(audit.engagement_within_deadline)

    def test_07_audit_engagement_too_late(self):
        """Art. 321: contratación <90 días antes del cierre rechazada."""
        with self.assertRaises(ValidationError):
            self.Audit.create({
                "company_id": self.company.id,
                "period_year": 2025,
                "auditor_name": "Auditor",
                "engagement_date": "2025-12-01",
                "fiscal_year_end": "2025-12-31",
            })
        # 89 días de anticipación también rechazada (límite: 90).
        with self.assertRaises(ValidationError):
            self.Audit.create({
                "company_id": self.company.id,
                "period_year": 2025,
                "auditor_name": "Auditor",
                "engagement_date": "2025-10-03",
                "fiscal_year_end": "2025-12-31",
            })

    def test_08_audit_notification_within_30_days(self):
        """Art. 321: notificación ≤30 días."""
        audit = self.Audit.create({
            "company_id": self.company.id,
            "period_year": 2025,
            "auditor_name": "Auditor",
            "engagement_date": "2025-06-01",
            "fiscal_year_end": "2025-12-31",
            "notification_date": "2025-06-15",
        })
        self.assertTrue(audit.notification_within_deadline)

    def test_09_audit_notification_too_late(self):
        """Art. 321: notificación >30 días rechazada."""
        with self.assertRaises(ValidationError):
            self.Audit.create({
                "company_id": self.company.id,
                "period_year": 2025,
                "auditor_name": "Auditor",
                "engagement_date": "2025-06-01",
                "fiscal_year_end": "2025-12-31",
                "notification_date": "2025-07-15",
            })

    def test_10_audit_notify_scvs(self):
        """Notificación a SCVS."""
        audit = self.Audit.create({
            "company_id": self.company.id,
            "period_year": 2025,
            "auditor_name": "Auditor",
            "engagement_date": "2025-06-01",
            "fiscal_year_end": "2025-12-31",
        })
        audit._l10n_ec_notify_scvs()
        self.assertEqual(audit.state, "notified")

    def test_11_audit_deliver_report(self):
        """Art. 324: entrega del informe."""
        audit = self.Audit.create({
            "company_id": self.company.id,
            "period_year": 2025,
            "auditor_name": "Auditor",
            "engagement_date": "2025-06-01",
            "fiscal_year_end": "2025-12-31",
        })
        audit._l10n_ec_deliver_report()
        self.assertEqual(audit.state, "delivered")

    def test_12_fine_for_late_submission(self):
        """Art. 457: multa por presentación tardía."""
        report = self.Report.create({
            "company_id": self.company.id,
            "period_year": 2025,
            "state": "submitted",
            "submission_date": "2026-06-01",  # 32 días tarde
        })
        self.assertGreater(report.fine_amount, 0)
        self.assertLessEqual(report.fine_amount, 12.0)  # Máx 12 SBU
