import copy
import json
import pathlib
import unittest

from scripts.validate_cost_analysis import validate

EXAMPLE = pathlib.Path(__file__).resolve().parents[1] / "investment-cost-analyzer" / "references" / "example-cost.json"
DOC_SRC = {"kind": "documento", "ref": "Preventivo fornitore del 2026-02-10", "date": "2026-02-10", "examined": True}
MSG_SRC = {"kind": "messaggio_utente", "ref": "messaggio dell'utente del 2026-03-01", "date": "2026-03-01", "examined": False}


def sample():
    return copy.deepcopy(json.loads(EXAMPLE.read_text(encoding="utf-8")))


def item(doc, iid):
    return next(i for i in doc["items"] if i["id"] == iid)


def complete():
    """Scheda COMPLETO: perimetro pieno, nessuna voce mancante, importi dichiarati o verificati."""
    d = sample()
    d["items"] = [i for i in d["items"] if i["id"] in ("C1", "C2", "C3")]
    for i in d["items"]:
        i["status"] = "DICHIARATO"
        i["source"] = copy.deepcopy(MSG_SRC)
    item(d, "C1")["status"] = "VERIFICATO"
    item(d, "C1")["source"] = copy.deepcopy(DOC_SRC)
    d["context"]["declarations"]["residual"] = "nessun valore residuo"
    d["outcome"] = "COMPLETO"
    d["outcome_reason"] = None
    d["results"] = {"capex_total": {"value": 55000, "status": "DICHIARATO"}, "opex_total": {"value": 2000, "status": "DICHIARATO"},
                    "total": {"value": 57000, "status": "DICHIARATO"}, "summed_ids": ["C1", "C2", "C3"],
                    "missing_ids": [], "not_summed_ids": [], "partial": False}
    return d


class ValidateCost(unittest.TestCase):
    def bad(self, doc, fragment):
        errs = validate(doc)
        self.assertTrue(any(fragment in e for e in errs), f"{fragment!r} non trovato in {errs}")

    def test_example_passes(self):
        self.assertEqual(validate(sample()), [])

    def test_complete_sample_passes(self):
        self.assertEqual(validate(complete()), [])

    def test_totals_are_recomputed(self):
        for k in ("capex_total", "opex_total", "total"):
            a = sample(); a["results"][k]["value"] += 1
            self.bad(a, f"results.{k}.value")
        a = sample(); a["results"]["missing_ids"] = []
        self.bad(a, "results.missing_ids")
        a = sample(); a["results"]["partial"] = False
        self.bad(a, "results.partial")

    def test_missing_item_is_null_never_zero(self):
        a = sample(); item(a, "C4")["amount"] = 0
        self.bad(a, "zero ammesso solo se dichiarato")
        a = sample(); item(a, "C4")["status"] = "IPOTESI"
        self.bad(a, "importo null richiede stato MANCANTE")
        a = sample(); item(a, "C4")["amount"] = "n.d."
        self.bad(a, "amount")
        # zero dichiarato dall'utente con riferimento: ammesso
        a = sample(); c = item(a, "C4"); c.update(amount=0, status="DICHIARATO", source=copy.deepcopy(MSG_SRC))
        a["results"]["missing_ids"] = []; a["results"]["summed_ids"].append("C4"); a["results"]["summed_ids"].sort()
        a["results"]["partial"] = True
        self.assertEqual(validate(a), [])

    def test_total_only_from_known_items(self):
        a = sample(); item(a, "C4")["amount"] = 1000; item(a, "C4")["status"] = "IPOTESI"
        self.bad(a, "results.total.value")  # il totale precedente non include C4
        a["results"]["opex_total"]["value"] = 7000; a["results"]["total"]["value"] = 62000
        a["results"]["summed_ids"] = ["C1", "C2", "C3", "C4", "C5"]; a["results"]["missing_ids"] = []
        self.assertEqual(validate(a), [])

    def test_no_known_items_no_totals(self):
        a = sample()
        for i in a["items"]:
            i.update(amount=None, status="MANCANTE")
        self.bad(a, "results null")
        a["results"] = None; a["outcome"] = "BLOCCATO_DA_DATI"
        self.assertEqual(validate(a), [])
        a["outcome"] = "PARZIALE"
        self.bad(a, "BLOCCATO_DA_DATI")
        a["items"] = []; a["outcome"] = "BLOCCATO_DA_DATI"
        self.assertEqual(validate(a), [])

    def test_capex_opex_distinct(self):
        a = sample(); item(a, "C1")["kind"] = "altro"
        self.bad(a, "capex oppure opex")
        a = sample(); item(a, "C1")["kind"] = None; item(a, "C1")["status"] = "DA_CONFERMARE"
        self.bad(a, "results.capex_total.value")  # senza tipo la voce non entra nei subtotali
        a["results"]["capex_total"]["value"] = 5000; a["results"]["total"]["value"] = 11000
        a["results"]["summed_ids"] = ["C2", "C3", "C5"]; a["results"]["not_summed_ids"] = ["C1", "C6"]
        self.assertEqual(validate(a), [])

    def test_amortization_is_not_a_cost_item(self):
        a = sample(); item(a, "C1")["category"] = "ammortamento"
        self.bad(a, "doppio conteggio")

    def test_sunk_cost_and_recoverable_vat_not_summed(self):
        a = sample(); item(a, "C6")["treatment"] = "incrementale"
        self.bad(a, "results.not_summed_ids")
        a = sample(); item(a, "C6")["treatment"] = "iva_recuperabile"
        self.assertEqual(validate(a), [])
        a = sample(); item(a, "C6")["treatment"] = "sconosciuto"
        self.bad(a, "treatment")

    def test_negative_amount_rejected(self):
        a = sample(); item(a, "C1")["amount"] = -50000
        self.bad(a, "numero finito >= 0")

    def test_currency_rules(self):
        a = sample(); item(a, "C1")["currency"] = "USD"
        self.bad(a, "nessuna conversione di valuta")
        a = sample(); a["context"]["currency"] = None; item(a, "C1")["currency"] = "USD"
        self.bad(a, "valute diverse")
        a = sample(); item(a, "C2")["currency"] = None
        self.bad(a, "results.total.value")  # senza valuta la voce non si somma
        a = sample(); item(a, "C2")["currency"] = "non indicato"
        self.bad(a, "segnaposto")

    def test_period_rules(self):
        a = sample(); item(a, "C3")["period"] = 9
        self.bad(a, "oltre l'orizzonte")
        a = sample(); item(a, "C3")["period"] = -1
        self.bad(a, "intero >= 0")
        a = sample(); item(a, "C3")["period"] = None
        self.assertEqual(validate(a), [])

    def test_placeholders_rejected_everywhere(self):
        for ph in ("n.d.", "non indicato", "TBD", "da definire", "unknown", "-", "ignoto"):
            a = sample(); a["context"]["perspective"] = ph
            self.bad(a, "segnaposto")
            a = sample(); a["context"]["declarations"]["residual"] = ph
            self.bad(a, "declarations.residual")
            a = sample(); item(a, "C1")["note"] = ph
            self.bad(a, "note")
        a = sample(); a["context"]["perspective"] = None; a["context"]["declarations"]["taxes"] = None
        self.assertEqual(validate(a), [])

    def test_vocabulary(self):
        a = sample(); item(a, "C1")["status"] = "CONFERMATO"
        self.bad(a, "stati ammessi")
        a = sample(); a["outcome"] = "FATTO"; self.bad(a, "esiti ammessi")
        a = sample(); a["results"]["total"]["status"] = "OK"
        self.bad(a, "stati ammessi")

    def test_verified_needs_examined_dated_document(self):
        a = sample(); c = item(a, "C1"); c["status"] = "VERIFICATO"; c["source"] = None
        self.bad(a, "VERIFICATO richiede un documento")
        c["source"] = dict(DOC_SRC, examined=False)
        self.bad(a, "VERIFICATO richiede un documento")
        c["source"] = dict(DOC_SRC, date=None)
        self.bad(a, "VERIFICATO richiede un documento")
        c["source"] = copy.deepcopy(MSG_SRC)
        self.bad(a, "VERIFICATO richiede un documento")  # chat mai VERIFICATO
        c["source"] = copy.deepcopy(DOC_SRC)
        a["results"]["capex_total"]["status"] = "IPOTESI"
        self.assertEqual(validate(a), [])

    def test_message_cannot_be_examined_document(self):
        a = sample(); c = item(a, "C1"); c["status"] = "DICHIARATO"; c["source"] = dict(MSG_SRC, examined=True)
        self.bad(a, "non è un documento esaminato")

    def test_declared_needs_reference(self):
        a = sample(); c = item(a, "C1"); c["status"] = "DICHIARATO"; c["source"] = None
        self.bad(a, "DICHIARATO richiede un riferimento")
        c["source"] = copy.deepcopy(MSG_SRC)
        a["results"]["capex_total"]["status"] = "IPOTESI"
        self.assertEqual(validate(a), [])

    def test_result_status_not_better_than_items(self):
        a = sample(); a["results"]["total"]["status"] = "DICHIARATO"
        self.bad(a, "migliore del più debole")
        a = sample(); a["results"]["capex_total"]["status"] = "VERIFICATO"
        self.bad(a, "migliore del più debole")

    def test_partial_total_capped_at_da_confermare(self):
        a = sample()
        for i in a["items"]:
            if i["amount"] is not None:
                i["status"] = "DICHIARATO"; i["source"] = copy.deepcopy(MSG_SRC)
        for k in ("capex_total", "opex_total", "total"):
            a["results"][k]["status"] = "DICHIARATO"
        self.bad(a, "totale parziale")
        for k in ("capex_total", "opex_total", "total"):
            a["results"][k]["status"] = "DA_CONFERMARE"
        self.assertEqual(validate(a), [])

    def test_conflict_needs_two_distinct_documents(self):
        a = sample(); c = item(a, "C4"); c["status"] = "CONFLITTO_FONTI"
        self.bad(a, "almeno due fonti documentali distinte")
        c["conflict_sources"] = [DOC_SRC, DOC_SRC]
        self.bad(a, "almeno due fonti documentali distinte")
        c["conflict_sources"] = [DOC_SRC, MSG_SRC]
        self.bad(a, "almeno due fonti documentali distinte")
        c["conflict_sources"] = [DOC_SRC, dict(DOC_SRC, ref="Contratto di manutenzione del 2026-01-15", date="2026-01-15")]
        self.assertEqual(validate(a), [])
        c["amount"] = 1500
        self.bad(a, "l'importo è null")
        a = sample(); item(a, "C4")["conflict_sources"] = [DOC_SRC]
        self.bad(a, "ammesso solo con stato CONFLITTO_FONTI")

    def test_outcome_reason_required_unless_complete(self):
        a = sample(); a["outcome_reason"] = None
        self.bad(a, "outcome_reason")
        a["outcome_reason"] = "n.d."
        self.bad(a, "outcome_reason")
        d = complete(); d["outcome_reason"] = None
        self.assertEqual(validate(d), [])

    def test_complete_incompatible_with_gaps(self):
        a = complete(); a["items"].append(dict(item(a, "C3"), id="C9", amount=None, status="MANCANTE", source=None))
        a["results"]["missing_ids"] = ["C9"]; a["results"]["partial"] = True
        a["results"]["total"]["status"] = "DA_CONFERMARE"; a["results"]["capex_total"]["status"] = "DA_CONFERMARE"; a["results"]["opex_total"]["status"] = "DA_CONFERMARE"
        self.bad(a, "COMPLETO incompatibile con totale parziale")
        a = complete(); item(a, "C2")["status"] = "DA_CONFERMARE"
        a["results"]["total"]["status"] = a["results"]["capex_total"]["status"] = "DA_CONFERMARE"
        self.bad(a, "COMPLETO incompatibile con voci MANCANTE, DA_CONFERMARE")
        a = complete()
        for i in a["items"]:
            i["status"] = "IPOTESI"; i["source"] = None
        for k in ("capex_total", "opex_total", "total"):
            a["results"][k]["status"] = "IPOTESI"
        self.bad(a, "tutte IPOTESI")

    def test_complete_incompatible_with_unknown_scope(self):
        for path in ("currency", "period_unit", "horizon_periods", "perspective", "baseline"):
            a = complete(); a["context"][path] = None
            self.bad(a, "perimetro incompleto")
        for k in ("taxes", "inflation", "sunk_costs", "residual"):
            a = complete(); a["context"]["declarations"][k] = None
            self.bad(a, "perimetro incompleto")

    def test_complete_incompatible_with_unexamined_document(self):
        a = complete(); item(a, "C2")["source"] = dict(DOC_SRC, examined=False)
        self.bad(a, "documenti citati e non esaminati")

    def test_complete_needs_period_on_summed_items(self):
        a = complete(); item(a, "C2")["period"] = None
        self.bad(a, "senza periodo")

    def test_blocked_from_sources_needs_source_problem(self):
        a = sample()
        for i in a["items"]:
            i.update(amount=None, status="MANCANTE")
        a["results"] = None; a["outcome"] = "BLOCCATO_DA_FONTI"
        self.bad(a, "BLOCCATO_DA_FONTI richiede")
        item(a, "C1")["source"] = dict(DOC_SRC, examined=False)
        self.assertEqual(validate(a), [])

    def test_blocked_has_null_results(self):
        a = sample(); a["outcome"] = "BLOCCATO_DA_DATI"
        self.bad(a, "risultati sono null")
        a["results"] = None
        self.assertEqual(validate(a), [])

    def test_forbidden_fields(self):
        for k in ("rendimento_garantito", "ammissibile", "merito_creditizio", "parere", "consulenza", "convenienza", "classifica"):
            a = sample(); a[k] = True
            self.bad(a, "campo non ammesso")

    def test_duplicate_ids_and_limits(self):
        a = sample(); item(a, "C2")["id"] = "C1"
        self.bad(a, "duplicato")
        a = sample(); a["limits"] = []
        self.bad(a, "limits")

    def test_analysis_type_and_root(self):
        a = sample(); a["analysis_type"] = "tco_attualizzato"
        self.bad(a, "analysis_type")
        self.assertTrue(validate([]))


if __name__ == "__main__":
    unittest.main()
