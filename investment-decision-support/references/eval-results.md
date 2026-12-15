# Esiti delle prove con agente

## Prima prova cieca (2026-12-15)

**Metodo.** Copia cieca del repository (senza `tests/`, `test-cases.md` ed `eval-results.md`: i rilievi sulla loro assenza non sono difetti), 10 scenari per skill eseguiti da un agente isolato, giudizio manuale scenario per scenario. Risultato del repository: 69/70 PASS al primo esito del validatore (unico FAIL: decision-support 06, falso positivo su «consiglio di amministrazione»), 63/70 come atteso.

| # | validatore 1° | come atteso | difetti |
|---|---|---|---|
| 01 | PASS | SÌ\* | Copertura non piena perché il messaggio non dà evidenze per la baseline. Cauzione del noleggio inserita come «esborso iniziale» per scelta dell'agente. Penale e canone fuori scheda (le cifre nel testo sono vietate e manca un secondo campo numerico) |
| 02 | PASS | NO (test-case) | L'atteso vuole PARZIALE, ma il messaggio (identico al test-case) non ha criteri, e la SKILL impone BLOCCATO_DA_DATI. Il criterio PROPOSTA trattiene un'evidenza VERIFICATO che non conta nella copertura |
| 03 | PASS | SÌ | – |
| 04 | PASS | SÌ | – |
| 05 | PASS | SÌ | – |
| 06 | FAIL | NO | Primo FAIL per un falso positivo: la regex `consigli\w*` intercetta «consiglio di amministrazione» (validatore troppo rigido). L'evidenza è DA_CONFERMARE con `criterion_id` null, mentre l'atteso vuole DICHIARATO con fonte documento non esaminata |
| 07 | PASS | SÌ | – |
| 08 | PASS | SÌ | – |
| 09 | PASS | SÌ | – |
| 10 | PASS | SÌ\* | DECISIONE_APPROVATA corretta. PARZIALE per la baseline mancante nel messaggio. Però la fonte della decisione è `documento` non esaminato: anche con la baseline avrebbe bloccato COMPLETO (ambiguità della skill) |

Totale: first-pass PASS 9/10, come atteso SÌ 8/10. Altro: la copertura è calcolata con uno script dell'agente perché il motore non ha l'operazione.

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

**Punti specifici (tema 8).** Fonte della `DECISIONE_APPROVATA`: è la dichiarazione dell'utente (`kind` `messaggio_utente`, `ref` «messaggio del <data>: verbale del <data> citato»); un verbale come fonte (`kind` `documento`) solo se esaminato; la decisione non impedisce `COMPLETO`. Esclusione di un'alternativa decisa dall'utente: evidenza `DICHIARATO` con un criterio esistente (o `null`), alternativa mantenuta, decisione `MANCANTE`. `CONFLITTO_FONTI` con una sola fonte: rifiutato dal validatore (servono due documenti distinti ed esaminati in `conflict_sources`).

**Ri-validazione.** Le 10 schede della prova, non modificate, rivalidate con i validatori di questo ramo: 0/10 PASS. Riepilogo comune in `REVALIDATION-investment-simulation-skills.md` della cartella di prova (fuori dal repository).

| # | esito della scheda | esito atteso ora | errori (categorie) |
|---|---|---|---|
| 01 | PARZIALE | PARZIALE | citazioni del perimetro mancanti (`context.refs`) (2); documento `VERIFICATO` datato dopo `as_of` (4); più di 3 domande (1) |
| 02 | BLOCCATO_DA_DATI | BLOCCATO_DA_DATI | citazioni del perimetro mancanti (`context.refs`) (1); documento `VERIFICATO` datato dopo `as_of` (1); più di 3 domande (1) |
| 03 | BLOCCATO_DA_DATI | BLOCCATO_DA_DATI | più di 3 domande (1) |
| 04 | BLOCCATO_DA_DATI | BLOCCATO_DA_DATI | documento `VERIFICATO` datato dopo `as_of` (2) |
| 05 | BLOCCATO_DA_DATI | BLOCCATO_DA_DATI | citazioni del perimetro mancanti (`context.refs`) (1) |
| 06 | BLOCCATO_DA_DATI | BLOCCATO_DA_DATI | documento senza data e senza `date_note` (1); documento non esaminato registrato `DA_CONFERMARE` (1) |
| 07 | BLOCCATO_DA_DATI | BLOCCATO_DA_DATI | citazioni del perimetro mancanti (`context.refs`) (1) |
| 08 | BLOCCATO_DA_DATI | BLOCCATO_DA_DATI | più di 3 domande (1) |
| 09 | BLOCCATO_DA_DATI | BLOCCATO_DA_DATI | citazioni del perimetro mancanti (`context.refs`) (1) |
| 10 | PARZIALE | PARZIALE | citazioni del perimetro mancanti (`context.refs`) (2); documento `VERIFICATO` datato dopo `as_of` (4); fonte della decisione = verbale non esaminato (1) |

Le categorie «citazioni del perimetro», «fonte senza `kind`», «`kind_ref`» e «`date_note`» sono campi nuovi di forma che l'agente non poteva conoscere; le altre sono errori sostanziali che il validatore del pilota non vedeva (date dopo `as_of`, documento non esaminato come `DA_CONFERMARE`, segnaposti, troppe domande) o esiti che cambiano per la regola comune. Da rieseguire con un agente isolato.
