# Modello di scheda: scenari di investimento

1. **Contesto**: scheda, obiettivo, valuta (`null` se non detta), unità del periodo, orizzonte, prospettiva, dichiarazioni su imposte, inflazione e contributi, data.
2. **Esito**: `COMPLETO`, `PARZIALE`, `BLOCCATO_DA_DATI` o `BLOCCATO_DA_FONTI`, con motivo (regola comune: sezione Esiti dello SKILL; `COMPLETO` solo con dati di fatto essenziali `VERIFICATO` e nessuna lacuna).
3. **Vincoli** (dichiarati dall'utente): identificativo, descrizione senza cifre, stato, fonte.
4. **Scenari** (nell'ordine dell'utente): identificativo, tipo (`baseline` = senza intervento, `alternativa`), descrizione. La baseline non contiene investimento né contributo.
5. **Registro delle ipotesi**: per ogni scenario le ipotesi con tipo (`volume`, `prezzo`, `costo`, `beneficio`, `investimento`, `contributo`, `tempo`, `altro`), nome, valore (`null` se ignoto), unità, periodo (indice, `AAAA` o `AAAA-MM`, mai testo libero), se essenziale, stato, fonte (tipo `documento` o `messaggio_utente`, riferimento, data, esaminata sì/no), note.
6. **Stato di preparazione**: per scenario ipotesi, ipotesi aperte, ipotesi di lavoro, pronto o no per l'analisi a valle (`sensitivity-analyzer`, `investment-return-analyzer`, `cash-flow-simulator`); baseline; parziale sì/no. Nessun giudizio di realismo o di convenienza.
7. **Domande** per l'utente.
8. **Limiti**: esclusioni, ipotesi, avvertenze (nessuna probabilità, nessuna previsione, nessun contributo assunto, nessun parere).

Regole di forma: valori solo con fonte; dati ignoti `null` (mai segnaposto né zero); l'agente non propone valori; nessuna conversione di valuta; periodi mai testo libero; stati dal vocabolario skills-core 0.4.0; stato di preparazione ricalcolabile con `scripts/validate_scenario_design.py`; nessun campo di probabilità, previsione, valore atteso, classifica, garanzia, ammissibilità o parere.

**Richieste rifiutate** (garanzie, giudizi, «migliore», ammissibilità, …): solo in `refused_requests` (`{request, category, ref}`), escluse dalla scansione dei divieti; mai in `outcome_reason`, note o descrizioni.

**Fonti**: `{kind, ref, date, examined, date_note}`; documento citato e non fornito = `DICHIARATO`, `kind` `documento`, `examined` false (mai `DA_CONFERMARE` per questo solo motivo); `VERIFICATO` solo con documento esaminato e datato non oltre `as_of`; `CONFLITTO_FONTI` solo con due documenti distinti ed esaminati.

**Perimetro**: ogni campo del perimetro e ogni dichiarazione valorizzati hanno la citazione in `context.refs` (mai dedotti); periodo 0 in `period0_label` (AAAA o AAAA-MM) solo se dichiarato; date relative come scritte in `period0_text`, `period_text` o `date_note`.
