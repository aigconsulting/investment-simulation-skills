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
import sheet_rules  # noqa: E402

STATUSES = {
    "VERIFICATO", "DICHIARATO", "DA_CONFERMARE", "NON_VERIFICABILE", "CONFLITTO_FONTI",
    "IPOTESI", "PROPOSTA", "DECISIONE_APPROVATA", "MANCANTE", "NON_APPLICABILE",
}
OUTCOMES = {"COMPLETO", "PARZIALE", "BLOCCATO_DA_DATI"}
PERIODS = {"anno", "semestre", "trimestre", "mese"}
BASES = {"nominale", "reale"}
DECLARATIONS = ("taxes", "inflation", "working_capital", "residual")
# campi del perimetro che richiedono una citazione in context.refs (mai dedotti)
REF_FIELDS = ("currency", "period_unit", "horizon_periods", "perspective", "baseline", "period0_label") + DECLARATIONS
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
    sheet_rules.walk(node, path, errors, FORBIDDEN_KEYS, "nessun rendimento garantito, ammissibilità, merito creditizio o classifica")


def _check_source(obj, tag, errors, as_of=None, has_value=False):
    """Fonte nella forma comune (sheet_rules) e conflitto; ritorna (documento non esaminato, conflitto valido)."""
    st = obj.get("status")
    _ok, unexamined = sheet_rules.status_source(st, obj.get("source"), tag, errors, as_of)
    conflict = sheet_rules.check_conflict(st, obj.get("conflict_sources"), has_value, tag, errors, as_of)
    return unexamined, conflict


def validate(doc):
    errors = []
    if not isinstance(doc, dict):
        return ["radice: deve essere un oggetto"]
    _walk(doc, "$", errors)
    sheet_rules.check_refused(doc, errors)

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
    as_of = sheet_rules.full_date(ctx.get("as_of"))
    sheet_rules.check_unit(ctx.get("currency"), "context.currency", errors)
    refs_missing = sheet_rules.check_refs(ctx, REF_FIELDS, errors)
    sheet_rules.check_period0(ctx, errors)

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
        elif flows_status not in ("MANCANTE", "CONFLITTO_FONTI") and not partial:
            errors.append("flows: valori null richiedono stato MANCANTE (o CONFLITTO_FONTI con le fonti in conflict_sources)")
        _check_source(flows, "flows", errors, as_of, has_value=flows.get("values") is not None)

    # periodo non dichiarato (regola unica, come sensitivity): niente calcoli, flussi al massimo DA_CONFERMARE
    if values is not None and (unit is None or horizon is None):
        if RANK.get(flows_status, 0) > RANK["DA_CONFERMARE"]:
            errors.append("flows: periodo o orizzonte non dichiarati dall'utente: stato DA_CONFERMARE (o IPOTESI), non " + str(flows_status))
        values = None
        no_period = True
    else:
        no_period = False

    # tasso (regole comuni a return e sensitivity: sheet_rules.check_discount_rate)
    dr, rate, rate_status = sheet_rules.check_discount_rate(doc, unit, as_of, errors)

    # valori dichiarati da terzi (per esempio TIR di un consulente): registrati, mai ricalcolati né usati per ordinare
    dv = doc.get("declared_values")
    if dv is not None:
        if not isinstance(dv, list):
            errors.append("declared_values: elenco di {label, declared_value, unit, status, source, note} oppure assente")
            dv = []
        for i, v in enumerate(dv):
            tag = f"declared_values[{i}]"
            if not isinstance(v, dict):
                errors.append(f"{tag}: oggetto richiesto")
                continue
            if not _text(v.get("label")) or sheet_rules.placeholder(v.get("label")) or sheet_rules.MERIT.search(v["label"]):
                errors.append(f"{tag}.label: descrizione del valore dichiarato (nessuna frase di merito o classifica)")
            if not _num(v.get("declared_value")):
                errors.append(f"{tag}.declared_value: numero dichiarato dall'utente o dal documento (non ricalcolato)")
            if not _text(v.get("unit")):
                errors.append(f"{tag}.unit: unità del valore richiesta")
            sheet_rules.check_unit(v.get("unit"), f"{tag}.unit", errors)
            if v.get("status") not in ("DICHIARATO", "VERIFICATO"):
                errors.append(f"{tag}.status: DICHIARATO (o VERIFICATO se letto in un documento esaminato): è un valore di terzi, non un risultato")
            sheet_rules.status_source(v.get("status"), v.get("source"), tag, errors, as_of)
            if v.get("source") is None:
                errors.append(f"{tag}.source: fonte richiesta")
            if v.get("note") is not None and (not _text(v["note"]) or sheet_rules.MERIT.search(v["note"])):
                errors.append(f"{tag}.note: testo senza frasi di merito oppure null")

    results = doc.get("results")
    if values is None:
        if results not in (None, {}):
            errors.append("results: senza flussi completi, periodo e orizzonte dichiarati non si calcola nulla (results null)")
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
