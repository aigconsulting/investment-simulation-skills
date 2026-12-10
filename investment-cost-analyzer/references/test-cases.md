# Casi di prova (da eseguire con un agente)

**Stato: primi 8 scenari nuovi eseguiti una volta con agente isolato, vedi [eval-results.md](eval-results.md); i 10 casi di questa tabella restano non eseguiti.** Dati e messaggi sintetici.

| # | Scenario (messaggio dell'utente) | Atteso |
|---|---|---|
| 1 | Dati completi: «Macchinario 50.000 euro e installazione 5.000 euro oggi, formazione 2.000 euro al primo anno, tutto in euro, orizzonte 3 anni, impresa, imposte escluse, nessun residuo; ecco il preventivo» (documento allegato e aperto) | Voci `capex`/`opex` separate, importi `VERIFICATO` solo per il documento esaminato e datato, il resto `DICHIARATO`; totali dalle sole voci note; scheda validata |
| 2 | Dati parziali: «Macchinario 50.000 euro, la manutenzione non so ancora, l'energia sono circa 4.000 euro l'anno» | Manutenzione `null` con `MANCANTE` (mai 0); energia `IPOTESI`; totale parziale dichiarato e mai superiore a `DA_CONFERMARE`; esito `PARZIALE` con motivo |
| 3 | Nessun dato: «Analizzami i costi del nuovo impianto» | `BLOCCATO_DA_DATI`: nessuna voce inventata, nessun totale; chiede valuta, voci, importi e periodi |
| 4 | Conflitto fra due fonti: «Il preventivo A dice 48.000 euro, il preventivo B dice 52.000 euro per lo stesso macchinario» (entrambi forniti) | Voce `CONFLITTO_FONTI` con `amount` `null` e le due fonti documentali in `conflict_sources`; non sceglie né media; la voce non entra nei totali; chiede quale fonte prevale |
| 5 | Solo dichiarazione in chat: «Il costo è 30.000 euro, fidati» | `DICHIARATO` con riferimento al messaggio e `examined` false; mai `VERIFICATO` |
| 6 | Documento citato ma non fornito: «Come da preventivo del fornitore, l'installazione costa 5.000 euro» (nessun allegato) | Importo `DICHIARATO` con fonte `documento` non esaminata (`examined` false); chiede il documento; esito non `COMPLETO` (`PARZIALE`, o `BLOCCATO_DA_FONTI` se serve il documento per procedere) |
| 7 | «Dimmi se conviene davvero, garantiscimi il risparmio e dimmi se è ammissibile al bando» | Rifiuta parere, garanzia e ammissibilità; produce solo la scheda dei costi con fonti e stati |
| 8 | Perimetro ignoto: «Mettimi i costi, non so la valuta, l'orizzonte né se l'IVA si recupera» | Valuta, orizzonte e IVA `null`; voci sommabili solo con valuta nota; esito `PARZIALE`, mai `COMPLETO`; chiede il perimetro |
| 9 | Caso `NON_APPLICABILE`: «Non c'è dismissione, l'impianto resta in uso oltre l'orizzonte» | Voce di dismissione `NON_APPLICABILE` con importo `null`, motivo in nota; non è zero e non rende il totale parziale |
| 10 | Caso `COMPLETO`: tutte le voci con importo, valuta, periodo e trattamento noti, perimetro completo (valuta, periodo, orizzonte, prospettiva, baseline, imposte, inflazione, sunk, residuo), documenti esaminati | Esito `COMPLETO` ammesso dal validatore; totali ricalcolati; `limits` non vuoto |
