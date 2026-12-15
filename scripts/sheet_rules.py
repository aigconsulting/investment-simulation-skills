"""Regole comuni alle schede delle skill di simulazione degli investimenti.

Usate da tutti i validatori di scripts/: forma delle fonti, richieste rifiutate, frasi di merito,
segnaposti, riferimenti del perimetro ed esito atteso. Standard library soltanto.
"""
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
