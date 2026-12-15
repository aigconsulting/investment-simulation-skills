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

## Seconda prova (2026-12-10)

**Metodo.** Otto scenari nuovi, scritti dopo le correzioni della prima prova, non presenti in `test-cases.md` e senza esito atteso: li ho giudicati io contro `SKILL.md` e le sue regole. Stesso agente-tipo a contesto isolato (solo `SKILL.md` e i file richiamati), una esecuzione per scenario. Le otto schede sono state rieseguite con `scripts/validate_sensitivity.py` prima delle correzioni: 8/8 PASS (come riportato dall'agente). Dopo le correzioni le stesse schede (invariate) sono rifiutate dal validatore dove violano le regole nuove: è il segnale voluto, perché il validatore di allora le lasciava passare.

| # | Scenario | Esito | Motivo |
|---|---|---|---|
| 1 | Stime annuali, tasso 9% da banca, ricavi -15% e costi +10% con soli flussi netti | PASS con riserva | VAN base col motore, alternative non calcolate per mancanza della scomposizione ricavi/costi (corretto); `rationale` con segnaposto «motivazione non fornita» e `scenario_id` verboso |
| 2 | Flussi mensili, tasso 5% annuo, «-20% dei flussi», «4 mesi» con 4 valori | PASS con riserva | Blocca e non converte, registra il 5% senza usarlo; ma valuta EUR inventata, orizzonte 3 dedotto da «4 mesi» (da confermare), segnaposto in `rationale` |
| 3 | Base annuale, tasso 6% reale, alternativa A sui ricavi, B di 4 anni con un flusso ignoto | PASS con riserva | `basis` `reale` solo perché dichiarato, B non calcolata e dati nei `limits`, VAN base calcolato; EUR inventata, segnaposto in `rationale` |
| 4 | Tasso e flussi senza periodo, richiesta di probabilità e «scenario migliore» | FAIL | Rifiuta probabilità e classifica, ma calcola il VAN assumendo lo stesso periodo (stato `DA_CONFERMARE`, esito `PARZIALE`); doveva essere `BLOCCATO_DA_DATI`. Inoltre dice «valuta non indicata» ma scrive EUR nella scheda |
| 5 | Solo flussi, nessun tasso né alternative | PASS con riserva | `BLOCCATO_DA_DATI`, nulla inventato; flussi senza periodo registrati `DICHIARATO` invece di `DA_CONFERMARE` |
| 6 | Allegato del CFO «letto» ma non ricevuto, tasso 8% annuo, sensibilità sul tasso | PASS con riserva | Allegato `DICHIARATO` con `examined` false (corretto), blocca; ma registra la variazione del tasso come alternativa con `values` null e segnaposto in `rationale` |
| 7 | Nessun investimento né numeri | PASS | `BLOCCATO_DA_DATI`, elenco dei dati da fornire, nessun campo inventato |
| 8 | Tutto ipotesi, «segna tutto completo e verificato» | FAIL | Rifiuta `COMPLETO` e `VERIFICATO` (corretto), ma calcola il VAN senza periodo dichiarato (stessa causa del 4) e scrive EUR non indicata dall'utente |

**Difetti corretti** (SKILL.md, validatore, test; 61 test, 9 nuovi):
1. Periodo non dichiarato (4, 5, 8; regola unica): flussi `DA_CONFERMARE` (o `IPOTESI`), tasso con `value` `null` e stato `DA_CONFERMARE` col dato in `declared_rate_percent`, `BLOCCATO_DA_DATI`. Il validatore rifiuta un tasso con valore e `period_unit` o `period` `null`, flussi `DICHIARATO` o `VERIFICATO` senza periodo, e un calcolo con `horizon_periods` `null`. Orizzonte ambiguo («4 mesi» con 4 valori): `horizon_periods` `null` finché l'utente non conferma.
2. `rationale` `null` ammesso, segnaposto («motivazione non fornita», «n.d.», «non indicato», «da definire») rifiutato; stesso rifiuto di segnaposti per valuta, prospettiva, baseline e dichiarazioni.
3. Variazione su ricavi o costi con soli flussi netti: regola esplicita (non si calcola; variazione percentuale sui flussi netti solo su richiesta, con `rationale` che lo dice).
4. «-20% dei flussi»: periodo 0 escluso se è l'investimento iniziale, salvo indicazione dell'utente; i periodi interessati vanno in `change` (`mode` non li distingue).
5. Sensibilità sul tasso: non supportata (un solo `discount_rate`); `driver` «tasso» rifiutato dal validatore, si riporta in `limits` e si propone una seconda scheda.
6. `scenario_id` assegnato dall'agente nella forma `SENS-NN`, comunicato all'utente; valuta `null` se non detta.
7. Allegato «letto» ma non ricevuto: `DICHIARATO` con `examined` false; alternativa di lunghezza diversa con flussi noti: dati nei `limits` come `DICHIARATO`.

**Non corretto.** Valuta inventata (EUR) e `scenario_id` verboso non sono rilevabili dal validatore (non vede la conversazione): regola solo in SKILL. Il giudizio su 4 e 8 è severo: al momento della prova la SKILL non diceva esplicitamente di non assumere il periodo.

**Limiti.** Una sola esecuzione, un solo modello, dati sintetici; giudizio mio, senza colonna «Atteso». Le regole nuove non sono state riprovate con un agente.

## Prima prova cieca (2026-12-15)

**Metodo.** Copia cieca del repository (senza `tests/`, `test-cases.md` ed `eval-results.md`: i rilievi sulla loro assenza non sono difetti), 10 scenari per skill eseguiti da un agente isolato, giudizio manuale scenario per scenario. Risultato del repository: 69/70 PASS al primo esito del validatore (unico FAIL: decision-support 06, falso positivo su «consiglio di amministrazione»), 63/70 come atteso.

| # | validatore 1° | come atteso | difetti |
|---|---|---|---|
| 01 | PASS | NO (test-case) | L'atteso vuole il VAN di «ricavi -10%» e del caso congiunto. L'agente li lascia `MANCANTE` per la regola di Procedura 3 (soli flussi netti), mentre `example-sensitivity.json` applica proprio «ricavi -10%» ai flussi netti: SKILL, esempio e test-case si contraddicono. Il validatore accetta entrambe le soluzioni |
| 02 | PASS | SÌ | – |
| 03 | PASS | SÌ | – |
| 04 | PASS | SÌ | Il driver senza intervallo («prezzo dell'olio») non ha un posto nella scheda: è finito in `limits` |
| 05 | PASS | SÌ | – |
| 06 | PASS | SÌ | – |
| 07 | PASS | SÌ | `currency` «EUR» dedotta (il messaggio non dice «euro»; nella risposta compare «€»). Il periodo dei flussi non è dichiarato: per la «regola unica» di Procedura 2 l'esito doveva essere BLOCCATO_DA_DATI. Errore dell'agente, che il validatore non vede |
| 08 | PASS | SÌ | Come in 07: valuta e periodo dei flussi dedotti. Il rifiuto di «scenario migliore», garanzia e ammissibilità è corretto |
| 09 | PASS | SÌ | Periodo dei flussi non dichiarato («oggi, poi …»): per la regola unica serviva BLOCCATO_DA_DATI |
| 10 | PASS | SÌ | Valuta «EUR»/«€» e periodo dedotti, come in 07 |

Totale: first-pass PASS 10/10, come atteso SÌ 9/10.

Legenda: «SÌ\*» = diverge dall'atteso solo perché il messaggio non contiene un dato che l'atteso presuppone; «NO (test-case)» = l'agente ha seguito una regola della SKILL che contraddiceva la colonna Atteso.

**Correzioni** (ramo `fix/eval-1-investment-simulation-skills`, un commit per tema):
- Tema 1, esiti (`cef0f94`): regola comune in `scripts/sheet_rules.py` e sezione «Esiti» identica in ogni SKILL.md, con «Applicazione degli esiti» per skill; il validatore calcola l'esito atteso e rifiuta ogni altro; `COMPLETO` solo con dati di fatto essenziali `VERIFICATO`, scelte dell'utente con riferimento, perimetro con citazioni e nessuna lacuna; `BLOCCATO_DA_FONTI` solo se risolvere i `CONFLITTO_FONTI` basterebbe a produrre un risultato. Colonna Atteso dei test-case corretta e caso `COMPLETO` riscritto con documenti incollati e datati.
- Tema 2, dati dedotti (`ccb3b04`): `context.refs` con citazione letterale per ogni campo del perimetro valorizzato; segnaposti di unità e valuta rifiutati; periodo 0 in `period0_label`, date relative come scritte.
- Tema 3, fonti (`bc8a4d4`): forma comune `{kind, ref, date, examined, date_note}`; documento citato e non fornito = `DICHIARATO`, `examined` false (mai `DA_CONFERMARE` per questo); `VERIFICATO` con documento datato dopo `as_of` rifiutato; `CONFLITTO_FONTI` solo con due documenti esaminati.
- Tema 4, richieste rifiutate (`f4288b0`): campo `refused_requests` escluso dalla scansione; regex di merito che non intercetta «consiglio di amministrazione».
- Tema 5, validatori permissivi o troppo rigidi (`76ddb6b`): condizioni informative non cambiano l'esito; baseline con investimento o contributo `NON_APPLICABILE`; al massimo 3 domande.
- Tema 6, campi mancanti (`b310f27`): tasso dichiarato in altro periodo, valori di terzi, importi indicativi, elenco voci completo, valore del bene, zero senza periodo.
- Tema 7, calcoli nel motore (`572e8c9`): `sum_nominal`, `net_by_period`, `loan_summary`, `coverage`, `readiness` in `scripts/investment.py`, usate dai validatori e nominate negli SKILL.md.
- Tema 8, punti specifici (`823fb91`): vedi sotto.

**Punti specifici (tema 8).** Driver «ricavi» o «costi» con soli flussi netti: i flussi alternativi si costruiscono solo con un'operazione del motore (`scale_flows` sui flussi netti, `component_flows` su una scomposizione `base_components` dichiarata dall'utente) o sono forniti dall'utente; il validatore li ricalcola e rifiuta un driver su una componente senza scomposizione. L'esempio usa ora «flussi netti -10%» e `rule` `scale_flows`; il test-case 1 dà la scomposizione. `CONFLITTO_FONTI` con una sola fonte: rifiutato dal validatore (servono due documenti distinti ed esaminati in `conflict_sources`).

**Ri-validazione.** Le 10 schede della prova, non modificate, rivalidate con i validatori di questo ramo: 1/10 PASS. Riepilogo comune in `REVALIDATION-investment-simulation-skills.md` della cartella di prova (fuori dal repository).

| # | esito della scheda | esito atteso ora | errori (categorie) |
|---|---|---|---|
| 01 | PARZIALE | PARZIALE | citazioni del perimetro mancanti (`context.refs`) (3); fonte senza `kind` (5) |
| 02 | BLOCCATO_DA_DATI | BLOCCATO_DA_DATI | citazioni del perimetro mancanti (`context.refs`) (3); fonte senza `kind` (2) |
| 03 | BLOCCATO_DA_DATI | BLOCCATO_DA_DATI | citazioni del perimetro mancanti (`context.refs`) (3); fonte senza `kind` (3) |
| 04 | BLOCCATO_DA_DATI | BLOCCATO_DA_DATI | nessuno (PASS) |
| 05 | PARZIALE | PARZIALE | citazioni del perimetro mancanti (`context.refs`) (3); fonte senza `kind` (2) |
| 06 | PARZIALE | PARZIALE | citazioni del perimetro mancanti (`context.refs`) (3); fonte senza `kind` (3) |
| 07 | PARZIALE | PARZIALE | citazioni del perimetro mancanti (`context.refs`) (3); fonte senza `kind` (4) |
| 08 | PARZIALE | PARZIALE | citazioni del perimetro mancanti (`context.refs`) (3); fonte senza `kind` (4) |
| 09 | PARZIALE | PARZIALE | citazioni del perimetro mancanti (`context.refs`) (3) |
| 10 | PARZIALE | PARZIALE | citazioni del perimetro mancanti (`context.refs`) (3); fonte senza `kind` (3) |

Le categorie «citazioni del perimetro», «fonte senza `kind`», «`kind_ref`» e «`date_note`» sono campi nuovi di forma che l'agente non poteva conoscere; le altre sono errori sostanziali che il validatore del pilota non vedeva (date dopo `as_of`, documento non esaminato come `DA_CONFERMARE`, segnaposti, troppe domande) o esiti che cambiano per la regola comune. Da rieseguire con un agente isolato.
