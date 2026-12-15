import unittest
import json
import pathlib
import subprocess
import sys

from scripts.investment import (npv, cumulative, roi, payback, irr, tco, loan_schedule, sensitivity_npv, sum_nominal,
                                net_by_period, loan_summary, coverage, readiness, scale_flows, component_flows)

ROOT = pathlib.Path(__file__).resolve().parents[1]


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

    def test_sum_nominal(self):
        self.assertEqual(sum_nominal([50000, 5000, 2000]), 57000)
        self.assertAlmostEqual(sum_nominal([0.1] * 10), 1.0)
        self.assertIsNone(sum_nominal([]))  # nessuna voce: None, mai 0
        for bad in ([None], ["1"], [float("nan")], None):
            with self.assertRaises(ValueError):
                sum_nominal(bad)

    def test_net_by_period(self):
        rows = net_by_period([{"period": 0, "amount": -50000}, {"period": 1, "amount": 30000},
                              {"period": 1, "amount": -10000}], 2)
        self.assertEqual(rows, [{"period": 0, "net": -50000}, {"period": 1, "net": 20000}, {"period": 2, "net": None}])
        with self.assertRaises(ValueError):
            net_by_period([{"period": 3, "amount": 1}], 2)
        with self.assertRaises(ValueError):
            net_by_period([{"period": 0, "amount": None}], 2)

    def test_loan_summary(self):
        rows = loan_schedule(100000, .06, 5)
        s = loan_summary(100000, .06, 5)
        self.assertEqual(s["installment"], rows[0]["payment"])
        self.assertAlmostEqual(s["total_interest"], sum(r["interest"] for r in rows))
        self.assertAlmostEqual(s["total_payments"], 100000 + s["total_interest"])

    def test_coverage(self):
        ev = [{"alternative_id": "A1", "criterion_id": "K1", "status": "VERIFICATO", "value": 10, "unit": "EUR"},
              {"alternative_id": "A2", "criterion_id": "K1", "status": "IPOTESI", "value": 12, "unit": "USD"},
              {"alternative_id": "A2", "criterion_id": "K2", "status": "NON_APPLICABILE", "value": None, "text": None}]
        res = coverage(["A1", "A2"], ["K1", "K2"], ev)
        self.assertEqual(res["coverage"], [
            {"alternative_id": "A1", "covered_criteria": ["K1"], "uncovered_criteria": ["K2"]},
            {"alternative_id": "A2", "covered_criteria": ["K2"], "uncovered_criteria": ["K1"]}])
        self.assertEqual(res["units_mismatch"], ["K1"])

    def test_readiness(self):
        sc = [{"id": "S0", "kind": "baseline"}, {"id": "S1", "kind": "alternativa"}]
        asm = [{"id": "H1", "scenario_id": "S0", "kind": "volume", "value": 10, "unit": "pezzi", "status": "DICHIARATO"},
               {"id": "H2", "scenario_id": "S1", "kind": "costo", "value": 5, "unit": "USD", "status": "IPOTESI"}]
        res = readiness(sc, asm, "EUR")
        self.assertEqual(res["baseline_id"], "S0")
        self.assertTrue(res["by_scenario"][0]["ready"])
        self.assertEqual(res["by_scenario"][1]["open_ids"], ["H2"])  # valuta diversa: aperta
        self.assertEqual(res["by_scenario"][1]["hypothesis_ids"], ["H2"])

    def test_scale_and_component_flows(self):
        self.assertEqual(scale_flows([-100000, 30000, 40000, 50000], [1, .9, .9, .9]), [-100000, 27000, 36000, 45000])
        with self.assertRaises(ValueError):
            scale_flows([1, 2], [1])
        comp = {"investimento": [-100000, 0, 0], "ricavi": [0, 50000, 60000], "costi": [0, -20000, -20000]}
        self.assertEqual(component_flows(comp, {}), [-100000, 30000, 40000])
        self.assertEqual(component_flows(comp, {"ricavi": .9}), [-100000, 25000, 34000])
        with self.assertRaises(ValueError):
            component_flows(comp, {"prezzo": .9})
        with self.assertRaises(ValueError):
            component_flows({"a": [1, 2], "b": [1]}, {})

    def test_cli_new_operations(self):
        req = {"operation": "sum_nominal", "inputs": {"values": [1, 2]}}
        path = ROOT / "tests" / "_tmp_cli.json"
        path.write_text(json.dumps(req), encoding="utf-8")
        try:
            out = subprocess.run([sys.executable, "-I", str(ROOT / "scripts" / "investment.py"), str(path)],
                                 capture_output=True, text=True, check=True).stdout
        finally:
            path.unlink()
        self.assertEqual(json.loads(out)["result"], 3)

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
