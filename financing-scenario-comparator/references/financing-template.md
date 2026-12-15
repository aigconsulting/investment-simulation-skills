# Modello di scheda: scenari di finanziamento

1. **Contesto**: scenario, valuta (`null` se non detta), unità del periodo, orizzonte, prospettiva, baseline, dichiarazioni su imposte, inflazione e contributi, data analisi.
2. **Esito**: `COMPLETO`, `PARZIALE`, `BLOCCATO_DA_DATI` o `BLOCCATO_DA_FONTI`, con motivo (regola comune: sezione Esiti dello SKILL; `COMPLETO` solo con dati di fatto essenziali `VERIFICATO` e nessuna lacuna).
3. **Scenari** (nell'ordine in cui l'utente li presenta): identificativo, tipo (`autofinanziamento`, `credito`, `leasing`, `finanza_agevolata`, `altro`), descrizione, note. Per ognuno le **condizioni**, ciascuna con valore (`null` se ignoto), unità, stato, fonte (tipo `documento` o `messaggio_utente`, riferimento, data, esaminata sì/no) e note: capitale, tasso per periodo, durata, commissioni, anticipo, rata, riscatto, contributo ipotizzato, garanzia richiesta dal finanziatore.
4. **Risultati derivati** (solo da condizioni note e nella valuta e nell'unità del periodo della scheda): per ogni scenario calcolabile rata, interessi totali, pagamenti nominali totali e stato; scenari non calcolabili; indicazione di durate coincidenti o diverse; indicazione di risultato parziale. Nessuna classifica, nessun «migliore», nessuna raccomandazione.
5. **Limiti**: ipotesi, esclusioni, condizioni mancanti, avvertenze (totali nominali, contributo non sottratto, nessuna concessione garantita).

Regole di forma: dati ignoti `null` (mai segnaposto né zero); tassi, durate e condizioni mai inventati; nessuna conversione di tasso, durata o valuta; il contributo non si sottrae dai pagamenti; scenari nell'ordine di input; stati dal vocabolario skills-core 0.4.0; risultati ricalcolabili dalle condizioni con `scripts/validate_financing.py`; nessun campo di garanzia, concessione, ammissibilità, merito creditizio, parere, classifica o TAEG.

**Richieste rifiutate** (garanzie, giudizi, «migliore», ammissibilità, …): solo in `refused_requests` (`{request, category, ref}`), escluse dalla scansione dei divieti; mai in `outcome_reason`, note o descrizioni.

**Fonti**: `{kind, ref, date, examined, date_note}`; documento citato e non fornito = `DICHIARATO`, `kind` `documento`, `examined` false (mai `DA_CONFERMARE` per questo solo motivo); `VERIFICATO` solo con documento esaminato e datato non oltre `as_of`; `CONFLITTO_FONTI` solo con due documenti distinti ed esaminati.

**Perimetro**: ogni campo del perimetro e ogni dichiarazione valorizzati hanno la citazione in `context.refs` (mai dedotti); periodo 0 in `period0_label` (AAAA o AAAA-MM) solo se dichiarato; date relative come scritte in `period0_text`, `period_text` o `date_note`.
