import copy
import json
import math
import pathlib
import unittest

from scripts.validate_financing import validate
from scripts import investment

EXAMPLE = pathlib.Path(__file__).resolve().parents[1] / "financing-scenario-comparator" / "references" / "example-financing.json"
DOC_SRC = {"kind": "documento", "ref": "Offerta della banca A del 2026-02-10", "date": "2026-02-10", "examined": True}
DOC_SRC_B = {"kind": "documento", "ref": "Offerta della banca B del 2026-02-12", "date": "2026-02-12", "examined": True}
MSG_SRC = {"kind": "messaggio_utente", "ref": "messaggio dell'utente del 2026-03-01", "date": "2026-03-01", "examined": False}


def sample():
    return copy.deepcopy(json.loads(EXAMPLE.read_text(encoding="utf-8")))


def scn(doc, sid):
    return next(s for s in doc["scenarios"] if s["id"] == sid)


def term(v, u, st, src=None, note=None):
    return {"value": v, "unit": u, "status": st, "source": src, "note": note}


def complete():
    """Due scenari (credito e leasing) con tutte le condizioni dichiarate o verificate e perimetro pieno."""
    d = sample()
    d["scenarios"] = [scn(d, "S2"), scn(d, "S3")]
    b, c = d["scenarios"]
    b["note"] = None
    b["terms"] = {"principal": term(100000, "EUR", "VERIFICATO", copy.deepcopy(DOC_SRC)),
                  "periodic_rate": term(0.06, "anno", "VERIFICATO", copy.deepcopy(DOC_SRC)),
                  "periods": term(5, "anno", "VERIFICATO", copy.deepcopy(DOC_SRC)),
                  "upfront_fee": term(0, "EUR", "DICHIARATO", copy.deepcopy(MSG_SRC)),
                  "collateral": term("fideiussione dei soci", None, "DICHIARATO", copy.deepcopy(MSG_SRC))}
    d["context"]["declarations"]["contributions"] = "nessun contributo previsto"
    rb = investment.loan_schedule(100000, 0.06, 5)
    d["outcome"] = "COMPLETO"
    d["outcome_reason"] = None
    d["results"] = {"by_scenario": [
        {"scenario_id": "S2", "method": "loan_schedule", "installment": rb[0]["payment"],
         "total_interest": math.fsum(r["interest"] for r in rb), "total_nominal_outflows": math.fsum(r["payment"] for r in rb),
         "status": "DICHIARATO"},
        {"scenario_id": "S3", "method": "pagamenti_espliciti", "installment": 22000, "total_interest": None,
         "total_nominal_outflows": 125000, "status": "DICHIARATO"}],
        "not_computed_ids": [], "comparable_horizon": True, "partial": False}
    return d


class ValidateFinancing(unittest.TestCase):
    def bad(self, doc, fragment):
        errs = validate(doc)
        self.assertTrue(any(fragment in e for e in errs), f"{fragment!r} non trovato in {errs}")

    def test_example_passes(self):
        self.assertEqual(validate(sample()), [])

    def test_complete_sample_passes(self):
        self.assertEqual(validate(complete()), [])

    def test_results_are_recomputed_with_engine(self):
        a = sample(); a["results"]["by_scenario"][1]["installment"] += 1
        self.bad(a, "results.by_scenario[S2].installment")
        a = sample(); a["results"]["by_scenario"][1]["total_interest"] += 1
        self.bad(a, "total_interest")
        a = sample(); a["results"]["by_scenario"][2]["total_nominal_outflows"] += 1
        self.bad(a, "total_nominal_outflows")
        a = sample(); a["results"]["by_scenario"][0]["total_nominal_outflows"] = 99999
        self.bad(a, "total_nominal_outflows")
        a = sample(); a["results"]["partial"] = False
        self.bad(a, "results.partial")
        a = sample(); a["results"]["by_scenario"][1]["total_nominal_outflows"] = 120000
        self.bad(a, "non calcolabile dalle condizioni note")  # commissioni MANCANTI: il totale resta null

    def test_unknown_terms_are_null_never_invented(self):
        a = sample(); scn(a, "S2")["terms"]["periodic_rate"].update(value=0, status="IPOTESI")
        self.bad(a, "zero ammesso solo se dichiarato")
        a = sample(); scn(a, "S2")["terms"]["periodic_rate"].update(value=None)
        self.bad(a, "valore null richiede stato MANCANTE")
        a = sample(); scn(a, "S2")["terms"]["periodic_rate"].update(value=None, status="MANCANTE")
        self.bad(a, "results.by_scenario")  # senza tasso lo scenario non è calcolabile
        a["results"]["by_scenario"] = [e for e in a["results"]["by_scenario"] if e["scenario_id"] != "S2"]
        a["results"]["not_computed_ids"] = ["S2"]
        self.assertEqual(validate(a), [])
        a = sample(); scn(a, "S2")["terms"]["periodic_rate"]["value"] = "da definire"
        self.bad(a, "frazione per periodo")
        a = sample(); del scn(a, "S2")["terms"]["periodic_rate"]
        self.bad(a, "condizione essenziale")
        a = sample(); scn(a, "S2")["terms"]["periodic_rate"].update(value=None, status="NON_APPLICABILE")
        self.bad(a, "NON_APPLICABILE non ammesso")

    def test_placeholders_rejected_only_when_whole_value(self):
        a = sample(); scn(a, "S2")["description"] = "n.d."
        self.bad(a, "description")
        a = sample(); scn(a, "S2")["terms"]["collateral"].update(value="non indicato", status="DICHIARATO", source=copy.deepcopy(MSG_SRC))
        self.bad(a, "segnaposto")
        a = sample(); scn(a, "S2")["terms"]["collateral"].update(value="ipoteca di primo grado, da definire il perito", status="DICHIARATO", source=copy.deepcopy(MSG_SRC))
        self.assertEqual(validate(a), [])
        a = sample(); a["context"]["baseline"] = "TBD"
        self.bad(a, "segnaposto")

    def test_rate_and_periods_follow_scheda_unit_without_conversion(self):
        a = sample(); scn(a, "S2")["terms"]["periodic_rate"]["unit"] = "mese"
        self.bad(a, "results.by_scenario")  # unità diversa dal periodo della scheda: non si converte né si usa
        a["results"]["by_scenario"] = [e for e in a["results"]["by_scenario"] if e["scenario_id"] != "S2"]
        a["results"]["not_computed_ids"] = ["S2"]
        self.assertEqual(validate(a), [])
        a = sample(); scn(a, "S2")["terms"]["periodic_rate"]["unit"] = "annuo"
        self.bad(a, "unità del periodo")
        a = sample(); scn(a, "S2")["terms"]["periodic_rate"]["value"] = 6
        self.bad(a, "frazione per periodo")
        a = sample(); scn(a, "S2")["terms"]["periods"]["value"] = 5.5
        self.bad(a, "intero tra 1 e 1200")

    def test_currency_not_converted(self):
        a = sample(); scn(a, "S1")["terms"]["principal"]["unit"] = "USD"
        self.bad(a, "results.by_scenario")
        a = sample(); a["context"]["currency"] = None
        self.bad(a, "results null")
        a["results"] = None; a["outcome"] = "BLOCCATO_DA_DATI"
        self.assertEqual(validate(a), [])

    def test_grant_is_never_netted(self):
        a = sample(); r = a["results"]["by_scenario"][3]
        r["total_nominal_outflows"] -= 15000
        self.bad(a, "total_nominal_outflows")
        a = sample(); scn(a, "S4")["terms"]["grant_amount"].update(value=40000, status="DECISIONE_APPROVATA",
                                                             source=copy.deepcopy(DOC_SRC))
        self.assertEqual(validate(a), [])  # anche concesso, non riduce i pagamenti: resta un dato a parte

    def test_no_ranking_order_or_fields(self):
        a = sample(); a["results"]["by_scenario"].reverse()
        self.bad(a, "nell'ordine di input")
        for key in ("migliore", "ranking", "raccomandazione", "convenienza", "winner", "taeg"):
            a = sample(); a["results"][key] = "S1"
            self.bad(a, "campo non ammesso")
        a = sample(); scn(a, "S1")["note"] = "È la soluzione più conveniente"
        self.bad(a, "nessuna conclusione di merito")
        a = sample(); scn(a, "S3")["description"] = "Leasing, migliore dei due"
        self.bad(a, "nessuna conclusione di merito")
        a = sample(); a["outcome_reason"] = "Si consiglia il credito"
        self.bad(a, "nessuna conclusione di merito")
        a = sample(); a["limits"].append("Nessun parere e nessuna raccomandazione di scelta")
        self.assertEqual(validate(a), [])

    def test_status_vocabulary_and_source_rules(self):
        a = sample(); scn(a, "S1")["terms"]["principal"]["status"] = "CONFERMATO"
        self.bad(a, "stati ammessi")
        a = sample(); scn(a, "S1")["terms"]["principal"].update(status="VERIFICATO", source=copy.deepcopy(MSG_SRC))
        self.bad(a, "VERIFICATO richiede un documento esaminato e datato")
        a = sample(); scn(a, "S1")["terms"]["principal"].update(status="VERIFICATO", source=dict(DOC_SRC, examined=False))
        self.bad(a, "VERIFICATO richiede un documento esaminato")
        a = sample(); scn(a, "S1")["terms"]["principal"].update(status="VERIFICATO", source=dict(DOC_SRC, date=None))
        self.bad(a, "VERIFICATO richiede un documento esaminato e datato")
        a = sample(); scn(a, "S1")["terms"]["principal"]["source"] = None
        self.bad(a, "DICHIARATO richiede un riferimento")
        a = sample(); scn(a, "S1")["terms"]["principal"].update(status="VERIFICATO", source=copy.deepcopy(DOC_SRC))
        a["results"]["by_scenario"][0]["status"] = "VERIFICATO"
        self.assertEqual(validate(a), [])

    def test_result_status_not_better_than_terms(self):
        a = sample(); a["results"]["by_scenario"][1]["status"] = "DICHIARATO"
        self.bad(a, "migliore del più debole")
        # garanzia richiesta MANCANTE e contributo IPOTESI sono informativi (mai usati nel calcolo): non limitano lo stato
        a = sample(); a["results"]["by_scenario"][3]["status"] = "DICHIARATO"
        self.assertEqual(validate(a), [])
        # una condizione usata nel calcolo ancora da confermare lo limita
        a = sample(); scn(a, "S4")["terms"]["periodic_rate"]["status"] = "DA_CONFERMARE"
        a["results"]["by_scenario"][3]["status"] = "DICHIARATO"
        self.bad(a, "DICHIARATO migliore")
        a["results"]["by_scenario"][3]["status"] = "DA_CONFERMARE"
        self.assertEqual(validate(a), [])
        a = sample(); a["results"]["by_scenario"][0]["status"] = "VERIFICATO"
        self.bad(a, "migliore del più debole")

    def test_conflict_needs_two_distinct_documents(self):
        a = sample(); t = scn(a, "S2")["terms"]["periodic_rate"]; t.update(value=None, status="CONFLITTO_FONTI")
        self.bad(a, "almeno due fonti documentali distinte")
        t["conflict_sources"] = [copy.deepcopy(DOC_SRC), copy.deepcopy(DOC_SRC)]
        self.bad(a, "almeno due fonti documentali distinte")
        t["conflict_sources"] = [copy.deepcopy(DOC_SRC), dict(DOC_SRC_B, examined=False)]
        self.bad(a, "almeno due fonti documentali distinte")
        t["conflict_sources"] = [copy.deepcopy(DOC_SRC), copy.deepcopy(DOC_SRC_B)]
        a["results"]["by_scenario"] = [e for e in a["results"]["by_scenario"] if e["scenario_id"] != "S2"]
        a["results"]["not_computed_ids"] = ["S2"]
        self.assertEqual(validate(a), [])
        a = sample(); scn(a, "S1")["terms"]["principal"]["conflict_sources"] = [copy.deepcopy(DOC_SRC), copy.deepcopy(DOC_SRC_B)]
        self.bad(a, "ammesso solo con stato CONFLITTO_FONTI")

    def test_outcome_rules(self):
        a = sample(); a["outcome_reason"] = None
        self.bad(a, "motivo richiesto")
        a = sample(); a["outcome"] = "FINITO"
        self.bad(a, "esiti ammessi")
        a = sample(); a["outcome"] = "COMPLETO"
        self.bad(a, "COMPLETO incompatibile")
        a = sample(); a["scenarios"] = []; a["results"] = None
        self.bad(a, "BLOCCATO_DA_DATI")
        a["outcome"] = "BLOCCATO_DA_DATI"
        self.assertEqual(validate(a), [])
        a["outcome"] = "BLOCCATO_DA_FONTI"
        self.bad(a, "richiede una condizione CONFLITTO_FONTI")

    def test_blocked_by_sources_only_without_data_gaps(self):
        a = sample(); a["results"] = None
        a["scenarios"] = [scn(a, "S2")]
        t = a["scenarios"][0]["terms"]
        t["periodic_rate"].update(value=None, status="CONFLITTO_FONTI", conflict_sources=[copy.deepcopy(DOC_SRC), copy.deepcopy(DOC_SRC_B)])
        t["upfront_fee"].update(status="NON_VERIFICABILE", value=None)
        a["outcome"] = "BLOCCATO_DA_FONTI"
        self.bad(a, "valore null richiede stato MANCANTE")   # NON_VERIFICABILE non è un valore ignoto: usare MANCANTE o un valore
        t["upfront_fee"].update(status="CONFLITTO_FONTI", conflict_sources=[copy.deepcopy(DOC_SRC), copy.deepcopy(DOC_SRC_B)])
        self.assertEqual(validate(a), [])
        t["periods"].update(value=None, status="MANCANTE")
        self.bad(a, "la precedenza è BLOCCATO_DA_DATI")

    def test_complete_conditions(self):
        a = complete(); a["scenarios"] = a["scenarios"][:1]; a["results"]["by_scenario"] = a["results"]["by_scenario"][:1]
        a["results"]["comparable_horizon"] = None
        self.bad(a, "un solo scenario")
        a = complete(); scn(a, "S3")["terms"]["installment"].update(status="IPOTESI", source=None)
        self.bad(a, "COMPLETO richiede condizioni usate nel calcolo solo")
        # tema 5: una condizione non essenziale e non usata (garanzia richiesta) registrata MANCANTE non cambia l'esito
        a = complete(); scn(a, "S2")["terms"]["collateral"].update(value=None, status="MANCANTE", source=None)
        self.assertEqual(validate(a), [])
        a = complete(); scn(a, "S2")["terms"]["upfront_fee"].update(status="DA_CONFERMARE")
        self.bad(a, "COMPLETO incompatibile")
        a = complete(); a["context"]["perspective"] = None
        self.bad(a, "perimetro incompleto")
        a = complete(); a["context"]["declarations"]["taxes"] = None
        self.bad(a, "perimetro incompleto")
        a = complete(); scn(a, "S3")["terms"]["installment"]["source"] = dict(DOC_SRC, examined=False)
        self.bad(a, "documenti citati e non esaminati")
        a = complete(); a["limits"] = []
        self.bad(a, "limits")
        a = complete(); scn(a, "S3")["terms"]["redemption"].update(value=None, status="MANCANTE", source=None)
        self.bad(a, "total_nominal_outflows")

    def test_enums_and_forbidden_content(self):
        a = sample(); scn(a, "S1")["type"] = "mutuo"
        self.bad(a, ".type")
        a = sample(); scn(a, "S1")["terms"]["tasso_nascosto"] = term(0.1, "anno", "IPOTESI")
        self.bad(a, "condizione non prevista")
        a = sample(); a["analysis_type"] = "altro"
        self.bad(a, "scheda_finanziamenti")
        for key in ("rendimento_garantito", "ammissibile", "merito_creditizio", "parere", "consulenza", "concesso"):
            a = sample(); a["results"][key] = True
            self.bad(a, "campo non ammesso")
        a = sample(); scn(a, "S2")["terms"]["principal"]["value"] = -5
        self.bad(a, "numero finito >= 0")
        a = sample(); scn(a, "S2")["terms"]["principal"].update(value=0, status="DICHIARATO")
        self.bad(a, "capitale di un finanziamento è > 0")
        a = sample(); scn(a, "S1")["terms"]["principal"]["source"] = dict(MSG_SRC, examined=True)
        self.bad(a, "non è un documento esaminato")


if __name__ == "__main__":
    unittest.main()
