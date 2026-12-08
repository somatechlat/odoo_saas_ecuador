# -*- coding: utf-8 -*-
"""Tests for the SBU (Salario Básico Unificado) year rollover.

Legal base verified:
  * Acuerdo MDT-2025-195 (RO Supl. 187): SBU 2026 = $482
  * Decreto 538: SBU 2027 = $500, vigente desde 2027-01-01

The rollover is by calendar year — a payslip dated 2026-12-31 uses $482 and
one dated 2027-01-01 uses $500.  This test locks that boundary so décimos
and utilidades are never computed with a stale SBU.
"""
import datetime
import unittest

from mcp_server.rules import (
    SBU_BY_YEAR,
    SBU_DEFAULT,
    sbu_for_date,
)


class TestSbuRollover(unittest.TestCase):

    def test_2026_value(self):
        self.assertEqual(sbu_for_date("2026-06-15"), 482.0)

    def test_2027_value(self):
        self.assertEqual(sbu_for_date("2027-01-01"), 500.0)

    def test_boundary_dec31_vs_jan1(self):
        """Dec 31 2026 = 482; Jan 1 2027 = 500 (Decreto 538)."""
        self.assertEqual(sbu_for_date(datetime.date(2026, 12, 31)), 482.0)
        self.assertEqual(sbu_for_date(datetime.date(2027, 1, 1)), 500.0)

    def test_future_years_hold_latest(self):
        """Dates beyond the table use the latest known value (500)."""
        self.assertEqual(sbu_for_date(datetime.date(2030, 3, 1)), 500.0)

    def test_past_years_fall_back_to_default(self):
        """Dates before the table use SBU_DEFAULT (482)."""
        self.assertEqual(sbu_for_date(datetime.date(2020, 1, 1)), SBU_DEFAULT)

    def test_datetime_accepted(self):
        self.assertEqual(
            sbu_for_date(datetime.datetime(2027, 7, 1, 12, 0)), 500.0
        )

    def test_table_matches_decree(self):
        self.assertEqual(SBU_BY_YEAR[2026], 482.0)
        self.assertEqual(SBU_BY_YEAR[2027], 500.0)

    def test_decimo_cuarto_uses_current_sbu(self):
        """Décimo 14 with 2027 SBU = 500/360 × 150 = 208.33.

        Mirrors the inline formula in ``mcp_server.rules`` (SBU/360 × days).
        """
        sbu = sbu_for_date("2027-03-15")
        self.assertAlmostEqual(
            round(float(sbu) / 360.0 * 150, 2), 208.33, places=2
        )
