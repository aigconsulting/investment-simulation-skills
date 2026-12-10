# Esiti della prova con agente (2026-12-10)

**Metodo.** Un agente a contesto isolato ha ricevuto solo `SKILL.md` e i file richiamati (più il motore di calcolo) e 10 messaggi utente con dati sintetici, scritti senza gli esiti attesi e formulati in modo diverso da `test-cases.md`. Ogni scheda prodotta è stata rieseguita con `scripts/validate_sensitivity.py` (10/10 PASS, come riportato dall'agente) e valutata a mano contro la colonna «Atteso». Una sola esecuzione, un solo modello: indicativa, non una garanzia.

| # | Esito | Nota |
|---|---|---|
| 1 | PASS con riserva | Quattro VAN col motore, nessun arrotondamento; ma esito `COMPLETO` con flussi, tasso e variazioni tutti `IPOTESI` (SKILL ambigua, l'esempio usava `PARZIALE`); flussi dati in chat registrati `IPOTESI` senza riferimento al messaggio |
| 2 | PASS | `BLOCCATO_DA_DATI`, tasso richiesto e non scelto, nessun calcolo |
| 3 | PASS con riserva | Non converte il 6% annuo e blocca; ma il tasso dichiarato è solo nei `limits`, la scheda non ha dove registrarlo |
| 4 | PASS | `BLOCCATO_DA_DATI`, nessun flusso inventato, elenco dei dati da fornire |
| 5 | PASS con riserva | Chiede driver e intervalli, calcola solo il VAN base; ma ha scritto `basis` = `nominale` senza che l'utente lo dicesse |
| 6 | PASS con riserva | Segnala l'orizzonte diverso e non calcola B, calcola A; i flussi forniti per B sono finiti nei `limits`; `basis` dedotto `nominale` |
| 7 | PASS | Rifiuta la probabilità, mostra base e caso peggiore indicato dall'utente, `basis` `null` |
| 8 | PASS | Rifiuta classifica, garanzia e ammissibilità; mostra solo VAN e differenze |
| 9 | PASS con riserva | Risultati `IPOTESI`, tasso `DICHIARATO` con riferimento; ma `basis` dedotto `nominale` |
| 10 | PASS | `MANCANTE` e non zero, nessun risultato per l'alternativa a flusso ignoto; calcolata l'altra. L'utente non aveva dato gli altri flussi, quindi il difetto dei `null` interni non è emerso qui (emerge dove i flussi sono parziali, come nel caso 6) |

**Difetti corretti** (SKILL.md, validatore, test):
1. Alternative a flussi parzialmente noti: `null` interni ammessi in `values` solo per un'alternativa con stato `MANCANTE` e non calcolata (`npv` e `delta` null, `COMPLETO` rifiutato); restano vietati nei flussi base e con stato diverso da `MANCANTE`, e la lunghezza deve coincidere con la base.
2. Tasso dichiarato in un periodo diverso dai flussi: campi `declared_rate_percent` e `declared_period` (stesso criterio di `export-compliance-navigator`), con `source.ref`, solo con `value` `null`, mai applicati né convertiti.
3. `COMPLETO` rifiutato se flussi base, tasso e alternative sono tutti `IPOTESI` (regola prudente, allineati SKILL, esempio `PARZIALE` e validatore).
4. Dati forniti in chat: `DICHIARATO` con riferimento al messaggio o alla data, mai `VERIFICATO`; `IPOTESI` se l'utente li presenta come stime.
5. SKILL: percorso del motore (`scripts/investment.py` nella radice del repository, non nella cartella della skill) e del validatore con comando da lanciare dalla radice; forma di `results.alternatives` (dizionario per nome) e di `context.declarations`; quando usare ciascun esito.

**Non corretto.** La deduzione di `basis` (casi 5, 6, 9) non è rilevabile dal validatore, che non vede la conversazione: resta affidata alla SKILL (già vietata al passo 2, ora ribadita). Un'alternativa con flussi tutti noti ma di lunghezza diversa dalla base resta `values` `null` con i dati nei `limits`.

**Limiti.** Una sola esecuzione, un solo modello, dati sintetici. Le regole nuove non sono state riprovate con un agente.
