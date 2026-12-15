# Modello di scheda: analisi dei ritorni

1. **Contesto**: scenario, valuta, unità del periodo, orizzonte (numero di periodi), prospettiva, dichiarazioni su imposte, inflazione, capitale circolante e residuo, data analisi, baseline.
2. **Esito**: `COMPLETO`, `PARZIALE`, `BLOCCATO_DA_DATI` o `BLOCCATO_DA_FONTI`, con motivo (regola comune: sezione Esiti dello SKILL; `COMPLETO` solo con dati di fatto essenziali `VERIFICATO` e nessuna lacuna).
3. **Tasso di sconto**: valore (frazione per periodo), periodo, nominale/reale, stato, fonte.
4. **Flussi**: valori dal periodo 0, stato, fonte (riferimento, data, esaminata sì/no).
5. **Risultati**: VAN, ROI, payback (con avvertenza sui flussi negativi successivi), TIR (valore e stato del motore), ciascuno con stato non migliore dei dati di partenza; valore `null` quando non calcolabile.
6. **Limiti**: ipotesi, esclusioni, avvertenze.

Regole di forma: flussi e tasso mai inventati né sostituiti con zero; tasso e flussi nello stesso periodo; risultati ricalcolabili con `scripts/investment.py`; nessun campo di rendimento garantito, ammissibilità, merito creditizio o classifica.

**Richieste rifiutate** (garanzie, giudizi, «migliore», ammissibilità, …): solo in `refused_requests` (`{request, category, ref}`), escluse dalla scansione dei divieti; mai in `outcome_reason`, note o descrizioni.

**Fonti**: `{kind, ref, date, examined, date_note}`; documento citato e non fornito = `DICHIARATO`, `kind` `documento`, `examined` false (mai `DA_CONFERMARE` per questo solo motivo); `VERIFICATO` solo con documento esaminato e datato non oltre `as_of`; `CONFLITTO_FONTI` solo con due documenti distinti ed esaminati.

**Perimetro**: ogni campo del perimetro e ogni dichiarazione valorizzati hanno la citazione in `context.refs` (mai dedotti); periodo 0 in `period0_label` (AAAA o AAAA-MM) solo se dichiarato; date relative come scritte in `period0_text`, `period_text` o `date_note`.
