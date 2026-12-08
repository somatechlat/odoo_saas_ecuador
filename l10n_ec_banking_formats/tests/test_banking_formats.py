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
        """Generar archivo TXT posiciones fijas (registros H/D/T)."""
        fmt = self._make_format(format_type="txt_fixed")
        batch = self.PaymentBatch.create({
            "company_id": self.company.id,
            "bank_format_id": fmt.id,
            "payment_type": "vendor",
            "date": "2026-01-15",
            "debit_account": "2200001111",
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
        lines = content.split("\n")
        # Registros H (cabecera), D (detalle) y T (control), mismo largo.
        self.assertEqual(len(lines), 3)
        self.assertEqual(lines[0][0], "H")
        self.assertEqual(lines[1][0], "D")
        self.assertEqual(lines[2][0], "T")
        self.assertTrue(all(len(line) == len(lines[0]) for line in lines))
        # Monto en centavos enteros (1000.00 -> 100000) y código de
        # identificación 04 (RUC) en el detalle.
        self.assertIn("000000000100000", lines[1])
        self.assertEqual(lines[1][1:3], "04")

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

    # ==================================================================
    # Tests: validación de identificación (cédula mod-10 / RUC mod-11)
    # ==================================================================
    def _make_batch_with_line(self, fmt, id_number, **line_kw):
        batch = self.PaymentBatch.create({
            "company_id": self.company.id,
            "bank_format_id": fmt.id,
            "payment_type": "vendor",
            "date": "2026-01-15",
        })
        vals = {
            "batch_id": batch.id,
            "sequence": 1,
            "beneficiary_id_number": id_number,
            "beneficiary_name": "Test",
            "amount": 100.0,
        }
        vals.update(line_kw)
        self.BatchLine.create(vals)
        return batch

    def test_20_validate_rejects_invalid_id(self):
        """Identificadores basura como '123' no pasan la validación."""
        fmt = self._make_format()
        batch = self._make_batch_with_line(fmt, "123")
        with self.assertRaises(ValidationError):
            batch._l10n_ec_validate()

    def test_21_validate_accepts_cedula_and_passport(self):
        """Cédula mod-10 y pasaporte válidos pasan la validación."""
        fmt = self._make_format()
        for id_number in ("1710034065", "A1234567"):
            batch = self._make_batch_with_line(fmt, id_number)
            batch._l10n_ec_validate()
            self.assertEqual(batch.state, "validated")

    def test_22_fixed_file_requires_debit_account(self):
        """Posiciones fijas sin cuenta de débito no genera archivo."""
        fmt = self._make_format(format_type="txt_fixed")
        batch = self._make_batch_with_line(fmt, "1713488185001")
        with self.assertRaises(ValidationError):
            batch._l10n_ec_generate_file()

    def test_23_id_type_codes_emitted(self):
        """El archivo emite 04 (RUC) / 05 (cédula) / 06 (pasaporte)."""
        fmt = self._make_format()
        batch = self._make_batch_with_line(fmt, "1710034065")
        batch._l10n_ec_generate_file()
        content = batch.file_data.decode("utf-8")
        self.assertTrue(content.startswith("05|"))

    # ==================================================================
    # Tests: escaping de valores (CSV / TXT delimitado)
    # ==================================================================
    def test_24_csv_escapes_commas_in_names(self):
        """'Pérez, Ana' no corrompe las columnas del CSV."""
        import csv
        import io
        fmt = self._make_format(format_type="csv")
        batch = self._make_batch_with_line(
            fmt, "1713488185001", beneficiary_name="Pérez, Ana",
            concept="Rol, noviembre",
        )
        batch._l10n_ec_generate_file()
        content = batch.file_data.decode("utf-8")
        parsed = next(csv.reader(io.StringIO(content)))
        self.assertEqual(len(parsed), 7)
        self.assertEqual(parsed[2], "Pérez, Ana")
        self.assertEqual(parsed[6], "Rol, noviembre")

    def test_25_delimited_sanitizes_delimiter_in_values(self):
        """El delimitador dentro de un valor no desplaza las columnas."""
        fmt = self._make_format()
        batch = self._make_batch_with_line(
            fmt, "1713488185001", beneficiary_name="Foo|Bar",
        )
        batch._l10n_ec_generate_file()
        content = batch.file_data.decode("utf-8")
        self.assertEqual(len(content.split("|")), 7)

    def test_26_delimiter_must_be_one_char(self):
        """El delimitador debe ser exactamente un carácter."""
        with self.assertRaises(ValidationError):
            self._make_format(delimiter="||")
        with self.assertRaises(ValidationError):
            self._make_format(delimiter="")
