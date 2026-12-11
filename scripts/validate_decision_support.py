#!/usr/bin/env python3
"""Valida una scheda di supporto alla decisione (criteri dichiarati, alternative, evidenze con stato, lacune, domande).

La scheda non sceglie, non consiglia, non giudica la convenienza: ricalcola solo la copertura (quali criteri dichiarati
hanno una evidenza solida per ogni alternativa) e le unità incoerenti fra evidenze dello stesso criterio.
Regole: criteri, pesi e soglie solo se dichiarati dall'utente con riferimento (mai imposti); ignoto = null (mai segnaposto né 0);
VERIFICATO solo con documento esaminato e datato; DICHIARATO con riferimento; CONFLITTO_FONTI solo con almeno due fonti
documentali distinte ed esaminate; la decisione è DECISIONE_APPROVATA solo se l'utente la dichiara con riferimento, altrimenti
MANCANTE; ogni lacuna ha una voce in gaps; nessun punteggio, classifica, «migliore», raccomandazione, parere, garanzia,
ammissibilità o merito creditizio; un confronto parziale non è mai COMPLETO.
"""
import json
import math
import re
import sys
from datetime import date

STATUSES = {
    "VERIFICATO", "DICHIARATO", "DA_CONFERMARE", "NON_VERIFICABILE", "CONFLITTO_FONTI",
    "IPOTESI", "PROPOSTA", "DECISIONE_APPROVATA", "MANCANTE", "NON_APPLICABILE",
}
OUTCOMES = {"COMPLETO", "PARZIALE", "BLOCCATO_DA_DATI", "BLOCCATO_DA_FONTI"}
BLOCKED = {"BLOCCATO_DA_DATI", "BLOCCATO_DA_FONTI"}
WITH_VALUE = {"VERIFICATO", "DICHIARATO", "DA_CONFERMARE", "NON_VERIFICABILE", "IPOTESI", "PROPOSTA", "DECISIONE_APPROVATA"}
SOLID = {"VERIFICATO", "DICHIARATO", "DECISIONE_APPROVATA"}
UNRESOLVED = {"MANCANTE", "DA_CONFERMARE", "CONFLITTO_FONTI", "NON_VERIFICABILE"}
USER_CRITERIA = {"DICHIARATO", "DECISIONE_APPROVATA"}
CRITERION_STATUSES = USER_CRITERIA | {"DA_CONFERMARE", "PROPOSTA"}
SOURCE_KINDS = {"documento", "messaggio_utente"}
ALT_KINDS = {"baseline", "alternativa"}
DIRECTIONS = {"minimo", "massimo"}
FORBIDDEN_KEYS = {
    "rendimento_garantito", "garantito", "guaranteed_return", "guarantee", "garanzia", "garanzie",
    "ammissibile", "ammissibilita", "eligible", "eligibility", "merito_creditizio", "creditworthiness",
    "approvato", "concesso", "raccomandazione", "recommendation", "recommended", "raccomandata", "consigliata",
    "parere", "consulenza", "convenienza", "ranking", "classifica", "best_option", "best", "migliore", "preferred",
    "preferito", "winner", "vincitore", "punteggio", "score", "weighted_score", "totale_pesato", "verdict", "giudizio",
    "scelta_consigliata", "decisione_consigliata", "piu_conveniente", "cheapest", "rendimento", "van", "npv", "tir", "irr",
}
PARTIAL_DATE = re.compile(r"^\d{4}(-\d{2}(-\d{2})?)?$")
FIGURE = re.compile(r"\d[\d.,]*\s*(%|€|eur\w*|euro|anni|mesi|k\b|mila\b|milioni\b)", re.IGNORECASE)
VOC = ", ".join(sorted(STATUSES))
OUT = ", ".join(sorted(OUTCOMES))
PLACEHOLDER = re.compile(
    r"^\s*(n\.?\s?d\.?|n/?a|tbd|todo|-+|—|\?+|\.\.\.|nessuna|nessuno|ignot[oa]|unknown|"
    r"non (indicat[oa]|fornit[oa]|disponibile|specificat[oa]|noto|nota)|da (definire|indicare|compilare))\s*\.?\s*$",
    re.IGNORECASE)
MERIT = re.compile(
    r"\b(conviene|convenient\w*|migliore|migliori|meglio|peggiore|preferibile|da preferire|da scegliere|consigli\w*|raccomand\w*|"
    r"sicuramente|garantit\w*|ammissibil\w*|meno costos\w*|pi[uù] economic\w*|pi[uù] adatt\w*|ottimal\w*|ideale|"
    r"vincente|vantaggios\w*|svantaggios\w*)\b",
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


def _walk(node, path, errors):
    if isinstance(node, dict):
        for k, v in node.items():
            if isinstance(k, str) and k.lower() in FORBIDDEN_KEYS:
                errors.append(f"{path}.{k}: campo non ammesso (nessun punteggio, classifica, «migliore», raccomandazione, parere, consulenza, garanzia, ammissibilità o merito creditizio)")
            _walk(v, f"{path}.{k}", errors)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            _walk(v, f"{path}[{i}]", errors)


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


def _opt_text(obj, key, tag, errors, merit=True):
    v = obj.get(key)
    if v is not None and (not _text(v) or _placeholder(v)):
        errors.append(f"{tag}.{key}: testo oppure null se non fornito (non un segnaposto)")
    elif isinstance(v, str) and merit and MERIT.search(v):
        errors.append(f"{tag}.{key}: nessuna conclusione di merito, consiglio, classifica o garanzia nei campi della scheda (le avvertenze vanno in limits)")
    elif isinstance(v, str) and merit and FIGURE.search(v):
        errors.append(f"{tag}.{key}: cifre e soglie vanno nei campi numerici (value, unit), non nel testo")


def _req_text(obj, key, tag, errors):
    v = obj.get(key)
    if not _text(v) or _placeholder(v):
        errors.append(f"{tag}.{key}: testo richiesto (non un segnaposto)")
    else:
        _opt_text(obj, key, tag, errors)


def _list(doc, key, errors):
    v = doc.get(key)
    if not isinstance(v, list):
        errors.append(f"{key}: elenco richiesto (anche vuoto)")
        return []
    return v


def _unique_ids(items, name, errors):
    ids = []
    for i, it in enumerate(items):
        if not isinstance(it, dict):
            errors.append(f"{name}[{i}]: oggetto richiesto")
            continue
        iid = it.get("id")
        if not _text(iid):
            errors.append(f"{name}[{i}].id: identificativo richiesto")
        elif iid in ids:
            errors.append(f"{name}[{i}].id: identificativo duplicato {iid!r}")
        else:
            ids.append(iid)
    return ids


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
        _opt_text(ctx, f, "context", errors)
    _opt_text(ctx, "decision_question", "context", errors, merit=False)
    if not _full_date(ctx.get("as_of")):
        errors.append("context.as_of: data ISO richiesta")

    if doc.get("analysis_type") != "scheda_supporto_decisione":
        errors.append("analysis_type: deve essere 'scheda_supporto_decisione'")

    outcome = doc.get("outcome")
    if outcome not in OUTCOMES:
        errors.append(f"outcome: esito {outcome!r} non ammesso; esiti ammessi: {OUT}")
    elif outcome != "COMPLETO" and not _text(doc.get("outcome_reason")):
        errors.append("outcome_reason: motivo richiesto per un esito non COMPLETO")
    elif outcome != "COMPLETO" and _placeholder(doc.get("outcome_reason")):
        errors.append("outcome_reason: motivo reale richiesto, non un segnaposto")
    elif isinstance(doc.get("outcome_reason"), str) and MERIT.search(doc["outcome_reason"]):
        errors.append("outcome_reason: nessuna conclusione di merito, classifica o garanzia (le avvertenze vanno in limits)")

    doc_unexamined = False
    flagged = False

    def track_source(src):
        nonlocal doc_unexamined
        if isinstance(src, dict) and src.get("kind") == "documento" and src.get("examined") is False:
            doc_unexamined = True

    # criteri
    criteria = _list(doc, "criteria", errors)
    crit_ids = _unique_ids(criteria, "criteria", errors)
    declared = []
    any_undeclared = False
    for i, c in enumerate(criteria):
        if not isinstance(c, dict):
            continue
        tag = f"criteria[{i}]"
        _req_text(c, "label", tag, errors)
        _opt_text(c, "description", tag, errors)
        st = c.get("status")
        if st not in STATUSES:
            errors.append(f"{tag}.status: stato {st!r} non ammesso; stati ammessi: {VOC}")
        elif st not in CRITERION_STATUSES:
            errors.append(f"{tag}.status: un criterio è DICHIARATO o DECISIONE_APPROVATA dall'utente, oppure PROPOSTA o DA_CONFERMARE (mai {st})")
        src = c.get("source")
        src_ok = False
        if src is not None:
            src_ok = _check_source(src, f"{tag}.source", errors)
            track_source(src)
        if st in USER_CRITERIA:
            if not src_ok:
                errors.append(f"{tag}: {st} richiede un riferimento (messaggio o data) in source.ref")
            elif st == "DECISIONE_APPROVATA" and not _iso(src.get("date")):
                errors.append(f"{tag}: DECISIONE_APPROVATA richiede un riferimento datato")
            if isinstance(c.get("id"), str) and _text(c.get("id")):
                declared.append(c["id"])
        else:
            any_undeclared = True
        w = c.get("weight")
        if w is not None and (not _num(w) or w < 0):
            errors.append(f"{tag}.weight: numero >= 0 dichiarato dall'utente oppure null")
        th = c.get("threshold")
        thv = None
        if th is not None:
            if not isinstance(th, dict):
                errors.append(f"{tag}.threshold: oggetto {{value, unit, direction}} oppure null")
            else:
                thv = th.get("value")
                if thv is not None and not _num(thv):
                    errors.append(f"{tag}.threshold.value: numero oppure null")
                if _num(thv) and (not _text(th.get("unit")) or _placeholder(th.get("unit"))):
                    errors.append(f"{tag}.threshold.unit: unità richiesta con un valore")
                if th.get("direction") is not None and th.get("direction") not in DIRECTIONS:
                    errors.append(f"{tag}.threshold.direction: uno tra {sorted(DIRECTIONS)} oppure null")
        if (w is not None or thv is not None) and st not in USER_CRITERIA:
            errors.append(f"{tag}: pesi e soglie solo se dichiarati dall'utente con riferimento (stato DICHIARATO o DECISIONE_APPROVATA): non si impongono")

    # alternative
    alternatives = _list(doc, "alternatives", errors)
    alt_ids = _unique_ids(alternatives, "alternatives", errors)
    baselines = 0
    for i, a in enumerate(alternatives):
        if not isinstance(a, dict):
            continue
        tag = f"alternatives[{i}]"
        if a.get("kind") not in ALT_KINDS:
            errors.append(f"{tag}.kind: uno tra {sorted(ALT_KINDS)}")
        elif a["kind"] == "baseline":
            baselines += 1
        _req_text(a, "description", tag, errors)
        _opt_text(a, "note", tag, errors)
        if a.get("scenario_ref") is not None and (not _text(a.get("scenario_ref")) or _placeholder(a.get("scenario_ref"))):
            errors.append(f"{tag}.scenario_ref: identificativo dello scenario oppure null")
    if baselines > 1:
        errors.append("alternatives: al massimo una baseline")

    # evidenze
    evidence = _list(doc, "evidence", errors)
    ev_ids = _unique_ids(evidence, "evidence", errors)
    ev_by_id = {}
    for i, e in enumerate(evidence):
        if not isinstance(e, dict):
            continue
        tag = f"evidence[{i}]"
        if _text(e.get("id")):
            ev_by_id[e["id"]] = e
        _req_text(e, "label", tag, errors)
        _opt_text(e, "text", tag, errors)
        _opt_text(e, "note", tag, errors)
        for ref, pool, nm in (("alternative_id", alt_ids, "alternativa"), ("criterion_id", crit_ids, "criterio")):
            v = e.get(ref)
            if v is not None and v not in pool:
                errors.append(f"{tag}.{ref}: {nm} {v!r} non presente nella scheda (oppure null)")
        st = e.get("status")
        val = e.get("value")
        if st not in STATUSES:
            errors.append(f"{tag}.status: stato {st!r} non ammesso; stati ammessi: {VOC}")
            continue
        if val is not None and not _num(val):
            errors.append(f"{tag}.value: numero finito oppure null")
        if _num(val) and (not _text(e.get("unit")) or _placeholder(e.get("unit"))):
            errors.append(f"{tag}.unit: unità richiesta con un valore")
        if e.get("unit") is not None and (not _text(e.get("unit")) or _placeholder(e.get("unit"))):
            errors.append(f"{tag}.unit: testo oppure null (non un segnaposto)")
        content = val is not None or e.get("text") is not None
        if st in WITH_VALUE and not content:
            errors.append(f"{tag}: stato {st} richiede un valore o un testo; un dato ignoto è MANCANTE con value e text null")
        if st in ("MANCANTE", "NON_APPLICABILE", "CONFLITTO_FONTI") and content:
            errors.append(f"{tag}: con stato {st} value e text sono null (un dato ignoto non è zero né un testo presunto)")
        src = e.get("source")
        src_ok = False
        if src is not None:
            src_ok = _check_source(src, f"{tag}.source", errors)
            track_source(src)
        if st == "VERIFICATO" and not (src_ok and src.get("kind") == "documento" and src.get("examined") is True and _iso(src.get("date"))):
            errors.append(f"{tag}: VERIFICATO richiede un documento esaminato e datato (una dichiarazione in chat non è mai VERIFICATO)")
        if st in ("DICHIARATO", "DECISIONE_APPROVATA") and not src_ok:
            errors.append(f"{tag}: {st} richiede un riferimento (messaggio o data) in source.ref")
        if content and not src_ok and st in SOLID:
            errors.append(f"{tag}: un valore o testo solido richiede una fonte")
        conf = e.get("conflict_sources")
        if st == "CONFLITTO_FONTI":
            good = []
            if isinstance(conf, list):
                for j, c in enumerate(conf):
                    if _check_source(c, f"{tag}.conflict_sources[{j}]", errors) and c.get("kind") == "documento" and c.get("examined") is True:
                        good.append(c["ref"])
            if len(set(good)) < 2:
                errors.append(f"{tag}: CONFLITTO_FONTI richiede almeno due fonti documentali distinte ed esaminate in conflict_sources")
            flagged = True
        elif conf is not None:
            errors.append(f"{tag}.conflict_sources: ammesso solo con stato CONFLITTO_FONTI")
        if st == "NON_VERIFICABILE":
            flagged = True

    # lacune e domande
    gaps = _list(doc, "gaps", errors)
    _unique_ids(gaps, "gaps", errors)
    gap_ev, gap_pairs = set(), set()
    for i, g in enumerate(gaps):
        if not isinstance(g, dict):
            continue
        tag = f"gaps[{i}]"
        _req_text(g, "description", tag, errors)
        _opt_text(g, "source_category", tag, errors)
        for ref, pool, nm in (("evidence_id", ev_ids, "evidenza"), ("alternative_id", alt_ids, "alternativa"), ("criterion_id", crit_ids, "criterio")):
            v = g.get(ref)
            if v is not None and v not in pool:
                errors.append(f"{tag}.{ref}: {nm} {v!r} non presente nella scheda (oppure null)")
        if g.get("evidence_id") in ev_by_id:
            gap_ev.add(g["evidence_id"])
            ev = ev_by_id[g["evidence_id"]]
            gap_pairs.add((ev.get("alternative_id"), ev.get("criterion_id")))
        gap_pairs.add((g.get("alternative_id"), g.get("criterion_id")))
    questions = _list(doc, "questions", errors)
    for i, q in enumerate(questions):
        if not _text(q) or _placeholder(q):
            errors.append(f"questions[{i}]: testo richiesto (non un segnaposto)")
        elif MERIT.search(q):
            errors.append(f"questions[{i}]: nessuna conclusione di merito, consiglio o garanzia")
    if (gaps or outcome in ("PARZIALE",) or outcome in BLOCKED) and not questions:
        errors.append("questions: con lacune o un esito non COMPLETO serve almeno una domanda per l'utente")

    # decisione
    decision = doc.get("decision")
    if not isinstance(decision, dict):
        errors.append("decision: oggetto {status, chosen_alternative_id, source} richiesto")
        decision = {}
    dst = decision.get("status")
    if dst not in ("DECISIONE_APPROVATA", "MANCANTE"):
        errors.append("decision.status: solo DECISIONE_APPROVATA (dichiarata dall'utente con riferimento) oppure MANCANTE; la skill non propone né sceglie")
    elif dst == "DECISIONE_APPROVATA":
        csrc = decision.get("source")
        if not _check_source(csrc, "decision.source", errors):
            errors.append("decision: DECISIONE_APPROVATA richiede un riferimento (messaggio o documento) in source")
        elif not _iso(csrc.get("date")):
            errors.append("decision.source.date: DECISIONE_APPROVATA richiede un riferimento datato")
        if decision.get("chosen_alternative_id") not in alt_ids:
            errors.append("decision.chosen_alternative_id: alternativa presente nella scheda, scelta dall'utente")
    else:
        if decision.get("chosen_alternative_id") is not None or decision.get("source") is not None:
            errors.append("decision: con stato MANCANTE chosen_alternative_id e source sono null (nessuna scelta senza dichiarazione dell'utente)")

    # calcolo: copertura e unità
    n_decl = len(declared)
    computable = len(alt_ids) >= 2 and n_decl >= 1
    coverage = []
    uncovered_pairs = []
    for aid in alt_ids:
        cov, unc = [], []
        for cid in declared:
            ok = any(isinstance(e, dict) and e.get("alternative_id") == aid and e.get("criterion_id") == cid
                     and (e.get("status") == "NON_APPLICABILE"
                          or (e.get("status") in SOLID and (e.get("value") is not None or e.get("text") is not None)))
                     for e in evidence)
            (cov if ok else unc).append(cid)
            if not ok:
                uncovered_pairs.append((aid, cid))
        coverage.append({"alternative_id": aid, "covered_criteria": cov, "uncovered_criteria": unc})
    n_covered = sum(len(c["covered_criteria"]) for c in coverage)
    mismatch = []
    for cid in declared:
        units = {e.get("unit") for e in evidence if isinstance(e, dict) and e.get("criterion_id") == cid and _num(e.get("value")) and _text(e.get("unit"))}
        if len(units) > 1:
            mismatch.append(cid)
    unresolved_ev = [e["id"] for e in evidence if isinstance(e, dict) and e.get("status") in UNRESOLVED and _text(e.get("id"))]
    for eid in unresolved_ev:
        if eid not in gap_ev:
            errors.append(f"gaps: l'evidenza {eid!r} è {ev_by_id[eid].get('status')}: serve una lacuna con evidence_id {eid!r}")
    if computable and n_covered > 0:
        for aid, cid in uncovered_pairs:
            if (aid, cid) not in gap_pairs:
                errors.append(f"gaps: alternativa {aid!r} e criterio {cid!r} senza evidenza solida: serve una lacuna con alternative_id e criterion_id")
    partial = bool(uncovered_pairs or unresolved_ev or any_undeclared or mismatch)

    results = doc.get("results")
    limits = doc.get("limits")
    limits_ok = isinstance(limits, list) and bool(limits) and all(_text(x) for x in limits)

    if not computable:
        if results not in (None, {}):
            errors.append("results: senza almeno due alternative e un criterio dichiarato dall'utente non si calcola nulla (results null)")
        if outcome in OUTCOMES and outcome != "BLOCCATO_DA_DATI":
            errors.append("outcome: senza almeno due alternative e un criterio dichiarato dall'utente l'esito è BLOCCATO_DA_DATI (criteri e alternative li dà l'utente)")
    elif n_covered == 0:
        if results not in (None, {}):
            errors.append("results: senza alcuna evidenza solida per un criterio dichiarato non si calcola nulla (results null)")
        if outcome in OUTCOMES and outcome not in BLOCKED:
            errors.append("outcome: senza evidenze solide per alcun criterio l'esito è BLOCCATO_DA_DATI o BLOCCATO_DA_FONTI")
        if outcome == "BLOCCATO_DA_FONTI" and not (flagged or doc_unexamined):
            errors.append("outcome BLOCCATO_DA_FONTI richiede un'evidenza CONFLITTO_FONTI o NON_VERIFICABILE oppure un documento citato e non esaminato; altrimenti BLOCCATO_DA_DATI")
    else:
        if outcome in BLOCKED:
            errors.append("outcome: ci sono evidenze solide per almeno un criterio: l'esito è PARZIALE o COMPLETO, non bloccato")
    if not computable or n_covered == 0 or outcome in BLOCKED or outcome not in OUTCOMES:
        return errors

    if not isinstance(results, dict):
        errors.append("results: oggetto richiesto")
        return errors
    if results.get("coverage") != coverage:
        errors.append(f"results.coverage: ricalcolo = {coverage!r} (alternative nell'ordine di input; criteri dichiarati nell'ordine della scheda)")
    if results.get("units_mismatch") != mismatch:
        errors.append(f"results.units_mismatch: ricalcolo = {mismatch!r} (criteri con evidenze numeriche in unità diverse: nessuna conversione)")
    if results.get("partial") is not partial:
        errors.append(f"results.partial: ricalcolo = {partial!r}")
    if not limits_ok:
        errors.append("limits: elenco non vuoto di limiti e avvertenze richiesto")

    if outcome == "COMPLETO":
        if partial:
            errors.append("outcome COMPLETO incompatibile con copertura incompleta, evidenze MANCANTE o non risolte, criteri non dichiarati o unità diverse")
        if gaps:
            errors.append("outcome COMPLETO incompatibile con lacune aperte")
        if doc_unexamined:
            errors.append("outcome COMPLETO incompatibile con documenti citati e non esaminati")
        if any(isinstance(e, dict) and e.get("status") in ("IPOTESI", "PROPOSTA") for e in evidence):
            errors.append("outcome COMPLETO incompatibile con evidenze solo IPOTESI o PROPOSTA")
        if ctx.get("decision_question") is None or ctx.get("perspective") is None or ctx.get("baseline") is None:
            errors.append("outcome COMPLETO incompatibile con perimetro incompleto (domanda di decisione, prospettiva, baseline)")
    return errors


def main(argv):
    if len(argv) != 2:
        print("uso: validate_decision_support.py <scheda.json>", file=sys.stderr)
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
