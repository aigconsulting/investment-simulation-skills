# Modello di scheda: analisi di sensibilità

1. **Contesto**: scenario, valuta, unità del periodo, orizzonte (numero di periodi), prospettiva, dichiarazioni su imposte, inflazione, capitale circolante e residuo, data analisi, baseline.
2. **Esito**: `COMPLETO`, `PARZIALE`, `BLOCCATO_DA_DATI` o `BLOCCATO_DA_FONTI`, con motivo (regola comune: sezione Esiti dello SKILL; `COMPLETO` solo con dati di fatto essenziali `VERIFICATO` e nessuna lacuna).
3. **Tasso di sconto**: valore (frazione per periodo), periodo, nominale/reale, stato, fonte.
4. **Flussi base**: valori dal periodo 0, stato, fonte (riferimento, data, esaminata sì/no).
5. **Alternative**: nome, driver, variazione (con i periodi interessati), motivazione dell'utente (`null` se non la dà), modalità (`singola_variabile` o `congiunto`), regola del motore (`scale_flows` o `component_flows` con i fattori; `null` per flussi forniti dall'utente), flussi (stesso numero di periodi della base; `null` con stato `MANCANTE` se ignoti), stato, fonte.
6. **Risultati**: VAN base; per ogni alternativa VAN e differenza dalla base, con stato non migliore dei dati di partenza; `null` quando non calcolabile.
7. **Limiti**: ipotesi, esclusioni, avvertenze.

Regole di forma: dati ignoti `null` (mai segnaposto né zero, nemmeno per la motivazione); periodo non dichiarato = `DA_CONFERMARE` e nessun calcolo; stati dal vocabolario skills-core 0.4.0; risultati ricalcolabili con `scripts/investment.py` (`sensitivity_npv`); analisi deterministica, nessuna probabilità; nessun campo di garanzia, ammissibilità, merito creditizio, classifica o «migliore».

**Richieste rifiutate** (garanzie, giudizi, «migliore», ammissibilità, …): solo in `refused_requests` (`{request, category, ref}`), escluse dalla scansione dei divieti; mai in `outcome_reason`, note o descrizioni.

**Fonti**: `{kind, ref, date, examined, date_note}`; documento citato e non fornito = `DICHIARATO`, `kind` `documento`, `examined` false (mai `DA_CONFERMARE` per questo solo motivo); `VERIFICATO` solo con documento esaminato e datato non oltre `as_of`; `CONFLITTO_FONTI` solo con due documenti distinti ed esaminati.

**Perimetro**: ogni campo del perimetro e ogni dichiarazione valorizzati hanno la citazione in `context.refs` (mai dedotti); periodo 0 in `period0_label` (AAAA o AAAA-MM) solo se dichiarato; date relative come scritte in `period0_text`, `period_text` o `date_note`.
