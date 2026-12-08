# -*- coding: utf-8 -*-
"""
Tests for IESS Planilla Electrónica official format (P3.2).
Fixed-width text file with Type 1 (header), Type 2 (worker), Type 3 (trailer).
"""
import unittest
import importlib.util
import os
import sys

# Load modules directly to avoid Odoo imports
_BASE = os.path.join(os.path.dirname(__file__), "..", "..")

def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

_calc = _load("l10n_ec_payroll_calc", os.path.join(_BASE, "l10n_ec_hr_payroll", "models", "l10n_ec_payroll_calc.py"))
sys.modules["l10n_ec_payroll_calc"] = _calc
_pe = _load("planilla_export", os.path.join(_BASE, "l10n_ec_hr_payroll", "models", "planilla_export.py"))
sys.modules["planilla_export"] = _pe
_iess = _load("iess", os.path.join(_BASE, "l10n_ec_hr_payroll", "models", "iess_planilla_oficial.py"))


def _sample_rows():
    records = [
        {
            "cedula": "1710888882",
            "apellidos_nombres": "GARCIA LOPEZ JUAN CARLOS",
            "cargo": "GERENTE",
            "dias_trabajados": 30,
            "sueldo": 1000.00,
        },
        {
            "cedula": "1710888882",  # same cedula is fine for format test
            "apellidos_nombres": "HERNANDEZ MARIA ELENA",
            "cargo": "CONTADORA",
            "dias_trabajados": 30,
            "sueldo": 800.00,
        },
    ]
    return _pe.build_planilla_rows(records)


class TestIESSHeader(unittest.TestCase):
    """Type 1 — header record."""

    def _header(self):
        rows = _sample_rows()
        return _iess._build_header("1792088887001", "ECUATECH DEMO S.A.S.", 2026, 1, len(rows))

    def test_header_record_type(self):
        h = self._header()
        self.assertEqual(h[0], "1")

    def test_header_id_type_ruc(self):
        h = self._header()
        self.assertEqual(h[1:3], "01")

    def test_header_ruc(self):
        h = self._header()
        self.assertEqual(h[3:16].strip(), "1792088887001")

    def test_header_company_name(self):
        h = self._header()
        self.assertEqual(h[16:76].strip(), "ECUATECH DEMO S.A.S.")

    def test_header_period(self):
        h = self._header()
        self.assertEqual(h[76:78], "01")
        self.assertEqual(h[78:82], "2026")

    def test_header_worker_count(self):
        h = self._header()
        self.assertEqual(h[82:87].strip(), "00002")

    def test_header_total_length(self):
        h = self._header()
        expected_width = sum(w for _, w in _iess.IESS_FIELD_WIDTHS_HEADER)
        self.assertEqual(len(h), expected_width)

    def test_header_padded(self):
        h = self._header()
        self.assertTrue(h[87:].strip() == "")


class TestIESSWorkerRow(unittest.TestCase):
    """Type 2 — worker record."""

    def _first_worker(self):
        rows = _sample_rows()
        return _iess._build_worker_row(rows[0])

    def test_worker_record_type(self):
        w = self._first_worker()
        self.assertEqual(w[0], "2")

    def test_worker_id_type(self):
        w = self._first_worker()
        self.assertEqual(w[1:3], "02")

    def test_worker_cedula(self):
        w = self._first_worker()
        self.assertIn("1710888882", w[3:16])

    def test_worker_name(self):
        w = self._first_worker()
        self.assertIn("GARCIA LOPEZ", w[16:76])

    def test_worker_position(self):
        w = self._first_worker()
        self.assertEqual(w[76:106].strip(), "GERENTE")

    def test_worker_days(self):
        w = self._first_worker()
        self.assertEqual(w[106:108], "30")

    def test_worker_money_in_cents(self):
        w = self._first_worker()
        # sueldo 1000.00 → 100000 cents
        self.assertEqual(w[108:118], "0000100000")

    def test_worker_personal_contribution(self):
        w = self._first_worker()
        # 1000 * 9.45% = 94.50 → 9450 cents
        self.assertEqual(w[118:128], "0000009450")

    def test_worker_total_length(self):
        w = self._first_worker()
        expected_width = sum(w_ for _, w_ in _iess.IESS_FIELD_WIDTHS_WORKER)
        self.assertEqual(len(w), expected_width)


class TestIESSTrailer(unittest.TestCase):
    """Type 3 — trailer record."""

    def _trailer(self):
        rows = _sample_rows()
        totals = _pe.planilla_totals(rows)
        return _iess._build_trailer(rows, totals)

    def test_trailer_record_type(self):
        t = self._trailer()
        self.assertEqual(t[0], "3")

    def test_trailer_record_count(self):
        t = self._trailer()
        self.assertEqual(t[1:6].strip(), "00002")

    def test_trailer_total_length(self):
        t = self._trailer()
        expected_width = sum(w for _, w in _iess.IESS_FIELD_WIDTHS_TRAILER)
        self.assertEqual(len(t), expected_width)

    def test_trailer_has_totals(self):
        t = self._trailer()
        # total base = 1000 + 800 = 1800 → 180000 cents, padded to 14
        self.assertIn("180000", t[6:20])


class TestFullFile(unittest.TestCase):
    """Complete IESS planilla file generation."""

    def _file(self):
        rows = _sample_rows()
        return _iess.generate_iess_planilla(
            "1792088887001", "ECUATECH DEMO S.A.S.", 2026, 1, rows
        )

    def test_three_record_types(self):
        content = self._file()
        lines = content.rstrip("\n").split("\n")
        self.assertEqual(len(lines), 4)  # header + 2 workers + trailer
        self.assertEqual(lines[0][0], "1")
        self.assertEqual(lines[1][0], "2")
        self.assertEqual(lines[2][0], "2")
        self.assertEqual(lines[3][0], "3")

    def test_file_ends_with_newline(self):
        content = self._file()
        self.assertTrue(content.endswith("\n"))

    def test_records_have_expected_widths(self):
        content = self._file()
        lines = content.rstrip("\n").split("\n")
        header_width = sum(w for _, w in _iess.IESS_FIELD_WIDTHS_HEADER)
        worker_width = sum(w for _, w in _iess.IESS_FIELD_WIDTHS_WORKER)
        trailer_width = sum(w for _, w in _iess.IESS_FIELD_WIDTHS_TRAILER)
        self.assertEqual(len(lines[0]), header_width)
        self.assertEqual(len(lines[1]), worker_width)
        self.assertEqual(len(lines[2]), worker_width)
        self.assertEqual(len(lines[3]), trailer_width)

    def test_no_empty_records(self):
        content = self._file()
        lines = content.strip().split("\n")
        for i, line in enumerate(lines):
            self.assertGreater(len(line.strip()), 0, f"Line {i} is empty")


class TestReservaFundsColumn(unittest.TestCase):
    """F2 — fondos de reserva (CT arts. 196/197) in the fixed-width layout.

    The provision is its own cents column of the Type 2 worker record,
    right after ``total`` (21.60% aportes), and its own total in the
    Type 3 trailer.  Layout offsets (worker): total [158:168],
    reserve_funds [168:178], filler [178:200] — total width unchanged.
    """

    def _worker(self, record):
        return _iess._build_worker_row(_pe.build_planilla_rows([record])[0])

    def _record(self, **extra):
        record = {
            "cedula": "1710888882",
            "apellidos_nombres": "GARCIA LOPEZ JUAN CARLOS",
            "cargo": "GERENTE",
            "dias_trabajados": 30,
            "sueldo": 1000.00,
        }
        record.update(extra)
        return record

    def test_total_aporte_before_reserve(self):
        w = self._worker(self._record())
        # 21.60% of 1000 = 216.00 → 21600 cents
        self.assertEqual(w[158:168], "0000021600")

    def test_reserve_funds_default_zero(self):
        w = self._worker(self._record())
        self.assertEqual(w[168:178], "0000000000")

    def test_reserve_funds_in_cents(self):
        w = self._worker(self._record(fondos_reserva=83.30))
        self.assertEqual(w[168:178], "0000008330")

    def test_reserve_funds_position_and_filler(self):
        w = self._worker(self._record(fondos_reserva=83.30))
        self.assertEqual(w[178:], " " * 22)
        self.assertEqual(
            len(w), sum(width for _, width in _iess.IESS_FIELD_WIDTHS_WORKER)
        )
        self.assertEqual(len(w), 200)  # width contract unchanged

    def test_trailer_reserve_funds_total(self):
        rows = _pe.build_planilla_rows([
            self._record(fondos_reserva=83.30),
            self._record(fondos_reserva=66.64),
        ])
        t = _iess._build_trailer(rows, _pe.planilla_totals(rows))
        # 83.30 + 66.64 = 149.94 → 14994 cents at [90:104]
        self.assertEqual(t[90:104], "00000000014994")
        self.assertEqual(t[104:], " " * 86)
        self.assertEqual(
            len(t), sum(width for _, width in _iess.IESS_FIELD_WIDTHS_TRAILER)
        )
        self.assertEqual(len(t), 190)  # width contract unchanged

    def test_full_file_carries_reserve_funds(self):
        rows = _pe.build_planilla_rows([self._record(fondos_reserva=83.30)])
        content = _iess.generate_iess_planilla(
            "1792088887001", "ECUATECH DEMO S.A.S.", 2026, 1, rows
        )
        lines = content.rstrip("\n").split("\n")
        self.assertEqual(lines[1][168:178], "0000008330")
        self.assertEqual(lines[2][90:104], "00000000008330")


class TestWorkerIdTypeFixedWidth(unittest.TestCase):
    """F3 — tipo_identificacion (02 = cédula / 03 = pasaporte) at [1:3]."""

    def _worker(self, record):
        return _iess._build_worker_row(_pe.build_planilla_rows([record])[0])

    def test_cedula_type_emitted(self):
        w = self._worker({"cedula": "1710888882", "sueldo": 1000.0})
        self.assertEqual(w[1:3], "02")

    def test_passport_type_emitted(self):
        w = self._worker({"cedula": "P1234567", "sueldo": 1000.0})
        self.assertEqual(w[1:3], "03")

    def test_explicit_type_wins(self):
        w = self._worker({
            "cedula": "1710888882",
            "tipo_identificacion": "03",
            "sueldo": 1000.0,
        })
        self.assertEqual(w[1:3], "03")

    def test_row_without_type_defaults_to_cedula(self):
        row = {
            "cedula": "1710888882",
            "apellidos_nombres": "X",
            "cargo": "Y",
            "dias_trabajados": 30,
            "sueldo": 1000.0,
            "aporte_personal": 94.5,
            "aporte_patronal": 111.5,
            "secap": 5.0,
            "iece": 5.0,
            "total_aporte": 216.0,
        }
        w = _iess._build_worker_row(row)
        self.assertEqual(w[1:3], "02")


if __name__ == "__main__":
    unittest.main()
