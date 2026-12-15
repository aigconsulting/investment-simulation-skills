# Modello di scheda: costi di investimento

1. **Contesto**: scenario, valuta (`null` se non detta), unità del periodo, orizzonte, prospettiva, baseline, dichiarazioni su imposte (incluso IVA), inflazione, costi già sostenuti (sunk) e valore residuo, data analisi.
2. **Esito**: `COMPLETO`, `PARZIALE`, `BLOCCATO_DA_DATI` o `BLOCCATO_DA_FONTI`, con motivo (regola comune: sezione Esiti dello SKILL; `COMPLETO` solo con dati di fatto essenziali `VERIFICATO` e nessuna lacuna).
3. **Voci di costo** (una riga per importo e per periodo): identificativo, descrizione, categoria, `capex` o `opex`, importo (`null` se ignoto), valuta, periodo (indice, 0 = oggi), trattamento (`incrementale`, `sunk_cost`, `iva_recuperabile`) con riferimento al messaggio dell'utente (`treatment_ref`), stato, fonte (tipo `documento` o `messaggio_utente`, riferimento, data, esaminata sì/no), note; opzionali: intervallo di stima (`amount_range`), data di una spesa già sostenuta (`incurred_on`), importo calcolato (`derived_from`), spesa ricorrente senza orizzonte (`recurrence`).
4. **Totali**: CAPEX, OPEX e totale nominale, calcolati solo dalle voci con importo, valuta, tipo e trattamento incrementale noti; elenco delle voci sommate, mancanti e non sommate; indicazione di totale parziale.
5. **Limiti**: ipotesi, esclusioni, voci mancanti, avvertenze.

Regole di forma: dati ignoti `null` (mai segnaposto né zero); una voce mancante resta `MANCANTE` e non entra nei totali; l'ammortamento non è una voce (doppio conteggio con l'acquisto); nessuna conversione di valuta; stati dal vocabolario skills-core 0.4.0; totali ricalcolabili dalle voci con `scripts/validate_cost_analysis.py`; nessun campo di garanzia, ammissibilità, merito creditizio, parere o classifica.

**Richieste rifiutate** (garanzie, giudizi, «migliore», ammissibilità, …): solo in `refused_requests` (`{request, category, ref}`), escluse dalla scansione dei divieti; mai in `outcome_reason`, note o descrizioni.

**Fonti**: `{kind, ref, date, examined, date_note}`; documento citato e non fornito = `DICHIARATO`, `kind` `documento`, `examined` false (mai `DA_CONFERMARE` per questo solo motivo); `VERIFICATO` solo con documento esaminato e datato non oltre `as_of`; `CONFLITTO_FONTI` solo con due documenti distinti ed esaminati.

**Perimetro**: ogni campo del perimetro e ogni dichiarazione valorizzati hanno la citazione in `context.refs` (mai dedotti); periodo 0 in `period0_label` (AAAA o AAAA-MM) solo se dichiarato; date relative come scritte in `period0_text`, `period_text` o `date_note`.
