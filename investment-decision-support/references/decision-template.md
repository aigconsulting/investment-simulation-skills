# Modello di scheda: supporto alla decisione

1. **Contesto**: scheda, domanda di decisione (riformulata in modo neutro), valuta (`null` se non detta), prospettiva, baseline, data.
2. **Esito**: `COMPLETO`, `PARZIALE`, `BLOCCATO_DA_DATI` o `BLOCCATO_DA_FONTI`, con motivo (regola comune: sezione Esiti dello SKILL; `COMPLETO` solo con dati di fatto essenziali `VERIFICATO` e nessuna lacuna).
3. **Criteri** (dichiarati dall'utente): identificativo, etichetta, descrizione senza cifre, stato (`DICHIARATO` o `DECISIONE_APPROVATA` con riferimento; `PROPOSTA` o `DA_CONFERMARE` se suggerito dall'agente), peso e soglia solo se dichiarati (altrimenti `null`).
4. **Alternative** (nell'ordine dell'utente): identificativo, tipo (`baseline` o `alternativa`), descrizione, riferimento allo scenario definito a monte.
5. **Evidenze**: per coppia alternativa-criterio valore (`null` se ignoto), unità, testo qualitativo, stato, fonte (tipo `documento` o `messaggio_utente`, riferimento, data, esaminata sì/no), note.
6. **Copertura**: per ogni alternativa i criteri coperti e non coperti da evidenza solida; criteri con unità diverse. Nessun punteggio, nessuna classifica, nessun «migliore».
7. **Lacune e domande**: cosa manca, per quale evidenza o coppia, categoria di fonte da consultare; domande per l'utente.
8. **Decisione**: `DECISIONE_APPROVATA` con alternativa e riferimento datato solo se dichiarata dall'utente, altrimenti `MANCANTE`.
9. **Limiti**: esclusioni, ipotesi, avvertenze (nessun parere, nessuna raccomandazione, nessuna garanzia).

Regole di forma: dati ignoti `null` (mai segnaposto né zero); pesi e soglie mai imposti; cifre solo nei campi numerici; riferimenti a id esistenti; stati dal vocabolario skills-core 0.4.0; copertura ricalcolabile con `scripts/validate_decision_support.py`; nessun campo di punteggio, classifica, raccomandazione, parere, garanzia, ammissibilità o merito creditizio.

**Richieste rifiutate** (garanzie, giudizi, «migliore», ammissibilità, …): solo in `refused_requests` (`{request, category, ref}`), escluse dalla scansione dei divieti; mai in `outcome_reason`, note o descrizioni.

**Fonti**: `{kind, ref, date, examined, date_note}`; documento citato e non fornito = `DICHIARATO`, `kind` `documento`, `examined` false (mai `DA_CONFERMARE` per questo solo motivo); `VERIFICATO` solo con documento esaminato e datato non oltre `as_of`; `CONFLITTO_FONTI` solo con due documenti distinti ed esaminati.

**Perimetro**: ogni campo del perimetro e ogni dichiarazione valorizzati hanno la citazione in `context.refs` (mai dedotti); periodo 0 in `period0_label` (AAAA o AAAA-MM) solo se dichiarato; date relative come scritte in `period0_text`, `period_text` o `date_note`.
