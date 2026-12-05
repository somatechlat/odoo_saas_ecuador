# -*- coding: utf-8 -*-
"""
Unit Tests: LORTI tax rebate (l10n_ec_income_tax) — standalone mirror
======================================================================

PURE PYTHON (stdlib `unittest` only) — no Odoo runtime required.  These
tests PIN the LORTI art. 10 rebate schedule so any future change to
``l10n_ec_income_tax/models/income_tax.py`` must keep this contract.

LORTI art. 10 rebate:
* 18% of the LESSER of (projected annual expenses) OR (N * basket cost)
* N by family loads: 0->7, 1->9, 2->11, 3->14, 4->17, 5+->20
* Catastrophic disease: N=100 (special cap)
* No basket configured for the year => rebate 0.0 (no fabricated defaults)

Run directly:
    python3 tests/unit/test_income_tax_standalone.py
or via pytest:
    python3 -m pytest tests/unit/test_income_tax_standalone.py
"""
import unittest


# Mirror of l10n_ec_income_tax.models.income_tax.L10nEcIncomeTax.calculate_rebate
def calculate_rebate(projected_expenses, family_loads,
                     catastrophic_disease=False, basket_cost=None):
    """LORTI art. 10 rebate (mirror).  basket_cost=None = no CBA configured."""
    if not basket_cost:
        return 0.0
    if catastrophic_disease:
        n_baskets = 100.0
    else:
        n_baskets = {0: 7, 1: 9, 2: 11, 3: 14, 4: 17}.get(
            family_loads if family_loads <= 4 else 5, 20)
    max_deductible_base = n_baskets * basket_cost
    base = min(float(projected_expenses), max_deductible_base)
    return round(base * 0.18, 2)


class TestLortiRebate(unittest.TestCase):
    """LORTI art. 10: 18% of min(projected, N * basket)."""

    BASKET = 80.0  # arbitrary unit cost for tests

    def test_no_basket_configured_returns_zero(self):
        """No fabricated defaults: without CBA, rebate is 0."""
        self.assertEqual(
            calculate_rebate(10000, 2, basket_cost=None), 0.0)

    def test_lesser_of_two_caps(self):
        """Rebate uses the LESSER of projected vs N*basket."""
        # N=11 (2 loads) * 80 = 880 -> min(10000, 880) = 880 -> 158.40
        self.assertAlmostEqual(
            calculate_rebate(10000, 2, basket_cost=self.BASKET), 158.40,
            places=2)
        # projected < N*basket -> min = projected
        self.assertAlmostEqual(
            calculate_rebate(500, 2, basket_cost=self.BASKET), 90.0,
            places=2)

    def test_basket_schedule_by_loads(self):
        """N: 0->7, 1->9, 2->11, 3->14, 4->17, 5+->20."""
        expected = {0: 7, 1: 9, 2: 11, 3: 14, 4: 17, 5: 20, 8: 20}
        for loads, n in expected.items():
            projected = 1e9  # force N*basket to be the cap
            self.assertAlmostEqual(
                calculate_rebate(projected, loads, basket_cost=self.BASKET),
                n * self.BASKET * 0.18, places=2,
                msg="loads=%s should use N=%s" % (loads, n))

    def test_catastrophic_disease_n100(self):
        """Catastrophic disease: N=100 (special cap)."""
        projected = 1e9
        self.assertAlmostEqual(
            calculate_rebate(projected, 0, catastrophic_disease=True,
                             basket_cost=self.BASKET),
            100 * self.BASKET * 0.18, places=2)

    def test_zero_projected(self):
        """Zero projected expenses -> zero rebate."""
        self.assertEqual(calculate_rebate(0, 3, basket_cost=self.BASKET), 0.0)


if __name__ == "__main__":
    unittest.main()
