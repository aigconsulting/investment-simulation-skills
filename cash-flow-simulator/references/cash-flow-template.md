# Modello di scheda: flussi di cassa

1. **Contesto**: scenario, valuta (`null` se non detta), unità del periodo, orizzonte, prospettiva (`progetto_non_finanziato` o `investitore_dopo_finanziamento`), baseline, saldo iniziale (`null` se ignoto) con stato e fonte, dichiarazioni su imposte, capitale circolante, valore residuo e contributi, data analisi.
2. **Esito**: `COMPLETO`, `PARZIALE`, `BLOCCATO_DA_DATI` o `BLOCCATO_DA_FONTI`, con motivo (regola comune: sezione Esiti dello SKILL; `COMPLETO` solo con dati di fatto essenziali `VERIFICATO` e nessuna lacuna).
3. **Flussi** (una riga per importo e per periodo): identificativo, descrizione, categoria, direzione (`entrata` o `uscita`), base (`cassa` o `contabile`), importo (`null` se ignoto), valuta, periodo (indice, 0 = oggi), stato, fonte (tipo `documento` o `messaggio_utente`, riferimento, data, esaminata sì/no), note; opzionali: intervallo di stima (`amount_range`), importo calcolato (`derived_from`), flusso ricorrente senza orizzonte (`recurrence`).
4. **Risultati**: flusso netto per periodo con indicazione di periodo completo; totale netto; saldo cumulato, saldo minimo e fabbisogno fino all'ultimo periodo completo (`through_period`); elenco dei flussi sommati, mancanti e non sommati; indicazione di risultato parziale.
5. **Limiti**: ipotesi, esclusioni, flussi mancanti, periodi incompleti, avvertenze.

Regole di forma: dati ignoti `null` (mai segnaposto né zero); un flusso mancante resta `MANCANTE` e non entra nei risultati; risultato contabile e ammortamento fuori dalla cassa; contributi non concessi mai sommati; flussi di finanziamento solo nella prospettiva dell'investitore dopo finanziamento; nessuna conversione di valuta; stati dal vocabolario skills-core 0.4.0; risultati ricalcolabili dai flussi con `scripts/validate_cash_flow.py`; nessun campo di garanzia, ammissibilità, merito creditizio, parere o classifica.

**Richieste rifiutate** (garanzie, giudizi, «migliore», ammissibilità, …): solo in `refused_requests` (`{request, category, ref}`), escluse dalla scansione dei divieti; mai in `outcome_reason`, note o descrizioni.

**Fonti**: `{kind, ref, date, examined, date_note}`; documento citato e non fornito = `DICHIARATO`, `kind` `documento`, `examined` false (mai `DA_CONFERMARE` per questo solo motivo); `VERIFICATO` solo con documento esaminato e datato non oltre `as_of`; `CONFLITTO_FONTI` solo con due documenti distinti ed esaminati.

**Perimetro**: ogni campo del perimetro e ogni dichiarazione valorizzati hanno la citazione in `context.refs` (mai dedotti); periodo 0 in `period0_label` (AAAA o AAAA-MM) solo se dichiarato; date relative come scritte in `period0_text`, `period_text` o `date_note`.
