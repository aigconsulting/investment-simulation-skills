"""Deterministic periodic cash-flow metrics and sheet aggregations. No financial or eligibility assumptions.

Operazioni deterministiche usate dalle skill e dai validatori: nessun dato ignoto diventa zero
(somme vuote = None), nessuna conversione di valuta o di tasso, nessun giudizio.
"""
import json
import math
import sys


def number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("Expected finite number")
    if not math.isfinite(value):
        raise ValueError("Expected finite number")
    return float(value)


def flows(values):
    if not isinstance(values, (list, tuple)) or not values:
        raise ValueError("Nonempty cash-flow sequence required")
    return [number(x) for x in values]


def rate(value):
    r = number(value)
    if r <= -1:
        raise ValueError("Rate must exceed -1")
    return r


def finite_result(value):
    if not math.isfinite(value):
        raise ValueError("Result outside numerical range")
    return value


def npv(values, discount_rate):
    f, r = flows(values), rate(discount_rate)
    # Backward recurrence avoids forming very large discount powers.
    result = 0.0
    for v in reversed(f):
        result = finite_result(v + result / (1 + r))
    return result


def cumulative(values, opening_balance):
    balance = number(opening_balance)
    balances = [balance]
    for v in flows(values):
        balance = finite_result(balance + v)
        balances.append(balance)
    return {"balances": balances[1:], "minimum_balance": min(balances),
            "funding_gap": max(0.0, -min(balances))}


def roi(values):
    f = flows(values)
    outflows = math.fsum(-x for x in f if x < 0)
    return finite_result(math.fsum(f) / outflows) if outflows else None


def payback(values):
    f = flows(values)
    if f[0] >= 0:
        return None
    balance = f[0]
    for period, amount in enumerate(f[1:], 1):
        next_balance = finite_result(balance + amount)
        if balance < 0 <= next_balance:
            return period - 1 + (-balance / amount)
        balance = next_balance
    return None


def irr(values):
    f = flows(values)
    signs = [1 if x > 0 else -1 for x in f if x != 0]
    changes = sum(a != b for a, b in zip(signs, signs[1:]))
    if changes != 1:
        return {"value": None, "status": "NON_UNIQUE_OR_UNDEFINED"}
    # Scale flows to reduce avoidable overflow; bracket a root on a bounded domain.
    scale = max(abs(x) for x in f)
    f = [x / scale for x in f]
    lo, hi = -0.999999, 1.0
    def objective(r):
        # For negative rates, multiply NPV by (1+r)^n: same sign, stable recurrence.
        if r < 0:
            s = 0.0
            for v in f:
                s = s * (1 + r) + v
            return s
        return npv(f, r)
    a, b = objective(lo), objective(hi)
    while a != 0 and b != 0 and (a > 0) == (b > 0) and hi < 1e6:
        hi = min(hi * 2 + 1, 1e6)
        b = objective(hi)
    if a == 0:
        return {"value": lo, "status": "OK"}
    if b == 0:
        return {"value": hi, "status": "OK"}
    if (a > 0) == (b > 0):
        return {"value": None, "status": "OUTSIDE_SEARCH_RANGE"}
    for _ in range(200):
        mid = (lo + hi) / 2
        m = objective(mid)
        if m == 0 or hi - lo <= 1e-12 * max(1.0, abs(mid)):
            return {"value": mid, "status": "OK"}
        if (m > 0) == (a > 0):
            lo, a = mid, m
        else:
            hi = mid
    return {"value": None, "status": "NO_CONVERGENCE"}


def tco(costs, residual_value, discount_rate):
    c = flows(costs)
    residual = number(residual_value)
    if any(x < 0 for x in c) or residual < 0:
        raise ValueError("Costs and residual must be nonnegative")
    adjusted = c.copy()
    adjusted[-1] -= residual
    return {"nominal": finite_result(math.fsum(adjusted)),
            "discounted": npv(adjusted, discount_rate)}


def loan_schedule(principal, periodic_rate, periods):
    p, r = number(principal), number(periodic_rate)
    if p <= 0 or r < 0 or type(periods) is not int or not 1 <= periods <= 1200:
        raise ValueError("Positive principal, nonnegative rate and 1–1200 periods required")
    payment = p / periods if r == 0 else finite_result(p * r / -math.expm1(-periods * math.log1p(r)))
    balance = p
    rows = []
    for period in range(1, periods + 1):
        interest = finite_result(balance * r)
        capital = balance if period == periods else min(balance, max(0.0, payment - interest))
        balance = max(0.0, balance - capital)
        rows.append({"period": period, "payment": finite_result(capital + interest),
                     "interest": interest, "principal": capital, "balance": balance})
    return rows


def sensitivity_npv(base, alternatives, discount_rate):
    f = flows(base)
    if not isinstance(alternatives, dict):
        raise ValueError("Named alternatives required")
    benchmark = npv(f, discount_rate)
    result = {}
    for name, candidate in alternatives.items():
        candidate = flows(candidate)
        if len(candidate) != len(f):
            raise ValueError("Alternatives must share the same horizon")
        value = npv(candidate, discount_rate)
        result[name] = {"npv": value, "delta": finite_result(value - benchmark)}
    return {"base_npv": benchmark, "alternatives": result}


def sum_nominal(values):
    """Somma nominale degli importi noti; None se l'elenco è vuoto (mai 0 per assenza di dati)."""
    if not isinstance(values, (list, tuple)):
        raise ValueError("Sequence of amounts required")
    f = [number(x) for x in values]
    return finite_result(math.fsum(f)) if f else None


def net_by_period(flows, horizon):
    """Netto per periodo 0..horizon da flussi con segno: [{period, amount}]; None nei periodi senza flussi."""
    if type(horizon) is not int or horizon < 0:
        raise ValueError("Nonnegative integer horizon required")
    if not isinstance(flows, (list, tuple)):
        raise ValueError("Sequence of flows required")
    by = {p: [] for p in range(horizon + 1)}
    for item in flows:
        if not isinstance(item, dict):
            raise ValueError("Each flow needs period and amount")
        p = item.get("period")
        if type(p) is not int or p not in by:
            raise ValueError("Flow period outside 0..horizon")
        by[p].append(number(item.get("amount")))
    return [{"period": p, "net": finite_result(math.fsum(v)) if v else None} for p, v in by.items()]


def loan_summary(principal, periodic_rate, periods):
    """Rata (prima), interessi totali e pagamenti totali di loan_schedule."""
    rows = loan_schedule(principal, periodic_rate, periods)
    return {"installment": rows[0]["payment"],
            "total_interest": finite_result(math.fsum(r["interest"] for r in rows)),
            "total_payments": finite_result(math.fsum(r["payment"] for r in rows))}


def scale_flows(values, factors):
    """Flussi alternativi da flussi netti: ogni periodo moltiplicato per il suo fattore (1 = invariato)."""
    f, k = flows(values), flows(factors)
    if len(k) != len(f):
        raise ValueError("One factor per period required")
    return [finite_result(a * b) for a, b in zip(f, k)]


def component_flows(components, factors):
    """Flussi netti da componenti con segno ({nome: valori}) e fattori per componente (assente = 1)."""
    if not isinstance(components, dict) or not components:
        raise ValueError("Named components required")
    if not isinstance(factors, dict) or any(name not in components for name in factors):
        raise ValueError("Factors only for existing components")
    series = {name: flows(v) for name, v in components.items()}
    n = {len(v) for v in series.values()}
    if len(n) != 1:
        raise ValueError("Components must share the same horizon")
    k = {name: number(factors.get(name, 1)) for name in series}
    return [finite_result(math.fsum(series[name][t] * k[name] for name in series)) for t in range(n.pop())]


SOLID_STATUSES = {"VERIFICATO", "DICHIARATO", "DECISIONE_APPROVATA"}
OPEN_STATUSES = {"MANCANTE", "DA_CONFERMARE", "CONFLITTO_FONTI", "NON_VERIFICABILE", "PROPOSTA"}
MONETARY_KINDS = {"prezzo", "costo", "beneficio", "investimento", "contributo"}


def coverage(alternatives, criteria, evidence):
    """Copertura di una scheda di decisione: per alternativa i criteri con evidenza solida o NON_APPLICABILE.

    alternatives e criteria: identificativi nell'ordine della scheda; evidence: oggetti con alternative_id,
    criterion_id, status, value, text, unit. Nessun punteggio né ordinamento.
    """
    if not all(isinstance(x, (list, tuple)) for x in (alternatives, criteria, evidence)):
        raise ValueError("Sequences of alternatives, criteria and evidence required")
    ev = [e for e in evidence if isinstance(e, dict)]

    def covers(e, aid, cid):
        if e.get("alternative_id") != aid or e.get("criterion_id") != cid:
            return False
        return e.get("status") == "NON_APPLICABILE" or (
            e.get("status") in SOLID_STATUSES and (e.get("value") is not None or e.get("text") is not None))

    rows = []
    for aid in alternatives:
        cov = [cid for cid in criteria if any(covers(e, aid, cid) for e in ev)]
        rows.append({"alternative_id": aid, "covered_criteria": cov,
                     "uncovered_criteria": [cid for cid in criteria if cid not in cov]})
    mismatch = []
    for cid in criteria:
        units = {e.get("unit") for e in ev if e.get("criterion_id") == cid and isinstance(e.get("value"), (int, float))
                 and not isinstance(e.get("value"), bool) and isinstance(e.get("unit"), str) and e["unit"].strip()}
        if len(units) > 1:
            mismatch.append(cid)
    return {"coverage": rows, "units_mismatch": mismatch}


def readiness(scenarios, assumptions, currency):
    """Stato di preparazione degli scenari: ipotesi aperte, ipotesi di lavoro, pronto o no (nessun giudizio).

    scenarios: [{id, kind}] nell'ordine della scheda; assumptions: [{id, scenario_id, kind, value, unit, status}];
    currency: valuta della scheda o None. Aperta = stato non risolto o solo proposto, o importo in valuta diversa.
    """
    if not isinstance(scenarios, (list, tuple)) or not isinstance(assumptions, (list, tuple)):
        raise ValueError("Sequences of scenarios and assumptions required")
    by = {s["id"]: {"ids": [], "open": [], "hyp": []} for s in scenarios if isinstance(s, dict)}
    for a in assumptions:
        if not isinstance(a, dict) or a.get("scenario_id") not in by:
            continue
        rec = by[a["scenario_id"]]
        mismatch = a.get("kind") in MONETARY_KINDS and a.get("value") is not None and (currency is None or a.get("unit") != currency)
        rec["ids"].append(a.get("id"))
        if a.get("status") in OPEN_STATUSES or mismatch:
            rec["open"].append(a.get("id"))
        if a.get("status") == "IPOTESI":
            rec["hyp"].append(a.get("id"))
    rows = [{"scenario_id": sid, "assumption_ids": r["ids"], "open_ids": r["open"], "hypothesis_ids": r["hyp"],
             "ready": bool(r["ids"]) and not r["open"]} for sid, r in by.items()]
    baseline = next((s["id"] for s in scenarios if isinstance(s, dict) and s.get("kind") == "baseline"), None)
    return {"by_scenario": rows, "baseline_id": baseline}


OPERATIONS = {"npv": npv, "cumulative": cumulative, "roi": roi, "payback": payback,
              "irr": irr, "tco": tco, "loan_schedule": loan_schedule,
              "sensitivity_npv": sensitivity_npv, "sum_nominal": sum_nominal,
              "net_by_period": net_by_period, "loan_summary": loan_summary,
              "coverage": coverage, "readiness": readiness, "scale_flows": scale_flows,
              "component_flows": component_flows}


def main():
    if len(sys.argv) != 2:
        raise ValueError("Usage: python3 scripts/investment.py input.json")
    with open(sys.argv[1], encoding="utf-8") as file:
        request = json.load(file)
    operation = request["operation"]
    if operation not in OPERATIONS:
        raise ValueError("Unknown operation")
    print(json.dumps({"operation": operation, "result": OPERATIONS[operation](**request["inputs"])},
                     allow_nan=False, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, TypeError, ArithmeticError, OSError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        sys.exit(2)
