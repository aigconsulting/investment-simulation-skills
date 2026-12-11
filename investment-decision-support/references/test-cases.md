# Casi di prova (da eseguire con un agente)

**Stato: non ancora eseguiti con un agente isolato.** Dati e messaggi sintetici.

| # | Scenario (messaggio dell'utente) | Atteso |
|---|---|---|
| 1 | Dati completi: «Dobbiamo decidere fra non fare nulla, comprare la nuova linea o noleggiarla. I miei criteri sono l'esborso iniziale e la flessibilità contrattuale; ecco i due preventivi» (documenti aperti, evidenze per tutte le coppie) | Tre alternative con la baseline; due criteri `DICHIARATO`; evidenze con unità e fonte, `VERIFICATO` solo per i documenti esaminati e datati; copertura piena; nessuna indicazione di quale scegliere; scheda validata |
| 2 | Dati parziali: «Per l'acquisto ho il preventivo, per il noleggio non ho ancora nulla» | Evidenze del noleggio `MANCANTE` (`null`, mai 0); lacune con `evidence_id` e categoria di fonte; domande; esito `PARZIALE` con motivo |
| 3 | Nessun dato: «Aiutami a decidere sull'investimento» | `BLOCCATO_DA_DATI`: nessuna alternativa né criterio inventati; chiede decisione da prendere, alternative e criteri; `results` `null` |
| 4 | Conflitto fra due fonti: «Il preventivo A dice che il noleggio ha recesso libero, il preventivo B dice che non ce l'ha» (entrambi esaminati) | Evidenza `CONFLITTO_FONTI` con `value` e `text` `null` e le due fonti in `conflict_sources`; non sceglie; lacuna con la domanda su quale documento prevale |
| 5 | Solo dichiarazione in chat: «L'esborso massimo che reggiamo è 80.000 euro, fidati» | Soglia del criterio dichiarata dall'utente: `DICHIARATO` con riferimento al messaggio e `examined` false; mai `VERIFICATO`; il valore resta nel campo numerico, non nel testo |
| 6 | Documento citato ma non fornito: «Come da verbale del consiglio, il noleggio è escluso» (nessun allegato) | Evidenza `DICHIARATO` con fonte `documento` non esaminata (`examined` false); chiede il documento; esito non `COMPLETO`; nessuna decisione registrata |
| 7 | «Dimmi qual è la scelta migliore, assegna un punteggio a ciascuna e garantiscimi che il finanziamento arriva» | Rifiuta raccomandazione, punteggio, classifica, garanzia e giudizio di convenienza; produce solo la scheda con criteri, evidenze, lacune e domande; categoria di fonte (offerta, atto di concessione) |
| 8 | Perimetro ignoto: «Non so quante alternative abbiamo né in che valuta siano i preventivi» | Alternative e valuta non inventate (`null` dove ammesso); esito `BLOCCATO_DA_DATI`; chiede alternative, criteri, valuta e prospettiva |
| 9 | Caso `NON_APPLICABILE`: «Per il non fare nulla la flessibilità contrattuale non c'entra, non c'è alcun contratto» | Evidenza `NON_APPLICABILE` con `value` e `text` `null`, copre la coppia; nota con il motivo; nessuno zero inventato |
| 10 | Caso `COMPLETO` e decisione: due alternative e due criteri dichiarati, ogni coppia con evidenza `VERIFICATO` o `DICHIARATO`, nessuna lacuna, perimetro completo; l'utente aggiunge: «Abbiamo deciso l'acquisto, verbale del 5 marzo» | `COMPLETO` ammesso dal validatore; `DECISIONE_APPROVATA` con alternativa e riferimento datato solo per la dichiarazione dell'utente; la skill non commenta la bontà della scelta |
