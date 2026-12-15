import copy
import json
import pathlib
import unittest

from scripts.validate_scenario_design import validate
from tests.complete_fixtures import complete_scenarios

EXAMPLE = pathlib.Path(__file__).resolve().parents[1] / "investment-scenario-designer" / "references" / "example-scenarios.json"
MSG = {"kind": "messaggio_utente", "ref": "messaggio dell'utente del 2026-03-01", "date": "2026-03-01", "examined": False}
DOC = {"kind": "documento", "ref": "Preventivo del fornitore A del 2026-02-20", "date": "2026-02-20", "examined": True}
DOC_B = {"kind": "documento", "ref": "Preventivo del fornitore B del 2026-02-22", "date": "2026-02-22", "examined": True}


def sample():
    return copy.deepcopy(json.loads(EXAMPLE.read_text(encoding="utf-8")))


def asm(doc, aid):
    return next(x for x in doc["assumptions"] if x["id"] == aid)


def refresh(d):
    """Ricalcola results come il validatore, per costruire casi ammessi."""
    by = []
    for s in d["scenarios"]:
        mine = [x for x in d["assumptions"] if x["scenario_id"] == s["id"]]
        op = [x["id"] for x in mine if x["status"] in ("MANCANTE", "DA_CONFERMARE", "CONFLITTO_FONTI", "NON_VERIFICABILE", "PROPOSTA")
              or (x["kind"] in ("prezzo", "costo", "beneficio", "investimento", "contributo") and x["value"] is not None
                  and x["unit"] != d["context"]["currency"])]
        by.append({"scenario_id": s["id"], "assumption_ids": [x["id"] for x in mine], "open_ids": op,
                   "hypothesis_ids": [x["id"] for x in mine if x["status"] == "IPOTESI"], "ready": bool(mine) and not op})
    d["results"]["by_scenario"] = by
    d["results"]["partial"] = any(not e["ready"] for e in by)
    return d


def complete():
    """Baseline e alternative con importi da documenti esaminati e volumi dichiarati (tests/complete_fixtures)."""
    return refresh(complete_scenarios()[1])


class ValidateScenarioDesign(unittest.TestCase):
    def bad(self, doc, fragment):
        errs = validate(doc)
        self.assertTrue(any(fragment in e for e in errs), f"{fragment!r} non trovato in {errs}")

    def test_example_and_complete_pass(self):
        self.assertEqual(validate(sample()), [])
        self.assertEqual(validate(complete()), [])

    def test_no_invented_values_every_value_has_source(self):
        a = sample(); asm(a, "H1")["source"] = None
        self.bad(a, "ogni valore ha una fonte")
        a = sample(); asm(a, "H4")["source"] = None
        self.bad(a, "ogni valore ha una fonte")
        a = sample(); asm(a, "H5").update(value=5000, status="DICHIARATO", source=None)
        self.bad(a, "richiede un riferimento")
        a = sample(); asm(a, "H5")["value"] = 5000
        self.bad(a, "con un valore presente lo stato non può essere MANCANTE")

    def test_agent_may_propose_only_without_value(self):
        a = sample(); asm(a, "H5").update(status="PROPOSTA")
        a["results"]["by_scenario"][1]["open_ids"] = ["H5", "H6"]
        self.assertEqual(validate(a), [])
        a = sample(); asm(a, "H5").update(status="PROPOSTA", value=5000, source=copy.deepcopy(MSG))
        self.bad(a, "PROPOSTA solo con value null")

    def test_unknown_is_null_never_placeholder_or_zero(self):
        a = sample(); asm(a, "H5").update(value=0)
        self.bad(a, "con un valore presente")
        a = sample(); asm(a, "H4").update(value=0, status="IPOTESI")
        self.bad(a, "zero ammesso solo se dichiarato")
        a = sample(); asm(a, "H1").update(value=0, status="DICHIARATO")
        self.assertEqual(validate(a), [])
        a = sample(); asm(a, "H5")["value"] = "da definire"
        self.bad(a, "numero finito")
        a = sample(); asm(a, "H4").update(status="DICHIARATO", value=None)
        self.bad(a, "valore null richiede stato")
        a = sample(); a["scenarios"][1]["description"] = "n.d."
        self.bad(a, "segnaposto")
        a = sample(); a["scenarios"][1]["description"] = "Acquisto, dettagli da definire con il fornitore"
        self.assertEqual(validate(a), [])
        a = sample(); a["context"]["objective"] = "TBD"
        self.bad(a, "segnaposto")
        a = sample(); asm(a, "H1")["value"] = -3
        self.bad(a, "numero >= 0")

    def test_period_is_never_free_text(self):
        a = sample(); asm(a, "H2")["period"] = "primo anno"
        self.bad(a, "mai testo libero")
        a = sample(); asm(a, "H2")["period"] = "2027-03"
        self.assertEqual(validate(a), [])
        a = sample(); asm(a, "H2")["period"] = "2027"
        self.assertEqual(validate(a), [])
        a = sample(); asm(a, "H2")["period"] = 9
        self.bad(a, "oltre l'orizzonte")
        a = sample(); asm(a, "H2")["period"] = -1
        self.bad(a, "mai testo libero")

    def test_currency_not_converted(self):
        a = sample(); asm(a, "H3")["unit"] = "USD"
        self.bad(a, "results.by_scenario")
        a = refresh(a)
        self.assertEqual(validate(a), [])  # registrato ma aperto: non si converte
        self.assertIn("H3", a["results"]["by_scenario"][1]["open_ids"])
        a = complete(); asm(a, "H3")["unit"] = "USD"; refresh(a)
        self.bad(a, "valuta diversa")
        a = complete(); a["context"]["currency"] = None; refresh(a)
        self.bad(a, "valuta diversa")

    def test_no_public_contribution_assumed_and_baseline_has_no_intervention(self):
        a = sample(); asm(a, "H6").update(value=30000, status="IPOTESI", source=copy.deepcopy(MSG))
        self.bad(a, "non si assume")
        a = sample(); asm(a, "H6").update(value=30000, status="DICHIARATO", source=copy.deepcopy(MSG)); refresh(a)
        self.assertEqual(validate(a), [])
        a = sample(); asm(a, "H3")["scenario_id"] = "S0"
        self.bad(a, "nessun investimento nella baseline")
        a = sample(); asm(a, "H6")["scenario_id"] = "S0"
        self.bad(a, "nessun contributo nella baseline")
        a = sample(); a["scenarios"][1]["kind"] = "baseline"
        self.bad(a, "al massimo una baseline")

    def test_verified_needs_examined_dated_document(self):
        a = sample(); asm(a, "H3")["source"] = dict(DOC, examined=False)
        self.bad(a, "VERIFICATO richiede un documento esaminato e datato")
        a = sample(); asm(a, "H3")["source"] = dict(DOC, date=None)
        self.bad(a, "VERIFICATO richiede un documento esaminato e datato")
        a = sample(); asm(a, "H3")["source"] = copy.deepcopy(MSG)
        self.bad(a, "VERIFICATO richiede un documento esaminato e datato")
        a = sample(); asm(a, "H1")["source"] = dict(MSG, examined=True)
        self.bad(a, "non è un documento esaminato")

    def test_conflict_needs_two_distinct_examined_documents(self):
        a = sample(); x = asm(a, "H7"); x["status"] = "CONFLITTO_FONTI"
        self.bad(a, "almeno due fonti documentali distinte")
        x["conflict_sources"] = [copy.deepcopy(DOC), copy.deepcopy(DOC)]
        self.bad(a, "almeno due fonti documentali distinte")
        x["conflict_sources"] = [copy.deepcopy(DOC), dict(DOC_B, examined=False)]
        self.bad(a, "almeno due fonti documentali distinte")
        x["conflict_sources"] = [copy.deepcopy(DOC), copy.deepcopy(DOC_B)]
        self.assertEqual(validate(a), [])
        a = sample(); asm(a, "H1")["conflict_sources"] = [copy.deepcopy(DOC), copy.deepcopy(DOC_B)]
        self.bad(a, "ammesso solo con stato CONFLITTO_FONTI")

    def test_no_probability_forecast_or_merit(self):
        for key in ("probability", "probabilita", "forecast", "previsione", "expected_value", "valore_atteso", "best_case", "caso_peggiore",
                    "ranking", "migliore", "raccomandazione", "parere", "garanzia", "ammissibile"):
            a = sample(); a["results"][key] = 1
            self.bad(a, "campo non ammesso")
        a = sample(); a["scenarios"][1]["description"] = "Scenario più probabile: acquisto"
        self.bad(a, "nessuna probabilità")
        a = sample(); asm(a, "H4")["note"] = "Previsione di crescita del volume"
        self.bad(a, "nessuna probabilità")
        a = sample(); a["scenarios"][2]["description"] = "Caso migliore: noleggio"
        self.bad(a, "nessuna")
        a = sample(); a["scenarios"][2]["note"] = "Scenario ottimistico"
        self.bad(a, "nessuna probabilità")
        a = sample(); a["questions"][0] = "Ti consiglio il noleggio: confermi?"
        self.bad(a, "nessuna conclusione di merito")
        a = sample(); a["limits"].append("Nessuna probabilità, nessuna previsione, nessun parere")
        self.assertEqual(validate(a), [])
        a = sample(); asm(a, "H2")["note"] = "Contributo previsto dal bando, in attesa di atto"
        self.assertEqual(validate(a), [])

    def test_figures_not_in_descriptive_fields(self):
        a = sample(); asm(a, "H3")["name"] = "Esborso di 95000 euro"
        self.bad(a, "cifre e soglie")

    def test_references_must_exist(self):
        a = sample(); asm(a, "H1")["scenario_id"] = "S9"
        self.bad(a, "scenario 'S9' non presente")
        a = sample(); a["assumptions"][1]["id"] = "H1"
        self.bad(a, "identificativo duplicato")
        a = sample(); a["scenarios"][1]["id"] = "S0"
        self.bad(a, "identificativo duplicato")

    def test_results_recomputed(self):
        a = sample(); a["results"]["by_scenario"][0]["ready"] = False
        self.bad(a, "results.by_scenario")
        a = sample(); a["results"]["by_scenario"].reverse()
        self.bad(a, "results.by_scenario")
        a = sample(); a["results"]["baseline_id"] = "S1"
        self.bad(a, "results.baseline_id")
        a = sample(); a["results"]["partial"] = False
        self.bad(a, "results.partial")

    def test_outcome_rules(self):
        a = sample(); a["outcome_reason"] = None
        self.bad(a, "motivo reale richiesto")
        a = sample(); a["outcome"] = "FINITO"
        self.bad(a, "esiti ammessi")
        a = sample(); a["outcome"] = "COMPLETO"
        self.bad(a, "COMPLETO incompatibile")
        a = sample(); a["scenarios"] = []; a["assumptions"] = []; a["results"] = None
        self.bad(a, "l'esito è BLOCCATO_DA_DATI")
        a["outcome"] = "BLOCCATO_DA_DATI"
        self.assertEqual(validate(a), [])
        a["outcome"] = "BLOCCATO_DA_FONTI"
        self.bad(a, "BLOCCATO_DA_DATI")
        a = sample(); a["outcome"] = "BLOCCATO_DA_DATI"
        self.bad(a, "l'esito è PARZIALE")
        a = sample(); a["questions"] = []
        self.bad(a, "serve almeno una domanda")

    def test_blocked_by_sources(self):
        a = sample(); a["results"] = None; a["outcome"] = "BLOCCATO_DA_FONTI"
        for x in a["assumptions"]:
            x.update(value=None, status="MANCANTE", source=None)
        self.bad(a, "l'esito è BLOCCATO_DA_DATI")
        asm(a, "H7").update(status="CONFLITTO_FONTI", conflict_sources=[copy.deepcopy(DOC), copy.deepcopy(DOC_B)])
        self.assertEqual(validate(a), [])
        a["results"] = {"by_scenario": [], "baseline_id": "S0", "partial": True}
        self.bad(a, "results: senza scenari e ipotesi con valore")

    def test_complete_conditions(self):
        a = complete(); asm(a, "H4").update(status="IPOTESI"); refresh(a)
        self.bad(a, "ipotesi H4 IPOTESI")
        # importo essenziale scritto in chat: dato di fatto non verificato
        a = complete(); asm(a, "H2").update(status="DICHIARATO", source=copy.deepcopy(MSG)); refresh(a)
        self.bad(a, "ipotesi H2 DICHIARATO (per COMPLETO serve VERIFICATO)")
        a = complete(); asm(a, "H4").update(status="IPOTESI", essential=False); refresh(a)
        self.assertEqual(validate(a), [])
        a = complete(); a["scenarios"] = a["scenarios"][:1]; a["assumptions"] = [x for x in a["assumptions"] if x["scenario_id"] == "S0"]; refresh(a)
        self.bad(a, "una baseline e almeno un'alternativa")
        a = complete(); a["scenarios"][0]["kind"] = "alternativa"; a["results"]["baseline_id"] = None
        a["assumptions"] = [x for x in a["assumptions"] if x["kind"] not in ("investimento", "contributo") or x["scenario_id"] != "S0"]
        self.bad(a, "una baseline e almeno un'alternativa")
        a = complete(); asm(a, "H7").update(value=None, status="MANCANTE", source=None); refresh(a)
        self.bad(a, "COMPLETO incompatibile")
        a = complete(); a["assumptions"] = [x for x in a["assumptions"] if x["scenario_id"] != "S2"]; refresh(a)
        self.bad(a, "COMPLETO incompatibile")
        a = complete(); asm(a, "H7")["source"] = dict(DOC, examined=False); asm(a, "H7")["status"] = "DICHIARATO"
        self.bad(a, "documenti citati e non esaminati")
        a = complete(); a["context"]["period_unit"] = None
        self.bad(a, "perimetro incompleto")
        a = complete(); a["context"]["declarations"]["taxes"] = None
        self.bad(a, "perimetro incompleto")
        a = complete(); a["limits"] = []
        self.bad(a, "limits")
        a = complete(); a["constraints"][0].update(status="MANCANTE", source=None); refresh(a)
        self.bad(a, "COMPLETO incompatibile")

    def test_vocabulary_and_enums(self):
        a = sample(); asm(a, "H1")["status"] = "CONFERMATO"
        self.bad(a, "stati ammessi")
        a = sample(); asm(a, "H1")["kind"] = "ricavo"
        self.bad(a, ".kind")
        a = sample(); a["analysis_type"] = "altro"
        self.bad(a, "scheda_scenari")
        a = sample(); a["context"]["period_unit"] = "annuo"
        self.bad(a, "period_unit")
        a = sample(); asm(a, "H1")["essential"] = "sì"
        self.bad(a, "essential")
        a = sample(); a["constraints"][0]["source"] = None
        self.bad(a, "richiede un riferimento")


if __name__ == "__main__":
    unittest.main()
