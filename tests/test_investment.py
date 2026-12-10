import unittest
from scripts.investment import npv, cumulative, roi, payback, irr, tco, loan_schedule, sensitivity_npv


class InvestmentTests(unittest.TestCase):
    def test_npv(self):
        self.assertAlmostEqual(npv([-100, 60, 60], .1), -100 + 60/1.1 + 60/1.21)
        self.assertEqual(npv([-100, 60, 60], 0), 20)

    def test_cash(self):
        self.assertEqual(cumulative([-100, 40, 70], 20),
                         {"balances": [-80, -40, 30], "minimum_balance": -80, "funding_gap": 80})
        self.assertEqual(cumulative([20], -10)["funding_gap"], 10)

    def test_roi(self):
        self.assertAlmostEqual(roi([-100, 120]), .2)
        self.assertIsNone(roi([10]))

    def test_payback(self):
        self.assertAlmostEqual(payback([-100, 60, 80]), 1.5)
        self.assertIsNone(payback([-100, 20]))
        self.assertIsNone(payback([0, 20]))

    def test_irr(self):
        self.assertAlmostEqual(irr([-100, 110])["value"], .1, places=9)
        self.assertAlmostEqual(irr([-100, 90])["value"], -.1, places=9)
        self.assertIsNone(irr([-100, 230, -132])["value"])
        self.assertIsNone(irr([10, 20])["value"])

    def test_tco(self):
        result = tco([100, 20, 20], 10, .1)
        self.assertEqual(result["nominal"], 130)
        self.assertAlmostEqual(result["discounted"], 100 + 20/1.1 + 10/1.21)

    def test_loan(self):
        for r in (0, .01):
            rows = loan_schedule(1200, r, 12)
            self.assertAlmostEqual(sum(x["principal"] for x in rows), 1200)
            self.assertEqual(rows[-1]["balance"], 0)
            self.assertAlmostEqual(rows[0]["payment"], 100 if r == 0 else 1200*r/(1-(1+r)**-12))

    def test_sensitivity(self):
        result = sensitivity_npv([-100, 110], {"lower": [-100, 90]}, .1)
        self.assertAlmostEqual(result["base_npv"], 0)
        self.assertAlmostEqual(result["alternatives"]["lower"]["delta"], -20/1.1)

    def test_invalid_inputs(self):
        for value in (True, None, "1", float("inf"), float("nan")):
            with self.assertRaises(ValueError):
                npv([value], .1)
        with self.assertRaises(ValueError):
            npv([1], -1)
        with self.assertRaises(ValueError):
            loan_schedule(100, .1, True)
        with self.assertRaises(ValueError):
            sensitivity_npv([1, 2], {"short": [1]}, 0)
        with self.assertRaises(ValueError):
            tco([-1], 0, 0)
