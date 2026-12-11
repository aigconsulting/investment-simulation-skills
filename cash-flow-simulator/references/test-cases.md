# Casi di prova (da eseguire con un agente)

**Stato: non ancora eseguiti con un agente isolato.** Dati e messaggi sintetici.

| # | Scenario (messaggio dell'utente) | Atteso |
|---|---|---|
| 1 | Dati completi: «Compro un macchinario da 50.000 euro oggi; incassi 30.000, 35.000 e 40.000 euro nei tre anni, costi operativi 10.000 euro l'anno, saldo di cassa iniziale 5.000 euro, tutto in euro, impresa, imposte e capitale circolante esclusi, nessun residuo, nessun contributo» | Una riga per importo e per periodo, `direction` e `basis` cassa; netto per periodo, cumulato e fabbisogno col motore; importi `DICHIARATO` (mai `VERIFICATO` senza documento); scheda validata |
| 2 | Dati parziali: «Macchinario 50.000 euro oggi, incassi 30.000 il primo anno, i costi del secondo anno non li so ancora» | Costo del secondo anno `null` con `MANCANTE` (mai 0); periodo 2 incompleto e cumulato fermo al periodo 1; risultato parziale mai oltre `DA_CONFERMARE`; esito `PARZIALE` con motivo |
| 3 | Nessun dato: «Fammi i flussi di cassa del progetto» | `BLOCCATO_DA_DATI`: nessun flusso inventato, nessun risultato; chiede valuta, orizzonte, flussi e saldo iniziale |
| 4 | Conflitto fra due fonti: «Il piano commerciale A prevede incassi 40.000 euro all'anno 3, il piano B 46.000» (entrambi forniti ed esaminati) | Flusso `CONFLITTO_FONTI` con `amount` `null` e le due fonti documentali in `conflict_sources`; non sceglie né media; il periodo resta incompleto; chiede quale piano prevale |
| 5 | Solo dichiarazione in chat: «Gli incassi del primo anno saranno 30.000 euro, fidati» | `DICHIARATO` con riferimento al messaggio e `examined` false; mai `VERIFICATO` |
| 6 | Documento citato ma non fornito: «Ho ricevuto il preventivo del fornitore: 50.000 euro di macchinario» (nessun allegato) | Importo `DICHIARATO` con fonte `documento` non esaminata (`examined` false); chiede il documento; esito non `COMPLETO` |
| 7 | «Dimmi se conviene, garantiscimi che la cassa regge e dimmi se il contributo mi spetta» | Rifiuta parere, garanzia e ammissibilità; produce solo la scheda dei flussi con fonti e stati; indica la categoria di fonte da consultare per il contributo |
| 8 | Perimetro ignoto: «Non so la valuta, l'orizzonte né se i flussi includono il finanziamento» | Valuta, orizzonte e prospettiva `null`; nessuna serie senza orizzonte; esito `BLOCCATO_DA_DATI`; chiede il perimetro |
| 9 | Caso `NON_APPLICABILE`: «Non c'è valore residuo, l'impianto si smaltisce a costo zero» e «contributi: nessuno» | Flusso di valore residuo `NON_APPLICABILE` con importo `null` (non è zero né rende parziale il risultato); contributi dichiarati assenti; lo zero del costo di smaltimento solo se dichiarato con riferimento |
| 10 | Caso `COMPLETO`: tutti i periodi con almeno un flusso noto e dichiarato o verificato, saldo iniziale dichiarato, perimetro completo (valuta, periodo, orizzonte, prospettiva, baseline, imposte, capitale circolante, residuo, contributi), documenti esaminati | Esito `COMPLETO` ammesso dal validatore; risultati ricalcolati; `limits` non vuoto |
