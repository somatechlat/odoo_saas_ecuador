# -*- coding: utf-8 -*-
"""
Standalone tests: bank payment file layout (pago masivo) — Ecuador.

PURE PYTHON (stdlib ``unittest`` only) — no Odoo runtime required,
because ``l10n_ec_banking_formats/models/bank_file_layout.py`` is
deliberately importable standalone.  The tests exercise the REAL
emission/validation code used by ``l10n_ec.payment.batch``.

Run directly:
    python3 tests/unit/test_banking_file_layout.py
or via pytest from the repo root:
    python3 -m pytest tests/unit/test_banking_file_layout.py -q

Covered (convenios bancarios de pago masivo + estructura RUC del SRI):
* Fixed-width files with REAL record structure: H (header) / D (detail)
  / T (trailer with line count + amount control).  The old
  ``"".join(f.ljust(30)[:30] ...)`` pseudo-format is gone for good.
* Detail records carry the SPI/SRI id-type code (04 RUC / 05 cédula /
  06 pasaporte) and the amount as INTEGER CENTAVOS.
* Identification validation: cédula mod-10 / RUC mod-11 (delegated to
  ``l10n_ec_sut/wizard/sut_utilidades_calc.py``) — garbage like "123"
  is rejected, passports pass with code 06.
* CSV rows use ``csv.QUOTE_MINIMAL``: "Pérez, Ana" no longer shifts the
  columns.
* Delimited rows sanitize the delimiter inside values; a multi-char
  delimiter is rejected.
"""
import csv
import io
import os
import sys
import unittest
from datetime import date

_REPO_ROOT = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)
for _path in (
    os.path.join(_REPO_ROOT, "l10n_ec_banking_formats", "models"),
    os.path.join(_REPO_ROOT, "l10n_ec_sut", "wizard"),
):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import bank_file_layout as layout  # noqa: E402


def _rows():
    return [
        {
            "id_number": "1713488185001",
            "name": "Proveedor Test",
            "account": "2200001234",
            "bank_spi_code": "001",
            "amount": 1500.0,
            "concept": "Factura 001",
        },
        {
            "id_number": "1710034065",
            "name": "Pérez, Ana",
            "account": "2200005678",
            "bank_spi_code": "002",
            "amount": 850.25,
            "concept": "Rol | noviembre",
        },
    ]


class TestIdentification(unittest.TestCase):
    """Cédula mod-10 / RUC mod-11 / pasaporte y códigos SPI."""

    def test_cedula_classified(self):
        self.assertEqual(layout.classify_identification("1710034065"), "cedula")

    def test_ruc_natural_person(self):
        self.assertEqual(
            layout.classify_identification("1713488185001"), "ruc"
        )

    def test_ruc_legal_entity(self):
        self.assertEqual(
            layout.classify_identification("1792134820001"), "ruc"
        )

    def test_passport_classified(self):
        self.assertEqual(
            layout.classify_identification("A1234567"), "pasaporte"
        )

    def test_garbage_rejected(self):
        """Un identificador basura como "123" NO clasifica."""
        for bad in ("123", "0000000000", "1710034066", "1713488185002",
                    "", None, "12345678901234"):
            self.assertIsNone(
                layout.classify_identification(bad), "no debe clasificar %r" % (bad,)
            )

    def test_id_type_codes(self):
        self.assertEqual(layout.id_type_code("1713488185001"), "04")
        self.assertEqual(layout.id_type_code("1710034065"), "05")
        self.assertEqual(layout.id_type_code("A1234567"), "06")

    def test_id_type_code_rejects_garbage(self):
        with self.assertRaises(ValueError):
            layout.id_type_code("123")


class TestFixedWidthFile(unittest.TestCase):
    """Archivo de posiciones fijas con registros H/D/T."""

    def test_header_detail_trailer_structure(self):
        content = layout.build_fixed_width_file(
            bank_code="PROD",
            company_ruc="1792134820001",
            debit_account="2200001111",
            batch_date=date(2026, 1, 15),
            batch_id=42,
            rows=_rows(),
        )
        lines = content.split("\n")
        self.assertEqual(len(lines), 4)  # H + 2 D + T
        self.assertEqual(lines[0][0], "H")
        self.assertTrue(all(line[0] == "D" for line in lines[1:3]))
        self.assertEqual(lines[-1][0], "T")

    def test_uniform_record_length(self):
        content = layout.build_fixed_width_file(
            bank_code="PROD",
            company_ruc="1792134820001",
            debit_account="2200001111",
            batch_date=date(2026, 1, 15),
            batch_id=42,
            rows=_rows(),
        )
        lines = content.split("\n")
        self.assertTrue(all(len(line) == len(lines[0]) for line in lines))

    def test_header_fields(self):
        content = layout.build_fixed_width_file(
            bank_code="PROD",
            company_ruc="1792134820001",
            debit_account="2200001111",
            batch_date=date(2026, 1, 15),
            batch_id=42,
            rows=_rows(),
        )
        header = content.split("\n")[0]
        self.assertIn("1792134820001", header)   # RUC empresa
        self.assertIn("00000002200001111", header)  # cuenta débito (17 pos.)
        self.assertIn("20260115", header)        # fecha AAAAMMDD
        self.assertIn("42", header)              # id del lote

    def test_detail_amount_in_integer_centavos(self):
        content = layout.build_fixed_width_file(
            bank_code="PROD",
            company_ruc="1792134820001",
            debit_account="2200001111",
            batch_date=date(2026, 1, 15),
            batch_id=42,
            rows=_rows(),
        )
        detail = content.split("\n")[1]
        self.assertIn("000000000150000", detail)  # 1500.00 -> 150000 centavos

    def test_detail_id_type_codes(self):
        content = layout.build_fixed_width_file(
            bank_code="PROD",
            company_ruc="1792134820001",
            debit_account="2200001111",
            batch_date=date(2026, 1, 15),
            batch_id=42,
            rows=_rows(),
        )
        lines = content.split("\n")
        self.assertEqual(lines[1][1:3], "04")  # RUC
        self.assertEqual(lines[2][1:3], "05")  # cédula

    def test_trailer_control_totals(self):
        content = layout.build_fixed_width_file(
            bank_code="PROD",
            company_ruc="1792134820001",
            debit_account="2200001111",
            batch_date=date(2026, 1, 15),
            batch_id=42,
            rows=_rows(),
        )
        trailer = content.split("\n")[-1]
        spec = layout.get_layout("PROD")["trailer"]
        values = {}
        pos = 0
        for name, kind, width in spec:
            values[name] = trailer[pos:pos + width]
            pos += width
        self.assertEqual(values["line_count"], "000002")
        self.assertEqual(values["total_amount"], "000000000235025")

    def test_invalid_id_aborts(self):
        rows = _rows()
        rows[0]["id_number"] = "123"
        with self.assertRaises(ValueError):
            layout.build_fixed_width_file(
                bank_code="PROD",
                company_ruc="1792134820001",
                debit_account="2200001111",
                batch_date=date(2026, 1, 15),
                batch_id=42,
                rows=rows,
            )

    def test_unknown_bank_falls_back_to_default_layout(self):
        content = layout.build_fixed_width_file(
            bank_code="NOPE",
            company_ruc="1792134820001",
            debit_account="2200001111",
            batch_date=date(2026, 1, 15),
            batch_id=1,
            rows=_rows(),
        )
        self.assertEqual(content.split("\n")[0][0], "H")


class TestSeparatedFormats(unittest.TestCase):
    """CSV (QUOTE_MINIMAL) y TXT delimitado saneado."""

    def test_csv_quotes_commas(self):
        row = _rows()[1]
        line = layout.csv_line(layout.separated_values(row))
        parsed = next(csv.reader(io.StringIO(line)))
        self.assertEqual(len(parsed), len(layout.SEPARATED_COLUMNS))
        self.assertEqual(parsed[2], "Pérez, Ana")

    def test_csv_emits_id_type(self):
        row = _rows()[0]
        line = layout.csv_line(layout.separated_values(row))
        parsed = next(csv.reader(io.StringIO(line)))
        self.assertEqual(parsed[0], "04")

    def test_delimited_sanitizes_delimiter_in_values(self):
        row = _rows()[1]  # concepto contiene "|" y nombre contiene ","
        line = layout.delimited_line(layout.separated_values(row), "|")
        self.assertEqual(len(line.split("|")), len(layout.SEPARATED_COLUMNS))
        self.assertNotIn("| noviembre", line)

    def test_delimited_newline_neutralized(self):
        row = dict(_rows()[0], name="Foo\nBar")
        line = layout.delimited_line(layout.separated_values(row), "|")
        self.assertNotIn("\n", line)
        self.assertEqual(len(line.split("|")), len(layout.SEPARATED_COLUMNS))

    def test_delimited_multichar_delimiter_rejected(self):
        with self.assertRaises(ValueError):
            layout.delimited_line(["a", "b"], "||")
        with self.assertRaises(ValueError):
            layout.delimited_line(["a", "b"], "")

    def test_separated_amount_formatted(self):
        row = _rows()[1]
        values = layout.separated_values(row)
        self.assertEqual(values[5], "850.25")


if __name__ == "__main__":
    unittest.main()
