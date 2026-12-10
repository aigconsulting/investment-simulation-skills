#!/usr/bin/env python3
"""Valida una scheda di analisi dei ritorni (VAN, ROI, payback, TIR) e la ricalcola con il motore.

Controlla forma, coerenza e ricalcolabilità, non la bontà dell'investimento né le fonti.
Regole: flussi e tasso mai inventati (null se ignoti) né sostituiti con zero; tasso e flussi nello stesso
periodo (nessuna conversione automatica); risultati uguali a quelli di scripts/investment.py; stato dei
risultati non migliore dei dati di partenza; nessun rendimento garantito, ammissibilità, merito
creditizio o classifica.
"""
import json
import math
import os
import re
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import investment  # noqa: E402

STATUSES = {
    "VERIFICATO", "DICHIARATO", "DA_CONFERMARE", "NON_VERIFICABILE", "CONFLITTO_FONTI",
    "IPOTESI", "PROPOSTA", "DECISIONE_APPROVATA", "MANCANTE", "NON_APPLICABILE",
}
OUTCOMES = {"COMPLETO", "PARZIALE", "BLOCCATO_DA_DATI"}
PERIODS = {"anno", "semestre", "trimestre", "mese"}
BASES = {"nominale", "reale"}
DECLARATIONS = ("taxes", "inflation", "working_capital", "residual")
RANK = {"VERIFICATO": 4, "DECISIONE_APPROVATA": 4, "DICHIARATO": 3, "DA_CONFERMARE": 2, "PROPOSTA": 1, "IPOTESI": 1}
FORBIDDEN_KEYS = {
    "rendimento_garantito", "garantito", "guaranteed_return", "ammissibile", "eligible",
    "merito_creditizio", "creditworthiness", "approvato", "raccomandazione", "ranking", "best_option",
    "alternativa_migliore",
}
PARTIAL_DATE = re.compile(r"^\d{4}(-\d{2}(-\d{2})?)?$")
TOL = 1e-9


def _iso(v):
    if not isinstance(v, str) or not PARTIAL_DATE.match(v):
        return False
    try:
        date.fromisoformat(v if len(v) == 10 else v + ("-01" if len(v) == 7 else "-01-01"))
        return True
    except ValueError:
        return False


def _full_date(v):
    try:
        date.fromisoformat(v)
        return True
    except (TypeError, ValueError):
        return False


def _text(v):
    return isinstance(v, str) and v.strip() != ""


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _close(a, b):
    return abs(a - b) <= TOL * max(1.0, abs(a), abs(b))


def _walk(node, path, errors):
    if isinstance(node, dict):
        for k, v in node.items():
            if k in FORBIDDEN_KEYS:
                errors.append(f"{path}.{k}: campo non ammesso (nessun rendimento garantito, ammissibilità, merito creditizio o classifica)")
            _walk(v, f"{path}.{k}", errors)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            _walk(v, f"{path}[{i}]", errors)


def _check_source(obj, tag, errors):
    src = obj.get("source")
    status = obj.get("status")
    if src is not None:
        if not isinstance(src, dict) or not _text(src.get("ref")):
            errors.append(f"{tag}.source: oggetto con ref oppure null")
            return
        if src.get("date") is not None and not _iso(src.get("date")):
            errors.append(f"{tag}.source.date: data AAAA, AAAA-MM o AAAA-MM-GG oppure null")
        if not isinstance(src.get("examined"), bool):
            errors.append(f"{tag}.source.examined: true o false")
    if status == "VERIFICATO" and not (isinstance(src, dict) and src.get("examined") is True and _iso(src.get("date"))):
        errors.append(f"{tag}: VERIFICATO richiede fonte esaminata e datata")
    if status == "DICHIARATO" and not (isinstance(src, dict) and _text(src.get("ref"))):
        errors.append(f"{tag}: DICHIARATO richiede un riferimento alla fonte")


def validate(doc):
    errors = []
    if not isinstance(doc, dict):
        return ["radice: deve essere un oggetto"]
    _walk(doc, "$", errors)

    ctx = doc.get("context")
    if not isinstance(ctx, dict):
        errors.append("context: mancante")
        ctx = {}
    if not _text(ctx.get("scenario_id")):
        errors.append("context.scenario_id: richiesto")
    for f in ("currency", "perspective", "baseline"):
        if ctx.get(f) is not None and not _text(ctx.get(f)):
            errors.append(f"context.{f}: testo oppure null se non fornito (non un segnaposto)")
    unit = ctx.get("period_unit")
    if unit is not None and unit not in PERIODS:
        errors.append(f"context.period_unit: uno tra {sorted(PERIODS)} oppure null")
    horizon = ctx.get("horizon_periods")
    if horizon is not None and (isinstance(horizon, bool) or not isinstance(horizon, int) or horizon < 1):
        errors.append("context.horizon_periods: intero positivo oppure null")
    decl = ctx.get("declarations")
    if not isinstance(decl, dict):
        errors.append("context.declarations: oggetto con imposte, inflazione, capitale circolante e residuo")
        decl = {}
    for k in DECLARATIONS:
        if k not in decl or (decl[k] is not None and not _text(decl[k])):
            errors.append(f"context.declarations.{k}: testo (incluso/escluso/valore) oppure null se ignoto")
    if not _full_date(ctx.get("as_of")):
        errors.append("context.as_of: data ISO richiesta")

    outcome = doc.get("outcome")
    if outcome not in OUTCOMES:
        errors.append(f"outcome: uno tra {sorted(OUTCOMES)}")
    elif outcome != "COMPLETO" and not _text(doc.get("outcome_reason")):
        errors.append("outcome_reason: motivo richiesto per un esito non COMPLETO")

    # flussi
    flows = doc.get("flows")
    values = None
    partial = False
    flows_status = None
    if not isinstance(flows, dict):
        errors.append("flows: oggetto richiesto (values null se ignoti)")
    else:
        flows_status = flows.get("status")
        if flows_status not in STATUSES:
            errors.append("flows.status: fuori dal vocabolario comune")
        values = flows.get("values")
        if (isinstance(values, list) and values and any(x is None for x in values)
                and all(x is None or _num(x) for x in values)):
            # flussi parzialmente noti: ammessi solo come scheda bloccata, senza calcoli
            if flows_status != "MANCANTE" or outcome != "BLOCCATO_DA_DATI" or doc.get("results") not in (None, {}):
                errors.append("flows.values: valori null interni ammessi solo con stato MANCANTE, esito BLOCCATO_DA_DATI e results null (un flusso ignoto non è zero)")
            elif horizon is not None and len(values) != horizon + 1:
                errors.append(f"flows.values: {horizon + 1} valori attesi (periodo 0 + {horizon} periodi), trovati {len(values)}")
            values = None
            partial = True
        elif values is not None:
            if not isinstance(values, list) or not values or not all(_num(x) for x in values):
                errors.append("flows.values: elenco di numeri finiti oppure null (un flusso ignoto non è zero né null interno)")
                values = None
            elif horizon is not None and len(values) != horizon + 1:
                errors.append(f"flows.values: {horizon + 1} valori attesi (periodo 0 + {horizon} periodi), trovati {len(values)}")
            if flows_status in ("MANCANTE", "NON_APPLICABILE"):
                errors.append("flows: con valori presenti lo stato non può essere MANCANTE o NON_APPLICABILE")
        elif flows_status != "MANCANTE" and not partial:
            errors.append("flows: valori null richiedono stato MANCANTE")
        _check_source(flows, "flows", errors)

    # tasso
    dr = doc.get("discount_rate")
    rate = None
    rate_status = None
    if not isinstance(dr, dict):
        errors.append("discount_rate: oggetto richiesto (value null se non fornito)")
    else:
        rate_status = dr.get("status")
        if rate_status not in STATUSES:
            errors.append("discount_rate.status: fuori dal vocabolario comune")
        rate = dr.get("value")
        if rate is not None:
            if not _num(rate) or rate <= -1:
                errors.append("discount_rate.value: frazione per periodo maggiore di -1 oppure null")
                rate = None
            if dr.get("period") != unit:
                errors.append("discount_rate.period: deve coincidere con context.period_unit (nessuna conversione automatica di tassi annuali in periodali)")
            if dr.get("basis") is not None and dr.get("basis") not in BASES:
                errors.append(f"discount_rate.basis: uno tra {sorted(BASES)} oppure null se l'utente non l'ha indicato (non si deduce)")
            if rate_status in ("MANCANTE", "NON_APPLICABILE"):
                errors.append("discount_rate: con un valore lo stato non può essere MANCANTE o NON_APPLICABILE")
        elif rate_status != "MANCANTE":
            errors.append("discount_rate: value null richiede stato MANCANTE")
        _check_source(dr, "discount_rate", errors)

    results = doc.get("results")
    if values is None:
        if results not in (None, {}):
            errors.append("results: senza flussi non si calcola nulla (results null)")
        if outcome not in (None, "BLOCCATO_DA_DATI") and outcome in OUTCOMES:
            errors.append("outcome: senza flussi l'esito è BLOCCATO_DA_DATI")
        return errors
    if outcome == "BLOCCATO_DA_DATI":
        errors.append("outcome: con flussi presenti BLOCCATO_DA_DATI non è coerente")
    if not isinstance(results, dict):
        errors.append("results: oggetto richiesto")
        return errors

    flow_rank = RANK.get(flows_status, 0)

    def check_status(tag, res, limit_rank):
        st = res.get("status")
        if st not in STATUSES:
            errors.append(f"{tag}.status: fuori dal vocabolario comune")
        elif res.get("value") is None:
            if st not in ("MANCANTE", "NON_APPLICABILE", "NON_VERIFICABILE"):
                errors.append(f"{tag}: valore null con stato {st}: usare MANCANTE, NON_APPLICABILE o NON_VERIFICABILE")
        elif RANK.get(st, 0) > limit_rank:
            errors.append(f"{tag}.status: {st} migliore del più debole fra i dati di partenza")

    # VAN
    npv_res = results.get("npv")
    if not isinstance(npv_res, dict):
        errors.append("results.npv: oggetto richiesto (value null senza tasso)")
    else:
        if rate is None:
            if npv_res.get("value") is not None:
                errors.append("results.npv: senza tasso di sconto il VAN è null")
        else:
            exp = investment.npv(values, rate)
            if not _num(npv_res.get("value")) or not _close(npv_res["value"], exp):
                errors.append(f"results.npv.value: ricalcolo col motore = {exp!r}")
        check_status("results.npv", npv_res, min(flow_rank, RANK.get(rate_status, 0)))

    # ROI
    roi_res = results.get("roi")
    if not isinstance(roi_res, dict):
        errors.append("results.roi: oggetto richiesto")
    else:
        exp = investment.roi(values)
        got = roi_res.get("value")
        if (exp is None) != (got is None) or (exp is not None and not (_num(got) and _close(got, exp))):
            errors.append(f"results.roi.value: ricalcolo col motore = {exp!r}")
        check_status("results.roi", roi_res, flow_rank)

    # payback
    pb = results.get("payback")
    if not isinstance(pb, dict):
        errors.append("results.payback: oggetto richiesto")
    else:
        exp = investment.payback(values)
        got = pb.get("value")
        if (exp is None) != (got is None) or (exp is not None and not (_num(got) and _close(got, exp))):
            errors.append(f"results.payback.value: ricalcolo col motore = {exp!r}")
        if exp is not None:
            later_negative = any(x < 0 for x in values[int(math.floor(exp)) + 1:])
            if later_negative and pb.get("caveat_later_negative") is not True:
                errors.append("results.payback: flussi negativi dopo il recupero: caveat_later_negative deve essere true")
        check_status("results.payback", pb, flow_rank)

    # TIR
    ir = results.get("irr")
    if not isinstance(ir, dict):
        errors.append("results.irr: oggetto richiesto")
    else:
        exp = investment.irr(values)
        got = ir.get("value")
        if (exp["value"] is None) != (got is None) or (exp["value"] is not None and not (_num(got) and _close(got, exp["value"]))):
            errors.append(f"results.irr.value: ricalcolo col motore = {exp['value']!r}")
        if ir.get("engine_status") != exp["status"]:
            errors.append(f"results.irr.engine_status: ricalcolo col motore = {exp['status']!r}")
        check_status("results.irr", ir, flow_rank)

    if not isinstance(doc.get("limits"), list) or not doc.get("limits") or not all(_text(x) for x in doc["limits"]):
        errors.append("limits: elenco non vuoto di limiti e avvertenze richiesto")

    if outcome == "COMPLETO":
        if rate is None:
            errors.append("outcome COMPLETO incompatibile con tasso di sconto mancante")
        elif dr.get("basis") is None:
            errors.append("outcome COMPLETO incompatibile con tasso nominale/reale non indicato")
        if any(decl.get(k) is None for k in DECLARATIONS) or ctx.get("perspective") is None or unit is None or horizon is None:
            errors.append("outcome COMPLETO incompatibile con perimetro incompleto (periodo, orizzonte, prospettiva, imposte, inflazione, capitale circolante, residuo)")
    return errors


def main(argv):
    if len(argv) != 2:
        print("uso: validate_return_analysis.py <scheda.json>", file=sys.stderr)
        return 2
    try:
        with open(argv[1], encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"FAIL: {exc}")
        return 1
    errors = validate(doc)
    for e in errors:
        print("ERRORE:", e)
    print("PASS" if not errors else f"FAIL: {len(errors)} errori")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
