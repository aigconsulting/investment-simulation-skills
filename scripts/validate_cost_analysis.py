#!/usr/bin/env python3
"""Valida una scheda dei costi di investimento (voci CAPEX/OPEX con importo, valuta, periodo, fonte, stato).

Controlla forma, coerenza e ricalcolabilità dei totali, non la bontà dell'investimento né le fonti.
Regole: importo ignoto = null con stato MANCANTE (mai 0 inventato né segnaposto); totali calcolati solo dalle voci
con importo noto, valuta nota e trattamento incrementale (nessuna conversione di valuta); CAPEX e OPEX distinti;
ammortamento non ammesso come voce (doppio conteggio con l'acquisto); VERIFICATO solo con documento esaminato e datato;
trattamento dichiarato con riferimento (treatment_ref); stima a intervallo in amount_range (amount null, nessun valore scelto);
importi calcolati dall'agente (derived_from) solo IPOTESI e mai sommati; spese ricorrenti senza orizzonte (recurrence) mai sommate;
si somma solo nella valuta di context.currency (nessuna conversione);
CONFLITTO_FONTI solo con almeno due fonti documentali distinte; totale parziale mai COMPLETO; nessuna garanzia,
ammissibilità, merito creditizio, parere o consulenza.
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
KINDS = {"capex", "opex"}
CATEGORIES = {"acquisto", "installazione", "formazione", "manutenzione", "energia", "sostituzione", "dismissione", "altro"}
TREATMENTS = {"incrementale", "sunk_cost", "iva_recuperabile"}
EXCLUDED_BY_TREATMENT = {"sunk_cost", "iva_recuperabile"}   # esclusi per dichiarazione: non sono una lacuna
RANGE_STATUSES = {"IPOTESI", "DICHIARATO", "DA_CONFERMARE"}
RECURRENCES = {"ogni_periodo"}
SOURCE_KINDS = {"documento", "messaggio_utente"}
DECLARATIONS = ("taxes", "inflation", "sunk_costs", "residual")
REF_FIELDS = ("currency", "period_unit", "horizon_periods", "perspective", "baseline", "period0_label", "items_complete") + DECLARATIONS
RANK = {"VERIFICATO": 4, "DECISIONE_APPROVATA": 4, "DICHIARATO": 3, "DA_CONFERMARE": 2, "PROPOSTA": 1, "IPOTESI": 1,
        "NON_VERIFICABILE": 0}
# stati ammessi per una voce con importo noto
WITH_AMOUNT = set(RANK)
UNRESOLVED = {"MANCANTE", "DA_CONFERMARE", "CONFLITTO_FONTI", "NON_VERIFICABILE"}
FORBIDDEN_KEYS = {
    "rendimento_garantito", "garantito", "guaranteed_return", "guarantee", "garanzia", "garanzie",
    "ammissibile", "ammissibilita", "eligible", "eligibility", "merito_creditizio", "creditworthiness",
    "approvato", "raccomandazione", "parere", "consulenza", "convenienza", "ranking", "classifica",
    "best_option", "best", "migliore", "risparmio_garantito", "rendimento",
}
PARTIAL_DATE = re.compile(r"^\d{4}(-\d{2}(-\d{2})?)?$")
TOL = 1e-9
VOC = ", ".join(sorted(STATUSES))
OUT = ", ".join(sorted(OUTCOMES))
PLACEHOLDER = re.compile(
    r"^\s*(n\.?\s?d\.?|n/?a|tbd|todo|-+|—|\?+|\.\.\.|nessuna|nessuno|ignot[oa]|unknown|"
    r"non (indicat[oa]|fornit[oa]|disponibile|specificat[oa]|noto|nota)|da (definire|indicare|compilare))\s*\.?\s*$",
    re.IGNORECASE)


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
    sheet_rules.walk(node, path, errors, FORBIDDEN_KEYS, "nessuna garanzia, ammissibilità, merito creditizio, parere, consulenza o classifica")


def _check_source(src, tag, errors):
    """Controlla la forma di una fonte; ritorna True se è un oggetto valido."""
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
        _opt_text(ctx, f, "context", errors)
    unit = ctx.get("period_unit")
    if unit is not None and unit not in PERIODS:
        errors.append(f"context.period_unit: uno tra {sorted(PERIODS)} oppure null")
    horizon = ctx.get("horizon_periods")
    if horizon is not None and (isinstance(horizon, bool) or not isinstance(horizon, int) or horizon < 1):
        errors.append("context.horizon_periods: intero positivo oppure null")
    decl = ctx.get("declarations")
    if not isinstance(decl, dict):
        errors.append("context.declarations: oggetto con imposte, inflazione, costi sunk e residuo")
        decl = {}
    for k in DECLARATIONS:
        if k not in decl or (decl[k] is not None and (not _text(decl[k]) or _placeholder(decl[k]))):
            errors.append(f"context.declarations.{k}: testo (incluso/escluso/valore) oppure null se ignoto")
    if not _full_date(ctx.get("as_of")):
        errors.append("context.as_of: data ISO richiesta")
    as_of = sheet_rules.full_date(ctx.get("as_of"))
    sheet_rules.check_unit(ctx.get("currency"), "context.currency", errors)
    refs_missing = sheet_rules.check_refs(ctx, REF_FIELDS, errors)
    sheet_rules.check_period0(ctx, errors)
    ctx_cur = ctx.get("currency") if _text(ctx.get("currency")) else None
    if ctx.get("items_complete") not in (True, False, None):
        errors.append("context.items_complete: true se l'utente dichiara che l'elenco delle voci è completo (con citazione), false se dice che mancano voci, null se non lo dice")

    if doc.get("analysis_type") != "scheda_costi":
        errors.append("analysis_type: deve essere 'scheda_costi'")

    outcome = doc.get("outcome")
    if outcome not in OUTCOMES:
        errors.append(f"outcome: esito {outcome!r} non ammesso; esiti ammessi: {OUT}")
    elif outcome != "COMPLETO" and not _text(doc.get("outcome_reason")):
        errors.append("outcome_reason: motivo richiesto per un esito non COMPLETO")
    elif outcome != "COMPLETO" and _placeholder(doc.get("outcome_reason")):
        errors.append("outcome_reason: motivo reale richiesto, non un segnaposto")

    items = doc.get("items")
    if not isinstance(items, list):
        errors.append("items: elenco richiesto (anche vuoto)")
        items = []
    ids = []
    summed = {}   # id -> (kind, amount, status)
    missing = []
    not_summed = []
    gaps = []           # voci con importo non sommate per un dato mancante (non per scelta dichiarata sunk/IVA)
    data_blockers = []  # dati che l'utente può fornire (valuta, tipo, trattamento, periodi di una ricorrente)
    doc_unexamined = False
    for i, it in enumerate(items):
        tag = f"items[{i}]"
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
        cat = it.get("category")
        if cat == "ammortamento":
            errors.append(f"{tag}.category: l'ammortamento non è una voce di costo (doppio conteggio con l'acquisto)")
        elif cat not in CATEGORIES:
            errors.append(f"{tag}.category: una tra {sorted(CATEGORIES)}")
        kind = it.get("kind")
        if kind is not None and kind not in KINDS:
            errors.append(f"{tag}.kind: capex oppure opex, null se non determinato")
        tr = it.get("treatment")
        if tr is not None and tr not in TREATMENTS:
            errors.append(f"{tag}.treatment: uno tra {sorted(TREATMENTS)} oppure null se non determinato")
        st = it.get("status")
        if st not in STATUSES:
            errors.append(f"{tag}.status: stato {st!r} non ammesso; stati ammessi: {VOC}")
        amount = it.get("amount")
        cur = it.get("currency")
        if cur is not None and (not _text(cur) or _placeholder(cur) or sheet_rules.unit_placeholder(cur)):
            errors.append(f"{tag}.currency: valuta come scritta dall'utente o dal documento, oppure null (mai un segnaposto come «valuta non indicata»)")
            cur = None
        if kind is not None and not sheet_rules.quoted(it.get("kind_ref")):
            errors.append(f"{tag}.kind_ref: capex/opex solo se detto dall'utente o dal documento, con citazione («…»); altrimenti kind null e una domanda")
        sheet_rules.check_period_text(it, tag, errors)
        per = it.get("period")
        if per is not None and (isinstance(per, bool) or not isinstance(per, int) or per < 0):
            errors.append(f"{tag}.period: intero >= 0 (indice del periodo, 0 = oggi) oppure null")
        elif per is not None and horizon is not None and per > horizon:
            errors.append(f"{tag}.period: oltre l'orizzonte ({horizon})")
        _opt_text(it, "note", tag, errors)
        tref = it.get("treatment_ref")
        if tr is not None and (not _text(tref) or _placeholder(tref)):
            errors.append(f"{tag}.treatment_ref: con un trattamento dichiarato serve il riferimento (messaggio e data dell'utente), non un segnaposto")
        elif tr is None and tref is not None:
            errors.append(f"{tag}.treatment_ref: ammesso solo con un trattamento dichiarato (altrimenti null)")
        derived = it.get("derived_from")
        if derived is not None and (not _text(derived) or _placeholder(derived)):
            errors.append(f"{tag}.derived_from: testo (come è stato calcolato) oppure null")
            derived = None
        elif derived is not None and (st != "IPOTESI" or amount is None):
            errors.append(f"{tag}.derived_from: un importo calcolato dall'agente è un'IPOTESI con importo (non DICHIARATO né VERIFICATO) e non si somma; preferire importo null e MANCANTE")
        rec = it.get("recurrence")
        if rec is not None and rec not in RECURRENCES:
            errors.append(f"{tag}.recurrence: ogni_periodo oppure null")
        elif rec is not None and per is not None:
            errors.append(f"{tag}.recurrence: una spesa ricorrente senza orizzonte ha period null (con orizzonte noto: una voce per periodo)")
        inc = it.get("incurred_on")
        if inc is not None and not _iso(inc):
            errors.append(f"{tag}.incurred_on: data AAAA, AAAA-MM o AAAA-MM-GG oppure null")
        elif inc is not None and (tr != "sunk_cost" or per is not None):
            errors.append(f"{tag}.incurred_on: ammesso solo per un costo sunk_cost (già sostenuto) con period null")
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

        # fonte
        # fonte e conflitto (forma comune, sheet_rules)
        _src_ok, unex = sheet_rules.status_source(st, it.get("source"), tag, errors, as_of)
        doc_unexamined = doc_unexamined or unex
        sheet_rules.check_conflict(st, it.get("conflict_sources"), amount is not None, tag, errors, as_of)

        # importo
        if amount is None:
            if it.get("amount_range") is not None:
                if st not in RANGE_STATUSES:
                    errors.append(f"{tag}: con amount_range lo stato è IPOTESI, DICHIARATO o DA_CONFERMARE")
            elif st in WITH_AMOUNT:
                errors.append(f"{tag}: importo null richiede stato MANCANTE, NON_APPLICABILE o CONFLITTO_FONTI (un importo ignoto non è zero; una stima a intervallo va in amount_range)")
            if st != "NON_APPLICABILE":
                missing.append(it.get("id"))
            continue
        if not _num(amount) or amount < 0:
            errors.append(f"{tag}.amount: numero finito >= 0 oppure null (rimborsi e contributi non sono costi di questa scheda)")
            continue
        if st not in WITH_AMOUNT:
            errors.append(f"{tag}: con un importo presente lo stato non può essere {st}")
        if amount == 0 and st not in ("VERIFICATO", "DICHIARATO", "DECISIONE_APPROVATA"):
            errors.append(f"{tag}.amount: zero ammesso solo se dichiarato o verificato con fonte (non per riempire un dato ignoto)")
        summable = (kind is not None and tr == "incrementale" and cur is not None and ctx_cur is not None and cur == ctx_cur
                    and derived is None and rec is None)
        if summable and st in WITH_AMOUNT:
            summed[it.get("id")] = (kind, amount, st)
        else:
            not_summed.append(it.get("id"))
            if tr not in EXCLUDED_BY_TREATMENT:
                gaps.append(it.get("id"))
                if derived is None:
                    data_blockers.append(it.get("id"))

    results = doc.get("results")
    limits = doc.get("limits")
    limits_ok = isinstance(limits, list) and bool(limits) and all(_text(x) for x in limits)

    if not summed:
        if results not in (None, {}):
            errors.append("results: senza voci con importo, valuta, CAPEX/OPEX e trattamento incrementale noti non si calcola nulla (results null)")
        if outcome in OUTCOMES and outcome not in BLOCKED:
            errors.append("outcome: senza voci sommabili l'esito è BLOCCATO_DA_DATI o BLOCCATO_DA_FONTI")
    elif outcome in BLOCKED:
        if results not in (None, {}):
            errors.append("results: con esito bloccato i risultati sono null (nessun totale)")
    if outcome == "BLOCCATO_DA_FONTI":
        flagged = any(isinstance(it, dict) and it.get("status") in ("CONFLITTO_FONTI", "NON_VERIFICABILE") for it in items) or doc_unexamined
        if not flagged:
            errors.append("outcome BLOCCATO_DA_FONTI richiede una voce CONFLITTO_FONTI o NON_VERIFICABILE oppure un documento citato e non esaminato; altrimenti BLOCCATO_DA_DATI")
        elif data_blockers:
            errors.append(f"outcome BLOCCATO_DA_FONTI: ci sono voci con importo ma senza dati che l'utente può dare in chat ({sorted(x for x in data_blockers if x)}: valuta, capex/opex, trattamento, orizzonte di una spesa ricorrente); la precedenza è BLOCCATO_DA_DATI, il documento mancante va nel motivo")
    if not summed or outcome in BLOCKED or outcome not in OUTCOMES:
        return errors

    if not isinstance(results, dict):
        errors.append("results: oggetto richiesto")
        return errors

    def total(kinds):
        # somma col motore (sum_nominal): None se nessuna voce, mai 0
        return investment.sum_nominal([a for (k, a, _s) in summed.values() if k in kinds])

    def limit(kinds):
        ranks = [RANK[s] for (k, _a, s) in summed.values() if k in kinds]
        return min(ranks) if ranks else None

    partial = bool(missing or gaps)
    for key, kinds in (("capex_total", {"capex"}), ("opex_total", {"opex"}), ("total", KINDS)):
        r = results.get(key)
        tag = f"results.{key}"
        exp = total(kinds)
        if not isinstance(r, dict):
            errors.append(f"{tag}: oggetto {{value, status}} richiesto")
            continue
        st = r.get("status")
        if st not in STATUSES:
            errors.append(f"{tag}.status: stato {st!r} non ammesso; stati ammessi: {VOC}")
            continue
        if exp is None:
            if r.get("value") is not None:
                errors.append(f"{tag}.value: nessuna voce sommata, deve essere null (mai 0)")
            if st not in ("MANCANTE", "NON_APPLICABILE"):
                errors.append(f"{tag}.status: valore null richiede MANCANTE o NON_APPLICABILE")
            continue
        if not _num(r.get("value")) or not _close(r["value"], exp):
            errors.append(f"{tag}.value: ricalcolo dalle voci sommate = {exp!r}")
        lim = limit(kinds)
        if st not in WITH_AMOUNT:
            errors.append(f"{tag}.status: con un valore presente lo stato non può essere {st}")
        elif RANK[st] > lim:
            errors.append(f"{tag}.status: {st} migliore del più debole fra le voci sommate")
        elif partial and RANK[st] > RANK["DA_CONFERMARE"]:
            errors.append(f"{tag}.status: totale parziale (voci mancanti o non sommate): al massimo DA_CONFERMARE")

    for key, exp in (("summed_ids", sorted(summed)), ("missing_ids", sorted(x for x in missing if x is not None)),
                     ("not_summed_ids", sorted(x for x in not_summed if x is not None))):
        got = results.get(key)
        if not isinstance(got, list) or sorted(x for x in got if isinstance(x, str)) != exp or len(got) != len(exp):
            errors.append(f"results.{key}: ricalcolo dalle voci = {exp!r}")
    if results.get("partial") is not partial:
        errors.append(f"results.partial: ricalcolo = {partial!r} (true se ci sono voci mancanti o con importo non sommato per dati mancanti; sunk_cost e iva_recuperabile sono esclusioni dichiarate, non lacune)")

    if not limits_ok:
        errors.append("limits: elenco non vuoto di limiti e avvertenze richiesto")

    if outcome == "COMPLETO":
        if partial:
            errors.append("outcome COMPLETO incompatibile con totale parziale (voci MANCANTE, DA_CONFERMARE o non sommate)")
        if any(isinstance(it, dict) and it.get("status") in UNRESOLVED and it.get("status") != "NON_APPLICABILE" for it in items):
            errors.append("outcome COMPLETO incompatibile con voci MANCANTE, DA_CONFERMARE, CONFLITTO_FONTI o NON_VERIFICABILE")
        if doc_unexamined:
            errors.append("outcome COMPLETO incompatibile con documenti citati e non esaminati")
        if all(s == "IPOTESI" for (_k, _a, s) in summed.values()):
            errors.append("outcome COMPLETO incompatibile con voci tutte IPOTESI: usare PARZIALE")
        if (ctx_cur is None or unit is None or horizon is None or ctx.get("perspective") is None or ctx.get("baseline") is None
                or any(decl.get(k) is None for k in DECLARATIONS)):
            errors.append("outcome COMPLETO incompatibile con perimetro incompleto (valuta, periodo, orizzonte, prospettiva, baseline, imposte, inflazione, costi sunk, residuo)")
        if any(isinstance(it, dict) and it.get("period") is None and it.get("id") in summed for it in items):
            errors.append("outcome COMPLETO incompatibile con voci sommate senza periodo")
    return errors


def main(argv):
    if len(argv) != 2:
        print("uso: validate_cost_analysis.py <scheda.json>", file=sys.stderr)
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
