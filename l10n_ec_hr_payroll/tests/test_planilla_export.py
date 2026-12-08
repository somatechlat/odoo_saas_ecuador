# -*- coding: utf-8 -*-
"""Pure-function tests for the IESS planilla extract builder (no Odoo).

Run standalone::

    python3 l10n_ec_hr_payroll/tests/test_planilla_export.py

or as part of the module test suite. Covers the PHASE D internal extract:
row math on the verified rates (9.45 / 11.15 / 0.5 / 0.5) over the FULL
remuneration (LSS art. 11 — no ceiling), cédula mod-10 row rejection, the
totals block, the CSV round trip and the honesty label.
"""
import os
import sys
import unittest

try:
    from odoo.addons.l10n_ec_hr_payroll.models import planilla_export as planilla
except ImportError:  # standalone execution
    sys.path.insert(
        0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "models")
    )
    import planilla_export as planilla


def make_cedula(first_nine):
    """Build a valid cédula from its first 9 digits (mod-10 check digit)."""
    digits = [int(d) for d in first_nine]
    assert len(digits) == 9
    coefficients = (2, 1, 2, 1, 2, 1, 2, 1, 2)
    total = 0
    for digit, coeff in zip(digits, coefficients):
        product = digit * coeff
        if product > 9:
            product -= 9
        total += product
    check = (10 - total % 10) % 10
    return first_nine + str(check)


GOOD_CEDULA = make_cedula("171003406")   # Pichincha, natural person
BAD_CEDULA = "1710034067"                # 10 digits, wrong check digit


def _record(cedula=GOOD_CEDULA, name="Pérez, Ana", cargo="Operario",
            dias=30.0, sueldo=1000.0, **extra):
    record = {
        "cedula": cedula,
        "apellidos_nombres": name,
        "cargo": cargo,
        "dias_trabajados": dias,
        "sueldo": sueldo,
    }
    record.update(extra)
    return record


class TestRowMath(unittest.TestCase):
    """9.45 / 11.15 / 0.5 / 0.5 over the FULL remuneration."""

    def test_rates_on_full_remuneration(self):
        (row,) = planilla.build_planilla_rows([_record(sueldo=1000.0)])
        self.assertEqual(row["sueldo"], 1000.0)
        self.assertEqual(row["aporte_personal"], 94.5)
        self.assertEqual(row["aporte_patronal"], 111.5)
        self.assertEqual(row["secap"], 5.0)
        self.assertEqual(row["iece"], 5.0)
        self.assertEqual(row["total_aporte"], 216.0)

    def test_no_ceiling_lss_art_11(self):
        # Base far beyond the fabricated 25×SBU cap: the contributions
        # must scale linearly (LSS art. 11 = full remuneration, no cap).
        (row,) = planilla.build_planilla_rows([_record(sueldo=50000.0)])
        self.assertEqual(row["aporte_personal"], 4725.0)   # 50000 × 9.45%
        self.assertEqual(row["aporte_patronal"], 5575.0)   # 50000 × 11.15%
        self.assertEqual(row["secap"], 250.0)              # 50000 ×  0.5%
        self.assertEqual(row["iece"], 250.0)               # 50000 ×  0.5%
        self.assertEqual(row["total_aporte"], 10800.0)     # 50000 × 21.60%

    def test_negative_sueldo_rejected(self):
        with self.assertRaises(ValueError):
            planilla.build_planilla_rows([_record(sueldo=-1.0)])

    def test_carry_fields_round_trip(self):
        (row,) = planilla.build_planilla_rows(
            [_record(name="Pérez, Ana", cargo="Operario", dias=30.0)]
        )
        self.assertEqual(row["apellidos_nombres"], "Pérez, Ana")
        self.assertEqual(row["cargo"], "Operario")
        self.assertEqual(row["dias_trabajados"], 30.0)


class TestCedulaValidation(unittest.TestCase):
    """Rows with invalid cédulas are REJECTED, never silently dropped."""

    def test_mod10_accepts_valid(self):
        self.assertTrue(planilla.is_cedula(GOOD_CEDULA))
        self.assertTrue(planilla.is_cedula(" %s " % GOOD_CEDULA))

    def test_mod10_rejects_invalid(self):
        self.assertFalse(planilla.is_cedula(BAD_CEDULA))
        self.assertFalse(planilla.is_cedula("1234567890"))  # bad check
        self.assertFalse(planilla.is_cedula("123"))          # wrong length
        self.assertFalse(planilla.is_cedula("250003406"))    # province > 24

    def test_validate_flags_bad_rows_with_index(self):
        rows = planilla.build_planilla_rows(
            [_record(), _record(cedula=BAD_CEDULA, sueldo=2000.0)]
        )
        errors = planilla.validate_planilla_rows(rows)
        self.assertEqual(len(errors), 1)
        self.assertIn("Fila 2", errors[0])
        self.assertIn("mod-10", errors[0])

    def test_validate_flags_negative_amounts_and_empty_name(self):
        rows = planilla.build_planilla_rows([_record(name="", dias=30.0)])
        rows[0]["aporte_personal"] = -5.0
        errors = planilla.validate_planilla_rows(rows)
        self.assertTrue(any("apellidos y nombres" in e for e in errors))
        self.assertTrue(any("aporte_personal" in e for e in errors))

    def test_clean_rows_have_no_errors(self):
        rows = planilla.build_planilla_rows([_record(), _record(sueldo=2000.0)])
        self.assertEqual(planilla.validate_planilla_rows(rows), [])


class TestIdentificacionYFondos(unittest.TestCase):
    """tipo_identificacion (02=cédula / 03=pasaporte) + fondos_reserva."""

    def test_tipo_identificacion_cedula_inferido(self):
        (row,) = planilla.build_planilla_rows([_record()])
        self.assertEqual(row["tipo_identificacion"], "02")

    def test_tipo_identificacion_pasaporte_inferido_y_valido(self):
        (row,) = planilla.build_planilla_rows([_record(cedula="A1234567")])
        self.assertEqual(row["tipo_identificacion"], "03")
        self.assertEqual(planilla.validate_planilla_rows([row]), [])

    def test_tipo_identificacion_explicito(self):
        # A purely numeric passport must carry the explicit type.
        (row,) = planilla.build_planilla_rows(
            [_record(cedula="123456789012", tipo_identificacion="03")]
        )
        self.assertEqual(row["tipo_identificacion"], "03")
        self.assertEqual(planilla.validate_planilla_rows([row]), [])
        (row2,) = planilla.build_planilla_rows(
            [_record(cedula="A1234567", tipo_identificacion="pasaporte")]
        )
        self.assertEqual(row2["tipo_identificacion"], "03")

    def test_tipo_identificacion_desconocido_rechazado(self):
        with self.assertRaises(ValueError):
            planilla.build_planilla_rows(
                [_record(tipo_identificacion="01")]
            )

    def test_pasaporte_invalido_flagged(self):
        (row,) = planilla.build_planilla_rows([_record(cedula="A1234567")])
        row["cedula"] = "AB"  # too short
        errors = planilla.validate_planilla_rows([row])
        self.assertEqual(len(errors), 1)
        self.assertIn("pasaporte", errors[0])

    def test_fondos_reserva_carry_totals_and_round_trip(self):
        (row,) = planilla.build_planilla_rows(
            [_record(sueldo=1000.0, fondos_reserva=83.30)]
        )
        self.assertEqual(row["fondos_reserva"], 83.30)
        totals = planilla.planilla_totals([row])
        self.assertEqual(totals["fondos_reserva"], 83.30)
        # FRO is NOT part of the 21.60% IESS total.
        self.assertEqual(totals["total_aporte"], 216.0)
        text = planilla.planilla_csv([row], totals)
        self.assertIn("# TOTAL;fondos_reserva;83.30", text)
        parsed = planilla.parse_planilla_csv(text)
        self.assertAlmostEqual(
            parsed["rows"][0]["fondos_reserva"], 83.30, places=2
        )
        self.assertAlmostEqual(
            parsed["totals"]["fondos_reserva"], 83.30, places=2
        )

    def test_fondos_reserva_defaults_to_zero_and_rejects_negative(self):
        (row,) = planilla.build_planilla_rows([_record()])
        self.assertEqual(row["fondos_reserva"], 0.0)
        (row2,) = planilla.build_planilla_rows(
            [_record(fondos_reserva=-1.0)]
        )
        errors = planilla.validate_planilla_rows([row2])
        self.assertTrue(any("fondos_reserva" in e for e in errors))


class TestTotalsAndCsv(unittest.TestCase):

    def test_totals_block_sums(self):
        rows = planilla.build_planilla_rows(
            [_record(sueldo=1000.0), _record(sueldo=2000.0)]
        )
        totals = planilla.planilla_totals(rows)
        self.assertEqual(totals["registros"], 2)
        self.assertEqual(totals["sueldo"], 3000.0)
        self.assertEqual(totals["aporte_personal"], 283.5)
        self.assertEqual(totals["aporte_patronal"], 334.5)
        self.assertEqual(totals["secap"], 15.0)
        self.assertEqual(totals["iece"], 15.0)
        self.assertEqual(totals["total_aporte"], 648.0)

    def test_csv_contains_honest_label(self):
        rows = planilla.build_planilla_rows([_record()])
        text = planilla.planilla_csv(rows, planilla.planilla_totals(rows))
        self.assertTrue(text.startswith("# "))
        self.assertIn("EXTRACTO INTERNO", text)
        self.assertIn("NO constituye el formato oficial", text)
        self.assertIn("iess_planilla_oficial.py", text)
        self.assertIn("delimitador ';'", text)
        self.assertIn("codificación utf-8", text)

    def test_csv_round_trip(self):
        rows = planilla.build_planilla_rows(
            [
                _record(name="Pérez, Ana"),
                _record(cedula=make_cedula("060213725"), name="López, Luis",
                        sueldo=1234.56),
            ]
        )
        totals = planilla.planilla_totals(rows)
        text = planilla.planilla_csv(rows, totals)
        parsed = planilla.parse_planilla_csv(text)
        self.assertIn("EXTRACTO INTERNO", parsed["disclaimer"])
        self.assertEqual(len(parsed["rows"]), 2)
        for original, back in zip(rows, parsed["rows"]):
            self.assertEqual(back["cedula"], original["cedula"])
            self.assertEqual(back["apellidos_nombres"],
                             original["apellidos_nombres"])
            self.assertAlmostEqual(back["sueldo"], original["sueldo"], places=2)
            self.assertAlmostEqual(back["aporte_personal"],
                                   original["aporte_personal"], places=2)
            self.assertAlmostEqual(back["total_aporte"],
                                   original["total_aporte"], places=2)
        self.assertEqual(parsed["totals"]["registros"], totals["registros"])
        self.assertAlmostEqual(parsed["totals"]["total_aporte"],
                               totals["total_aporte"], places=2)

    def test_csv_parse_rejects_foreign_header(self):
        with self.assertRaises(ValueError):
            planilla.parse_planilla_csv("a;b;c\n1;2;3\n")


if __name__ == "__main__":
    unittest.main()
