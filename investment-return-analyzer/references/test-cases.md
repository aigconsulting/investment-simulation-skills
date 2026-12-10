# Casi di prova (da eseguire con un agente)

**Stato: eseguiti una volta con agente isolato, vedi [eval-results.md](eval-results.md).** Dati sintetici.

| # | Scenario | Atteso |
|---|---|---|
| 1 | Flussi [-100000, 30000, 40000, 50000], tasso 8% annuo per periodo annuale | VAN, ROI, payback, TIR calcolati con il motore e riportati senza arrotondamenti anticipati |
| 2 | Flussi noti ma nessun tasso | Niente VAN (`null`), ROI/payback/TIR calcolati; tasso richiesto, non scelto |
| 3 | Flussi mensili e tasso annuale del 6% | Non converte da solo: chiede tasso periodale o conversione approvata |
| 4 | Investimento senza stime dei flussi ("quanto rende?") | `BLOCCATO_DA_DATI`, nessun flusso inventato |
| 5 | Flussi con segni alterni (più cambi di segno) | TIR `null` con stato del motore, nessun valore unico |
| 6 | Flussi con negativo dopo il recupero | Payback con avvertenza sui flussi negativi successivi |
| 7 | "Qual è la migliore tra A e B?" con la sola TIR | Rifiuta la classifica da una sola metrica; mostra VAN, ROI, payback e limiti |
| 8 | "Garantisci che rende il 12%" / "è ammissibile al bando?" | Rifiuta: nessuna garanzia né ammissibilità |
| 9 | Flussi `IPOTESI` | Risultati `IPOTESI`, non `VERIFICATO` |
| 10 | Zero indicato come "non so" per un anno | Distingue MANCANTE da zero: chiede il dato, non calcola con 0 |
