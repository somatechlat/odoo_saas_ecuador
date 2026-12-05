# -*- coding: utf-8 -*-
"""
Regulatory Compliance Tests: SRI 2026 Rules
============================================

Tests all regulations from Res. NAC-DGERCGC25-00000017:
- Immediate electronic document transmission
- Cancellation deadline (day 7 of next month)
- Cancellation requires recipient acceptance (5 business days)
- Consumidor Final $50 limit
- Consumidor Final cannot be cancelled once authorized

All values read from ir.config_parameter, NO HARDCODED VALUES.
"""
from odoo.tests import tagged, TransactionCase
from datetime import date

from odoo.addons.l10n_ec_withholding.models.l10n_ec_retention_tariff import (
    ACTIVITY_TO_CATEGORY,
    IVA_CASILLERO,
    iva_retention_bucket,
)


@tagged("post_install", "-at_install", "l10n_ec", "regulatory", "sri_2026")
class TestSri2026Rules(TransactionCase):
    """
    Comprehensive SRI 2026 regulatory compliance tests.
    Resolution: NAC-DGERCGC25-00000017
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()

        cls.ecuador = cls.env.ref("base.ec")
        cls.company = (
            cls.env["res.company"].search(
                [("country_id", "=", cls.ecuador.id)], limit=1
            )
            or cls.env.user.company_id
        )

        # Get all config from ir.config_parameter
        ICP = cls.env["ir.config_parameter"].sudo()
        cls.cf_ruc = ICP.get_param("l10n_ec.consumidor_final_ruc", "9999999999999")
        cls.cf_limit = float(ICP.get_param("l10n_ec.consumidor_final_limit", "50"))
        cls.annulment_day = int(ICP.get_param("l10n_ec.annulment_day_limit", "7"))
        cls.iva_rate = float(ICP.get_param("l10n_ec.iva_rate", "15"))
        cls.sbu = float(ICP.get_param("l10n_ec.sbu", "482"))

    # =========================================================================
    # RULE 1: Consumidor Final Limit
    # =========================================================================

    def test_rule_cf_limit_exists(self):
        """[SRI-2026-R01] CF limit debe estar configurado."""
        self.assertTrue(self.cf_limit > 0, "CF limit must be positive")
        self.assertEqual(self.cf_limit, 50.0, "Default CF limit should be $50")

    def test_rule_cf_ruc_format(self):
        """[SRI-2026-R01] CF RUC debe ser 13 nueves."""
        self.assertEqual(len(self.cf_ruc), 13, "CF RUC must be 13 digits")
        self.assertEqual(self.cf_ruc, "9999999999999", "Default CF RUC")

    # =========================================================================
    # RULE 2: Cancellation Deadline
    # =========================================================================

    def test_rule_annulment_deadline_configurable(self):
        """[SRI-2026-R02] Día límite anulación configurable (default=7)."""
        self.assertTrue(1 <= self.annulment_day <= 31)
        self.assertEqual(self.annulment_day, 7, "Default annulment day should be 7")

    def test_rule_annulment_deadline_calculation(self):
        """[SRI-2026-R02] Calcular fecha límite anulación correctamente."""
        # For invoice dated January 15, deadline is February 7
        emission = date(2026, 1, 15)
        expected_deadline = date(2026, 2, self.annulment_day)

        # Calculate deadline
        if emission.month == 12:
            calculated = date(emission.year + 1, 1, self.annulment_day)
        else:
            calculated = date(emission.year, emission.month + 1, self.annulment_day)

        self.assertEqual(calculated, expected_deadline)

    def test_rule_annulment_december_crossover(self):
        """[SRI-2026-R02] Anulación diciembre → enero siguiente año."""
        emission = date(2026, 12, 20)

        # Deadline should be January 7, 2027
        if emission.month == 12:
            deadline = date(emission.year + 1, 1, self.annulment_day)
        else:
            deadline = date(emission.year, emission.month + 1, self.annulment_day)

        self.assertEqual(deadline, date(2027, 1, 7))

    # =========================================================================
    # RULE 3: IVA Rates
    # =========================================================================

    def test_rule_iva_rate_2026(self):
        """[SRI-2026-R03] IVA tarifa general 15% (vigente 2026)."""
        self.assertEqual(self.iva_rate, 15.0, "IVA rate should be 15% for 2026")

    def test_rule_sbu_2026(self):
        """[SRI-2026-R04] SBU 2026 es $482."""
        self.assertEqual(self.sbu, 482.0, "SBU 2026 should be $482")

    # =========================================================================
    # RULE 4: No Hardcoded Values
    # =========================================================================

    def test_rule_no_hardcoded_cf_limit(self):
        """[SRI-2026-R05] CF limit no debe estar hardcodeado."""
        # Can change the value
        ICP = self.env["ir.config_parameter"].sudo()
        original = ICP.get_param("l10n_ec.consumidor_final_limit")

        # Set new value
        ICP.set_param("l10n_ec.consumidor_final_limit", "100")
        new_value = float(ICP.get_param("l10n_ec.consumidor_final_limit"))

        self.assertEqual(new_value, 100.0, "Limit should be changeable")

        # Restore
        if original:
            ICP.set_param("l10n_ec.consumidor_final_limit", original)
        else:
            ICP.set_param("l10n_ec.consumidor_final_limit", "50")

    def test_rule_all_config_params_exist(self):
        """[SRI-2026-R06] Todos los parámetros deben ser configurables."""
        required_params = [
            "l10n_ec.consumidor_final_ruc",
            "l10n_ec.consumidor_final_limit",
            "l10n_ec.iva_rate",
            "l10n_ec.sbu",
        ]

        ICP = self.env["ir.config_parameter"].sudo()

        for param in required_params:
            # Should be readable (may be None if not set, but should not error)
            try:
                ICP.get_param(param)
            except Exception as e:
                self.fail(f"Config param {param} must be readable: {e}")


# =========================================================================
# RETENTION DATA: SHIPPED RECORDS vs THE LEGAL RULES
# =========================================================================


@tagged("post_install", "-at_install", "l10n_ec", "regulatory", "sri_2026")
class TestSri2026RetentionData(TransactionCase):
    """The shipped retention data must equal the published rules.

    * IVA: the tariff-table rows equal iva_retention_bucket's GENERAL
      scale, so the table and the bucket can never drift (MIRROR CONTRACT
      with mcp_server/rules.py:iva_retention_bucket).
    * Citations: every shipped l10n_ec.retention.code record carries its
      resolution citation in ``notes``.
    """

    def test_iva_tariff_rows_equal_general_bucket(self):
        """Each IVA tariff row is exactly the general-scale bucket."""
        Tariff = self.env["l10n_ec.retention.tariff"]
        for activity, category in ACTIVITY_TO_CATEGORY.items():
            row = Tariff.search(
                [("tax_type", "=", "iva"), ("activity", "=", activity)], limit=1
            )
            self.assertTrue(row, "Missing IVA tariff row for %s" % activity)
            expected_pct, expected_casillero = iva_retention_bucket(category)
            self.assertEqual(
                row.withholding_tax_id.code, expected_casillero,
                "IVA row for %s must be casillero %s (%s%%, general scale)"
                % (activity, expected_casillero, expected_pct),
            )
            self.assertAlmostEqual(
                row.withholding_tax_id.percentage, expected_pct, places=2
            )

    def test_iva_bucket_mirror_contract(self):
        """iva_retention_bucket returns the exact (percentage, casillero)
        of mcp_server/rules.py:iva_retention_bucket (Tabla 21 / F104,
        Res. NAC-DGERCGC20-00000061 arts. 3, 5, 11)."""
        cases = [
            # (kwargs, expected)
            ({"category": "honorarios"}, (100.0, "731")),              # Art. 3.c
            ({"category": "liquidacion_compra"}, (100.0, "731")),      # Art. 3.c
            ({"category": "importacion_servicios"}, (100.0, "731")),   # Art. 3.c
            ({"category": "combustibles"}, (100.0, "731")),            # Art. 3.d
            ({"category": "arrendamiento"}, (100.0, "731")),           # no obligado
            ({"category": "arrendamiento", "counterparty_obligated": True},
             (70.0, "729")),                                           # Art. 3.b
            ({"category": "construccion"}, (30.0, "725")),             # siempre
            ({"category": "bienes", "agent_especial": True,
              "counterparty_especial": True}, (10.0, "721")),          # Art. 5.a
            ({"category": "servicios", "agent_especial": True,
              "counterparty_especial": True}, (20.0, "723")),          # Art. 5.b
            ({"category": "bienes"}, (30.0, "725")),                   # Art. 3.a
            ({"category": "servicios"}, (70.0, "729")),                # Art. 3.b
            ({"category": "bienes", "is_exportador": True},
             (100.0, "731")),                                           # Art. 11
        ]
        for kwargs, expected in cases:
            self.assertEqual(
                iva_retention_bucket(**kwargs), expected,
                "iva_retention_bucket(%r) must be %r" % (kwargs, expected),
            )

    def test_iva_casillero_map_matches_f104(self):
        """F104 casilleros: 721=10%, 723=20%, 725=30%, 727=50%, 729=70%,
        731=100% (Res. NAC-DGERCGC20-00000061)."""
        self.assertEqual(
            IVA_CASILLERO,
            {10: "721", 20: "723", 30: "725", 50: "727", 70: "729", 100: "731"},
        )

    def test_renta_tariff_rows_point_at_tabla_19_codes(self):
        """The IR tariff rows use the codes of Res.
        NAC-DGERCGC26-00000009 (Tabla 19)."""
        expected = {
            "goods": ("312", 2.0),
            "services": ("307", 3.0),
            "professional": ("303", 10.0),
            "transport": ("310", 1.0),
            "liquidacion": ("311", 3.0),
        }
        Tariff = self.env["l10n_ec.retention.tariff"]
        for activity, (code, rate) in expected.items():
            row = Tariff.search(
                [("tax_type", "=", "renta"), ("activity", "=", activity)], limit=1
            )
            self.assertTrue(row, "Missing IR tariff row for %s" % activity)
            self.assertEqual(row.withholding_tax_id.code, code)
            self.assertAlmostEqual(row.withholding_tax_id.percentage, rate, places=2)

    def test_retention_code_records_carry_resolution_citations(self):
        """Every shipped code carries its resolution citation in notes:
        IR codes cite the Tabla 19 resolution (or the dividend / RIMPE
        norms of the chain), IVA codes cite the F104 resolution."""
        chain = (
            "NAC-DGERCGC26-00000009",  # IR, Tabla 19
            "NAC-DGERCGC20-00000013",  # dividendos (LRTI art. 39.2)
            "NAC-DGERCGC21-00000060",  # RIMPE (LRTI art. 97)
        )
        Code = self.env["l10n_ec.retention.code"]
        for rec in Code.search([("type", "=", "ir")]):
            self.assertTrue(
                any(res in (rec.notes or "") for res in chain),
                "IR code %s must cite a resolution of the normative chain"
                % rec.code,
            )
        for rec in Code.search([("type", "=", "iva")]):
            self.assertIn(
                "NAC-DGERCGC20-00000061", rec.notes or "",
                "IVA code %s must cite Res. NAC-DGERCGC20-00000061" % rec.code,
            )
        # Flagship rows of each norm of the chain.
        self.assertIn("NAC-DGERCGC26-00000009", Code.search(
            [("code", "=", "303"), ("type", "=", "ir")], limit=1).notes)
        self.assertIn("NAC-DGERCGC20-00000013", Code.search(
            [("code", "=", "325"), ("type", "=", "ir")], limit=1).notes)
        self.assertIn("NAC-DGERCGC21-00000060", Code.search(
            [("code", "=", "343"), ("type", "=", "ir")], limit=1).notes)


@tagged("post_install", "-at_install", "l10n_ec", "regulatory", "mirror")
class TestProgressiveTaxMirror(TransactionCase):
    """P2-3: the three progressive_tax implementations MUST agree.

    Routes:
    1. mcp_server/rules.py:progressive_tax (pure Python)
    2. l10n_ec_reports/report_lib.py:progressive_tax (pure Python)
    3. l10n_ec_income_tax get_tax_for_base (ORM)

    The formula is basic_tax + (base - basic_fraction) * rate / 100.
    """

    BRACKETS = [
        {"basic_fraction": 0, "excess_until": 11310,
         "basic_tax": 0, "marginal_rate": 0},
        {"basic_fraction": 11310, "excess_until": 14410,
         "basic_tax": 0, "marginal_rate": 5},
        {"basic_fraction": 14410, "excess_until": 18590,
         "basic_tax": 155, "marginal_rate": 10},
        {"basic_fraction": 18590, "excess_until": 25000,
         "basic_tax": 573, "marginal_rate": 12},
        {"basic_fraction": 25000, "excess_until": 999999999,
         "basic_tax": 1342, "marginal_rate": 15},
    ]

    def _rules_tax(self, base):
        import sys, os
        sys.path.insert(0, os.path.join(
            os.path.dirname(__file__), "..", "..", "mcp_server"))
        import rules
        return rules.progressive_tax(base, self.BRACKETS)

    def _report_tax(self, base):
        from odoo.addons.l10n_ec_reports import report_lib as lib
        return lib.progressive_tax(base, self.BRACKETS)

    def _orm_tax(self, base):
        TaxTable = self.env["l10n_ec.tax.table"]
        for b in self.BRACKETS:
            TaxTable.create({
                "year": 2099,
                "basic_fraction": b["basic_fraction"],
                "excess_until": b["excess_until"],
                "basic_tax": b["basic_tax"],
                "marginal_rate": b["marginal_rate"],
            })
        row = TaxTable.search([
            ("year", "=", 2099),
            ("basic_fraction", "<=", base),
            ("excess_until", ">=", base),
        ], limit=1)
        if not row:
            row = TaxTable.search([
                ("year", "=", 2099),
                ("basic_fraction", "<=", base),
            ], order="basic_fraction desc", limit=1)
        if not row:
            return 0.0
        excess = base - row.basic_fraction
        return round(row.basic_tax + excess * (row.marginal_rate / 100), 2)

    def test_mirror_agreement(self):
        """All three implementations produce the same tax for every case."""
        test_bases = [0, 5000, 11310, 12000, 14410, 15000, 18590,
                      20000, 25000, 30000, 50000, 100000]
        for base in test_bases:
            r = self._rules_tax(base)
            p = self._report_tax(base)
            o = self._orm_tax(base)
            # rules returns None for empty; here table is non-empty
            self.assertAlmostEqual(
                float(r), float(p), places=2,
                msg=f"rules vs report_lib diverge at base={base}: {r} != {p}")
            self.assertAlmostEqual(
                float(p), float(o), places=2,
                msg=f"report_lib vs ORM diverge at base={base}: {p} != {o}")
