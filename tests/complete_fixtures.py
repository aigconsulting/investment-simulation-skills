"""Schede COMPLETO costruite dagli esempi: dati di fatto da documenti incollati, esaminati e datati prima di as_of;
scelte dell'utente dichiarate con riferimento; perimetro completo con citazioni; nessuna lacuna.

Servono a provare che COMPLETO è raggiungibile in ogni skill (regola comune degli Esiti) e come base dei test.
"""
import copy

from scripts import investment
from tests.test_sheet_rules import load

MSG = {"kind": "messaggio_utente", "ref": "messaggio dell'utente del 2026-03-01 (dato sintetico)", "date": "2026-03-01",
       "examined": False}


def doc_source(name, day="2026-02-15"):
    return {"kind": "documento", "ref": f"{name} del {day}, incollato dall'utente (dato sintetico)", "date": day,
            "examined": True}


def msg():
    return copy.deepcopy(MSG)


def complete_return():
    validate, d = load("investment-return-analyzer")
    d["outcome"] = "COMPLETO"
    d["outcome_reason"] = None
    d["flows"]["status"] = "VERIFICATO"
    d["flows"]["source"] = doc_source("piano dei flussi")
    d["discount_rate"]["status"] = "DICHIARATO"
    d["discount_rate"]["source"] = msg()
    r = d["results"]
    r["npv"]["status"] = "DICHIARATO"
    for k in ("roi", "payback", "irr"):
        if r[k]["value"] is not None:
            r[k]["status"] = "VERIFICATO"
    return validate, d


def complete_sensitivity():
    validate, d = load("sensitivity-analyzer")
    d["outcome"] = "COMPLETO"
    d["outcome_reason"] = None
    d["base_flows"]["status"] = "VERIFICATO"
    d["base_flows"]["source"] = doc_source("piano dei flussi")
    d["discount_rate"]["status"] = "DICHIARATO"
    d["discount_rate"]["source"] = msg()
    for a in d["alternatives"]:
        a["status"] = "DICHIARATO"
        a["source"] = msg()
    r = d["results"]
    r["base_npv"]["status"] = "DICHIARATO"
    for v in r["alternatives"].values():
        v["status"] = "DICHIARATO"
    return validate, d


def complete_cost():
    validate, d = load("investment-cost-analyzer")
    d["items"] = [i for i in d["items"] if i["id"] in ("C1", "C2", "C3")]
    for i in d["items"]:
        i["status"] = "VERIFICATO"
        i["source"] = doc_source("preventivo del fornitore", "2026-02-10")
        i["approximate"] = None
    ctx = d["context"]
    ctx["declarations"]["residual"] = "nessun valore residuo"
    ctx["refs"]["residual"] = "messaggio dell'utente del 2026-03-01: «nessun valore residuo»"
    ctx["items_complete"] = True
    ctx["refs"]["items_complete"] = "messaggio dell'utente del 2026-03-01: «non ci sono altre voci di costo»"
    d["outcome"] = "COMPLETO"
    d["outcome_reason"] = None
    d["results"] = {"capex_total": {"value": 55000, "status": "VERIFICATO"}, "opex_total": {"value": 2000, "status": "VERIFICATO"},
                    "total": {"value": 57000, "status": "VERIFICATO"}, "summed_ids": ["C1", "C2", "C3"],
                    "missing_ids": [], "not_summed_ids": [], "partial": False}
    return validate, d


def complete_cash_flow():
    """Flussi da documenti che obbligano le parti (contratto, ordine), saldo iniziale da estratto conto."""
    validate, d = load("cash-flow-simulator")
    ctx = d["context"]
    ctx["horizon_periods"] = 2
    ctx["refs"]["horizon_periods"] = "messaggio dell'utente del 2026-03-01: «orizzonte 2 anni»"
    ctx["declarations"]["residual"] = "nessun valore residuo"
    ctx["refs"]["residual"] = "messaggio dell'utente del 2026-03-01: «nessun valore residuo»"
    ctx["opening_balance"]["status"] = "VERIFICATO"
    ctx["opening_balance"]["source"] = doc_source("estratto conto al 2026-02-28", "2026-02-28")
    d["flows"] = [f for f in d["flows"] if f["id"] in ("F1", "F2", "F3", "F5", "F6")]
    for f in d["flows"]:
        f["status"] = "VERIFICATO"
        f["source"] = doc_source("contratto di fornitura firmato", "2026-02-10")
        f["approximate"] = None
    d["outcome"] = "COMPLETO"
    d["outcome_reason"] = None
    bal = investment.cumulative([-50000, 20000, 25000], ctx["opening_balance"]["value"])
    d["results"] = {
        "net_by_period": [{"period": 0, "net": -50000, "status": "VERIFICATO", "complete": True},
                          {"period": 1, "net": 20000, "status": "VERIFICATO", "complete": True},
                          {"period": 2, "net": 25000, "status": "VERIFICATO", "complete": True}],
        "total_net": {"value": -5000, "status": "VERIFICATO"},
        "cumulative": {"through_period": 2, "balances": bal["balances"], "minimum_balance": bal["minimum_balance"],
                       "funding_gap": bal["funding_gap"], "status": "VERIFICATO"},
        "summed_ids": ["F1", "F2", "F3", "F5", "F6"], "missing_ids": [], "not_summed_ids": [], "partial": False}
    return validate, d


def complete_financing():
    """Credito e leasing con tutte le condizioni lette nelle offerte esaminate; perimetro pieno."""
    import math
    validate, d = load("financing-scenario-comparator")
    by_id = {sc["id"]: sc for sc in d["scenarios"]}
    d["scenarios"] = [by_id["S2"], by_id["S3"]]
    b, c = d["scenarios"]
    bank = doc_source("offerta della banca A", "2026-02-10")
    lease = doc_source("offerta di leasing", "2026-02-12")

    def term(v, u):
        return {"value": v, "unit": u, "status": "VERIFICATO", "source": copy.deepcopy(bank), "note": None}
    b["note"] = None
    b["terms"] = {"principal": term(100000, "EUR"), "periodic_rate": term(0.06, "anno"), "periods": term(5, "anno"),
                  "upfront_fee": term(0, "EUR"), "collateral": term("fideiussione dei soci", None)}
    for t in c["terms"].values():
        if t.get("value") is not None:
            t["status"] = "VERIFICATO"
            t["source"] = copy.deepcopy(lease)
    d["context"]["declarations"]["contributions"] = "nessun contributo previsto"
    rb = investment.loan_schedule(100000, 0.06, 5)
    d["outcome"] = "COMPLETO"
    d["outcome_reason"] = None
    d["results"] = {"by_scenario": [
        {"scenario_id": "S2", "method": "loan_schedule", "installment": rb[0]["payment"],
         "total_interest": math.fsum(r["interest"] for r in rb), "total_nominal_outflows": math.fsum(r["payment"] for r in rb),
         "status": "VERIFICATO"},
        {"scenario_id": "S3", "method": "pagamenti_espliciti", "installment": 22000, "total_interest": None,
         "total_nominal_outflows": 125000, "status": "VERIFICATO"}],
        "not_computed_ids": [], "comparable_horizon": True, "partial": False}
    return validate, d


def complete_decision():
    """Due criteri dichiarati, tre alternative, ogni coppia con evidenza da documento esaminato; nessuna lacuna."""
    validate, d = load("investment-decision-support")
    d["criteria"] = d["criteria"][:2]
    ev = {e["id"]: e for e in d["evidence"]}
    ev["E3"].update(value=70000, unit="EUR", status="VERIFICATO")
    ev["E6"].update(text="Vendita senza recesso, da condizioni del fornitore", status="VERIFICATO")
    ev["E1"].update(value=None, unit=None, status="NON_APPLICABILE", source=None,
                    note="Nessun esborso: senza intervento non c'è acquisto (dichiarato dall'utente)")
    ev["E5"]["text"] = "Contratto con recesso anticipato"
    for e in d["evidence"]:
        if e["status"] != "NON_APPLICABILE":
            e["status"] = "VERIFICATO"
            e["source"] = doc_source("documentazione del fornitore", "2026-02-20")
    d["gaps"] = []
    d["questions"] = []
    d["outcome"] = "COMPLETO"
    d["outcome_reason"] = None
    d["results"] = {"coverage": [
        {"alternative_id": a, "covered_criteria": ["C1", "C2"], "uncovered_criteria": []} for a in ("A1", "A2", "A3")],
        "units_mismatch": [], "partial": False}
    return validate, d


def complete_scenarios():
    """Baseline e due alternative: importi da documenti esaminati, volumi dichiarati dall'utente; nessuna ipotesi aperta."""
    validate, d = load("investment-scenario-designer")
    a = {x["id"]: x for x in d["assumptions"]}
    quote = doc_source("preventivo del fornitore", "2026-02-20")
    a["H2"].update(status="VERIFICATO", source=doc_source("consuntivo dei costi 2025", "2026-01-31"))
    a["H4"].update(status="DICHIARATO", source=msg())
    a["H5"].update(value=6000, status="VERIFICATO", source=copy.deepcopy(quote))
    a["H6"].update(status="NON_APPLICABILE", source=None, note="L'utente dichiara che nessun contributo è richiesto")
    a["H7"].update(value=24000, status="VERIFICATO", source=copy.deepcopy(quote))
    d["outcome"] = "COMPLETO"
    d["outcome_reason"] = None
    d["questions"] = []
    open_st = {"MANCANTE", "DA_CONFERMARE", "CONFLITTO_FONTI", "NON_VERIFICABILE", "PROPOSTA"}
    d["results"]["by_scenario"] = [
        {"scenario_id": sc["id"], "assumption_ids": [x["id"] for x in d["assumptions"] if x["scenario_id"] == sc["id"]],
         "open_ids": [x["id"] for x in d["assumptions"] if x["scenario_id"] == sc["id"] and x["status"] in open_st],
         "hypothesis_ids": [x["id"] for x in d["assumptions"] if x["scenario_id"] == sc["id"] and x["status"] == "IPOTESI"],
         "ready": True} for sc in d["scenarios"]]
    d["results"]["partial"] = False
    return validate, d


BUILDERS = {
    "investment-scenario-designer": complete_scenarios,
    "investment-decision-support": complete_decision,
    "financing-scenario-comparator": complete_financing,
    "cash-flow-simulator": complete_cash_flow,
    "investment-cost-analyzer": complete_cost,
    "sensitivity-analyzer": complete_sensitivity,
    "investment-return-analyzer": complete_return,
}
