# -*- coding: utf-8 -*-
"""
Tests para Formatos Bancarios Ecuatorianos.
"""
from odoo.tests.common import TransactionCase
from odoo.exceptions import ValidationError


class TestBankingFormats(TransactionCase):
    """Tests para l10n_ec.bank.format y l10n_ec.payment.batch."""

    def setUp(self):
        super().setUp()
        self.BankFormat = self.env["l10n_ec.bank.format"]
        self.PaymentBatch = self.env["l10n_ec.payment.batch"]
        self.BatchLine = self.env["l10n_ec.payment.batch.line"]
        self.company = self.env.company

    def _make_format(self, **kw):
        vals = {
            "name": "Banco Test",
            "bank_code": "TEST",
            "format_type": "txt_delimited",
            "delimiter": "|",
        }
        vals.update(kw)
        return self.BankFormat.create(vals)

    def _make_batch(self, **kw):
        fmt = self._make_format()
        vals = {
            "company_id": self.company.id,
            "bank_format_id": fmt.id,
            "payment_type": "vendor",
            "date": "2026-01-15",
        }
        vals.update(kw)
        batch = self.PaymentBatch.create(vals)
        self.BatchLine.create({
            "batch_id": batch.id,
            "sequence": 1,
            "beneficiary_id_number": "1713488185001",
            "beneficiary_name": "Proveedor Test",
            "beneficiary_account": "2200001234",
            "amount": 1500.0,
            "concept": "Factura 001",
        })
        return batch

    # ==================================================================
    # Tests: formato bancario
    # ==================================================================
    def test_01_bank_format_created(self):
        """Formato bancario se crea."""
        fmt = self._make_format()
        self.assertTrue(fmt.id)
        self.assertTrue(fmt.active)

    def test_02_bank_format_code_required(self):
        """Código de banco no vacío."""
        with self.assertRaises(ValidationError):
            self._make_format(bank_code="  ")

    def test_03_predefined_formats(self):
        """Formatos predeterminados cargados."""
        pich = self.BankFormat.search([("bank_code", "=", "PICH")])
        self.assertTrue(pich)

    # ==================================================================
    # Tests: lote de pagos
    # ==================================================================
    def test_04_batch_created(self):
        """Lote se crea con línea."""
        batch = self._make_batch()
        self.assertTrue(batch.id)
        self.assertEqual(batch.total_amount, 1500.0)
        self.assertEqual(batch.line_count, 1)

    def test_05_batch_validate(self):
        """Validación del lote."""
        batch = self._make_batch()
        batch._l10n_ec_validate()
        self.assertEqual(batch.state, "validated")

    def test_06_batch_negative_amount_rejected(self):
        """Monto positivo en línea."""
        fmt = self._make_format()
        batch = self.PaymentBatch.create({
            "company_id": self.company.id,
            "bank_format_id": fmt.id,
            "payment_type": "vendor",
            "date": "2026-01-15",
        })
        self.BatchLine.create({
            "batch_id": batch.id,
            "sequence": 1,
            "beneficiary_id_number": "1713488185001",
            "beneficiary_name": "Test",
            "amount": 100.0,
        })
        with self.assertRaises(ValidationError):
            self.BatchLine.create({
                "batch_id": batch.id,
                "sequence": 2,
                "beneficiary_id_number": "0999999999",
                "beneficiary_name": "Test2",
                "amount": -50.0,
            })

    def test_07_generate_delimited_file(self):
        """Generar archivo TXT delimitado."""
        batch = self._make_batch()
        batch._l10n_ec_generate_file()
        self.assertEqual(batch.state, "generated")
        self.assertTrue(batch.file_data)
        content = batch.file_data.decode("utf-8")
        self.assertIn("|", content)
        self.assertIn("1713488185001", content)

    def test_08_generate_fixed_file(self):
        """Generar archivo TXT posiciones fijas."""
        fmt = self._make_format(format_type="txt_fixed")
        batch = self.PaymentBatch.create({
            "company_id": self.company.id,
            "bank_format_id": fmt.id,
            "payment_type": "vendor",
            "date": "2026-01-15",
        })
        self.BatchLine.create({
            "batch_id": batch.id,
            "sequence": 1,
            "beneficiary_id_number": "1713488185001",
            "beneficiary_name": "Proveedor",
            "amount": 1000.0,
        })
        batch._l10n_ec_generate_file()
        self.assertEqual(batch.state, "generated")
        content = batch.file_data.decode("utf-8")
        # Fixed-width: each field is 30 chars
        self.assertEqual(len(content.split("\n")[0]), 150)

    def test_09_generate_csv_file(self):
        """Generar archivo CSV."""
        fmt = self._make_format(format_type="csv")
        batch = self.PaymentBatch.create({
            "company_id": self.company.id,
            "bank_format_id": fmt.id,
            "payment_type": "payroll",
            "date": "2026-01-31",
        })
        self.BatchLine.create({
            "batch_id": batch.id,
            "sequence": 1,
            "beneficiary_id_number": "1713488185001",
            "beneficiary_name": "Empleado",
            "beneficiary_account": "2200009999",
            "amount": 850.0,
            "concept": "Rol enero",
        })
        batch._l10n_ec_generate_file()
        content = batch.file_data.decode("utf-8")
        self.assertIn(",", content)

    def test_10_batch_mark_sent_confirmed(self):
        """Flujo enviado → confirmado."""
        batch = self._make_batch()
        batch._l10n_ec_generate_file()
        batch._l10n_ec_mark_sent()
        self.assertEqual(batch.state, "sent")
        batch._l10n_ec_mark_confirmed()
        self.assertEqual(batch.state, "confirmed")

    def test_11_validate_requires_lines(self):
        """Validar sin líneas rechaza."""
        fmt = self._make_format()
        batch = self.PaymentBatch.create({
            "company_id": self.company.id,
            "bank_format_id": fmt.id,
            "payment_type": "vendor",
            "date": "2026-01-15",
        })
        with self.assertRaises(ValidationError):
            batch._l10n_ec_validate()

    def test_12_validate_requires_id_number(self):
        """Validar sin identificación rechaza."""
        fmt = self._make_format()
        batch = self.PaymentBatch.create({
            "company_id": self.company.id,
            "bank_format_id": fmt.id,
            "payment_type": "vendor",
            "date": "2026-01-15",
        })
        self.BatchLine.create({
            "batch_id": batch.id,
            "sequence": 1,
            "beneficiary_id_number": "1713488185001",
            "beneficiary_name": "Test",
            "amount": 100.0,
        })
        # Remove the ID from the line (simulate missing)
        batch.line_ids[0].beneficiary_id_number = ""
        with self.assertRaises(ValidationError):
            batch._l10n_ec_validate()

    # ==================================================================
    # Tests: F-01 cron de lotes vencidos
    # ==================================================================
    def test_13_cron_alerts_stale_batches(self):
        """Lotes con fecha valor vencida sin confirmar generan actividad."""
        Activity = self.env["mail.activity"].sudo()
        fmt = self._make_format()
        batch = self.PaymentBatch.create({
            "company_id": self.company.id,
            "bank_format_id": fmt.id,
            "payment_type": "vendor",
            "date": "2020-01-15",
        })
        self.BatchLine.create({
            "batch_id": batch.id,
            "sequence": 1,
            "beneficiary_id_number": "1713488185001",
            "beneficiary_name": "Proveedor Test",
            "amount": 1500.0,
        })
        batch._l10n_ec_generate_file()
        batch._l10n_ec_check_expirations()
        model = self.env["ir.model"]._get("l10n_ec.payment.batch")
        activities = Activity.search([
            ("res_model_id", "=", model.id),
            ("res_id", "=", batch.id),
        ])
        self.assertTrue(activities)

    def test_14_cron_skips_confirmed_batches(self):
        """Lotes confirmados no generan alertas."""
        Activity = self.env["mail.activity"].sudo()
        batch = self._make_batch(date="2020-01-15")
        batch._l10n_ec_generate_file()
        batch._l10n_ec_mark_sent()
        batch._l10n_ec_mark_confirmed()
        batch._l10n_ec_check_expirations()
        model = self.env["ir.model"]._get("l10n_ec.payment.batch")
        activities = Activity.search([
            ("res_model_id", "=", model.id),
            ("res_id", "=", batch.id),
        ])
        self.assertFalse(activities)
