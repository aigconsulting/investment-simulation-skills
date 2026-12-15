#!/usr/bin/env python3
"""Valida una scheda di flussi di cassa per periodo (entrate e uscite con importo, valuta, periodo, base di cassa, fonte, stato).

Controlla forma, coerenza e ricalcolabilità (flusso netto per periodo, totale e saldi cumulati col motore
scripts/investment.py), non la bontà dell'investimento né le fonti.
Regole: dato ignoto = null con stato MANCANTE (mai 0 inventato né segnaposto); si sommano solo i flussi con importo noto,
valuta di context.currency, periodo noto, base di cassa e direzione dichiarata (nessuna conversione di valuta); risultato
contabile (basis contabile) e ammortamento fuori dalla cassa; contributi non concessi mai sommati come entrate certe;
flussi di finanziamento solo nella prospettiva dell'investitore dopo finanziamento (nessuna miscela con i flussi di progetto
non finanziati); saldo iniziale esplicito o nessun cumulato; il cumulato si ferma al primo periodo incompleto; VERIFICATO
solo con documento esaminato e datato; CONFLITTO_FONTI solo con almeno due fonti documentali distinte; risultato parziale
mai COMPLETO; nessuna garanzia, ammissibilità, merito creditizio, parere, consulenza o conclusione di merito.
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
OUTCOMES = {"COMPLETO", "PARZIALE", "BLOCCATO_DA_DATI", "BLOCCATO_DA_FONTI"}
BLOCKED = {"BLOCCATO_DA_DATI", "BLOCCATO_DA_FONTI"}
PERIODS = {"anno", "semestre", "trimestre", "mese"}
PERSPECTIVES = {"progetto_non_finanziato", "investitore_dopo_finanziamento"}
DIRECTIONS = {"entrata", "uscita"}
CATEGORIES = {"incassi_operativi", "costi_operativi", "investimento", "capitale_circolante", "valore_residuo",
              "imposte", "contributo", "finanziamento", "altro"}
BASES = {"cassa", "contabile"}
RANGE_STATUSES = {"IPOTESI", "DICHIARATO", "DA_CONFERMARE"}
RECURRENCES = {"ogni_periodo"}
SOURCE_KINDS = {"documento", "messaggio_utente"}
DECLARATIONS = ("taxes", "working_capital", "residual", "contributions")
REF_FIELDS = ("currency", "period_unit", "horizon_periods", "perspective", "baseline", "period0_label") + DECLARATIONS
# la prospettiva sceglie fra progetto non finanziato e investitore dopo il finanziamento: la citazione deve parlarne
FINANCING_WORDS = re.compile(r"finanz|prestit|mutu|debit|leasing|\brate\b|erogazion|fondi propri|mezzi propri", re.IGNORECASE)
RANK = {"VERIFICATO": 4, "DECISIONE_APPROVATA": 4, "DICHIARATO": 3, "DA_CONFERMARE": 2, "PROPOSTA": 1, "IPOTESI": 1,
        "NON_VERIFICABILE": 0}
WITH_AMOUNT = set(RANK)
SOLID = {"VERIFICATO", "DICHIARATO", "DECISIONE_APPROVATA"}
UNRESOLVED = {"MANCANTE", "DA_CONFERMARE", "CONFLITTO_FONTI", "NON_VERIFICABILE"}
GRANTED = {"VERIFICATO", "DECISIONE_APPROVATA"}   # un contributo entra solo se concesso e documentato
FORBIDDEN_KEYS = {
    "rendimento_garantito", "garantito", "guaranteed_return", "guarantee", "garanzia", "garanzie",
    "ammissibile", "ammissibilita", "eligible", "eligibility", "merito_creditizio", "creditworthiness",
    "approvato", "raccomandazione", "parere", "consulenza", "convenienza", "ranking", "classifica",
    "best_option", "best", "migliore", "rendimento", "van", "npv", "tir", "irr",
}
PARTIAL_DATE = re.compile(r"^\d{4}(-\d{2}(-\d{2})?)?$")
TOL = 1e-9
VOC = ", ".join(sorted(STATUSES))
OUT = ", ".join(sorted(OUTCOMES))
PLACEHOLDER = re.compile(
    r"^\s*(n\.?\s?d\.?|n/?a|tbd|todo|-+|—|\?+|\.\.\.|nessuna|nessuno|ignot[oa]|unknown|"
    r"non (indicat[oa]|fornit[oa]|disponibile|specificat[oa]|noto|nota)|da (definire|indicare|compilare))\s*\.?\s*$",
    re.IGNORECASE)
MERIT = sheet_rules.MERIT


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


def _placeholder(v):
    return isinstance(v, str) and bool(PLACEHOLDER.match(v))


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _close(a, b):
    return abs(a - b) <= TOL * max(1.0, abs(a), abs(b))


def _walk(node, path, errors):
    sheet_rules.walk(node, path, errors, FORBIDDEN_KEYS, "nessuna garanzia, ammissibilità, merito creditizio, parere, consulenza, classifica o indicatore di rendimento: questa scheda non li calcola")


def _check_source(src, tag, errors):
    if not isinstance(src, dict) or not _text(src.get("ref")) or _placeholder(src.get("ref")):
        errors.append(f"{tag}: oggetto con ref (testo) oppure null")
        return False
    if src.get("kind") not in SOURCE_KINDS:
        errors.append(f"{tag}.kind: uno tra {sorted(SOURCE_KINDS)}")
    if src.get("date") is not None and not _iso(src.get("date")):
        errors.append(f"{tag}.date: data AAAA, AAAA-MM o AAAA-MM-GG oppure null")
    if not isinstance(src.get("examined"), bool):
        errors.append(f"{tag}.examined: true o false")
    elif src.get("kind") == "messaggio_utente" and src.get("examined") is True:
        errors.append(f"{tag}: un messaggio dell'utente non è un documento esaminato (examined false)")
    return True


def _opt_text(obj, key, tag, errors):
    v = obj.get(key)
    if v is not None and (not _text(v) or _placeholder(v)):
        errors.append(f"{tag}.{key}: testo oppure null se non fornito (non un segnaposto)")
    elif isinstance(v, str) and MERIT.search(v):
        errors.append(f"{tag}.{key}: nessuna conclusione di merito, consiglio o garanzia nei campi della scheda (le avvertenze vanno in limits)")


def _status_source(st, src, tag, errors, as_of=None):
    """Regole comuni fra stato e fonte (sheet_rules). Ritorna (src_ok, documento_non_esaminato)."""
    return sheet_rules.status_source(st, src, tag, errors, as_of)


def _conflict(st, conf, value, tag, errors, as_of=None):
    return sheet_rules.check_conflict(st, conf, value is not None, tag, errors, as_of)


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
    for f in ("currency", "baseline"):
        _opt_text(ctx, f, "context", errors)
    persp = ctx.get("perspective")
    if persp is not None and persp not in PERSPECTIVES:
        errors.append(f"context.perspective: una tra {sorted(PERSPECTIVES)} oppure null")
    unit = ctx.get("period_unit")
    if unit is not None and unit not in PERIODS:
        errors.append(f"context.period_unit: uno tra {sorted(PERIODS)} oppure null")
    horizon = ctx.get("horizon_periods")
    if horizon is not None and (isinstance(horizon, bool) or not isinstance(horizon, int) or horizon < 1):
        errors.append("context.horizon_periods: intero positivo oppure null")
    decl = ctx.get("declarations")
    if not isinstance(decl, dict):
        errors.append("context.declarations: oggetto con imposte, capitale circolante, residuo e contributi")
        decl = {}
    for k in DECLARATIONS:
        if k not in decl or (decl[k] is not None and (not _text(decl[k]) or _placeholder(decl[k]))):
            errors.append(f"context.declarations.{k}: testo (incluso/escluso/descrizione) oppure null se ignoto")
        elif isinstance(decl[k], str) and MERIT.search(decl[k]):
            errors.append(f"context.declarations.{k}: nessuna conclusione di merito o garanzia")
    if not _full_date(ctx.get("as_of")):
        errors.append("context.as_of: data ISO richiesta")
    as_of = sheet_rules.full_date(ctx.get("as_of"))
    sheet_rules.check_unit(ctx.get("currency"), "context.currency", errors)
    refs_missing = sheet_rules.check_refs(ctx, REF_FIELDS, errors, [("perspective", FINANCING_WORDS.search, "la prospettiva (progetto_non_finanziato o investitore_dopo_finanziamento) richiede una citazione che parli del finanziamento; «punto di vista dell'impresa» non sceglie fra le due: null e una domanda")])
    sheet_rules.check_period0(ctx, errors)
    ctx_cur = ctx.get("currency") if _text(ctx.get("currency")) else None

    ob = ctx.get("opening_balance")
    ob_ok = False
    ob_unexamined = False
    if ob is not None:
        if not isinstance(ob, dict):
            errors.append("context.opening_balance: oggetto {value, status, source} oppure null se ignoto")
        else:
            ost = ob.get("status")
            if ost not in STATUSES:
                errors.append(f"context.opening_balance.status: stato {ost!r} non ammesso; stati ammessi: {VOC}")
            elif ost not in WITH_AMOUNT:
                errors.append(f"context.opening_balance.status: con un saldo presente lo stato non può essere {ost} (saldo ignoto: opening_balance null)")
            if not _num(ob.get("value")):
                errors.append("context.opening_balance.value: numero finito (anche negativo o zero se dichiarato); se ignoto opening_balance è null")
            elif ob.get("value") == 0 and ost not in SOLID:
                errors.append("context.opening_balance.value: zero ammesso solo se dichiarato o verificato con fonte")
            s_ok, ob_unexamined = _status_source(ost, ob.get("source"), "context.opening_balance", errors, as_of)
            _opt_text(ob, "note", "context.opening_balance", errors)
            ob_ok = _num(ob.get("value")) and ost in WITH_AMOUNT

    if doc.get("analysis_type") != "scheda_flussi":
        errors.append("analysis_type: deve essere 'scheda_flussi'")

    outcome = doc.get("outcome")
    if outcome not in OUTCOMES:
        errors.append(f"outcome: esito {outcome!r} non ammesso; esiti ammessi: {OUT}")
    elif outcome != "COMPLETO" and not _text(doc.get("outcome_reason")):
        errors.append("outcome_reason: motivo richiesto per un esito non COMPLETO")
    elif outcome != "COMPLETO" and _placeholder(doc.get("outcome_reason")):
        errors.append("outcome_reason: motivo reale richiesto, non un segnaposto")
    elif isinstance(doc.get("outcome_reason"), str) and MERIT.search(doc["outcome_reason"]):
        errors.append("outcome_reason: nessuna conclusione di merito o garanzia (le avvertenze vanno in limits)")

    flows = doc.get("flows")
    if not isinstance(flows, list):
        errors.append("flows: elenco richiesto (anche vuoto)")
        flows = []
    ids = []
    summed = {}   # id -> (signed amount, period, status)
    missing = []
    not_summed = []
    gaps = []
    data_blockers = []
    missing_periods = set()
    global_gap = False
    doc_unexamined = ob_unexamined
    for i, it in enumerate(flows):
        tag = f"flows[{i}]"
        if not isinstance(it, dict):
            errors.append(f"{tag}: oggetto richiesto")
            continue
        iid = it.get("id")
        if not _text(iid):
            errors.append(f"{tag}.id: identificativo richiesto")
        elif iid in ids:
            errors.append(f"{tag}.id: identificativo duplicato {iid!r}")
        else:
            ids.append(iid)
        if not _text(it.get("description")) or _placeholder(it.get("description")):
            errors.append(f"{tag}.description: testo richiesto")
        elif MERIT.search(it["description"]):
            errors.append(f"{tag}.description: nessuna conclusione di merito o garanzia")
        cat = it.get("category")
        if cat == "ammortamento":
            errors.append(f"{tag}.category: l'ammortamento non è un flusso di cassa (risultato contabile, non cassa)")
        elif cat not in CATEGORIES:
            errors.append(f"{tag}.category: una tra {sorted(CATEGORIES)}")
        dire = it.get("direction")
        if dire not in DIRECTIONS:
            errors.append(f"{tag}.direction: entrata oppure uscita")
        basis = it.get("basis")
        if basis is not None and basis not in BASES:
            errors.append(f"{tag}.basis: cassa oppure contabile, null se non determinata")
        st = it.get("status")
        if st not in STATUSES:
            errors.append(f"{tag}.status: stato {st!r} non ammesso; stati ammessi: {VOC}")
        amount = it.get("amount")
        cur = it.get("currency")
        if cur is not None and (not _text(cur) or _placeholder(cur) or sheet_rules.unit_placeholder(cur)):
            errors.append(f"{tag}.currency: valuta come scritta dall'utente o dal documento, oppure null (mai un segnaposto come «valuta non indicata»)")
            cur = None
        sheet_rules.check_period_text(it, tag, errors)
        per = it.get("period")
        if per is not None and (isinstance(per, bool) or not isinstance(per, int) or per < 0):
            errors.append(f"{tag}.period: intero >= 0 (indice del periodo, 0 = oggi) oppure null")
            per = None
        elif per is not None and horizon is not None and per > horizon:
            errors.append(f"{tag}.period: oltre l'orizzonte ({horizon})")
        _opt_text(it, "note", tag, errors)
        derived = it.get("derived_from")
        if derived is not None and (not _text(derived) or _placeholder(derived)):
            errors.append(f"{tag}.derived_from: testo (come è stato calcolato) oppure null")
            derived = None
        elif derived is not None and (st != "IPOTESI" or amount is None):
            errors.append(f"{tag}.derived_from: un importo calcolato dall'agente è un'IPOTESI con importo (non DICHIARATO né VERIFICATO) e non si somma; preferire importo null e MANCANTE")
        rec = it.get("recurrence")
        if rec is not None and rec not in RECURRENCES:
            errors.append(f"{tag}.recurrence: ogni_periodo oppure null")
        elif rec is not None and it.get("period") is not None:
            errors.append(f"{tag}.recurrence: un flusso ricorrente senza orizzonte ha period null (con orizzonte noto: una voce per periodo)")
        approx = it.get("approximate")
        if approx not in (None, False, True):
            errors.append(f"{tag}.approximate: true per un importo indicativo («circa 4.000») oppure null")
        elif approx is True and (amount is None or st not in ("IPOTESI", "DICHIARATO")):
            errors.append(f"{tag}.approximate: importo indicativo dell'utente («circa X»): amount X, stato IPOTESI (o DICHIARATO se lo riporta un documento), mai VERIFICATO")
        rng = it.get("amount_range")
        if rng is not None:
            if amount is not None:
                errors.append(f"{tag}.amount_range: con un importo presente l'intervallo non serve (amount_range null)")
            if not isinstance(rng, dict) or any(k not in ("low", "high") for k in rng) or (rng.get("low") is None and rng.get("high") is None):
                errors.append(f"{tag}.amount_range: oggetto {{low, high}} con almeno un estremo dichiarato (null per l'estremo non detto)")
            else:
                ends = [rng.get("low"), rng.get("high")]
                if any(e is not None and (not _num(e) or e < 0) for e in ends):
                    errors.append(f"{tag}.amount_range: estremi numeri finiti >= 0 oppure null")
                elif None not in ends and ends[0] > ends[1]:
                    errors.append(f"{tag}.amount_range: low maggiore di high")
        if cat == "finanziamento" and persp == "progetto_non_finanziato":
            errors.append(f"{tag}: flussi di finanziamento non ammessi nella prospettiva progetto_non_finanziato (non mescolare progetto e investitore dopo finanziamento)")

        src = it.get("source")
        _ok, unex = _status_source(st, src, tag, errors, as_of)
        doc_unexamined = doc_unexamined or unex
        _conflict(st, it.get("conflict_sources"), amount, tag, errors, as_of)

        if amount is None:
            if rng is not None:
                if st not in RANGE_STATUSES:
                    errors.append(f"{tag}: con amount_range lo stato è IPOTESI, DICHIARATO o DA_CONFERMARE")
            elif st in WITH_AMOUNT:
                errors.append(f"{tag}: importo null richiede stato MANCANTE, NON_APPLICABILE o CONFLITTO_FONTI (un importo ignoto non è zero; una stima a intervallo va in amount_range)")
            if st != "NON_APPLICABILE":
                missing.append(iid)
                if per is not None:
                    missing_periods.add(per)
                else:
                    global_gap = True
            continue
        if not _num(amount) or amount < 0:
            errors.append(f"{tag}.amount: numero finito >= 0 oppure null (il verso è in direction)")
            continue
        if st not in WITH_AMOUNT:
            errors.append(f"{tag}: con un importo presente lo stato non può essere {st}")
        if amount == 0 and st not in SOLID:
            errors.append(f"{tag}.amount: zero ammesso solo se dichiarato o verificato con fonte (non per riempire un dato ignoto)")
        # uno zero dichiarato senza periodo («smaltimento a costo zero») non sposta nessun periodo: registrato, non una lacuna
        zero_no_period = amount == 0 and per is None and st in SOLID and rec is None
        excluded_by_choice = basis == "contabile" or (cat == "contributo" and st not in GRANTED) or zero_no_period
        summable = (dire in DIRECTIONS and basis == "cassa" and cur is not None and ctx_cur is not None and cur == ctx_cur
                    and per is not None and derived is None and rec is None and st in WITH_AMOUNT
                    and not (cat == "contributo" and st not in GRANTED)
                    and not (cat == "finanziamento" and persp != "investitore_dopo_finanziamento"))
        if summable:
            summed[iid] = (amount if dire == "entrata" else -amount, per, st)
        else:
            not_summed.append(iid)
            if not excluded_by_choice:
                gaps.append(iid)
                if per is not None:
                    missing_periods.add(per)
                else:
                    global_gap = True
                if derived is None:
                    data_blockers.append(iid)

    results = doc.get("results")
    limits = doc.get("limits")
    limits_ok = isinstance(limits, list) and bool(limits) and all(_text(x) for x in limits)
    series_ok = bool(summed) and horizon is not None and ctx_cur is not None

    if not series_ok:
        if results not in (None, {}):
            errors.append("results: senza flussi sommabili (importo, valuta, periodo, base di cassa) e senza orizzonte non si calcola nulla (results null)")
        if outcome in OUTCOMES and outcome not in BLOCKED:
            errors.append("outcome: senza flussi sommabili o senza orizzonte l'esito è BLOCCATO_DA_DATI o BLOCCATO_DA_FONTI")
    elif outcome in BLOCKED and results not in (None, {}):
        errors.append("results: con esito bloccato i risultati sono null (nessun totale)")
    if outcome == "BLOCCATO_DA_FONTI":
        flagged = any(isinstance(it, dict) and it.get("status") in ("CONFLITTO_FONTI", "NON_VERIFICABILE") for it in flows) or doc_unexamined
        if not flagged:
            errors.append("outcome BLOCCATO_DA_FONTI richiede un flusso CONFLITTO_FONTI o NON_VERIFICABILE oppure un documento citato e non esaminato; altrimenti BLOCCATO_DA_DATI")
        elif data_blockers or horizon is None or ctx_cur is None:
            errors.append("outcome BLOCCATO_DA_FONTI: mancano dati che l'utente può dare in chat (valuta, orizzonte, periodo, base di cassa o direzione dei flussi); la precedenza è BLOCCATO_DA_DATI e il documento mancante va nel motivo")
    if not series_ok or outcome in BLOCKED or outcome not in OUTCOMES:
        return errors

    if not isinstance(results, dict):
        errors.append("results: oggetto richiesto")
        return errors

    # ricalcolo per periodo
    periods = list(range(0, horizon + 1))
    # netto per periodo col motore (net_by_period): None nei periodi senza flussi sommati, mai 0
    nets = {e["period"]: e["net"] for e in investment.net_by_period(
        [{"period": pp, "amount": a} for (a, pp, _s) in summed.values() if pp <= horizon], horizon)}
    ranks = {}
    for p in periods:
        rr = [RANK[s] for (_a, pp, s) in summed.values() if pp == p]
        ranks[p] = min(rr) if rr else None
    complete = {p: (nets[p] is not None and p not in missing_periods and not global_gap) for p in periods}
    partial = bool(missing or gaps or not all(complete.values()) or not ob_ok)
    all_rank = min(RANK[s] for (_a, _p, s) in summed.values())

    nbp = results.get("net_by_period")
    if not isinstance(nbp, list) or [e.get("period") if isinstance(e, dict) else None for e in nbp] != periods:
        errors.append(f"results.net_by_period: un elemento per ogni periodo 0..{horizon}, in ordine")
    else:
        for e in nbp:
            p = e["period"]
            tag = f"results.net_by_period[{p}]"
            st = e.get("status")
            if st not in STATUSES:
                errors.append(f"{tag}.status: stato {st!r} non ammesso; stati ammessi: {VOC}")
                continue
            if nets[p] is None:
                if e.get("net") is not None:
                    errors.append(f"{tag}.net: nessun flusso sommato nel periodo, deve essere null (mai 0)")
                if st != "MANCANTE":
                    errors.append(f"{tag}.status: valore null richiede MANCANTE")
            else:
                if not _num(e.get("net")) or not _close(e["net"], nets[p]):
                    errors.append(f"{tag}.net: ricalcolo (entrate meno uscite sommate) = {nets[p]!r}")
                if st not in WITH_AMOUNT:
                    errors.append(f"{tag}.status: con un valore presente lo stato non può essere {st}")
                elif RANK[st] > ranks[p]:
                    errors.append(f"{tag}.status: {st} migliore del più debole fra i flussi del periodo")
                elif not complete[p] and RANK[st] > RANK["DA_CONFERMARE"]:
                    errors.append(f"{tag}.status: periodo incompleto (flussi mancanti o non sommati): al massimo DA_CONFERMARE")
            if e.get("complete") is not complete[p]:
                errors.append(f"{tag}.complete: ricalcolo = {complete[p]!r}")

    total = investment.sum_nominal([a for (a, _p, _s) in summed.values()])
    r = results.get("total_net")
    if not isinstance(r, dict):
        errors.append("results.total_net: oggetto {value, status} richiesto")
    else:
        st = r.get("status")
        if st not in STATUSES:
            errors.append(f"results.total_net.status: stato {st!r} non ammesso; stati ammessi: {VOC}")
        else:
            if not _num(r.get("value")) or not _close(r["value"], total):
                errors.append(f"results.total_net.value: ricalcolo = {total!r}")
            if st not in WITH_AMOUNT:
                errors.append(f"results.total_net.status: con un valore presente lo stato non può essere {st}")
            elif RANK[st] > all_rank:
                errors.append(f"results.total_net.status: {st} migliore del più debole fra i flussi sommati")
            elif partial and RANK[st] > RANK["DA_CONFERMARE"]:
                errors.append("results.total_net.status: risultato parziale: al massimo DA_CONFERMARE")

    prefix = []
    for p in periods:
        if not complete[p]:
            break
        prefix.append(nets[p])
    cum = results.get("cumulative")
    if not ob_ok or not prefix:
        if cum is not None:
            errors.append("results.cumulative: senza saldo iniziale esplicito o senza un primo periodo completo non si calcola un cumulato (null)")
    elif not isinstance(cum, dict):
        errors.append("results.cumulative: oggetto richiesto (saldo iniziale noto e almeno un periodo completo)")
    else:
        exp = investment.cumulative(prefix, ob["value"])
        through = len(prefix) - 1
        if cum.get("through_period") != through:
            errors.append(f"results.cumulative.through_period: ricalcolo = {through!r} (ultimo periodo prima del primo incompleto)")
        for key, val in (("minimum_balance", exp["minimum_balance"]), ("funding_gap", exp["funding_gap"])):
            if not _num(cum.get(key)) or not _close(cum[key], val):
                errors.append(f"results.cumulative.{key}: ricalcolo = {val!r}")
        bal = cum.get("balances")
        if not isinstance(bal, list) or len(bal) != len(exp["balances"]) or not all(_num(b) and _close(b, e) for b, e in zip(bal, exp["balances"])):
            errors.append(f"results.cumulative.balances: ricalcolo = {exp['balances']!r}")
        st = cum.get("status")
        lim = min(all_rank, RANK[ob["status"]])
        if st not in STATUSES:
            errors.append(f"results.cumulative.status: stato {st!r} non ammesso; stati ammessi: {VOC}")
        elif st not in WITH_AMOUNT:
            errors.append(f"results.cumulative.status: con valori presenti lo stato non può essere {st}")
        elif RANK[st] > lim:
            errors.append(f"results.cumulative.status: {st} migliore del più debole fra saldo iniziale e flussi")
        elif (partial or through < horizon) and RANK[st] > RANK["DA_CONFERMARE"]:
            errors.append("results.cumulative.status: cumulato parziale (periodi incompleti o dati mancanti): al massimo DA_CONFERMARE")

    for key, exp in (("summed_ids", sorted(summed)), ("missing_ids", sorted(x for x in missing if x is not None)),
                     ("not_summed_ids", sorted(x for x in not_summed if x is not None))):
        got = results.get(key)
        if not isinstance(got, list) or sorted(x for x in got if isinstance(x, str)) != exp or len(got) != len(exp):
            errors.append(f"results.{key}: ricalcolo dai flussi = {exp!r}")
    if results.get("partial") is not partial:
        errors.append(f"results.partial: ricalcolo = {partial!r} (true se mancano flussi o saldo iniziale, o se un periodo è incompleto; contabile e contributi non concessi sono esclusioni dichiarate, non lacune)")

    if not limits_ok:
        errors.append("limits: elenco non vuoto di limiti e avvertenze richiesto")

    if outcome == "COMPLETO":
        if partial:
            errors.append("outcome COMPLETO incompatibile con risultato parziale (flussi mancanti o non sommati, periodi incompleti, saldo iniziale ignoto)")
        if any(isinstance(it, dict) and it.get("status") in UNRESOLVED for it in flows):
            errors.append("outcome COMPLETO incompatibile con flussi MANCANTE, DA_CONFERMARE, CONFLITTO_FONTI o NON_VERIFICABILE")
        if doc_unexamined:
            errors.append("outcome COMPLETO incompatibile con documenti citati e non esaminati")
        if any(s not in SOLID for (_a, _p, s) in summed.values()) or (ob_ok and ob["status"] not in SOLID):
            errors.append("outcome COMPLETO richiede flussi sommati e saldo iniziale VERIFICATO, DICHIARATO o DECISIONE_APPROVATA (non IPOTESI, PROPOSTA o DA_CONFERMARE)")
        if (ctx_cur is None or unit is None or persp is None or ctx.get("baseline") is None
                or any(decl.get(k) is None for k in DECLARATIONS)):
            errors.append("outcome COMPLETO incompatibile con perimetro incompleto (valuta, periodo, orizzonte, prospettiva, baseline, imposte, capitale circolante, residuo, contributi)")
    return errors


def main(argv):
    if len(argv) != 2:
        print("uso: validate_cash_flow.py <scheda.json>", file=sys.stderr)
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
