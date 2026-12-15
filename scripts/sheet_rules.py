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
