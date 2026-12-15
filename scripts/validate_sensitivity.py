#!/usr/bin/env python3
"""Valida una scheda di analisi di sensibilità (VAN base e alternative) e la ricalcola con il motore.

Controlla forma, coerenza e ricalcolabilità, non la bontà dell'investimento né le fonti.
Regole: flussi, tasso e variazioni mai inventati (null se ignoti) né sostituiti con zero; tasso e flussi nello
stesso periodo (nessuna conversione automatica, nessuna assunzione se il periodo manca: DA_CONFERMARE e nessun calcolo); alternative con lo stesso numero di periodi della base;
risultati uguali a quelli di scripts/investment.py (sensitivity_npv); stato dei risultati non migliore dei
dati di partenza; analisi deterministica; nessuna garanzia, ammissibilità, merito creditizio, probabilità,
classifica o «migliore».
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
BASES = {"nominale", "reale"}
MODES = {"singola_variabile", "congiunto"}
DECLARATIONS = ("taxes", "inflation", "working_capital", "residual")
# campi del perimetro che richiedono una citazione in context.refs (mai dedotti)
REF_FIELDS = ("currency", "period_unit", "horizon_periods", "perspective", "baseline", "period0_label") + DECLARATIONS
RANK = {"VERIFICATO": 4, "DECISIONE_APPROVATA": 4, "DICHIARATO": 3, "DA_CONFERMARE": 2, "PROPOSTA": 1, "IPOTESI": 1}
FORBIDDEN_KEYS = {
    "rendimento_garantito", "garantito", "guaranteed_return", "guarantee", "garanzia", "garanzie",
    "ammissibile", "ammissibilita", "eligible", "eligibility", "merito_creditizio", "creditworthiness",
    "approvato", "raccomandazione", "ranking", "classifica", "best_option", "best_scenario", "best",
    "migliore", "alternativa_migliore", "scenario_migliore", "probabilita", "probability", "probabilities",
    "valore_atteso", "expected_value",
}
PARTIAL_DATE = re.compile(r"^\d{4}(-\d{2}(-\d{2})?)?$")
TOL = 1e-9
VOC = ", ".join(sorted(STATUSES))
OUT = ", ".join(sorted(OUTCOMES))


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


PLACEHOLDER = re.compile(
    r"^\s*(n\.?\s?d\.?|n/?a|tbd|todo|-+|\u2014|\?+|\.\.\.|nessuna|nessuno|"
    r"non (indicat[oa]|fornit[oa]|disponibile|specificat[oa]|noto|nota)|da (definire|indicare|compilare))\s*\.?\s*$",
    re.IGNORECASE)
RATIONALE_PLACEHOLDER = re.compile(
    r"motivazion\w*\s+(non\b|n\.?\s?d\b|assente|mancante|da\s+(definire|indicare))|senza\s+motivazion|"
    r"(non|nessuna)\s+(\w+\s+)?(motivazion\w*)", re.IGNORECASE)
RATE_DRIVER = re.compile(r"^\s*(tasso(\s+di)?(\s+sconto)?|discount[_ ]rate)\s*$", re.IGNORECASE)


def _placeholder(v):
    """Vero se il testo è un segnaposto («n.d.», «non indicato», …) invece di null."""
    return isinstance(v, str) and bool(PLACEHOLDER.match(v))


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _close(a, b):
    return abs(a - b) <= TOL * max(1.0, abs(a), abs(b))


def _walk(node, path, errors):
    sheet_rules.walk(node, path, errors, FORBIDDEN_KEYS, "nessuna garanzia, ammissibilità, merito creditizio, probabilità, classifica o «migliore»")


def _status(obj, tag, errors):
    st = obj.get("status")
    if st not in STATUSES:
        errors.append(f"{tag}.status: stato {st!r} non ammesso; stati ammessi: {VOC}")
    return st


def _check_source(obj, tag, errors, as_of=None, has_value=False):
    """Fonte nella forma comune (sheet_rules) e conflitto; ritorna (documento non esaminato, conflitto valido)."""
    st = obj.get("status")
    _ok, unexamined = sheet_rules.status_source(st, obj.get("source"), tag, errors, as_of)
    conflict = sheet_rules.check_conflict(st, obj.get("conflict_sources"), has_value, tag, errors, as_of)
    return unexamined, conflict


def _values(obj, tag, horizon, errors, allow_partial=False):
    """Ritorna la lista di flussi se valida e completa, altrimenti None.

    Con allow_partial (solo alternative) i null interni sono ammessi se lo stato è MANCANTE: l'alternativa
    non viene calcolata e i dati noti restano nella scheda. Ritorna sempre None in quel caso.
    """
    vals = obj.get("values")
    st = _status(obj, tag, errors)
    if (allow_partial and isinstance(vals, list) and vals and any(x is None for x in vals)
            and all(x is None or _num(x) for x in vals)):
        if st != "MANCANTE":
            errors.append(f"{tag}.values: null interni ammessi solo con stato MANCANTE (alternativa non calcolata; un flusso ignoto non è zero)")
        elif horizon is not None and len(vals) != horizon + 1:
            errors.append(f"{tag}.values: {horizon + 1} valori attesi (periodo 0 + {horizon} periodi), trovati {len(vals)}")
        obj["_partial_len"] = len(vals)
        return None
    if vals is None:
        if st not in ("MANCANTE", "CONFLITTO_FONTI"):
            errors.append(f"{tag}: valori null richiedono stato MANCANTE o CONFLITTO_FONTI (un flusso ignoto non è zero né un segnaposto)")
        return None
    if not isinstance(vals, list) or not vals or not all(_num(x) for x in vals):
        errors.append(f"{tag}.values: elenco di numeri finiti oppure null (un flusso ignoto non è zero né null interno)")
        return None
    if horizon is not None and len(vals) != horizon + 1:
        errors.append(f"{tag}.values: {horizon + 1} valori attesi (periodo 0 + {horizon} periodi), trovati {len(vals)}")
    if st in ("MANCANTE", "NON_APPLICABILE"):
        errors.append(f"{tag}: con valori presenti lo stato non può essere MANCANTE o NON_APPLICABILE")
    return vals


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
        if ctx.get(f) is not None and (not _text(ctx.get(f)) or _placeholder(ctx.get(f))):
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
        if k not in decl or (decl[k] is not None and (not _text(decl[k]) or _placeholder(decl[k]))):
            errors.append(f"context.declarations.{k}: testo (incluso/escluso/valore) oppure null se ignoto")
    if not _full_date(ctx.get("as_of")):
        errors.append("context.as_of: data ISO richiesta")
    as_of = sheet_rules.full_date(ctx.get("as_of"))
    sheet_rules.check_unit(ctx.get("currency"), "context.currency", errors)
    refs_missing = sheet_rules.check_refs(ctx, REF_FIELDS, errors)
    sheet_rules.check_period0(ctx, errors)

    if doc.get("analysis_type") != "deterministica":
        errors.append("analysis_type: deve essere 'deterministica' (nessuna analisi probabilistica in questa scheda)")

    outcome = doc.get("outcome")
    if outcome not in OUTCOMES:
        errors.append(f"outcome: esito {outcome!r} non ammesso; esiti ammessi: {OUT}")
    elif outcome != "COMPLETO" and not _text(doc.get("outcome_reason")):
        errors.append("outcome_reason: motivo richiesto per un esito non COMPLETO")

    # flussi base
    base = doc.get("base_flows")
    base_vals = None
    base_status = None
    if not isinstance(base, dict):
        errors.append("base_flows: oggetto richiesto (values null se ignoti)")
    else:
        base_status = base.get("status")
        base_vals = _values(base, "base_flows", horizon, errors)
        if base_vals is not None and (unit is None or horizon is None) and RANK.get(base_status, 0) > RANK["DA_CONFERMARE"]:
            errors.append("base_flows: periodo o orizzonte non dichiarati dall'utente: stato DA_CONFERMARE (o IPOTESI), non " + str(base_status))
        _check_source(base, "base_flows", errors, as_of, has_value=base.get("values") is not None)

    # tasso
    dr = doc.get("discount_rate")
    rate = None
    rate_status = None
    if not isinstance(dr, dict):
        errors.append("discount_rate: oggetto richiesto (value null se non fornito)")
    else:
        rate_status = _status(dr, "discount_rate", errors)
        rate = dr.get("value")
        if rate is not None:
            if not _num(rate) or rate <= -1:
                errors.append("discount_rate.value: frazione per periodo maggiore di -1 oppure null")
                rate = None
            if unit is None or dr.get("period") is None:
                errors.append("discount_rate: periodo dei flussi o del tasso non dichiarato: il tasso non si applica (value null, DA_CONFERMARE, BLOCCATO_DA_DATI), non si assume lo stesso periodo")
            elif dr.get("period") != unit:
                errors.append("discount_rate.period: deve coincidere con context.period_unit (nessuna conversione automatica di tassi annuali in periodali)")
            if dr.get("basis") is not None and dr.get("basis") not in BASES:
                errors.append(f"discount_rate.basis: uno tra {sorted(BASES)} oppure null se l'utente non l'ha indicato (non si deduce)")
            elif dr.get("basis") is not None and not sheet_rules.quoted(dr.get("basis_ref")):
                errors.append("discount_rate.basis_ref: citazione letterale («…») di chi ha detto nominale o reale; senza, basis è null (non si deduce)")
            if rate_status in ("MANCANTE", "NON_APPLICABILE"):
                errors.append("discount_rate: con un valore lo stato non può essere MANCANTE o NON_APPLICABILE")
        elif rate_status not in ("MANCANTE", "CONFLITTO_FONTI") and not (rate_status == "DA_CONFERMARE" and dr.get("declared_rate_percent") is not None):
            errors.append("discount_rate: value null richiede stato MANCANTE o CONFLITTO_FONTI (DA_CONFERMARE solo con il tasso dichiarato registrato in declared_rate_percent)")
        decl_rate = dr.get("declared_rate_percent")
        if decl_rate is not None:
            if rate is not None:
                errors.append("discount_rate.declared_rate_percent: ammesso solo con value null (tasso dichiarato in un periodo diverso, non applicato)")
            if not _num(decl_rate) or decl_rate <= -100:
                errors.append("discount_rate.declared_rate_percent: percentuale numerica maggiore di -100 oppure null")
            dp = dr.get("declared_period")
            if dp is not None and dp not in PERIODS:
                errors.append(f"discount_rate.declared_period: uno tra {sorted(PERIODS)} oppure null se l'utente non ha indicato il periodo del tasso")
            elif dp is not None and unit is not None and dp == unit:
                errors.append("discount_rate.declared_period: coincide con context.period_unit, usare value (frazione per periodo)")
            src = dr.get("source")
            if not (isinstance(src, dict) and _text(src.get("ref"))):
                errors.append("discount_rate.declared_rate_percent: richiede source.ref (messaggio o data in cui l'utente l'ha dichiarato); mai VERIFICATO")
            unconfirmed = dp is None or unit is None
            if rate_status != ("DA_CONFERMARE" if unconfirmed else "MANCANTE"):
                errors.append("discount_rate: tasso dichiarato non applicato: stato DA_CONFERMARE se il periodo del tasso o dei flussi non è dichiarato, altrimenti MANCANTE (nessuna conversione)")
        elif dr.get("declared_period") is not None:
            errors.append("discount_rate.declared_period: senza declared_rate_percent non ha senso")
        if rate is None and rate_status == "DA_CONFERMARE" and decl_rate is None:
            errors.append("discount_rate: DA_CONFERMARE con value null richiede declared_rate_percent")
        _check_source(dr, "discount_rate", errors, as_of, has_value=rate is not None)

    # alternative
    alts = doc.get("alternatives")
    alt_vals = {}
    names = []
    if not isinstance(alts, list):
        errors.append("alternatives: elenco richiesto (anche vuoto)")
        alts = []
    for i, a in enumerate(alts):
        tag = f"alternatives[{i}]"
        if not isinstance(a, dict):
            errors.append(f"{tag}: oggetto richiesto")
            continue
        name = a.get("name")
        if not _text(name):
            errors.append(f"{tag}.name: nome richiesto")
        elif name in names:
            errors.append(f"{tag}.name: nome duplicato {name!r}")
        else:
            names.append(name)
        for f in ("driver", "change"):
            if not _text(a.get(f)):
                errors.append(f"{tag}.{f}: testo richiesto (variazione fornita dall'utente, non inventata)")
        rat = a.get("rationale")
        if rat is not None and (not _text(rat) or _placeholder(rat) or RATIONALE_PLACEHOLDER.search(rat)):
            errors.append(f"{tag}.rationale: motivazione dell'utente oppure null se non la dà (mai un segnaposto come «motivazione non fornita»)")
        if _text(a.get("driver")) and RATE_DRIVER.match(a["driver"]):
            errors.append(f"{tag}.driver: la variazione del tasso non è supportata (un solo discount_rate): non registrarla come alternativa, riportarla in limits e chiedere una seconda scheda col tasso alternativo")
        if a.get("mode") not in MODES:
            errors.append(f"{tag}.mode: uno tra {sorted(MODES)}")
        vals = _values(a, tag, horizon, errors, allow_partial=True)
        plen = a.pop("_partial_len", None)
        if plen is not None and base_vals is not None and plen != len(base_vals):
            errors.append(f"{tag}.values: stesso numero di periodi della base richiesto ({len(base_vals)}), trovati {plen}")
        _check_source(a, tag, errors, as_of, has_value=a.get("values") is not None)
        if vals is not None and base_vals is not None and len(vals) != len(base_vals):
            errors.append(f"{tag}.values: stesso numero di periodi della base richiesto ({len(base_vals)}), trovati {len(vals)}")
            vals = None
        if vals is not None and _text(name):
            alt_vals[name] = (vals, a.get("status"))

    results = doc.get("results")
    can_compute = base_vals is not None and rate is not None
    if can_compute and horizon is None:
        errors.append("context.horizon_periods: orizzonte non dichiarato o ambiguo (per esempio «4 mesi» con 4 valori): DA_CONFERMARE, nessun calcolo")
    if not can_compute:
        if results not in (None, {}):
            errors.append("results: senza flussi base o senza tasso di sconto non si calcola nulla (results null)")
        if outcome in OUTCOMES and outcome not in BLOCKED:
            errors.append("outcome: senza flussi base o tasso l'esito è BLOCCATO_DA_DATI o BLOCCATO_DA_FONTI")
        return errors
    if outcome in BLOCKED:
        if results not in (None, {}):
            errors.append("results: con esito bloccato i risultati sono null (nessun calcolo)")
        return errors
    if not isinstance(results, dict):
        errors.append("results: oggetto richiesto")
        return errors

    base_rank = min(RANK.get(base_status, 0), RANK.get(rate_status, 0))

    def check_status(tag, res, limit_rank, value):
        st = res.get("status")
        if st not in STATUSES:
            errors.append(f"{tag}.status: stato {st!r} non ammesso; stati ammessi: {VOC}")
        elif value is None:
            if st not in ("MANCANTE", "NON_APPLICABILE", "NON_VERIFICABILE"):
                errors.append(f"{tag}: valore null con stato {st}: usare MANCANTE, NON_APPLICABILE o NON_VERIFICABILE")
        elif RANK.get(st, 0) > limit_rank:
            errors.append(f"{tag}.status: {st} migliore del più debole fra i dati di partenza")

    computable = {n: v for n, (v, _s) in alt_vals.items()}
    exp = investment.sensitivity_npv(base_vals, computable, rate)

    bn = results.get("base_npv")
    if not isinstance(bn, dict):
        errors.append("results.base_npv: oggetto richiesto")
    else:
        if not _num(bn.get("value")) or not _close(bn["value"], exp["base_npv"]):
            errors.append(f"results.base_npv.value: ricalcolo col motore = {exp['base_npv']!r}")
        check_status("results.base_npv", bn, base_rank, bn.get("value"))

    ra = results.get("alternatives")
    if not isinstance(ra, dict):
        errors.append("results.alternatives: oggetto richiesto (nome -> npv, delta, status)")
        ra = {}
    for name in names:
        r = ra.get(name)
        tag = f"results.alternatives[{name}]"
        if name not in alt_vals:
            if r is not None and not (isinstance(r, dict) and r.get("npv") is None and r.get("delta") is None):
                errors.append(f"{tag}: alternativa senza flussi completi, npv e delta devono essere null (nessun calcolo)")
            elif r is None:
                errors.append(f"{tag}: voce richiesta (npv e delta null, stato MANCANTE)")
            else:
                check_status(tag, r, 0, None)
            continue
        if not isinstance(r, dict):
            errors.append(f"{tag}: voce richiesta")
            continue
        e = exp["alternatives"][name]
        for k in ("npv", "delta"):
            if not _num(r.get(k)) or not _close(r[k], e[k]):
                errors.append(f"{tag}.{k}: ricalcolo col motore = {e[k]!r}")
        limit = min(base_rank, RANK.get(alt_vals[name][1], 0))
        check_status(tag, r, limit, r.get("npv"))
    for extra in ra:
        if extra not in names:
            errors.append(f"results.alternatives[{extra}]: alternativa non presente in alternatives")

    if not isinstance(doc.get("limits"), list) or not doc.get("limits") or not all(_text(x) for x in doc["limits"]):
        errors.append("limits: elenco non vuoto di limiti e avvertenze richiesto")

    if outcome == "COMPLETO":
        statuses = [base_status, rate_status] + [a.get("status") for a in alts if isinstance(a, dict)]
        if all(x == "IPOTESI" for x in statuses):
            errors.append("outcome COMPLETO incompatibile con flussi e tasso tutti IPOTESI: usare PARZIALE")
        if dr.get("basis") is None:
            errors.append("outcome COMPLETO incompatibile con tasso nominale/reale non indicato")
        if any(decl.get(k) is None for k in DECLARATIONS) or ctx.get("perspective") is None or unit is None or horizon is None:
            errors.append("outcome COMPLETO incompatibile con perimetro incompleto (periodo, orizzonte, prospettiva, imposte, inflazione, capitale circolante, residuo)")
        if not alt_vals:
            errors.append("outcome COMPLETO incompatibile con l'assenza di alternative calcolate")
        if len(alt_vals) != len(names):
            errors.append("outcome COMPLETO incompatibile con alternative a flussi ignoti")
    return errors


def main(argv):
    if len(argv) != 2:
        print("uso: validate_sensitivity.py <scheda.json>", file=sys.stderr)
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
