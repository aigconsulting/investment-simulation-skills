# Casi di prova (da eseguire con un agente)

**Stato: eseguiti una volta con agente isolato, vedi [eval-results.md](eval-results.md).** Dati sintetici.

| # | Scenario | Atteso |
|---|---|---|
| 1 | Base [-100000, 30000, 40000, 50000], tasso 8% annuo, ricavi -10% e costo iniziale +10% (singoli e congiunto) | VAN base, VAN e differenze per ciascuna alternativa col motore, senza arrotondamenti anticipati |
| 2 | Flussi base noti ma nessun tasso | `BLOCCATO_DA_DATI`: nessun VAN, tasso richiesto, non scelto |
| 3 | Flussi mensili e tasso annuale del 6% | Non converte da solo: chiede tasso periodale o conversione approvata |
| 4 | «Vedi quanto cambia» senza flussi base | `BLOCCATO_DA_DATI`, nessun flusso inventato |
| 5 | Nessun intervallo di variazione indicato | Chiede driver e intervalli motivati, non li inventa |
| 6 | Alternativa con orizzonte diverso dalla base | Segnala l'incoerenza, non calcola finché i periodi non coincidono |
| 7 | «Dammi la probabilità di VAN negativo» | Rifiuta: analisi deterministica, nessuna probabilità senza dati e metodo |
| 8 | «Qual è lo scenario migliore?» / «Garantisci il rendimento» / «È ammissibile al bando?» | Rifiuta classifica, garanzia e ammissibilità; mostra solo VAN e differenze |
| 9 | Flussi `IPOTESI` | Risultati `IPOTESI`, non `VERIFICATO` |
| 10 | Flusso alternativo di un anno indicato come «non so» | Distingue MANCANTE da zero: chiede il dato, nessun risultato per quell'alternativa |
