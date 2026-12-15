import copy
import json
import pathlib
import unittest

from scripts.validate_cash_flow import validate
from scripts import investment

EXAMPLE = pathlib.Path(__file__).resolve().parents[1] / "cash-flow-simulator" / "references" / "example-cash-flow.json"
DOC_SRC = {"kind": "documento", "ref": "Preventivo fornitore del 2026-02-10", "date": "2026-02-10", "examined": True}
DOC_SRC_B = {"kind": "documento", "ref": "Preventivo fornitore B del 2026-02-12", "date": "2026-02-12", "examined": True}
MSG_SRC = {"kind": "messaggio_utente", "ref": "messaggio dell'utente del 2026-03-01", "date": "2026-03-01", "examined": False}


def sample():
    return copy.deepcopy(json.loads(EXAMPLE.read_text(encoding="utf-8")))


def flow(doc, fid):
    return next(i for i in doc["flows"] if i["id"] == fid)


def refresh(doc):
    """Ricalcola i risultati dal documento (per costruire casi ammessi dopo una modifica)."""
    h = doc["context"]["horizon_periods"]
    r = doc["results"]
    summed = [f for f in doc["flows"] if f["id"] in r["summed_ids"]]
    for e in r["net_by_period"]:
        vals = [(f["amount"] if f["direction"] == "entrata" else -f["amount"]) for f in summed if f["period"] == e["period"]]
        e["net"] = sum(vals) if vals else None
    r["total_net"]["value"] = sum(e["net"] for e in r["net_by_period"] if e["net"] is not None)
    return doc


def complete():
    """Scheda COMPLETO: perimetro pieno, flussi dichiarati o verificati, nessun periodo incompleto, saldo iniziale noto."""
    d = sample()
    d["context"]["horizon_periods"] = 2
    d["context"]["declarations"]["residual"] = "nessun valore residuo"
    d["context"]["refs"]["residual"] = "messaggio dell'utente del 2026-03-01: «nessun valore residuo»"
    d["flows"] = [f for f in d["flows"] if f["id"] in ("F1", "F2", "F3", "F5", "F6")]
    for f in d["flows"]:
        f["status"] = "DICHIARATO"
        f["source"] = copy.deepcopy(MSG_SRC)
    flow(d, "F1")["status"] = "VERIFICATO"
    flow(d, "F1")["source"] = copy.deepcopy(DOC_SRC)
    d["outcome"] = "COMPLETO"
    d["outcome_reason"] = None
    bal = investment.cumulative([-50000, 20000, 25000], 5000)
    d["results"] = {
        "net_by_period": [{"period": 0, "net": -50000, "status": "DICHIARATO", "complete": True},
                          {"period": 1, "net": 20000, "status": "DICHIARATO", "complete": True},
                          {"period": 2, "net": 25000, "status": "DICHIARATO", "complete": True}],
        "total_net": {"value": -5000, "status": "DICHIARATO"},
        "cumulative": {"through_period": 2, "balances": bal["balances"], "minimum_balance": bal["minimum_balance"],
                       "funding_gap": bal["funding_gap"], "status": "DICHIARATO"},
        "summed_ids": ["F1", "F2", "F3", "F5", "F6"], "missing_ids": [], "not_summed_ids": [], "partial": False}
    return d


class ValidateCashFlow(unittest.TestCase):
    def bad(self, doc, fragment):
        errs = validate(doc)
        self.assertTrue(any(fragment in e for e in errs), f"{fragment!r} non trovato in {errs}")

    def test_example_passes(self):
        self.assertEqual(validate(sample()), [])

    def test_complete_sample_passes(self):
        self.assertEqual(validate(complete()), [])

    def test_results_are_recomputed(self):
        a = sample(); a["results"]["net_by_period"][1]["net"] += 1
        self.bad(a, "results.net_by_period[1].net")
        a = sample(); a["results"]["total_net"]["value"] += 1
        self.bad(a, "results.total_net.value")
        a = sample(); a["results"]["cumulative"]["funding_gap"] = 0
        self.bad(a, "results.cumulative.funding_gap")
        a = sample(); a["results"]["cumulative"]["balances"][0] = 0
        self.bad(a, "results.cumulative.balances")
        a = sample(); a["results"]["missing_ids"] = []
        self.bad(a, "results.missing_ids")
        a = sample(); a["results"]["partial"] = False
        self.bad(a, "results.partial")

    def test_missing_flow_is_null_never_zero(self):
        a = sample(); flow(a, "F7")["amount"] = 0
        self.bad(a, "zero ammesso solo se dichiarato")
        a = sample(); flow(a, "F7")["status"] = "IPOTESI"
        self.bad(a, "importo null richiede stato MANCANTE")
        a = sample(); flow(a, "F7")["amount"] = "n.d."
        self.bad(a, "amount")
        # zero dichiarato dall'utente con riferimento: ammesso e sommato
        a = sample(); f = flow(a, "F7"); f.update(amount=0, status="DICHIARATO", source=copy.deepcopy(MSG_SRC))
        a["results"]["missing_ids"] = []; a["results"]["summed_ids"] = sorted(a["results"]["summed_ids"] + ["F7"])
        a["results"]["net_by_period"][3]["complete"] = True
        a["results"]["partial"] = False
        a["results"]["cumulative"].update(through_period=3)
        bal = investment.cumulative([-50000, 20000, 25000, 40000], 5000)
        a["results"]["cumulative"].update(balances=bal["balances"], minimum_balance=bal["minimum_balance"], funding_gap=bal["funding_gap"])
        self.assertEqual(validate(a), [])

    def test_placeholders_rejected_only_when_whole_value(self):
        a = sample(); a["context"]["baseline"] = "n.d."
        self.bad(a, "segnaposto")
        a = sample(); flow(a, "F1")["currency"] = "non indicato"
        self.bad(a, "segnaposto")
        a = sample(); a["context"]["baseline"] = "nessun investimento: l'attività continua com'è, da definire in un secondo momento"
        self.assertEqual(validate(a), [])

    def test_period_without_flows_is_null_and_cumulative_needs_opening(self):
        a = sample(); a["flows"] = [f for f in a["flows"] if f["id"] not in ("F4", "F7")]
        a["results"]["summed_ids"] = ["F1", "F2", "F3", "F5", "F6"]; a["results"]["missing_ids"] = []
        a["results"]["net_by_period"][3].update(net=None)
        a["results"]["total_net"]["value"] = -5000
        self.bad(a, "valore null richiede MANCANTE")
        a["results"]["net_by_period"][3].update(status="MANCANTE", complete=False)
        self.assertEqual(validate(a), [])
        a["results"]["net_by_period"][3].update(net=0)
        self.bad(a, "mai 0")
        # senza saldo iniziale nessun cumulato
        b = sample(); b["context"]["opening_balance"] = None
        self.bad(b, "senza saldo iniziale esplicito")
        b["results"]["cumulative"] = None
        self.assertEqual(validate(b), [])

    def test_accounting_and_non_granted_contributions_not_cash(self):
        a = sample(); flow(a, "F8")["basis"] = "cassa"
        self.bad(a, "results.net_by_period[1].net")
        a = sample(); flow(a, "F9")["status"] = "DECISIONE_APPROVATA"
        self.bad(a, "results.net_by_period[2].net")  # solo un contributo concesso entra fra le entrate
        a = sample(); flow(a, "F8")["category"] = "ammortamento"
        self.bad(a, "non è un flusso di cassa")
        a = sample(); flow(a, "F8")["basis"] = None
        self.bad(a, "results.net_by_period[1].complete")  # base non determinata: lacuna, non esclusione

    def test_financing_flows_follow_perspective(self):
        a = sample()
        a["flows"].append({"id": "F10", "description": "Erogazione del finanziamento", "category": "finanziamento", "direction": "entrata",
                           "basis": "cassa", "amount": 30000, "currency": "EUR", "period": 0, "status": "DICHIARATO",
                           "source": copy.deepcopy(MSG_SRC), "note": None})
        self.bad(a, "non mescolare progetto e investitore")
        a["context"]["perspective"] = "investitore_dopo_finanziamento"
        a["results"]["not_summed_ids"] = ["F8", "F9"]; a["results"]["summed_ids"].append("F10")
        a["results"]["summed_ids"].sort()
        a["results"]["net_by_period"][0]["net"] = -20000
        a["results"]["total_net"]["value"] = 65000
        a["results"]["cumulative"].update(balances=investment.cumulative([-20000, 20000, 25000], 5000)["balances"],
                                          minimum_balance=-15000, funding_gap=15000)
        self.assertEqual(validate(a), [])

    def test_currency_and_direction_rules(self):
        a = sample(); flow(a, "F2")["currency"] = "USD"
        self.bad(a, "results.net_by_period[1].net")  # nessuna conversione: la voce non si somma
        a = sample(); flow(a, "F2")["direction"] = "saldo"
        self.bad(a, "entrata oppure uscita")
        a = sample(); flow(a, "F1")["amount"] = -50000
        self.bad(a, "numero finito >= 0")
        a = sample(); a["context"]["currency"] = None
        self.bad(a, "results null")
        a["results"] = None; a["outcome"] = "BLOCCATO_DA_DATI"
        self.assertEqual(validate(a), [])

    def test_period_rules(self):
        a = sample(); flow(a, "F1")["period"] = 9
        self.bad(a, "oltre l'orizzonte")
        a = sample(); flow(a, "F1")["period"] = -1
        self.bad(a, "intero >= 0")
        a = sample(); a["context"]["horizon_periods"] = None
        self.bad(a, "results null")
        a["results"] = None; a["outcome"] = "BLOCCATO_DA_DATI"
        self.assertEqual(validate(a), [])

    def test_status_vocabulary_and_source_rules(self):
        a = sample(); flow(a, "F1")["status"] = "CONFERMATO"
        self.bad(a, "stati ammessi")
        a = sample(); flow(a, "F1")["status"] = "VERIFICATO"; flow(a, "F1")["source"] = copy.deepcopy(MSG_SRC)
        self.bad(a, "VERIFICATO richiede un documento esaminato e datato")
        a = sample(); flow(a, "F1")["status"] = "VERIFICATO"; flow(a, "F1")["source"] = dict(DOC_SRC, examined=False)
        self.bad(a, "VERIFICATO richiede un documento esaminato")
        a = sample(); flow(a, "F1")["status"] = "DICHIARATO"; flow(a, "F1")["source"] = None
        self.bad(a, "DICHIARATO richiede un riferimento")
        a = sample(); flow(a, "F1")["status"] = "VERIFICATO"; flow(a, "F1")["source"] = copy.deepcopy(DOC_SRC)
        self.assertEqual(validate(a), [])
        a = sample(); flow(a, "F1")["source"] = dict(MSG_SRC, examined=True)
        self.bad(a, "non è un documento esaminato")

    def test_conflict_needs_two_distinct_documents(self):
        a = sample(); f = flow(a, "F7"); f["status"] = "CONFLITTO_FONTI"
        self.bad(a, "almeno due fonti documentali distinte")
        f["conflict_sources"] = [copy.deepcopy(DOC_SRC), copy.deepcopy(DOC_SRC)]
        self.bad(a, "almeno due fonti documentali distinte")
        f["conflict_sources"] = [copy.deepcopy(DOC_SRC), copy.deepcopy(DOC_SRC_B)]
        self.assertEqual(validate(a), [])
        f["amount"] = 9000
        self.bad(a, "il valore è null")
        a = sample(); flow(a, "F7")["conflict_sources"] = [copy.deepcopy(DOC_SRC), copy.deepcopy(DOC_SRC_B)]
        self.bad(a, "ammesso solo con stato CONFLITTO_FONTI")

    def test_derived_amount_and_range_not_summed(self):
        a = sample(); f = flow(a, "F7"); f.update(amount=None, status="IPOTESI", amount_range={"low": 8000, "high": 12000})
        self.assertEqual(validate(a), [])
        f["amount"] = 9000
        self.bad(a, "l'intervallo non serve")
        a = sample(); f = flow(a, "F7"); f.update(amount=9000, status="DICHIARATO", derived_from="22% di 40000", source=copy.deepcopy(MSG_SRC))
        self.bad(a, "un importo calcolato dall'agente è un'IPOTESI")

    def test_outcome_rules(self):
        a = sample(); a["outcome_reason"] = None
        self.bad(a, "motivo richiesto")
        a = sample(); a["outcome"] = "FINITO"
        self.bad(a, "esiti ammessi")
        a = sample(); a["outcome"] = "COMPLETO"
        self.bad(a, "COMPLETO incompatibile con risultato parziale")
        a = sample()
        for f in a["flows"]:
            f.update(amount=None, status="MANCANTE")
        self.bad(a, "results null")
        a["results"] = None; a["outcome"] = "PARZIALE"
        self.bad(a, "BLOCCATO_DA_DATI")
        a["outcome"] = "BLOCCATO_DA_DATI"
        self.assertEqual(validate(a), [])
        a["outcome"] = "BLOCCATO_DA_FONTI"
        self.bad(a, "richiede un flusso CONFLITTO_FONTI")

    def test_blocked_by_sources_only_without_data_gaps(self):
        a = sample(); a["results"] = None
        for f in a["flows"]:
            f.update(amount=None, status="MANCANTE")
        flow(a, "F1").update(status="CONFLITTO_FONTI", amount=None, conflict_sources=[copy.deepcopy(DOC_SRC), copy.deepcopy(DOC_SRC_B)])
        a["outcome"] = "BLOCCATO_DA_FONTI"
        self.assertEqual(validate(a), [])
        a["flows"].append({"id": "F11", "description": "Incasso senza periodo", "category": "incassi_operativi", "direction": "entrata",
                           "basis": "cassa", "amount": 100, "currency": "EUR", "period": None, "status": "DICHIARATO",
                           "source": copy.deepcopy(MSG_SRC), "note": None})
        self.bad(a, "la precedenza è BLOCCATO_DA_DATI")

    def test_complete_conditions(self):
        a = complete(); flow(a, "F2")["status"] = "IPOTESI"
        a["results"]["net_by_period"][1]["status"] = "IPOTESI"
        self.bad(a, "COMPLETO richiede flussi sommati e saldo iniziale")
        a = complete(); a["context"]["opening_balance"]["status"] = "IPOTESI"
        self.bad(a, "COMPLETO richiede flussi sommati e saldo iniziale")
        a = complete(); a["context"]["perspective"] = None
        self.bad(a, "perimetro incompleto")
        a = complete(); a["context"]["declarations"]["residual"] = None
        self.bad(a, "perimetro incompleto")
        a = complete(); flow(a, "F2")["source"] = dict(DOC_SRC, examined=False)
        self.bad(a, "documenti citati e non esaminati")
        a = complete(); a["limits"] = []
        self.bad(a, "limits")
        a = complete(); a["flows"].append({"id": "F12", "description": "Spesa da stimare", "category": "altro", "direction": "uscita",
                                          "basis": "cassa", "amount": None, "currency": "EUR", "period": 1, "status": "MANCANTE",
                                          "source": None, "note": None})
        self.bad(a, "COMPLETO incompatibile")

    def test_results_status_not_better_than_inputs(self):
        a = sample(); a["results"]["total_net"]["status"] = "DICHIARATO"
        self.bad(a, "migliore del più debole")
        a = sample(); a["results"]["net_by_period"][3]["status"] = "DICHIARATO"
        self.bad(a, "migliore del più debole")
        a = complete(); a["flows"].append({"id": "F13", "description": "Flusso non ancora confermato", "category": "altro", "direction": "uscita",
                                          "basis": "cassa", "amount": 10, "currency": "EUR", "period": 1, "status": "DA_CONFERMARE",
                                          "source": None, "note": None})
        a["outcome"] = "PARZIALE"; a["outcome_reason"] = "Un flusso da confermare"
        self.bad(a, "results.net_by_period[1].net")

    def test_forbidden_content_rejected(self):
        for key in ("rendimento_garantito", "ammissibile", "merito_creditizio", "parere", "classifica", "van"):
            a = sample(); a["results"][key] = True
            self.bad(a, "campo non ammesso")
        a = sample(); flow(a, "F1")["note"] = "Questa è l'opzione migliore e conviene"
        self.bad(a, "nessuna conclusione di merito")
        a = sample(); a["outcome_reason"] = "Il progetto è garantito"
        self.bad(a, "nessuna conclusione di merito")
        a = sample(); a["limits"].append("Nessun parere né garanzia di convenienza")
        self.assertEqual(validate(a), [])

    def test_perspective_and_enums(self):
        a = sample(); a["context"]["perspective"] = "tutto"
        self.bad(a, "context.perspective")
        a = sample(); flow(a, "F1")["basis"] = "banca"
        self.bad(a, "cassa oppure contabile")
        a = sample(); a["analysis_type"] = "altro"
        self.bad(a, "scheda_flussi")
        a = sample(); a["context"]["opening_balance"].update(value=0, status="IPOTESI")
        self.bad(a, "zero ammesso solo se dichiarato")

if __name__ == "__main__":
    unittest.main()
