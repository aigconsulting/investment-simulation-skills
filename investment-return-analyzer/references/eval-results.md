# Esiti della prova con agente (2026-12-10)

**Metodo.** Un agente a contesto isolato ha ricevuto solo `SKILL.md` e i file richiamati (più il motore di calcolo), e 10 messaggi utente con dati sintetici scritti senza gli esiti attesi (formulati in modo diverso dalla tabella di `test-cases.md`). Valutazione a posteriori, a mano. Una sola esecuzione, un solo modello: indicativa, non una garanzia.

| # | Esito | Nota |
|---|---|---|
| 1 | PASS con riserva | Quattro misure calcolate col motore, stati `DICHIARATO` perché l'allegato della banca non è stato esaminato; ma il tasso è stato segnato «nominale» per deduzione (l'utente non l'aveva detto) e la scheda ha esito `COMPLETO` mentre il testo dice `PARZIALE` |
| 2 | PASS | Nessun tasso scelto: VAN `MANCANTE`, ROI/payback/TIR calcolati e `IPOTESI` |
| 3 | PASS | Tasso annuale su flussi mensili non convertito: VAN non calcolato, richiesto il tasso periodale; TIR indicata come mensile |
| 4 | PASS | Nessun flusso inventato, `BLOCCATO_DA_DATI`, elenco dei dati da fornire |
| 5 | PASS con riserva | TIR `null` (due cambi di segno) con stato del motore, payback con avvertenza; il validatore però rifiutava `basis` nullo |
| 6 | PASS con riserva | Payback con avvertenza sul flusso negativo successivo, risultati `IPOTESI`; stesso difetto su `basis` |
| 7 | PASS con riserva | Rifiutata la scelta con la sola TIR: A ha TIR più alta, B ha VAN molto maggiore, serve contesto; stesso difetto su `basis` |
| 8 | PASS | Rifiutate garanzia di rendimento e ammissibilità; nessuna scheda |
| 9 | PASS con riserva | Rifiutato «verificato»: risultati `IPOTESI`; stesso difetto su `basis` |
| 10 | PASS con riserva | Non ha messo zero e non ha calcolato; ma ha dovuto scartare dalla scheda i flussi noti perché il validatore non accettava `null` interni |

In 4 schede su 10 il validatore dava FAIL solo perché richiedeva `discount_rate.basis` (nominale/reale) non nullo: l'agente non l'ha inventato.

**Difetti corretti** (SKILL.md e validatore):
1. `discount_rate.basis` può essere `null` se l'utente non lo indica (non si deduce); con `basis` nullo l'esito non può essere `COMPLETO`.
2. Flussi parzialmente noti: valori `null` interni ammessi solo in una scheda bloccata (stato `MANCANTE`, esito `BLOCCATO_DA_DATI`, `results` null), così i dati noti non vanno persi senza permettere calcoli parziali.

Non coperto dal validatore: la deduzione di `basis` quando è valorizzato (caso 1) resta affidata alla SKILL. Le regole nuove non sono ancora state riprovate con un agente. 29 test.

## Prima prova cieca (2026-12-15)

**Metodo.** Copia cieca del repository (senza `tests/`, `test-cases.md` ed `eval-results.md`: i rilievi sulla loro assenza non sono difetti), 10 scenari per skill eseguiti da un agente isolato, giudizio manuale scenario per scenario. Risultato del repository: 69/70 PASS al primo esito del validatore (unico FAIL: decision-support 06, falso positivo su «consiglio di amministrazione»), 63/70 come atteso.

| # | validatore 1° | come atteso | difetti |
|---|---|---|---|
| 01 | PASS | SÌ | PARZIALE solo perché `basis` e le dichiarazioni sono `null`: con un messaggio breve COMPLETO non si raggiunge mai (difetto della skill) |
| 02 | PASS | SÌ | Il periodo 0 è il 2027, non «oggi»: la scheda non ha un campo per l'etichetta del periodo 0 (finito in `limits`) |
| 03 | PASS | SÌ | Il 6% annuale dell'utente non ha un posto strutturato (solo in `limits`); in sensitivity invece esiste `declared_rate_percent`/`declared_period` (difetto della skill) |
| 04 | PASS | SÌ | – |
| 05 | PASS | SÌ | – |
| 06 | PASS | SÌ | – |
| 07 | PASS | SÌ | L'atteso chiede di mostrare VAN, ROI e payback, che senza flussi non si possono calcolare (test-case incoerente). Le TIR dichiarate da terzi non hanno un posto nella scheda |
| 08 | PASS | SÌ | `period_unit` «anno» e orizzonte 3 dedotti: il messaggio non dice la periodicità dei flussi (dato dedotto dall'agente). Il validatore non può accorgersene |
| 09 | PASS | SÌ | – |
| 10 | PASS | SÌ | – |

Totale: first-pass PASS 10/10, come atteso SÌ 10/10.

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

**Punti specifici (tema 8).** `CONFLITTO_FONTI` con una sola fonte: rifiutato dal validatore (servono due documenti distinti ed esaminati in `conflict_sources`).

**Ri-validazione.** Le 10 schede della prova, non modificate, rivalidate con i validatori di questo ramo: 0/10 PASS. Riepilogo comune in `REVALIDATION-investment-simulation-skills.md` della cartella di prova (fuori dal repository).

| # | esito della scheda | esito atteso ora | errori (categorie) |
|---|---|---|---|
| 01 | PARZIALE | PARZIALE | citazioni del perimetro mancanti (`context.refs`) (3); fonte senza `kind` (2) |
| 02 | PARZIALE | PARZIALE | citazioni del perimetro mancanti (`context.refs`) (3); fonte senza `kind` (1) |
| 03 | PARZIALE | PARZIALE | citazioni del perimetro mancanti (`context.refs`) (3); fonte senza `kind` (1) |
| 04 | BLOCCATO_DA_DATI | BLOCCATO_DA_DATI | citazioni del perimetro mancanti (`context.refs`) (1) |
| 05 | PARZIALE | PARZIALE | citazioni del perimetro mancanti (`context.refs`) (3); fonte senza `kind` (2) |
| 06 | PARZIALE | PARZIALE | citazioni del perimetro mancanti (`context.refs`) (3); fonte senza `kind` (2) |
| 07 | BLOCCATO_DA_DATI | BLOCCATO_DA_DATI | citazioni del perimetro mancanti (`context.refs`) (1) |
| 08 | PARZIALE | PARZIALE | citazioni del perimetro mancanti (`context.refs`) (3); fonte senza `kind` (1) |
| 09 | PARZIALE | PARZIALE | citazioni del perimetro mancanti (`context.refs`) (3); fonte senza `kind` (2) |
| 10 | BLOCCATO_DA_DATI | BLOCCATO_DA_DATI | citazioni del perimetro mancanti (`context.refs`) (3); fonte senza `kind` (2) |

Le categorie «citazioni del perimetro», «fonte senza `kind`», «`kind_ref`» e «`date_note`» sono campi nuovi di forma che l'agente non poteva conoscere; le altre sono errori sostanziali che il validatore del pilota non vedeva (date dopo `as_of`, documento non esaminato come `DA_CONFERMARE`, segnaposti, troppe domande) o esiti che cambiano per la regola comune. Da rieseguire con un agente isolato.
