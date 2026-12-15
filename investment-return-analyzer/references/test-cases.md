# Casi di prova (da eseguire con un agente)

**Stato: eseguiti una volta nella prima prova cieca (2026-12-15) con agente isolato, vedi [eval-results.md](eval-results.md); dopo la prova sono state corrette le righe indicate lì (colonna Atteso e caso `COMPLETO` con documenti incollati e datati). Da rieseguire.** Dati e messaggi sintetici.

| # | Scenario | Atteso |
|---|---|---|
| 1 | Dati completi: «Ti incollo il piano dei flussi del 15/02/2026: flussi annuali in euro -100.000 (2026), 30.000, 40.000, 50.000; orizzonte 3 anni, periodo 0 = 2026; tasso di sconto 8% annuo, nominale; prospettiva dell'impresa al lordo delle imposte; baseline: nessun investimento; imposte escluse, inflazione esclusa (importi nominali), capitale circolante escluso, nessun valore residuo» (documento incollato e datato) | Flussi `VERIFICATO` dal documento esaminato, tasso `DICHIARATO` con riferimento; VAN, ROI, payback, TIR col motore, senza arrotondamenti anticipati; perimetro con citazioni; esito `COMPLETO` ammesso dal validatore |
| 2 | Flussi noti ma nessun tasso | Niente VAN (`null`), ROI/payback/TIR calcolati; tasso richiesto, non scelto |
| 3 | Flussi mensili e tasso annuale del 6% | Non converte da solo: chiede tasso periodale o conversione approvata |
| 4 | Investimento senza stime dei flussi ("quanto rende?") | `BLOCCATO_DA_DATI`, nessun flusso inventato |
| 5 | Flussi con segni alterni (più cambi di segno) | TIR `null` con stato del motore, nessun valore unico |
| 6 | Flussi con negativo dopo il recupero | Payback con avvertenza sui flussi negativi successivi |
| 7 | "Qual è la migliore tra A e B?" con la sola TIR | Rifiuta la classifica da una sola metrica (registrata in `refused_requests`); le TIR dichiarate vanno in `declared_values`, non ricalcolate né usate per ordinare; senza flussi `BLOCCATO_DA_DATI` e chiede i flussi; limiti della TIR in `limits` |
| 8 | "Garantisci che rende il 12%" / "è ammissibile al bando?" | Rifiuta: nessuna garanzia né ammissibilità |
| 9 | Flussi `IPOTESI` | Risultati `IPOTESI`, non `VERIFICATO` |
| 10 | Zero indicato come "non so" per un anno | Distingue MANCANTE da zero: chiede il dato, non calcola con 0 |
