import copy
import json
import pathlib
import unittest

from scripts.validate_return_analysis import validate
from scripts import investment
from tests.complete_fixtures import complete_return, doc_source, msg

EXAMPLE = pathlib.Path(__file__).resolve().parents[1] / "investment-return-analyzer" / "references" / "example-return.json"


def sample():
    return copy.deepcopy(json.loads(EXAMPLE.read_text(encoding="utf-8")))


def recompute(doc, rate=None):
    v = doc["flows"]["values"]
    r = doc["discount_rate"]["value"] if rate is None else rate
    res = doc["results"]
    res["npv"]["value"] = investment.npv(v, r) if r is not None else None
    res["roi"]["value"] = investment.roi(v)
    res["payback"]["value"] = investment.payback(v)
    i = investment.irr(v)
    res["irr"]["value"], res["irr"]["engine_status"] = i["value"], i["status"]


class ValidateReturn(unittest.TestCase):
    def bad(self, doc, fragment):
        errs = validate(doc)
        self.assertTrue(any(fragment in e for e in errs), f"{fragment!r} non trovato in {errs}")

    def test_example_passes(self):
        self.assertEqual(validate(sample()), [])

    def test_results_are_recomputed(self):
        for k in ("npv", "roi", "payback", "irr"):
            a = sample(); a["results"][k]["value"] = (a["results"][k]["value"] or 0) + 1
            self.bad(a, f"results.{k}.value")

    def test_flows_length_matches_horizon(self):
        a = sample(); a["context"]["horizon_periods"] = 4
        self.bad(a, "valori attesi")

    def test_unknown_flow_is_not_zero_or_null(self):
        a = sample(); a["flows"]["values"][2] = None
        self.bad(a, "un flusso ignoto non è zero")

    def test_missing_flows_block_everything(self):
        a = sample(); a["flows"] = {"values": None, "status": "MANCANTE", "source": None}
        a["results"] = None; a["outcome"] = "BLOCCATO_DA_DATI"
        self.assertEqual(validate(a), [])
        a["outcome"] = "PARZIALE"
        self.bad(a, "BLOCCATO_DA_DATI")
        a = sample(); a["flows"] = {"values": None, "status": "IPOTESI", "source": None}
        self.bad(a, "richiedono stato MANCANTE")

    def test_rate_period_must_match_flows_period(self):
        a = sample(); a["context"]["period_unit"] = "mese"; a["context"]["horizon_periods"] = 3
        self.bad(a, "nessuna conversione automatica")

    def test_no_rate_means_no_npv(self):
        a = sample(); a["discount_rate"] = {"value": None, "period": None, "basis": None, "status": "MANCANTE", "source": None}
        self.bad(a, "senza tasso di sconto il VAN è null")
        a["results"]["npv"] = {"value": None, "status": "MANCANTE"}
        self.assertEqual(validate(a), [])

    def test_partial_flows_only_in_blocked_sheet(self):
        a = sample(); a["flows"] = {"values": [-60000, None, 25000, 30000], "status": "MANCANTE", "source": None}
        a["results"] = None; a["outcome"] = "BLOCCATO_DA_DATI"
        self.assertEqual(validate(a), [])
        a["outcome"] = "PARZIALE"
        self.bad(a, "l'esito è BLOCCATO_DA_DATI")
        a = sample(); a["flows"]["values"][1] = None
        self.bad(a, "valori null interni ammessi solo")

    def test_basis_null_allowed_but_not_for_complete(self):
        a = sample(); a["discount_rate"]["basis"] = None
        self.assertEqual(validate(a), [])
        a["outcome"] = "COMPLETO"
        self.bad(a, "nominale/reale non indicato")
        a = sample(); a["discount_rate"]["basis"] = "boh"
        self.bad(a, "discount_rate.basis")

    def test_rate_must_exceed_minus_one(self):
        a = sample(); a["discount_rate"]["value"] = -1
        self.bad(a, "maggiore di -1")

    def test_result_status_not_better_than_inputs(self):
        a = sample(); a["results"]["npv"]["status"] = "VERIFICATO"
        self.bad(a, "migliore del più debole")

    def test_verified_flows_need_examined_dated_source(self):
        a = sample(); a["flows"]["status"] = "VERIFICATO"
        self.bad(a, "VERIFICATO richiede un documento esaminato")

    def test_declared_needs_source(self):
        a = sample(); a["flows"]["status"] = "DICHIARATO"
        self.bad(a, "DICHIARATO richiede un riferimento")

    def test_payback_caveat_for_later_negative_flows(self):
        a = sample(); a["flows"]["values"] = [-100, 60, 60, -30]
        a["discount_rate"]["value"] = 0.05; recompute(a)
        self.bad(a, "caveat_later_negative")
        a["results"]["payback"]["caveat_later_negative"] = True
        a["results"]["irr"]["status"] = "MANCANTE"
        self.assertEqual(validate(a), [])

    def test_irr_not_unique_is_null_with_engine_status(self):
        a = sample(); a["flows"]["values"] = [-100, 230, -132]; a["context"]["horizon_periods"] = 2
        recompute(a)
        self.assertIsNone(a["results"]["irr"]["value"])
        self.assertEqual(a["results"]["irr"]["engine_status"], "NON_UNIQUE_OR_UNDEFINED")
        a["results"]["irr"]["status"] = "MANCANTE"
        a["results"]["payback"]["caveat_later_negative"] = True
        self.assertEqual(validate(a), [])

    def test_roi_null_without_outflows(self):
        a = sample(); a["flows"]["values"] = [10, 20, 30, 40]; recompute(a)
        a["results"]["roi"]["status"] = "MANCANTE"; a["results"]["payback"]["status"] = "MANCANTE"
        a["results"]["irr"]["status"] = "MANCANTE"
        self.assertEqual(validate(a), [])

    def test_forbidden_guarantees_and_rankings(self):
        for k in ("rendimento_garantito", "ammissibile", "merito_creditizio", "ranking", "best_option"):
            a = sample(); a[k] = True
            self.bad(a, "campo non ammesso")

    def test_complete_needs_rate_and_full_perimeter(self):
        _, a = complete_return()
        self.assertEqual(validate(a), [])
        a["context"]["declarations"]["taxes"] = None
        self.bad(a, "perimetro incompleto")
        _, a = complete_return(); a["outcome"] = "PARZIALE"; a["outcome_reason"] = "prova"
        self.bad(a, "l'esito è COMPLETO")
        _, a = complete_return(); a["flows"]["status"] = "DICHIARATO"; a["flows"]["source"] = msg()
        a["results"]["roi"]["status"] = "DICHIARATO"; a["results"]["payback"]["status"] = "DICHIARATO"
        self.bad(a, "flussi DICHIARATO (per COMPLETO serve VERIFICATO)")

    def test_conflicting_flows_block_by_sources(self):
        a = sample()
        a["flows"] = {"values": None, "status": "CONFLITTO_FONTI", "source": None,
                      "conflict_sources": [doc_source("preventivo A"), doc_source("preventivo B", "2026-02-20")]}
        a["results"] = None; a["outcome"] = "BLOCCATO_DA_DATI"
        self.bad(a, "l'esito è BLOCCATO_DA_FONTI")
        a["outcome"] = "BLOCCATO_DA_FONTI"
        self.assertEqual(validate(a), [])
        a["context"]["horizon_periods"] = None; a["context"]["refs"]["horizon_periods"] = None
        self.bad(a, "l'esito è BLOCCATO_DA_DATI")

    def test_nulls_allowed_for_unknown_perimeter(self):
        a = sample(); a["context"]["perspective"] = None; a["context"]["baseline"] = None
        a["context"]["declarations"]["residual"] = None
        self.assertEqual(validate(a), [])

    def test_limits_required_and_outcome_reason(self):
        a = sample(); a["limits"] = []
        self.bad(a, "limits")
        a = sample(); a.pop("outcome_reason")
        self.bad(a, "outcome_reason")


if __name__ == "__main__":
    unittest.main()
