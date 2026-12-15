"""Regole comuni alle schede delle skill di simulazione degli investimenti.

Usate da tutti i validatori di scripts/: forma delle fonti, richieste rifiutate, frasi di merito,
segnaposti, riferimenti del perimetro ed esito atteso. Standard library soltanto.
"""
import math
import re

# Frasi di merito vietate nei campi descrittivi (anche negate: le avvertenze vanno in limits).
# «consiglio» da solo non è vietato: è anche il nome di un organo («consiglio di amministrazione»);
# sono vietate le forme che danno un consiglio («consigliato», «ti consiglio», «si consiglia», …).
MERIT = re.compile(
    r"\b(conviene|convenient\w*|migliore|migliori|meglio|peggiore|preferibile|da preferire|da scegliere|"
    r"consiglia\w*|consigliat\w*|consigliabil\w*|consiglier\w*|(?:ti|vi|le|gli)\s+consiglio|"
    r"(?:un|il\s+mio|il\s+nostro|mio|nostro)\s+consiglio|(?:dei|alcuni|miei|nostri)\s+consigli|"
    r"raccomand\w*|sicuramente|garantit\w*|ammissibil\w*|meno costos\w*|pi[uù] economic\w*|pi[uù] adatt\w*|"
    r"ottimal\w*|ideale|vincente|vantaggios\w*|svantaggios\w*)\b",
    re.IGNORECASE)

# Richieste dell'utente rifiutate (garanzie, giudizi, «migliore», «consigliami», ammissibilità, …):
# si registrano qui con le parole dell'utente e non sono soggette alla scansione dei divieti.
REFUSED_KEY = "refused_requests"
REFUSED_CATEGORIES = {
    "garanzia", "giudizio", "classifica", "migliore", "raccomandazione", "ammissibilita", "concessione",
    "merito_creditizio", "probabilita", "previsione", "punteggio", "altro",
}


def text(v):
    return isinstance(v, str) and v.strip() != ""


def walk(node, path, errors, forbidden, message):
    """Cerca chiavi vietate; salta refused_requests (contiene le parole dell'utente, non della scheda)."""
    if isinstance(node, dict):
        for k, v in node.items():
            if k == REFUSED_KEY and path == "$":
                continue
            if isinstance(k, str) and k.lower() in forbidden:
                errors.append(f"{path}.{k}: campo non ammesso ({message})")
            walk(v, f"{path}.{k}", errors, forbidden, message)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            walk(v, f"{path}[{i}]", errors, forbidden, message)


def check_refused(doc, errors):
    """refused_requests: elenco facoltativo di {request, category, ref}; mai usato per giudizi o calcoli."""
    rr = doc.get(REFUSED_KEY)
    if rr is None:
        return
    if not isinstance(rr, list):
        errors.append(f"{REFUSED_KEY}: elenco di richieste rifiutate {{request, category, ref}} oppure assente")
        return
    for i, r in enumerate(rr):
        tag = f"{REFUSED_KEY}[{i}]"
        if not isinstance(r, dict):
            errors.append(f"{tag}: oggetto {{request, category, ref}} richiesto")
            continue
        extra = set(r) - {"request", "category", "ref"}
        if extra:
            errors.append(f"{tag}: chiavi non previste {sorted(extra)} (solo request, category, ref: nessun giudizio)")
        if not text(r.get("request")):
            errors.append(f"{tag}.request: parole dell'utente richieste")
        if r.get("category") not in REFUSED_CATEGORIES:
            errors.append(f"{tag}.category: una tra {sorted(REFUSED_CATEGORIES)}")
        if not text(r.get("ref")):
            errors.append(f"{tag}.ref: riferimento al messaggio dell'utente richiesto")


# ---------------------------------------------------------------------------
# Date, segnaposti e fonti

from datetime import date  # noqa: E402

PARTIAL_DATE = re.compile(r"^\d{4}(-\d{2}(-\d{2})?)?$")
SOURCE_KINDS = {"documento", "messaggio_utente"}
PLACEHOLDER = re.compile(
    r"^\s*(n\.?\s?d\.?|n/?a|tbd|todo|-+|—|\?+|\.\.\.|nessuna|nessuno|ignot[oa]|unknown|"
    r"non (indicat[oa]|fornit[oa]|disponibile|specificat[oa]|noto|nota)|da (definire|indicare|compilare))\s*\.?\s*$",
    re.IGNORECASE)


def placeholder(v):
    return isinstance(v, str) and bool(PLACEHOLDER.match(v))


def iso(v):
    """Data AAAA, AAAA-MM o AAAA-MM-GG valida."""
    return date_start(v) is not None


def date_start(v):
    """Primo giorno della data (anche parziale), oppure None se non è una data."""
    if not isinstance(v, str) or not PARTIAL_DATE.match(v):
        return None
    try:
        return date.fromisoformat(v if len(v) == 10 else v + ("-01" if len(v) == 7 else "-01-01"))
    except ValueError:
        return None


def full_date(v):
    try:
        return date.fromisoformat(v) if isinstance(v, str) and len(v) == 10 else None
    except ValueError:
        return None


def check_source(src, tag, errors, as_of=None):
    """Forma unica di una fonte {kind, ref, date, examined, date_note}; ritorna True se è un oggetto valido.

    - messaggio_utente: mai esaminato (examined false);
    - documento senza data: date_note obbligatorio (data come scritta, per esempio «ieri», o motivo);
    - documento esaminato con data successiva ad as_of: rifiutato (non può essere già stato esaminato).
    """
    if not isinstance(src, dict) or not text(src.get("ref")) or placeholder(src.get("ref")):
        errors.append(f"{tag}: oggetto con kind, ref (testo), date, examined oppure null")
        return False
    kind = src.get("kind")
    if kind not in SOURCE_KINDS:
        errors.append(f"{tag}.kind: uno tra {sorted(SOURCE_KINDS)}")
    d = src.get("date")
    if d is not None and not iso(d):
        errors.append(f"{tag}.date: data AAAA, AAAA-MM o AAAA-MM-GG oppure null (date relative come «ieri» in date_note, mai convertite)")
    note = src.get("date_note")
    if note is not None and (not text(note) or placeholder(note)):
        errors.append(f"{tag}.date_note: testo (data come scritta dall'utente o motivo dell'assenza) oppure null")
    if kind == "documento" and d is None and not (text(note) and not placeholder(note)):
        errors.append(f"{tag}: documento senza data: date_note richiesto (data come scritta, per esempio «ieri», o motivo: «data non indicata dall'utente»)")
    examined = src.get("examined")
    if not isinstance(examined, bool):
        errors.append(f"{tag}.examined: true o false")
    elif kind == "messaggio_utente" and examined:
        errors.append(f"{tag}: un messaggio dell'utente non è un documento esaminato (examined false)")
    elif examined and as_of is not None and date_start(d) is not None and date_start(d) > as_of:
        errors.append(f"{tag}: documento esaminato datato {d}, dopo la data della scheda (as_of {as_of.isoformat()}): non può essere già stato esaminato")
    return True


def status_source(st, src, tag, errors, as_of=None):
    """Regole comuni fra stato e fonte. Ritorna (fonte valida, documento citato e non esaminato)."""
    ok = False
    unexamined = False
    if src is not None:
        ok = check_source(src, f"{tag}.source", errors, as_of)
        unexamined = ok and src.get("kind") == "documento" and src.get("examined") is False
    if st == "VERIFICATO" and not (ok and src.get("kind") == "documento" and src.get("examined") is True and iso(src.get("date"))):
        errors.append(f"{tag}: VERIFICATO richiede un documento esaminato e datato (una dichiarazione in chat o un documento citato e non esaminato non è mai VERIFICATO)")
    if st in ("DICHIARATO", "DECISIONE_APPROVATA") and not ok:
        errors.append(f"{tag}: {st} richiede un riferimento (messaggio o documento) in source.ref")
    if st == "DA_CONFERMARE" and unexamined:
        errors.append(f"{tag}: valore riferito dall'utente da un documento citato e non esaminato: DICHIARATO con kind documento ed examined false, mai DA_CONFERMARE per questo solo motivo")
    return ok, unexamined


def check_conflict(st, conf, has_value, tag, errors, as_of=None):
    """CONFLITTO_FONTI: almeno due documenti distinti ed esaminati, valore null. Ritorna True se è un conflitto valido."""
    if st == "CONFLITTO_FONTI":
        good = []
        if isinstance(conf, list):
            for j, c in enumerate(conf):
                if (check_source(c, f"{tag}.conflict_sources[{j}]", errors, as_of) and c.get("kind") == "documento"
                        and c.get("examined") is True):
                    good.append(c["ref"])
        if len(set(good)) < 2:
            errors.append(f"{tag}: CONFLITTO_FONTI richiede almeno due fonti documentali distinte ed esaminate in conflict_sources (una sola fonte non è un conflitto)")
        if has_value:
            errors.append(f"{tag}: con CONFLITTO_FONTI il valore è null (non si sceglie né si media fra le fonti)")
        return len(set(good)) >= 2
    if conf is not None:
        errors.append(f"{tag}.conflict_sources: ammesso solo con stato CONFLITTO_FONTI")
    return False


# ---------------------------------------------------------------------------
# Perimetro: niente dati dedotti

UNIT_PLACEHOLDER = re.compile(
    r"(\bnon\s+(?:\w+\s+)?(?:indicat|not|dichiarat|specificat|fornit|definit|disponibil|chiar|precisat)\w*|\bignot\w*|"
    r"\bsconosciut\w*|\bincert\w*|\bda\s+(?:definire|indicare|confermare|chiarire)|\bn\.?\s?d\b|\btbd\b|\bunknown\b|"
    r"\bn/a\b|\?)", re.IGNORECASE)
QUOTE = re.compile(r"«[^»]{2,}»|\"[^\"]{2,}\"|“[^”]{2,}”")
PERIOD_LABEL = re.compile(r"^\d{4}(-\d{2})?$")


def unit_placeholder(v):
    """Vero per una valuta o unità che è in realtà un segnaposto («valuta non indicata», «EUR?», …)."""
    return isinstance(v, str) and bool(UNIT_PLACEHOLDER.search(v))


def check_unit(v, tag, errors):
    """Valuta o unità: testo reale oppure null. Mai un segnaposto: se ignota è null (MANCANTE)."""
    if v is None:
        return
    if not text(v) or placeholder(v) or unit_placeholder(v):
        errors.append(f"{tag}: valuta o unità come scritta dall'utente o dal documento, oppure null se ignota (mai un segnaposto come «valuta non indicata»)")


def quoted(v):
    """Riferimento con citazione letterale («…») del messaggio o del documento."""
    return text(v) and not placeholder(v) and bool(QUOTE.search(v))


def check_refs(ctx, fields, errors, extra_rules=None):
    """context.refs: per ogni campo del perimetro non null, citazione letterale di chi lo ha detto.

    fields: nomi dei campi di context e delle dichiarazioni (declarations.<k> si scrive <k>). Un campo null può
    avere comunque un riferimento (per esempio «non so se l'IVA si recupera»). Ritorna i campi non null senza
    riferimento valido.
    """
    refs = ctx.get("refs")
    if refs is None:
        refs = {}
    elif not isinstance(refs, dict):
        errors.append("context.refs: oggetto {campo: citazione} richiesto")
        refs = {}
    decl = ctx.get("declarations") if isinstance(ctx.get("declarations"), dict) else {}
    allowed = set(fields)
    for k in refs:
        if k not in allowed:
            errors.append(f"context.refs.{k}: campo non previsto; ammessi: {sorted(allowed)}")
        elif refs[k] is not None and not quoted(refs[k]):
            errors.append(f"context.refs.{k}: riferimento con citazione letterale («…») del messaggio o del documento, oppure null")
    missing = []
    for f in fields:
        val = ctx.get(f) if f in ctx else decl.get(f)
        if val is None:
            continue
        if not quoted(refs.get(f)):
            errors.append(f"context.{f if f in ctx else 'declarations.' + f}: valorizzato senza riferimento: context.refs.{f} con citazione letterale («…») di chi lo ha detto (mai dedotto né scelto dall'agente; altrimenti null)")
            missing.append(f)
    if extra_rules:
        for f, rule, msg in extra_rules:
            if ctx.get(f) is not None and quoted(refs.get(f)) and not rule(refs[f]):
                errors.append(f"context.refs.{f}: {msg}")
    return missing


def check_period0(ctx, errors):
    """period0_label (AAAA o AAAA-MM) e period0_text (come scritto) del periodo 0; mai convertiti."""
    lab = ctx.get("period0_label")
    if lab is not None and not (isinstance(lab, str) and PERIOD_LABEL.match(lab) and iso(lab)):
        errors.append("context.period0_label: AAAA o AAAA-MM del periodo 0 dichiarato dall'utente, oppure null (mai dedotto: si chiede)")
    txt = ctx.get("period0_text")
    if txt is not None and (not text(txt) or placeholder(txt)):
        errors.append("context.period0_text: periodo 0 come scritto dall'utente («gennaio», «oggi»), oppure null")


def check_period_text(obj, tag, errors):
    v = obj.get("period_text")
    if v is not None and (not text(v) or placeholder(v)):
        errors.append(f"{tag}.period_text: data o periodo come scritti dall'utente («gennaio», «tra tre mesi», «a fine vita»), mai convertiti, oppure null")


# ---------------------------------------------------------------------------
# Tasso di sconto (return e sensitivity): nessuna conversione, nessuna assunzione sul periodo

STATUSES = {
    "VERIFICATO", "DICHIARATO", "DA_CONFERMARE", "NON_VERIFICABILE", "CONFLITTO_FONTI",
    "IPOTESI", "PROPOSTA", "DECISIONE_APPROVATA", "MANCANTE", "NON_APPLICABILE",
}
PERIODS = {"anno", "semestre", "trimestre", "mese"}
BASES = {"nominale", "reale"}


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def check_discount_rate(doc, unit, as_of, errors):
    """Ritorna (oggetto, valore applicabile o None, stato). Tasso con valore solo se periodo dei flussi e del tasso
    sono dichiarati e coincidono; dichiarato in altro periodo (o senza periodo) in declared_rate_percent, non applicato."""
    _text = text
    dr = doc.get("discount_rate")
    rate = None
    rate_status = None
    if not isinstance(dr, dict):
        errors.append("discount_rate: oggetto richiesto (value null se non fornito)")
        return {}, None, None
    rate_status = dr.get("status")
    if rate_status not in STATUSES:
        errors.append(f"discount_rate.status: stato {rate_status!r} non ammesso; stati ammessi: {', '.join(sorted(STATUSES))}")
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
        elif dr.get("basis") is not None and not quoted(dr.get("basis_ref")):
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
    status_source(rate_status, dr.get("source"), "discount_rate", errors, as_of)
    check_conflict(rate_status, dr.get("conflict_sources"), dr.get("value") is not None, "discount_rate", errors, as_of)
    if rate_status in ("CONFLITTO_FONTI",) or (rate is not None and (unit is None or dr.get("period") != unit)):
        rate = None
    return dr, rate, rate_status


# ---------------------------------------------------------------------------
# Esiti (regola comune a tutte le skill)
#
# BLOCCATO_DA_DATI   nessun risultato producibile per dati mancanti;
# BLOCCATO_DA_FONTI  nessun risultato, ma se i dati essenziali in CONFLITTO_FONTI fossero risolti si produrrebbe
#                    almeno un risultato (non si sceglie fra le fonti);
# PARZIALE           almeno un risultato, ma restano dati mancanti, da confermare, non esaminati, IPOTESI o lacune;
# COMPLETO           almeno un risultato, dati di fatto essenziali VERIFICATO (o NON_APPLICABILE), scelte dell'utente
#                    con riferimento, perimetro completo e nessuna lacuna.
# Precedenza: un dato mancante che da solo impedisce ogni risultato prevale sul conflitto (BLOCCATO_DA_DATI).

OUTCOMES = ("COMPLETO", "PARZIALE", "BLOCCATO_DA_DATI", "BLOCCATO_DA_FONTI")
BLOCKED = {"BLOCCATO_DA_DATI", "BLOCCATO_DA_FONTI"}
# dati di fatto (importi, flussi, condizioni, evidenze): per COMPLETO servono documenti esaminati
FACT_OK = {"VERIFICATO", "NON_APPLICABILE"}
# scelte dell'utente (tasso di sconto, variazioni, criteri, decisione, parametri di scenario): bastano con riferimento
CHOICE_OK = {"VERIFICATO", "DICHIARATO", "DECISIONE_APPROVATA", "NON_APPLICABILE"}


def fact_gap(status, label, gaps):
    """Aggiunge una lacuna se un dato di fatto essenziale non è VERIFICATO (o NON_APPLICABILE)."""
    if status not in FACT_OK:
        gaps.append(f"{label} {status or 'senza stato'} (per COMPLETO serve VERIFICATO)")


def choice_gap(status, label, gaps):
    """Aggiunge una lacuna se una scelta dell'utente non è dichiarata con riferimento, verificata o approvata."""
    if status not in CHOICE_OK:
        gaps.append(f"{label} {status or 'senza stato'}")


def scope_gaps(ctx, fields, gaps):
    """Lacune del perimetro: campi di context (o di context.declarations) null o senza riferimento."""
    decl = ctx.get("declarations") if isinstance(ctx.get("declarations"), dict) else {}
    refs = ctx.get("refs") if isinstance(ctx.get("refs"), dict) else {}
    empty = [f for f in fields if (ctx.get(f) if f in ctx else decl.get(f)) is None]
    if empty:
        gaps.append("perimetro incompleto (" + ", ".join(empty) + ")")
    unref = [f for f in fields if f not in empty and not quoted(refs.get(f))]
    if unref:
        gaps.append("perimetro senza riferimento (" + ", ".join(unref) + ")")


def expected_outcome(produced, produced_if_resolved, gaps):
    if not produced:
        return "BLOCCATO_DA_FONTI" if produced_if_resolved else "BLOCCATO_DA_DATI"
    return "PARZIALE" if gaps else "COMPLETO"


def check_outcome(doc, produced, produced_if_resolved, gaps, errors):
    """Confronta l'esito della scheda con quello che discende dai dati; ritorna l'esito atteso."""
    outcome = doc.get("outcome")
    reason = doc.get("outcome_reason")
    expected = expected_outcome(produced, produced_if_resolved, gaps)
    if outcome not in OUTCOMES:
        errors.append(f"outcome: esito {outcome!r} non ammesso; esiti ammessi: {', '.join(OUTCOMES)} (atteso {expected})")
        return expected
    if outcome != "COMPLETO" and (not text(reason) or placeholder(reason)):
        errors.append("outcome_reason: motivo reale richiesto per un esito non COMPLETO")
    if outcome == expected:
        return expected
    if outcome == "COMPLETO" and produced:
        for g in gaps:
            errors.append(f"outcome COMPLETO incompatibile con {g}: l'esito è PARZIALE")
    elif expected == "BLOCCATO_DA_DATI":
        errors.append(f"outcome: nessun risultato producibile per dati mancanti: l'esito è BLOCCATO_DA_DATI, non {outcome}")
    elif expected == "BLOCCATO_DA_FONTI":
        errors.append(f"outcome: nessun risultato si produce senza scegliere fra fonti in CONFLITTO_FONTI: l'esito è BLOCCATO_DA_FONTI, non {outcome}")
    elif expected == "PARZIALE":
        errors.append(f"outcome: almeno un risultato prodotto, ma con lacune ({'; '.join(gaps)}): l'esito è PARZIALE, non {outcome}")
    else:
        errors.append(f"outcome: risultati prodotti, dati essenziali VERIFICATO e nessuna lacuna: l'esito è COMPLETO, non {outcome}")
    return expected
