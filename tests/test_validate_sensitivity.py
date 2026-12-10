import copy
import json
import pathlib
import unittest

from scripts.validate_sensitivity import validate
from scripts import investment

EXAMPLE = pathlib.Path(__file__).resolve().parents[1] / "sensitivity-analyzer" / "references" / "example-sensitivity.json"


def sample():
    return copy.deepcopy(json.loads(EXAMPLE.read_text(encoding="utf-8")))


def recompute(doc):
    alts = {a["name"]: a["values"] for a in doc["alternatives"] if a["values"] is not None}
    r = investment.sensitivity_npv(doc["base_flows"]["values"], alts, doc["discount_rate"]["value"])
    doc["results"]["base_npv"]["value"] = r["base_npv"]
    for n, v in r["alternatives"].items():
        doc["results"]["alternatives"][n].update(npv=v["npv"], delta=v["delta"])


class ValidateSensitivity(unittest.TestCase):
    def bad(self, doc, fragment):
        errs = validate(doc)
        self.assertTrue(any(fragment in e for e in errs), f"{fragment!r} non trovato in {errs}")

    def test_example_passes(self):
        self.assertEqual(validate(sample()), [])

    def test_results_are_recomputed(self):
        a = sample(); a["results"]["base_npv"]["value"] += 1
        self.bad(a, "results.base_npv.value")
        for k in ("npv", "delta"):
            a = sample(); a["results"]["alternatives"]["Ricavi -10%"][k] += 1
            self.bad(a, f"[Ricavi -10%].{k}")

    def test_flows_length_matches_horizon_and_base(self):
        a = sample(); a["context"]["horizon_periods"] = 4
        self.bad(a, "valori attesi")
        a = sample(); a["alternatives"][0]["values"] = [-100000, 1, 2]; a["context"]["horizon_periods"] = None
        self.bad(a, "stesso numero di periodi")

    def test_unknown_flow_is_not_zero_or_null(self):
        a = sample(); a["base_flows"]["values"][2] = None
        self.bad(a, "un flusso ignoto non è zero")
        a = sample(); a["alternatives"][0]["values"][1] = None
        self.bad(a, "un flusso ignoto non è zero")

    def test_missing_base_or_rate_blocks_everything(self):
        a = sample(); a["base_flows"] = {"values": None, "status": "MANCANTE", "source": None}
        self.bad(a, "results null")
        a["results"] = None; a["outcome"] = "BLOCCATO_DA_DATI"
        self.assertEqual(validate(a), [])
        a["outcome"] = "PARZIALE"
        self.bad(a, "BLOCCATO_DA_DATI")
        a = sample(); a["discount_rate"] = {"value": None, "period": None, "basis": None, "status": "MANCANTE", "source": None}
        a["results"] = None; a["outcome"] = "BLOCCATO_DA_DATI"
        self.assertEqual(validate(a), [])
        a["outcome"] = "BLOCCATO_DA_FONTI"
        self.assertEqual(validate(a), [])

    def test_null_requires_mancante(self):
        a = sample(); a["base_flows"] = {"values": None, "status": "IPOTESI", "source": None}
        self.bad(a, "richiedono stato MANCANTE")

    def test_alternative_with_unknown_flows(self):
        a = sample()
        a["alternatives"][1].update(values=None, status="MANCANTE")
        n = a["alternatives"][1]["name"]
        self.bad(a, "devono essere null")
        a["results"]["alternatives"][n] = {"npv": None, "delta": None, "status": "MANCANTE"}
        self.assertEqual(validate(a), [])
        a["outcome"] = "COMPLETO"
        self.bad(a, "flussi ignoti")

    def test_rate_period_must_match_flows_period(self):
        a = sample(); a["context"]["period_unit"] = "mese"
        self.bad(a, "nessuna conversione automatica")

    def test_basis_null_allowed_but_not_for_complete(self):
        a = sample(); a["discount_rate"]["basis"] = None
        self.assertEqual(validate(a), [])
        a["outcome"] = "COMPLETO"
        self.bad(a, "nominale/reale non indicato")

    def test_vocabulary_errors_list_allowed_statuses(self):
        a = sample(); a["base_flows"]["status"] = "STIMATO"
        errs = validate(a)
        self.assertTrue(any("stati ammessi" in e and "CONFLITTO_FONTI" in e and "DECISIONE_APPROVATA" in e for e in errs), errs)
        a = sample(); a["outcome"] = "FATTO"
        self.bad(a, "BLOCCATO_DA_FONTI")

    def test_result_status_not_better_than_inputs(self):
        a = sample(); a["results"]["base_npv"]["status"] = "VERIFICATO"
        self.bad(a, "migliore del più debole")
        a = sample(); a["results"]["alternatives"]["Ricavi -10%"]["status"] = "DICHIARATO"
        self.bad(a, "migliore del più debole")

    def test_verified_and_declared_need_sources(self):
        a = sample(); a["base_flows"]["status"] = "VERIFICATO"
        self.bad(a, "VERIFICATO richiede fonte esaminata")
        a["base_flows"]["source"] = {"ref": "bilancio", "date": "2026-01", "examined": False}
        self.bad(a, "VERIFICATO richiede fonte esaminata")
        a = sample(); a["alternatives"][0]["status"] = "DICHIARATO"
        self.bad(a, "DICHIARATO richiede un riferimento")
        a["alternatives"][0]["source"] = {"ref": "email utente", "date": None, "examined": False}
        a["results"]["alternatives"]["Ricavi -10%"]["status"] = "DICHIARATO"
        a["base_flows"]["status"] = "DICHIARATO"; a["base_flows"]["source"] = {"ref": "x", "date": None, "examined": False}
        a["discount_rate"]["status"] = "DICHIARATO"; a["discount_rate"]["source"] = {"ref": "x", "date": None, "examined": False}
        a["results"]["base_npv"]["status"] = "DICHIARATO"
        self.assertEqual(validate(a), [])

    def test_forbidden_keys(self):
        for k in ("rendimento_garantito", "ammissibile", "merito_creditizio", "ranking", "best_scenario",
                  "migliore", "probabilita", "probability", "valore_atteso"):
            a = sample(); a["results"][k] = True
            self.bad(a, "campo non ammesso")

    def test_only_deterministic(self):
        a = sample(); a["analysis_type"] = "probabilistica"
        self.bad(a, "deterministica")

    def test_alternative_fields_and_duplicates(self):
        a = sample(); a["alternatives"][0]["mode"] = "mista"
        self.bad(a, "mode")
        a = sample(); a["alternatives"][0]["rationale"] = ""
        self.bad(a, "rationale")
        a = sample(); a["alternatives"][1]["name"] = a["alternatives"][0]["name"]
        self.bad(a, "duplicato")

    def test_result_for_unknown_alternative(self):
        a = sample(); a["results"]["alternatives"]["Fantasma"] = {"npv": 1.0, "delta": 1.0, "status": "IPOTESI"}
        self.bad(a, "non presente in alternatives")

    def test_complete_needs_full_perimeter_and_alternatives(self):
        a = sample(); a["outcome"] = "COMPLETO"
        a["base_flows"]["status"] = "DICHIARATO"; a["base_flows"]["source"] = {"ref": "messaggio utente 2026-03-01", "date": None, "examined": False}
        a["results"]["base_npv"]["status"] = "IPOTESI"
        self.assertEqual(validate(a), [])
        a["context"]["declarations"]["taxes"] = None
        self.bad(a, "perimetro incompleto")
        a = sample(); a["outcome"] = "COMPLETO"; a["alternatives"] = []; a["results"]["alternatives"] = {}
        self.bad(a, "assenza di alternative")

    def test_nulls_allowed_for_unknown_perimeter(self):
        a = sample(); a["context"]["perspective"] = None; a["context"]["baseline"] = None
        a["context"]["declarations"]["residual"] = None
        self.assertEqual(validate(a), [])
        a["context"]["perspective"] = "n.d."; a["context"]["baseline"] = ""
        self.bad(a, "context.baseline")

    def test_limits_required_and_outcome_reason(self):
        a = sample(); a["limits"] = []
        self.bad(a, "limits")
        a = sample(); a.pop("outcome_reason")
        self.bad(a, "outcome_reason")

    def test_complete_not_allowed_when_everything_is_hypothesis(self):
        a = sample(); a["outcome"] = "COMPLETO"
        self.bad(a, "tutti IPOTESI")
        a["outcome"] = "PARZIALE"
        self.assertEqual(validate(a), [])
        # basta un dato non IPOTESI (tasso dichiarato con riferimento) per ammettere COMPLETO
        a["outcome"] = "COMPLETO"
        a["discount_rate"]["status"] = "DICHIARATO"
        a["discount_rate"]["source"] = {"ref": "messaggio utente 2026-03-01", "date": None, "examined": False}
        for r in [a["results"]["base_npv"]] + list(a["results"]["alternatives"].values()):
            r["status"] = "IPOTESI"
        self.assertEqual(validate(a), [])

    def test_partial_alternative_flows_allowed_only_if_missing_and_not_computed(self):
        a = sample()
        n = a["alternatives"][1]["name"]
        a["alternatives"][1].update(values=[-110000, None, 40000, 50000], status="MANCANTE")
        a["results"]["alternatives"][n] = {"npv": None, "delta": None, "status": "MANCANTE"}
        self.assertEqual(validate(a), [])
        # stato diverso da MANCANTE: rifiutato
        b = copy.deepcopy(a); b["alternatives"][1]["status"] = "IPOTESI"
        self.bad(b, "null interni ammessi solo con stato MANCANTE")
        # risultato calcolato su flussi parziali: rifiutato
        b = copy.deepcopy(a); b["results"]["alternatives"][n] = {"npv": 1.0, "delta": 1.0, "status": "IPOTESI"}
        self.bad(b, "devono essere null")
        # COMPLETO incompatibile
        b = copy.deepcopy(a); b["outcome"] = "COMPLETO"
        self.bad(b, "flussi ignoti")
        # lunghezza diversa dalla base
        b = copy.deepcopy(a); b["alternatives"][1]["values"] = [-110000, None, 40000]
        self.bad(b, "stesso numero di periodi")
        # i flussi base non ammettono null interni
        b = sample(); b["base_flows"]["values"][2] = None
        self.bad(b, "un flusso ignoto non è zero")

    def test_declared_rate_in_other_period_recorded_not_applied(self):
        a = sample()
        a["context"]["period_unit"] = "mese"; a["context"]["horizon_periods"] = 3
        a["discount_rate"] = {"value": None, "period": None, "basis": None, "status": "MANCANTE",
                              "declared_rate_percent": 6, "declared_period": "anno",
                              "source": {"ref": "messaggio utente 2026-12-10", "date": "2026-12-10", "examined": False}}
        a["results"] = None; a["outcome"] = "BLOCCATO_DA_DATI"
        self.assertEqual(validate(a), [])
        # senza riferimento alla fonte: rifiutato
        b = copy.deepcopy(a); b["discount_rate"]["source"] = None
        self.bad(b, "richiede source.ref")
        # periodo uguale a quello dei flussi: va in value
        b = copy.deepcopy(a); b["discount_rate"]["declared_period"] = "mese"
        self.bad(b, "usare value")
        # non applicato: con calcoli presenti o esito non bloccato rifiutato
        b = copy.deepcopy(a); b["outcome"] = "PARZIALE"
        self.bad(b, "BLOCCATO_DA_DATI")
        # non ammesso accanto a un value
        c = sample(); c["discount_rate"]["declared_rate_percent"] = 6; c["discount_rate"]["declared_period"] = "mese"
        self.bad(c, "solo con value null")
        # stato non MANCANTE
        b = copy.deepcopy(a); b["discount_rate"]["status"] = "DICHIARATO"
        self.bad(b, "value null richiede stato MANCANTE")

    def test_recompute_helper_consistent(self):
        a = sample(); a["alternatives"][0]["values"][1] += 5000; recompute(a)
        self.assertEqual(validate(a), [])


if __name__ == "__main__":
    unittest.main()
