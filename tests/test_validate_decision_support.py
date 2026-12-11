import copy
import json
import pathlib
import unittest

from scripts.validate_decision_support import validate

EXAMPLE = pathlib.Path(__file__).resolve().parents[1] / "investment-decision-support" / "references" / "example-decision.json"
MSG = {"kind": "messaggio_utente", "ref": "messaggio dell'utente del 2026-03-01", "date": "2026-03-01", "examined": False}
DOC = {"kind": "documento", "ref": "Preventivo del fornitore A del 2026-02-20", "date": "2026-02-20", "examined": True}
DOC_B = {"kind": "documento", "ref": "Preventivo del fornitore B del 2026-02-22", "date": "2026-02-22", "examined": True}


def sample():
    return copy.deepcopy(json.loads(EXAMPLE.read_text(encoding="utf-8")))


def ev(doc, eid):
    return next(e for e in doc["evidence"] if e["id"] == eid)


def complete():
    """Due criteri dichiarati e tre alternative, ogni coppia con evidenza solida; nessuna lacuna."""
    d = sample()
    d["criteria"] = d["criteria"][:2]
    ev(d, "E3").update(value=70000, unit="EUR", status="DICHIARATO", source=copy.deepcopy(MSG))
    ev(d, "E6").update(text="Vendita senza recesso, da condizioni del fornitore", status="VERIFICATO", source=copy.deepcopy(DOC))
    d["gaps"] = []
    d["questions"] = []
    d["outcome"] = "COMPLETO"
    d["outcome_reason"] = None
    d["results"] = {"coverage": [
        {"alternative_id": a, "covered_criteria": ["C1", "C2"], "uncovered_criteria": []} for a in ("A1", "A2", "A3")],
        "units_mismatch": [], "partial": False}
    return d


class ValidateDecisionSupport(unittest.TestCase):
    def bad(self, doc, fragment):
        errs = validate(doc)
        self.assertTrue(any(fragment in e for e in errs), f"{fragment!r} non trovato in {errs}")

    def test_example_and_complete_pass(self):
        self.assertEqual(validate(sample()), [])
        self.assertEqual(validate(complete()), [])

    def test_decision_only_declared_by_user_with_reference(self):
        a = sample(); a["decision"] = {"status": "PROPOSTA", "chosen_alternative_id": "A2", "source": None}
        self.bad(a, "solo DECISIONE_APPROVATA")
        a = sample(); a["decision"] = {"status": "DECISIONE_APPROVATA", "chosen_alternative_id": "A2", "source": None}
        self.bad(a, "richiede un riferimento")
        a = sample(); a["decision"] = {"status": "DECISIONE_APPROVATA", "chosen_alternative_id": "A2", "source": dict(MSG, date=None)}
        self.bad(a, "riferimento datato")
        a = sample(); a["decision"] = {"status": "DECISIONE_APPROVATA", "chosen_alternative_id": "A9", "source": copy.deepcopy(MSG)}
        self.bad(a, "chosen_alternative_id")
        a = sample(); a["decision"] = {"status": "MANCANTE", "chosen_alternative_id": "A2", "source": None}
        self.bad(a, "nessuna scelta senza dichiarazione")
        a = sample(); a["decision"] = {"status": "DECISIONE_APPROVATA", "chosen_alternative_id": "A2", "source": copy.deepcopy(MSG)}
        self.assertEqual(validate(a), [])

    def test_criteria_weights_and_thresholds_only_if_declared(self):
        a = sample(); a["criteria"][2]["weight"] = 2
        self.bad(a, "non si impongono")
        a = sample(); a["criteria"][2]["threshold"] = {"value": 5, "unit": "anni", "direction": "massimo"}
        self.bad(a, "non si impongono")
        a = sample(); a["criteria"][1]["weight"] = 2
        self.assertEqual(validate(a), [])
        a = sample(); a["criteria"][1]["weight"] = -1
        self.bad(a, "weight")
        a = sample(); a["criteria"][0]["threshold"]["unit"] = None
        self.bad(a, "threshold.unit")
        a = sample(); a["criteria"][0]["source"] = None
        self.bad(a, "richiede un riferimento")
        a = sample(); a["criteria"][0]["status"] = "VERIFICATO"
        self.bad(a, "un criterio è DICHIARATO")

    def test_figures_not_in_descriptive_fields(self):
        a = sample(); a["criteria"][0]["description"] = "Esborso massimo di 80000 EUR"
        self.bad(a, "cifre e soglie")
        a = sample(); a["criteria"][0]["description"] = "Esborso iniziale (breve)"
        self.assertEqual(validate(a), [])

    def test_unknown_data_null_never_placeholder_or_invented(self):
        a = sample(); ev(a, "E3")["value"] = 0
        self.bad(a, "value e text sono null")
        a = sample(); ev(a, "E3").update(status="DICHIARATO", source=copy.deepcopy(MSG))
        self.bad(a, "richiede un valore o un testo")
        a = sample(); ev(a, "E5")["text"] = "n.d."
        self.bad(a, "segnaposto")
        a = sample(); ev(a, "E5")["text"] = "Recesso anticipato, condizioni da definire con il locatore"
        self.assertEqual(validate(a), [])
        a = sample(); a["context"]["perspective"] = "TBD"
        self.bad(a, "segnaposto")
        a = sample(); a["gaps"][0]["description"] = "da definire"
        self.bad(a, "segnaposto")

    def test_verified_needs_examined_dated_document(self):
        a = sample(); ev(a, "E2")["source"] = dict(DOC, examined=False)
        self.bad(a, "VERIFICATO richiede un documento esaminato e datato")
        a = sample(); ev(a, "E2")["source"] = dict(DOC, date=None)
        self.bad(a, "VERIFICATO richiede un documento esaminato e datato")
        a = sample(); ev(a, "E2")["source"] = copy.deepcopy(MSG)
        self.bad(a, "VERIFICATO richiede un documento esaminato e datato")
        a = sample(); ev(a, "E5")["source"] = None
        self.bad(a, "richiede un riferimento")
        a = sample(); ev(a, "E5")["source"] = dict(MSG, examined=True)
        self.bad(a, "non è un documento esaminato")

    def test_conflict_needs_two_distinct_examined_documents(self):
        a = sample(); e = ev(a, "E3"); e.update(status="CONFLITTO_FONTI", value=None)
        self.bad(a, "almeno due fonti documentali distinte")
        e["conflict_sources"] = [copy.deepcopy(DOC), copy.deepcopy(DOC)]
        self.bad(a, "almeno due fonti documentali distinte")
        e["conflict_sources"] = [copy.deepcopy(DOC), dict(DOC_B, examined=False)]
        self.bad(a, "almeno due fonti documentali distinte")
        e["conflict_sources"] = [copy.deepcopy(DOC), copy.deepcopy(DOC_B)]
        self.assertEqual(validate(a), [])
        a = sample(); ev(a, "E2")["conflict_sources"] = [copy.deepcopy(DOC), copy.deepcopy(DOC_B)]
        self.bad(a, "ammesso solo con stato CONFLITTO_FONTI")

    def test_references_must_exist(self):
        a = sample(); ev(a, "E2")["criterion_id"] = "C9"
        self.bad(a, "criterio 'C9' non presente")
        a = sample(); ev(a, "E2")["alternative_id"] = "A9"
        self.bad(a, "alternativa 'A9' non presente")
        a = sample(); a["gaps"][0]["evidence_id"] = "E99"
        self.bad(a, "evidenza 'E99' non presente")
        a = sample(); a["alternatives"][1]["id"] = "A1"
        self.bad(a, "identificativo duplicato")
        a = sample(); a["alternatives"][1]["kind"] = "baseline"
        self.bad(a, "al massimo una baseline")

    def test_gaps_required_for_unresolved_and_uncovered(self):
        a = sample(); a["gaps"] = [g for g in a["gaps"] if g["id"] != "G1"]
        self.bad(a, "serve una lacuna con evidence_id 'E3'")
        a = sample(); ev(a, "E5").update(status="DICHIARATO", text="Recesso", source=copy.deepcopy(MSG))
        a["evidence"] = [e for e in a["evidence"] if e["id"] != "E6"]
        a["gaps"] = [g for g in a["gaps"] if g["id"] != "G2"]
        self.bad(a, "senza evidenza solida")
        a["gaps"].append({"id": "G9", "evidence_id": None, "alternative_id": "A2", "criterion_id": "C2",
                          "description": "Manca l'evidenza sulla flessibilità dell'acquisto", "source_category": None})
        self.assertEqual(validate(a), [])
        a = sample(); a["questions"] = []
        self.bad(a, "serve almeno una domanda")

    def test_coverage_recomputed(self):
        a = sample(); a["results"]["coverage"][1]["covered_criteria"] = ["C1", "C2"]; a["results"]["coverage"][1]["uncovered_criteria"] = []
        self.bad(a, "results.coverage")
        a = sample(); a["results"]["coverage"].reverse()
        self.bad(a, "results.coverage")
        a = sample(); a["results"]["partial"] = False
        self.bad(a, "results.partial")
        a = sample(); a["evidence"][1]["unit"] = "USD"
        self.bad(a, "results.units_mismatch")
        a["results"]["units_mismatch"] = []
        self.bad(a, "results.units_mismatch")

    def test_units_mismatch_is_flagged_not_converted(self):
        a = complete(); ev(a, "E2")["unit"] = "USD"
        a["results"]["units_mismatch"] = ["C1"]; a["results"]["partial"] = True
        self.assertEqual(validate(a), ["outcome COMPLETO incompatibile con copertura incompleta, evidenze MANCANTE o non risolte, criteri non dichiarati o unità diverse"])

    def test_outcome_rules(self):
        a = sample(); a["outcome_reason"] = None
        self.bad(a, "motivo richiesto")
        a = sample(); a["outcome"] = "FINITO"
        self.bad(a, "esiti ammessi")
        a = sample(); a["outcome"] = "COMPLETO"
        self.bad(a, "COMPLETO incompatibile")
        a = sample(); a["alternatives"] = a["alternatives"][:1]; a["evidence"] = []; a["gaps"] = []; a["results"] = None
        self.bad(a, "l'esito è BLOCCATO_DA_DATI")
        a["outcome"] = "BLOCCATO_DA_DATI"
        self.assertEqual(validate(a), [])
        a["outcome"] = "BLOCCATO_DA_FONTI"
        self.bad(a, "BLOCCATO_DA_DATI")
        a = sample(); a["criteria"] = []; a["evidence"] = []; a["gaps"] = []; a["results"] = None; a["outcome"] = "BLOCCATO_DA_DATI"
        self.assertEqual(validate(a), [])
        a = sample(); a["outcome"] = "BLOCCATO_DA_DATI"
        self.bad(a, "ci sono evidenze solide")

    def test_blocked_by_sources(self):
        a = sample(); a["results"] = None; a["outcome"] = "BLOCCATO_DA_FONTI"
        a["evidence"] = [e for e in a["evidence"] if e["id"] in ("E3", "E6")]
        a["gaps"] = [g for g in a["gaps"] if g["id"] in ("G1", "G2")]
        self.bad(a, "richiede un'evidenza CONFLITTO_FONTI")
        a["evidence"][0].update(status="CONFLITTO_FONTI", value=None, conflict_sources=[copy.deepcopy(DOC), copy.deepcopy(DOC_B)])
        a["gaps"][0]["description"] = "Due preventivi indicano importi diversi"
        self.assertEqual(validate(a), [])
        a["outcome"] = "BLOCCATO_DA_DATI"
        self.assertEqual(validate(a), [])

    def test_complete_conditions(self):
        a = complete(); a["gaps"] = [{"id": "G1", "evidence_id": None, "alternative_id": None, "criterion_id": None, "description": "Dato accessorio da raccogliere", "source_category": None}]
        self.bad(a, "lacune aperte")
        a = complete(); a["questions"] = []
        self.assertEqual(validate(a), [])
        a = complete(); a["criteria"].append(copy.deepcopy(sample()["criteria"][2]))
        self.bad(a, "COMPLETO incompatibile")
        a = complete(); ev(a, "E3")["source"] = dict(DOC, examined=False); ev(a, "E3")["status"] = "DICHIARATO"
        self.bad(a, "documenti citati e non esaminati")
        a = complete(); a["context"]["baseline"] = None
        self.bad(a, "perimetro incompleto")
        a = complete(); a["limits"] = []
        self.bad(a, "limits")
        a = complete(); ev(a, "E3").update(status="IPOTESI", source=None)
        self.bad(a, "COMPLETO incompatibile")
        a = complete(); ev(a, "E3")["status"] = "MANCANTE"; ev(a, "E3")["value"] = None
        self.bad(a, "COMPLETO incompatibile")

    def test_no_recommendation_ranking_score_or_merit(self):
        for key in ("recommendation", "ranking", "punteggio", "score", "weighted_score", "migliore", "raccomandazione",
                    "decisione_consigliata", "parere", "ammissibile", "merito_creditizio", "garanzia"):
            a = sample(); a["results"][key] = "A2"
            self.bad(a, "campo non ammesso")
        a = sample(); a["alternatives"][1]["note"] = "È la soluzione più conveniente"
        self.bad(a, "nessuna conclusione di merito")
        a = sample(); a["alternatives"][1]["description"] = "Acquisto, opzione migliore"
        self.bad(a, "nessuna conclusione di merito")
        a = sample(); a["questions"][0] = "Ti consiglio l'acquisto: confermi?"
        self.bad(a, "nessuna conclusione di merito")
        a = sample(); a["outcome_reason"] = "Meglio il noleggio"
        self.bad(a, "nessuna conclusione di merito")
        a = sample(); a["limits"].append("Nessuna raccomandazione di scelta e nessuna garanzia")
        self.assertEqual(validate(a), [])

    def test_vocabulary_and_enums(self):
        a = sample(); ev(a, "E2")["status"] = "CONFERMATO"
        self.bad(a, "stati ammessi")
        a = sample(); a["analysis_type"] = "altro"
        self.bad(a, "scheda_supporto_decisione")
        a = sample(); a["alternatives"][0]["kind"] = "migliore"
        self.bad(a, ".kind")
        a = sample(); a["context"]["as_of"] = "ieri"
        self.bad(a, "as_of")


if __name__ == "__main__":
    unittest.main()
