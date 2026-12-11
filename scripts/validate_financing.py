#!/usr/bin/env python3
"""Valida una scheda di confronto fra scenari di finanziamento (strutture e condizioni dichiarate, con fonte e stato).

Controlla forma, coerenza e ricalcolabilità dei soli importi derivati (rata e interessi con loan_schedule del motore
scripts/investment.py; pagamenti nominali totali), non la bontà della scelta né le fonti.
Regole: ogni condizione (importo, tasso per periodo, durata, commissioni, anticipo, riscatto, garanzie reali) è un dato con
valore, unità, stato e fonte; ignoto = null con stato MANCANTE (mai 0 inventato né segnaposto), mai tassi, durate o condizioni
inventati; tasso e durata nell'unità del periodo di context.period_unit (nessuna conversione automatica) e importi nella valuta
di context.currency (nessuna conversione); contributi/agevolazioni mai sottratti dai pagamenti; scenari elencati nell'ordine
di input (nessuna classifica, nessun «migliore» né «più conveniente», nemmeno nel testo); VERIFICATO solo con documento
esaminato e datato; DICHIARATO con riferimento; CONFLITTO_FONTI solo con almeno due fonti documentali distinte ed esaminate;
un solo scenario o dati non risolti mai COMPLETO; nessuna garanzia di rendimento o concessione, ammissibilità, merito
creditizio, parere o consulenza.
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
OUTCOMES = {"COMPLETO", "PARZIALE", "BLOCCATO_DA_DATI", "BLOCCATO_DA_FONTI"}
BLOCKED = {"BLOCCATO_DA_DATI", "BLOCCATO_DA_FONTI"}
PERIODS = {"anno", "semestre", "trimestre", "mese"}
TYPES = {"autofinanziamento", "credito", "leasing", "finanza_agevolata", "altro"}
AMOUNT_TERMS = {"principal", "upfront_fee", "advance_payment", "installment", "redemption", "grant_amount"}
TERMS = AMOUNT_TERMS | {"periodic_rate", "periods", "collateral"}
OPTIONAL_NA = {"upfront_fee", "advance_payment", "redemption", "grant_amount", "collateral"}   # possono non esistere
ESSENTIAL = {
    "autofinanziamento": ("principal",),
    "credito": ("principal", "periodic_rate", "periods", "upfront_fee"),
    "leasing": ("installment", "periods", "advance_payment", "redemption", "upfront_fee"),
    "finanza_agevolata": ("principal", "periodic_rate", "periods", "upfront_fee"),
    "altro": (),
}
SOURCE_KINDS = {"documento", "messaggio_utente"}
DECLARATIONS = ("taxes", "inflation", "contributions")
RANK = {"VERIFICATO": 4, "DECISIONE_APPROVATA": 4, "DICHIARATO": 3, "DA_CONFERMARE": 2, "PROPOSTA": 1, "IPOTESI": 1,
        "NON_VERIFICABILE": 0}
WITH_VALUE = set(RANK)
SOLID = {"VERIFICATO", "DICHIARATO", "DECISIONE_APPROVATA"}
UNRESOLVED = {"MANCANTE", "DA_CONFERMARE", "CONFLITTO_FONTI", "NON_VERIFICABILE"}
FORBIDDEN_KEYS = {
    "rendimento_garantito", "garantito", "guaranteed_return", "guarantee", "garanzia", "garanzie",
    "ammissibile", "ammissibilita", "eligible", "eligibility", "merito_creditizio", "creditworthiness",
    "approvato", "concesso", "raccomandazione", "recommendation", "parere", "consulenza", "convenienza", "ranking",
    "classifica", "best_option", "best", "migliore", "preferred", "preferito", "winner", "punteggio", "score",
    "piu_conveniente", "cheapest", "rendimento", "taeg", "tan", "van", "npv", "tir", "irr",
}
PARTIAL_DATE = re.compile(r"^\d{4}(-\d{2}(-\d{2})?)?$")
TOL = 1e-9
VOC = ", ".join(sorted(STATUSES))
OUT = ", ".join(sorted(OUTCOMES))
PLACEHOLDER = re.compile(
    r"^\s*(n\.?\s?d\.?|n/?a|tbd|todo|-+|—|\?+|\.\.\.|nessuna|nessuno|ignot[oa]|unknown|"
    r"non (indicat[oa]|fornit[oa]|disponibile|specificat[oa]|noto|nota)|da (definire|indicare|compilare))\s*\.?\s*$",
    re.IGNORECASE)
MERIT = re.compile(
    r"\b(conviene|convenient\w*|migliore|migliori|peggiore|preferibile|da preferire|consigli\w*|raccomand\w*|"
    r"sicuramente|garantit\w*|ammissibil\w*|meno costos\w*|pi[uù] economic\w*|vincente|vantaggios\w*|svantaggios\w*)\b",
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
    if isinstance(node, dict):
        for k, v in node.items():
            if isinstance(k, str) and k.lower() in FORBIDDEN_KEYS:
                errors.append(f"{path}.{k}: campo non ammesso (nessuna garanzia, concessione, ammissibilità, merito creditizio, parere, consulenza, classifica, «migliore» o indicatore di rendimento o costo effettivo)")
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


def _opt_text(obj, key, tag, errors):
    v = obj.get(key)
    if v is not None and (not _text(v) or _placeholder(v)):
        errors.append(f"{tag}.{key}: testo oppure null se non fornito (non un segnaposto)")
    elif isinstance(v, str) and MERIT.search(v):
        errors.append(f"{tag}.{key}: nessuna conclusione di merito, consiglio, classifica o garanzia nei campi della scheda (le avvertenze vanno in limits)")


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
        elif isinstance(decl[k], str) and MERIT.search(decl[k]):
            errors.append(f"context.declarations.{k}: nessuna conclusione di merito o garanzia")
    if not _full_date(ctx.get("as_of")):
        errors.append("context.as_of: data ISO richiesta")
    ctx_cur = ctx.get("currency") if _text(ctx.get("currency")) else None

    if doc.get("analysis_type") != "scheda_finanziamenti":
        errors.append("analysis_type: deve essere 'scheda_finanziamenti'")

    outcome = doc.get("outcome")
    if outcome not in OUTCOMES:
        errors.append(f"outcome: esito {outcome!r} non ammesso; esiti ammessi: {OUT}")
    elif outcome != "COMPLETO" and not _text(doc.get("outcome_reason")):
        errors.append("outcome_reason: motivo richiesto per un esito non COMPLETO")
    elif outcome != "COMPLETO" and _placeholder(doc.get("outcome_reason")):
        errors.append("outcome_reason: motivo reale richiesto, non un segnaposto")
    elif isinstance(doc.get("outcome_reason"), str) and MERIT.search(doc["outcome_reason"]):
        errors.append("outcome_reason: nessuna conclusione di merito, classifica o garanzia (le avvertenze vanno in limits)")

    scenarios = doc.get("scenarios")
    if not isinstance(scenarios, list):
        errors.append("scenarios: elenco richiesto (anche vuoto)")
        scenarios = []
    ids = []
    doc_unexamined = False
    flagged = False
    data_blockers = []
    computed = []          # (id, record, used_ranks, solid_ok, periods, partial)
    not_computed = []
    any_unresolved = False

    def usable(t, name):
        if not isinstance(t, dict) or t.get("value") is None or t.get("status") not in WITH_VALUE:
            return False
        v = t["value"]
        if name == "periods":
            if isinstance(v, bool) or not isinstance(v, int) or not 1 <= v <= 1200:
                return False
        elif name == "periodic_rate":
            if not _num(v) or not 0 <= v <= 1:
                return False
        elif name in AMOUNT_TERMS and (not _num(v) or v < 0):
            return False
        if name in AMOUNT_TERMS:
            return ctx_cur is not None and t.get("unit") == ctx_cur
        if name in ("periodic_rate", "periods"):
            return unit is not None and t.get("unit") == unit
        return False

    for i, sc in enumerate(scenarios):
        tag = f"scenarios[{i}]"
        if not isinstance(sc, dict):
            errors.append(f"{tag}: oggetto richiesto")
            continue
        sid = sc.get("id")
        if not _text(sid):
            errors.append(f"{tag}.id: identificativo richiesto")
        elif sid in ids:
            errors.append(f"{tag}.id: identificativo duplicato {sid!r}")
        else:
            ids.append(sid)
        stype = sc.get("type")
        if stype not in TYPES:
            errors.append(f"{tag}.type: uno tra {sorted(TYPES)}")
        if not _text(sc.get("description")) or _placeholder(sc.get("description")):
            errors.append(f"{tag}.description: testo richiesto")
        elif MERIT.search(sc["description"]):
            errors.append(f"{tag}.description: nessuna conclusione di merito, classifica o garanzia")
        _opt_text(sc, "note", tag, errors)
        terms = sc.get("terms")
        if not isinstance(terms, dict):
            errors.append(f"{tag}.terms: oggetto di condizioni richiesto")
            terms = {}
        for name in ESSENTIAL.get(stype, ()):
            if name not in terms:
                errors.append(f"{tag}.terms.{name}: condizione essenziale per {stype}: registrarla (valore null e stato MANCANTE se ignota)")
        for name, t in terms.items():
            ttag = f"{tag}.terms.{name}"
            if name not in TERMS:
                errors.append(f"{ttag}: condizione non prevista; ammesse: {sorted(TERMS)}")
                continue
            if not isinstance(t, dict):
                errors.append(f"{ttag}: oggetto {{value, unit, status, source, note}} richiesto")
                continue
            st = t.get("status")
            val = t.get("value")
            if st not in STATUSES:
                errors.append(f"{ttag}.status: stato {st!r} non ammesso; stati ammessi: {VOC}")
            u = t.get("unit")
            if u is not None and (not _text(u) or _placeholder(u)):
                errors.append(f"{ttag}.unit: testo oppure null (non un segnaposto)")
                u = None
            if name in ("periodic_rate", "periods") and u is not None and u not in PERIODS:
                errors.append(f"{ttag}.unit: unità del periodo, una tra {sorted(PERIODS)} (nessuna conversione automatica)")
            _opt_text(t, "note", ttag, errors)
            if name == "collateral":
                if val is not None and (not _text(val) or _placeholder(val) or MERIT.search(val)):
                    errors.append(f"{ttag}.value: testo descrittivo della garanzia richiesta dal finanziatore, oppure null (non un segnaposto né una conclusione)")
            elif val is not None:
                if name == "periods":
                    if isinstance(val, bool) or not isinstance(val, int) or not 1 <= val <= 1200:
                        errors.append(f"{ttag}.value: intero tra 1 e 1200 (numero di periodi) oppure null")
                elif name == "periodic_rate":
                    if not _num(val) or not 0 <= val <= 1:
                        errors.append(f"{ttag}.value: frazione per periodo tra 0 e 1 (0.05 = 5%) oppure null")
                elif not _num(val) or val < 0:
                    errors.append(f"{ttag}.value: numero finito >= 0 oppure null")
                elif name == "principal" and val == 0 and stype in ("credito", "finanza_agevolata"):
                    errors.append(f"{ttag}.value: il capitale di un finanziamento è > 0")
                if _num(val) and val == 0 and st not in SOLID:
                    errors.append(f"{ttag}.value: zero ammesso solo se dichiarato o verificato con fonte (non per riempire un dato ignoto)")
            # stato e valore
            if val is None:
                if st in WITH_VALUE:
                    errors.append(f"{ttag}: valore null richiede stato MANCANTE, NON_APPLICABILE o CONFLITTO_FONTI (un dato ignoto non è zero né una condizione presunta)")
                if st == "NON_APPLICABILE" and name not in OPTIONAL_NA:
                    errors.append(f"{ttag}: NON_APPLICABILE non ammesso per una condizione essenziale del calcolo")
            elif st in ("MANCANTE", "NON_APPLICABILE", "CONFLITTO_FONTI"):
                errors.append(f"{ttag}: con un valore presente lo stato non può essere {st}")
            src = t.get("source")
            src_ok = False
            if src is not None:
                src_ok = _check_source(src, f"{ttag}.source", errors)
                if src_ok and src.get("kind") == "documento" and src.get("examined") is False:
                    doc_unexamined = True
            if st == "VERIFICATO" and not (src_ok and src.get("kind") == "documento" and src.get("examined") is True and _iso(src.get("date"))):
                errors.append(f"{ttag}: VERIFICATO richiede un documento esaminato e datato (una dichiarazione in chat non è mai VERIFICATO)")
            if st == "DICHIARATO" and not src_ok:
                errors.append(f"{ttag}: DICHIARATO richiede un riferimento (messaggio o data) in source.ref")
            conf = t.get("conflict_sources")
            if st == "CONFLITTO_FONTI":
                good = []
                if isinstance(conf, list):
                    for j, c in enumerate(conf):
                        if _check_source(c, f"{ttag}.conflict_sources[{j}]", errors) and c.get("kind") == "documento" and c.get("examined") is True:
                            good.append(c["ref"])
                if len(set(good)) < 2:
                    errors.append(f"{ttag}: CONFLITTO_FONTI richiede almeno due fonti documentali distinte ed esaminate in conflict_sources")
            elif conf is not None:
                errors.append(f"{ttag}.conflict_sources: ammesso solo con stato CONFLITTO_FONTI")
            if st in ("CONFLITTO_FONTI", "NON_VERIFICABILE"):
                flagged = True
            if st in UNRESOLVED:
                any_unresolved = True

        # calcolo (solo da condizioni note, usabili e nell'unità del periodo/valuta della scheda)
        ess = ESSENTIAL.get(stype, ())
        for name in ess:
            t = terms.get(name)
            if isinstance(t, dict) and (t.get("status") == "MANCANTE" or (t.get("value") is not None and not usable(t, name) and name != "collateral")):
                data_blockers.append(f"{sid}.{name}")
        g = lambda n: terms.get(n) if isinstance(terms.get(n), dict) else None   # noqa: E731

        def resolved(n):
            t = g(n)
            if t is None:
                return None
            if usable(t, n):
                return t["value"]
            if t.get("status") == "NON_APPLICABILE" and t.get("value") is None:
                return 0.0
            return None

        rec = None
        used = []
        if stype in ("credito", "finanza_agevolata") and all(g(n) and usable(g(n), n) for n in ("principal", "periodic_rate", "periods")):
            if g("principal")["value"] > 0:
                rows = investment.loan_schedule(g("principal")["value"], g("periodic_rate")["value"], g("periods")["value"])
                fee = resolved("upfront_fee")
                repaid = math.fsum(r["payment"] for r in rows)
                rec = {"method": "loan_schedule", "installment": rows[0]["payment"],
                       "total_interest": math.fsum(r["interest"] for r in rows),
                       "total_nominal_outflows": None if fee is None else repaid + fee}
                used = [n for n in ("principal", "periodic_rate", "periods") ] + (["upfront_fee"] if fee is not None and g("upfront_fee") and usable(g("upfront_fee"), "upfront_fee") else [])
        elif stype == "leasing" and all(g(n) and usable(g(n), n) for n in ("installment", "periods")):
            parts = [resolved(n) for n in ("advance_payment", "redemption", "upfront_fee")]
            n_per = g("periods")["value"]
            rec = {"method": "pagamenti_espliciti", "installment": g("installment")["value"], "total_interest": None,
                   "total_nominal_outflows": None if any(p is None for p in parts) else math.fsum(parts) + g("installment")["value"] * n_per}
            used = ["installment", "periods"] + [n for n in ("advance_payment", "redemption", "upfront_fee") if g(n) and usable(g(n), n)]
        elif stype == "autofinanziamento" and g("principal") and usable(g("principal"), "principal"):
            rec = {"method": "fondi_propri", "installment": None, "total_interest": None,
                   "total_nominal_outflows": g("principal")["value"]}
            used = ["principal"]
        if rec is None:
            not_computed.append(sid)
            continue
        ranks = [RANK[g(n)["status"]] for n in used]
        scen_partial = rec["total_nominal_outflows"] is None or any(
            isinstance(t, dict) and t.get("status") in UNRESOLVED for t in terms.values())
        periods_t = g("periods") if g("periods") and usable(g("periods"), "periods") else None
        computed.append((sid, rec, min(ranks), all(g(n)["status"] in SOLID for n in used), periods_t["value"] if periods_t else None, scen_partial))

    results = doc.get("results")
    limits = doc.get("limits")
    limits_ok = isinstance(limits, list) and bool(limits) and all(_text(x) for x in limits)

    if not computed:
        if results not in (None, {}):
            errors.append("results: senza scenari calcolabili (condizioni note, valuta e unità del periodo coerenti) non si calcola nulla (results null)")
        if outcome in OUTCOMES and outcome not in BLOCKED:
            errors.append("outcome: senza scenari calcolabili l'esito è BLOCCATO_DA_DATI o BLOCCATO_DA_FONTI")
    elif outcome in BLOCKED and results not in (None, {}):
        errors.append("results: con esito bloccato i risultati sono null (nessun calcolo)")
    if outcome == "BLOCCATO_DA_FONTI":
        if not (flagged or doc_unexamined):
            errors.append("outcome BLOCCATO_DA_FONTI richiede una condizione CONFLITTO_FONTI o NON_VERIFICABILE oppure un documento citato e non esaminato; altrimenti BLOCCATO_DA_DATI")
        elif data_blockers or not scenarios:
            errors.append(f"outcome BLOCCATO_DA_FONTI: mancano condizioni che l'utente può dare in chat ({sorted(data_blockers)}) o non ci sono scenari; la precedenza è BLOCCATO_DA_DATI e il documento mancante va nel motivo")
    if not computed or outcome in BLOCKED or outcome not in OUTCOMES:
        return errors

    if not isinstance(results, dict):
        errors.append("results: oggetto richiesto")
        return errors

    by = results.get("by_scenario")
    if not isinstance(by, list) or [e.get("scenario_id") if isinstance(e, dict) else None for e in by] != [c[0] for c in computed]:
        errors.append(f"results.by_scenario: un elemento per ogni scenario calcolato, nell'ordine di input (nessuna classifica): {[c[0] for c in computed]!r}")
    else:
        for e, (sid, rec, lim, _solid, _per, sp) in zip(by, computed):
            tag = f"results.by_scenario[{sid}]"
            if e.get("method") != rec["method"]:
                errors.append(f"{tag}.method: ricalcolo = {rec['method']!r}")
            for key in ("installment", "total_interest", "total_nominal_outflows"):
                exp = rec[key]
                got = e.get(key)
                if exp is None:
                    if got is not None:
                        errors.append(f"{tag}.{key}: non calcolabile dalle condizioni note, deve essere null (mai 0)")
                elif not _num(got) or not _close(got, exp):
                    errors.append(f"{tag}.{key}: ricalcolo = {exp!r}")
            st = e.get("status")
            if st not in STATUSES:
                errors.append(f"{tag}.status: stato {st!r} non ammesso; stati ammessi: {VOC}")
            elif st not in WITH_VALUE:
                errors.append(f"{tag}.status: con valori presenti lo stato non può essere {st}")
            elif RANK[st] > lim:
                errors.append(f"{tag}.status: {st} migliore del più debole fra le condizioni usate")
            elif sp and RANK[st] > RANK["DA_CONFERMARE"]:
                errors.append(f"{tag}.status: scenario con condizioni mancanti o non risolte: al massimo DA_CONFERMARE")

    nci = results.get("not_computed_ids")
    if not isinstance(nci, list) or sorted(x for x in nci if isinstance(x, str)) != sorted(not_computed) or len(nci) != len(not_computed):
        errors.append(f"results.not_computed_ids: ricalcolo = {sorted(not_computed)!r}")
    pers = [c[4] for c in computed]
    comp = None if len(computed) < 2 or any(p is None for p in pers) else len(set(pers)) == 1
    if results.get("comparable_horizon") is not comp:
        errors.append(f"results.comparable_horizon: ricalcolo = {comp!r} (true se le durate coincidono, false se differiscono, null se non determinabile; informativo, non un giudizio)")
    partial = bool(not_computed or any(c[5] for c in computed))
    if results.get("partial") is not partial:
        errors.append(f"results.partial: ricalcolo = {partial!r} (true se uno scenario non è calcolabile, ha condizioni mancanti o non risolte o un totale non determinabile)")

    if not limits_ok:
        errors.append("limits: elenco non vuoto di limiti e avvertenze richiesto")

    if outcome == "COMPLETO":
        if len(scenarios) < 2:
            errors.append("outcome COMPLETO incompatibile con un solo scenario: un confronto richiede almeno due strutture (PARZIALE)")
        if partial or not_computed:
            errors.append("outcome COMPLETO incompatibile con scenari non calcolabili o con condizioni mancanti o non risolte")
        if any_unresolved:
            errors.append("outcome COMPLETO incompatibile con condizioni MANCANTE, DA_CONFERMARE, CONFLITTO_FONTI o NON_VERIFICABILE")
        if doc_unexamined:
            errors.append("outcome COMPLETO incompatibile con documenti citati e non esaminati")
        if not all(c[3] for c in computed):
            errors.append("outcome COMPLETO richiede condizioni usate nel calcolo solo VERIFICATO, DICHIARATO o DECISIONE_APPROVATA (non IPOTESI, PROPOSTA o DA_CONFERMARE)")
        if (ctx_cur is None or unit is None or horizon is None or ctx.get("perspective") is None or ctx.get("baseline") is None
                or any(decl.get(k) is None for k in DECLARATIONS)):
            errors.append("outcome COMPLETO incompatibile con perimetro incompleto (valuta, periodo, orizzonte, prospettiva, baseline, imposte, inflazione, contributi)")
    return errors


def main(argv):
    if len(argv) != 2:
        print("uso: validate_financing.py <scheda.json>", file=sys.stderr)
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
