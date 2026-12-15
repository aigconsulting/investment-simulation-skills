#!/usr/bin/env python3
"""Valida una scheda di definizione degli scenari di investimento (baseline, alternative, registro delle ipotesi con stato).

La scheda definisce scenari con parametri dichiarati dall'utente: non inventa valori, non assegna probabilità, non fa
previsioni, non calcola risultati finanziari (a valle: sensitivity-analyzer, investment-return-analyzer, cash-flow-simulator).
Regole: ogni valore ha una fonte (messaggio o documento) e uno stato; ignoto = null (mai segnaposto né 0 inventato);
VERIFICATO solo con documento esaminato e datato; DICHIARATO con riferimento; CONFLITTO_FONTI solo con almeno due fonti
documentali distinte ed esaminate; l'agente può solo PROPORRE un'ipotesi senza valore; nessun contributo pubblico assunto;
la baseline non contiene investimento né contributo; importi nella valuta della scheda (nessuna conversione); periodi mai
testo libero; nessuna probabilità, previsione, scenario «migliore» o «peggiore», garanzia, parere o consulenza.
Ricalcola solo lo stato di preparazione degli scenari (ipotesi aperte, pronti o no per l'analisi a valle).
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
WITH_VALUE = {"VERIFICATO", "DICHIARATO", "DA_CONFERMARE", "NON_VERIFICABILE", "IPOTESI", "PROPOSTA", "DECISIONE_APPROVATA"}
SOLID = {"VERIFICATO", "DICHIARATO", "DECISIONE_APPROVATA"}
UNRESOLVED = {"MANCANTE", "DA_CONFERMARE", "CONFLITTO_FONTI", "NON_VERIFICABILE"}
SOURCE_KINDS = {"documento", "messaggio_utente"}
SCEN_KINDS = {"baseline", "alternativa"}
PERIODS = {"anno", "semestre", "trimestre", "mese"}
KINDS = {"volume", "prezzo", "costo", "beneficio", "investimento", "contributo", "tempo", "altro"}
MONETARY = {"prezzo", "costo", "beneficio", "investimento", "contributo"}
BASELINE_FORBIDDEN = {"investimento", "contributo"}
DECLARATIONS = ("taxes", "inflation", "contributions")
REF_FIELDS = ("currency", "period_unit", "horizon_periods", "perspective", "period0_label") + DECLARATIONS
FORBIDDEN_KEYS = {
    "rendimento_garantito", "garantito", "guaranteed_return", "guarantee", "garanzia", "garanzie",
    "ammissibile", "ammissibilita", "eligible", "eligibility", "merito_creditizio", "creditworthiness",
    "approvato", "concesso", "raccomandazione", "recommendation", "recommended", "raccomandata", "consigliata",
    "parere", "consulenza", "convenienza", "ranking", "classifica", "best_option", "best", "migliore", "preferred",
    "preferito", "winner", "vincitore", "punteggio", "score", "weighted_score", "totale_pesato", "verdict", "giudizio",
    "scelta_consigliata", "decisione_consigliata", "piu_conveniente", "cheapest", "rendimento", "van", "npv", "tir", "irr",
    "probability", "probabilita", "probabilities", "likelihood", "forecast", "previsione", "prediction", "expected",
    "expected_value", "valore_atteso", "atteso", "best_case", "worst_case", "caso_migliore", "caso_peggiore",
}
PARTIAL_DATE = re.compile(r"^\d{4}(-\d{2}(-\d{2})?)?$")
FIGURE = re.compile(r"\d[\d.,]*\s*(%|€|eur\w*|euro|anni|mesi|k\b|mila\b|milioni\b)", re.IGNORECASE)
PROB = re.compile(
    r"\b(probabil\w*|previsione|previsioni|prevedibil\w*|forecast\w*|verosimil\w*|pi[uù] probabil\w*|ottimistic\w*|pessimistic\w*|"
    r"caso (migliore|peggiore)|valore atteso)\b", re.IGNORECASE)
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


def _walk(node, path, errors):
    sheet_rules.walk(node, path, errors, FORBIDDEN_KEYS, "nessun punteggio, classifica, «migliore», raccomandazione, parere, consulenza, garanzia, ammissibilità o merito creditizio")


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
    elif isinstance(v, str) and merit and PROB.search(v):
        errors.append(f"{tag}.{key}: nessuna probabilità, previsione o scenario «migliore»/«peggiore»: i parametri li dichiara l'utente (le avvertenze vanno in limits)")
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




def _source_of(obj, tag, errors, track, as_of=None):
    src = obj.get("source")
    ok = False
    if src is not None:
        ok = sheet_rules.check_source(src, f"{tag}.source", errors, as_of)
        track(src)
    return src, ok


def _status_rules(obj, tag, errors, src, src_ok, st, has_content, as_of=None):
    """Stato e fonte nella forma comune (sheet_rules); ritorna True se l'oggetto è CONFLITTO_FONTI o NON_VERIFICABILE."""
    unexamined = src_ok and src.get("kind") == "documento" and src.get("examined") is False
    if st == "VERIFICATO" and not (src_ok and src.get("kind") == "documento" and src.get("examined") is True and _iso(src.get("date"))):
        errors.append(f"{tag}: VERIFICATO richiede un documento esaminato e datato (una dichiarazione in chat o un documento citato e non esaminato non è mai VERIFICATO)")
    if st in ("DICHIARATO", "DECISIONE_APPROVATA") and not src_ok:
        errors.append(f"{tag}: {st} richiede un riferimento (messaggio o documento) in source.ref")
    if st == "DA_CONFERMARE" and unexamined:
        errors.append(f"{tag}: valore riferito dall'utente da un documento citato e non esaminato: DICHIARATO con kind documento ed examined false, mai DA_CONFERMARE per questo solo motivo")
    conflict = sheet_rules.check_conflict(st, obj.get("conflict_sources"), obj.get("value") is not None and "value" in obj, tag, errors, as_of)
    return conflict or st in ("CONFLITTO_FONTI", "NON_VERIFICABILE")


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
    for f in ("objective", "currency", "perspective"):
        _opt_text(ctx, f, "context", errors)
    unit = ctx.get("period_unit")
    if unit is not None and unit not in PERIODS:
        errors.append(f"context.period_unit: uno tra {sorted(PERIODS)} oppure null")
    horizon = ctx.get("horizon_periods")
    if horizon is not None and (isinstance(horizon, bool) or not isinstance(horizon, int) or horizon < 1):
        errors.append("context.horizon_periods: intero positivo oppure null")
    decl = ctx.get("declarations")
    if not isinstance(decl, dict):
        errors.append("context.declarations: oggetto con imposte, inflazione e contributi")
        decl = {}
    for k in DECLARATIONS:
        if k not in decl or (decl[k] is not None and (not _text(decl[k]) or _placeholder(decl[k]))):
            errors.append(f"context.declarations.{k}: testo (incluso/escluso/descrizione) oppure null se ignoto")
        elif isinstance(decl[k], str) and (MERIT.search(decl[k]) or PROB.search(decl[k])):
            errors.append(f"context.declarations.{k}: nessuna conclusione di merito, probabilità o garanzia")
    if not _full_date(ctx.get("as_of")):
        errors.append("context.as_of: data ISO richiesta")
    as_of = sheet_rules.full_date(ctx.get("as_of"))
    sheet_rules.check_unit(ctx.get("currency"), "context.currency", errors)
    refs_missing = sheet_rules.check_refs(ctx, REF_FIELDS, errors)
    sheet_rules.check_period0(ctx, errors)
    cur = ctx.get("currency") if _text(ctx.get("currency")) else None

    if doc.get("analysis_type") != "scheda_scenari":
        errors.append("analysis_type: deve essere 'scheda_scenari'")

    outcome = doc.get("outcome")
    if outcome not in OUTCOMES:
        errors.append(f"outcome: esito {outcome!r} non ammesso; esiti ammessi: {OUT}")
    elif outcome != "COMPLETO" and not _text(doc.get("outcome_reason")):
        errors.append("outcome_reason: motivo richiesto per un esito non COMPLETO")
    elif outcome != "COMPLETO" and _placeholder(doc.get("outcome_reason")):
        errors.append("outcome_reason: motivo reale richiesto, non un segnaposto")
    elif isinstance(doc.get("outcome_reason"), str) and (MERIT.search(doc["outcome_reason"]) or PROB.search(doc["outcome_reason"])):
        errors.append("outcome_reason: nessuna conclusione di merito, probabilità o garanzia (le avvertenze vanno in limits)")

    state = {"unexamined": False, "flagged": False}

    def track(src):
        if isinstance(src, dict) and src.get("kind") == "documento" and src.get("examined") is False:
            state["unexamined"] = True

    # vincoli
    constraints = _list(doc, "constraints", errors)
    _unique_ids(constraints, "constraints", errors)
    constraints_open = False
    for i, c in enumerate(constraints):
        if not isinstance(c, dict):
            continue
        tag = f"constraints[{i}]"
        _req_text(c, "description", tag, errors)
        _opt_text(c, "note", tag, errors)
        st = c.get("status")
        if st not in STATUSES:
            errors.append(f"{tag}.status: stato {st!r} non ammesso; stati ammessi: {VOC}")
            continue
        src, ok = _source_of(c, tag, errors, track, as_of)
        if _status_rules(c, tag, errors, src, ok, st, True, as_of):
            state["flagged"] = True
        if st in UNRESOLVED or st == "PROPOSTA":
            constraints_open = True

    # scenari
    scenarios = _list(doc, "scenarios", errors)
    sids = _unique_ids(scenarios, "scenarios", errors)
    kind_of = {}
    for i, s in enumerate(scenarios):
        if not isinstance(s, dict):
            continue
        tag = f"scenarios[{i}]"
        if s.get("kind") not in SCEN_KINDS:
            errors.append(f"{tag}.kind: uno tra {sorted(SCEN_KINDS)}")
        elif _text(s.get("id")):
            kind_of[s["id"]] = s["kind"]
        _req_text(s, "description", tag, errors)
        _opt_text(s, "note", tag, errors)
    n_base = sum(1 for k in kind_of.values() if k == "baseline")
    if n_base > 1:
        errors.append("scenarios: al massimo una baseline (lo scenario senza intervento)")

    # ipotesi
    assumptions = _list(doc, "assumptions", errors)
    aids = _unique_ids(assumptions, "assumptions", errors)
    by_scn = {sid: {"ids": [], "open": [], "hyp": []} for sid in sids}
    n_usable = 0
    essential_not_solid = False
    any_open = False
    for i, a in enumerate(assumptions):
        if not isinstance(a, dict):
            continue
        tag = f"assumptions[{i}]"
        sid = a.get("scenario_id")
        if sid not in by_scn:
            errors.append(f"{tag}.scenario_id: scenario {sid!r} non presente nella scheda")
        _req_text(a, "name", tag, errors)
        _opt_text(a, "note", tag, errors)
        kind = a.get("kind")
        if kind not in KINDS:
            errors.append(f"{tag}.kind: uno tra {sorted(KINDS)}")
        if not isinstance(a.get("essential"), bool):
            errors.append(f"{tag}.essential: true o false")
        if kind in BASELINE_FORBIDDEN and kind_of.get(sid) == "baseline" and not (a.get("status") == "NON_APPLICABILE" and a.get("value") is None):
            errors.append(f"{tag}: la baseline è lo scenario senza intervento: nessun {kind} nella baseline (solo NON_APPLICABILE con value null, per registrare che l'utente lo esclude)")
        u = a.get("unit")
        if u is not None and (not _text(u) or _placeholder(u) or sheet_rules.unit_placeholder(u)):
            errors.append(f"{tag}.unit: testo oppure null (non un segnaposto come «valuta non indicata»: un importo in valuta ignota ha unit null)")
            u = None
        elif isinstance(u, str) and PROB.search(u):
            errors.append(f"{tag}.unit: nessuna probabilità o previsione")
        sheet_rules.check_period_text(a, tag, errors)
        per = a.get("period")
        if per is not None:
            if isinstance(per, bool) or not (isinstance(per, int) or _iso(per)):
                errors.append(f"{tag}.period: indice intero >= 0, data AAAA o AAAA-MM oppure null (mai testo libero)")
            elif isinstance(per, int):
                if per < 0:
                    errors.append(f"{tag}.period: indice intero >= 0, data AAAA o AAAA-MM oppure null (mai testo libero)")
                elif isinstance(horizon, int) and not isinstance(horizon, bool) and per > horizon:
                    errors.append(f"{tag}.period: indice oltre l'orizzonte della scheda")
        st = a.get("status")
        val = a.get("value")
        if st not in STATUSES:
            errors.append(f"{tag}.status: stato {st!r} non ammesso; stati ammessi: {VOC}")
            continue
        if val is not None:
            if not _num(val):
                errors.append(f"{tag}.value: numero finito oppure null")
            elif kind != "altro" and val < 0:
                errors.append(f"{tag}.value: numero >= 0 (segno e direzione sono nel tipo di ipotesi)")
            if not _text(u) and not (kind in MONETARY and cur is None):
                errors.append(f"{tag}.unit: unità richiesta con un valore (un importo in valuta ignota ha unit null e resta un'ipotesi aperta)")
            if st == "PROPOSTA":
                errors.append(f"{tag}: un valore non può essere PROPOSTA dall'agente: i parametri li dichiara l'utente (PROPOSTA solo con value null)")
            if _num(val) and val == 0 and st not in SOLID:
                errors.append(f"{tag}.value: zero ammesso solo se dichiarato o verificato con fonte (non per riempire un dato ignoto)")
            if kind == "contributo" and st not in SOLID:
                errors.append(f"{tag}: un contributo pubblico non si assume: valore solo se DICHIARATO, VERIFICATO o DECISIONE_APPROVATA")
        else:
            if st in WITH_VALUE and st != "PROPOSTA":
                errors.append(f"{tag}: valore null richiede stato MANCANTE, NON_APPLICABILE, CONFLITTO_FONTI o PROPOSTA (un dato ignoto non è zero né un parametro presunto)")
        if st in ("MANCANTE", "NON_APPLICABILE", "CONFLITTO_FONTI") and val is not None:
            errors.append(f"{tag}: con un valore presente lo stato non può essere {st}")
        src, ok = _source_of(a, tag, errors, track, as_of)
        if val is not None and not ok:
            errors.append(f"{tag}: ogni valore ha una fonte (messaggio dell'utente o documento): nessun valore inventato")
        if _status_rules(a, tag, errors, src, ok, st, val is not None, as_of):
            state["flagged"] = True
        mismatch = kind in MONETARY and val is not None and (cur is None or u != cur)
        is_open = st in UNRESOLVED or st == "PROPOSTA" or mismatch
        if is_open:
            any_open = True
        if val is not None and st in WITH_VALUE and not mismatch:
            n_usable += 1
        if a.get("essential") is True and st not in SOLID and st != "NON_APPLICABILE":
            essential_not_solid = True
        if sid in by_scn and _text(a.get("id")):
            rec = by_scn[sid]
            rec["ids"].append(a["id"])
            if is_open:
                rec["open"].append(a["id"])
            if st == "IPOTESI":
                rec["hyp"].append(a["id"])

    # domande
    questions = _list(doc, "questions", errors)
    for i, q in enumerate(questions):
        if not _text(q) or _placeholder(q):
            errors.append(f"questions[{i}]: testo richiesto (non un segnaposto)")
        elif MERIT.search(q) or PROB.search(q):
            errors.append(f"questions[{i}]: nessuna conclusione di merito, probabilità o garanzia")
    if outcome in OUTCOMES and outcome != "COMPLETO" and not questions:
        errors.append("questions: con un esito non COMPLETO serve almeno una domanda per l'utente")
    if len(questions) > 3:
        errors.append("questions: al massimo 3 domande, solo sui dati aperti")

    # calcolo: stato di preparazione
    # stato di preparazione col motore (operazione readiness)
    ready_res = investment.readiness([{"id": sid, "kind": kind_of.get(sid)} for sid in sids],
                                     [a for a in assumptions if isinstance(a, dict) and _text(a.get("id"))], cur)
    by_list = ready_res["by_scenario"]
    baseline_id = ready_res["baseline_id"]
    partial = bool(any_open or constraints_open or any(not e["ready"] for e in by_list) or baseline_id is None or len(sids) < 2)
    computable = bool(sids) and bool(aids)

    results = doc.get("results")
    limits = doc.get("limits")
    limits_ok = isinstance(limits, list) and bool(limits) and all(_text(x) for x in limits)

    if not computable:
        if results not in (None, {}):
            errors.append("results: senza scenari e ipotesi non si calcola nulla (results null)")
        if outcome in OUTCOMES and outcome != "BLOCCATO_DA_DATI":
            errors.append("outcome: senza scenari e ipotesi l'esito è BLOCCATO_DA_DATI (scenari e parametri li dà l'utente)")
    elif n_usable == 0:
        if results not in (None, {}):
            errors.append("results: senza alcuna ipotesi con valore, fonte e valuta coerente non si calcola nulla (results null)")
        if outcome in OUTCOMES and outcome not in BLOCKED:
            errors.append("outcome: senza ipotesi con valore l'esito è BLOCCATO_DA_DATI o BLOCCATO_DA_FONTI")
        if outcome == "BLOCCATO_DA_FONTI" and not (state["flagged"] or state["unexamined"]):
            errors.append("outcome BLOCCATO_DA_FONTI richiede un'ipotesi CONFLITTO_FONTI o NON_VERIFICABILE oppure un documento citato e non esaminato; altrimenti BLOCCATO_DA_DATI")
    elif outcome in BLOCKED:
        errors.append("outcome: ci sono ipotesi con valore, fonte e valuta coerente: l'esito è PARZIALE o COMPLETO, non bloccato")
    if not computable or n_usable == 0 or outcome in BLOCKED or outcome not in OUTCOMES:
        return errors

    if not isinstance(results, dict):
        errors.append("results: oggetto richiesto")
        return errors
    if results.get("by_scenario") != by_list:
        errors.append(f"results.by_scenario: ricalcolo = {by_list!r} (scenari nell'ordine di input; ipotesi aperte = non risolte, solo proposte o in valuta diversa)")
    if results.get("baseline_id") != baseline_id:
        errors.append(f"results.baseline_id: ricalcolo = {baseline_id!r}")
    if results.get("partial") is not partial:
        errors.append(f"results.partial: ricalcolo = {partial!r}")
    if not limits_ok:
        errors.append("limits: elenco non vuoto di limiti e avvertenze richiesto")

    if outcome == "COMPLETO":
        if baseline_id is None or len(sids) < 2:
            errors.append("outcome COMPLETO richiede una baseline e almeno un'alternativa")
        if any_open or constraints_open or any(not e["ready"] for e in by_list):
            errors.append("outcome COMPLETO incompatibile con ipotesi o vincoli MANCANTE, DA_CONFERMARE, CONFLITTO_FONTI, NON_VERIFICABILE o solo proposti, importi in valuta diversa o scenari senza ipotesi")
        if essential_not_solid:
            errors.append("outcome COMPLETO richiede ipotesi essenziali solo VERIFICATO, DICHIARATO o DECISIONE_APPROVATA (non IPOTESI)")
        if state["unexamined"]:
            errors.append("outcome COMPLETO incompatibile con documenti citati e non esaminati")
        if (ctx.get("objective") is None or cur is None or unit is None or horizon is None or ctx.get("perspective") is None
                or any(decl.get(k) is None for k in DECLARATIONS)):
            errors.append("outcome COMPLETO incompatibile con perimetro incompleto (obiettivo, valuta, periodo, orizzonte, prospettiva, imposte, inflazione, contributi)")
    return errors


def main(argv):
    if len(argv) != 2:
        print("uso: validate_scenario_design.py <scheda.json>", file=sys.stderr)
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
