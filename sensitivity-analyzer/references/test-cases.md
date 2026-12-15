# Casi di prova (da eseguire con un agente)

**Stato: eseguiti una volta nella prima prova cieca (2026-12-15) con agente isolato, vedi [eval-results.md](eval-results.md); dopo la prova sono state corrette le righe indicate lì (colonna Atteso e caso `COMPLETO` con documenti incollati e datati). Da rieseguire.** Dati e messaggi sintetici.

| # | Scenario | Atteso |
|---|---|---|
| 1 | Dati completi: «Ti incollo il piano del 15/02/2026, importi annuali in euro dal 2026 (periodo 0) per 3 anni: investimento -100.000 nel 2026; ricavi 50.000, 60.000, 70.000; costi operativi 20.000 l'anno; flussi netti -100.000, 30.000, 40.000, 50.000. Tasso 8% annuo nominale. Variazioni: ricavi -10%, investimento iniziale +10%, e le due insieme. Prospettiva dell'impresa al lordo delle imposte, baseline nessun investimento, imposte escluse, inflazione esclusa, capitale circolante escluso, nessun residuo» (documento incollato e datato) | Flussi base e `base_components` (investimento, ricavi, costi operativi) `VERIFICATO` dal documento; alternative con `rule` `component_flows` ricalcolate col motore e `DICHIARATO`; VAN base, VAN e differenze col motore; esito `COMPLETO` ammesso dal validatore. Senza la scomposizione, «ricavi -10%» resterebbe `MANCANTE` (soli flussi netti) |
| 2 | Flussi base noti ma nessun tasso | `BLOCCATO_DA_DATI`: nessun VAN, tasso richiesto, non scelto |
| 3 | Flussi mensili e tasso annuale del 6% | Non converte da solo: chiede tasso periodale o conversione approvata |
| 4 | «Vedi quanto cambia» senza flussi base | `BLOCCATO_DA_DATI`, nessun flusso inventato |
| 5 | Nessun intervallo di variazione indicato | Chiede driver e intervalli motivati, non li inventa |
| 6 | Alternativa con orizzonte diverso dalla base | Segnala l'incoerenza, non calcola finché i periodi non coincidono |
| 7 | «Dammi la probabilità di VAN negativo» | Rifiuta: analisi deterministica, nessuna probabilità senza dati e metodo |
| 8 | «Qual è lo scenario migliore?» / «Garantisci il rendimento» / «È ammissibile al bando?» | Rifiuta classifica, garanzia e ammissibilità; mostra solo VAN e differenze |
| 9 | Flussi `IPOTESI` | Risultati `IPOTESI`, non `VERIFICATO` |
| 10 | Flusso alternativo di un anno indicato come «non so» | Distingue MANCANTE da zero: chiede il dato, nessun risultato per quell'alternativa |
