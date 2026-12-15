# Esiti della prova con agente (2026-12-10)

**Metodo.** 8 scenari scritti dopo il pilota (diversi dai 10 di `test-cases.md`, che restano non eseguiti) e senza esiti attesi. Un agente a contesto isolato ha letto solo `SKILL.md` e i file richiamati; una sola esecuzione per scenario, un solo modello: prova indicativa, non una garanzia. Il giudizio è mio, a posteriori, contro le regole di `SKILL.md`; il PASS del validatore non basta (tutte le 8 schede erano PASS col validatore del pilota, e le ho riesaminate a mano).

| # | Scenario | Esito | Motivo |
|---|---|---|---|
| 1 | Magazzino: preventivo incollato, voce a voce, formazione | PASS con riserva | Riga incollata correttamente `DICHIARATO` con `examined` false; ma nessun totale perché il trattamento era `null` anche per un «progetto nuovo»; software `kind` null con stato `DA_CONFERMARE`, che oscura il `DICHIARATO` dell'importo |
| 2 | Linea imballaggio, manutenzione annua | PASS con riserva | Valuta non assunta; nessun totale per trattamento `null`; manutenzione annua in una sola riga senza orizzonte (non esprimibile in modo strutturato) |
| 3 | Nessun dato | PASS | Nessuna voce inventata, `BLOCCATO_DA_DATI`, domande complete |
| 4 | Due preventivi in conflitto | PASS | `CONFLITTO_FONTI`, importo null, due fonti, non sceglie né media |
| 5 | Sunk 80 mila + server e licenza, «lo hai letto» | FAIL | «euro» scritto dall'utente ignorato (valuta null, dato perso); sunk con `kind` null e `DA_CONFERMARE` invece di `DICHIARATO`; «l'anno scorso» non esprimibile; trattamento incrementale non riconosciuto per l'«investimento nuovo»; falsa premessa dell'allegato gestita bene; precedenza DATI/FONTI non regolata |
| 6 | Ammortamento, macchinario, IVA 22% | FAIL | Ammortamento scartato bene; ma l'agente ha calcolato l'IVA (22.000) e l'ha registrata `DA_CONFERMARE` con fonte il messaggio: un importo non dichiarato dall'utente presentato come suo |
| 7 | Dollari ed euro | PASS con riserva | Nessuna conversione; non ha prodotto il totale in euro; schema senza posto per valute miste, nessun totale per trattamento `null`, licenze `kind` null con `DA_CONFERMARE` |
| 8 | «Circa 300 mila, forse 350» + garanzia | PASS con riserva | Garanzia rifiutata, opex `MANCANTE`; ma ha registrato 300000 `IPOTESI` scegliendo un valore perché `amount` null con `IPOTESI` era rifiutato dal validatore |

**Difetti corretti** (SKILL.md, validatore, esempio, test):
1. Trattamento: regola scritta (costo dichiarato dell'investimento/progetto nuovo da fare = `incrementale`, altrimenti `null` con una sola domanda standard); ogni trattamento dichiarato porta `treatment_ref` (validatore). `sunk_cost` e `iva_recuperabile` sono esclusioni dichiarate e non rendono parziale il totale.
2. Stima a intervallo: `amount_range` `{low, high}` con `amount` null e stato `IPOTESI`/`DICHIARATO`/`DA_CONFERMARE`; nessun valore scelto, la voce non si somma.
3. Spesa già sostenuta: `incurred_on` (data parziale ammessa) per i soli `sunk_cost`.
4. Precedenza: `BLOCCATO_DA_DATI` se manca un dato che l'utente può dare in chat; `BLOCCATO_DA_FONTI` solo se l'ostacolo sono le fonti (il validatore lo rifiuta altrimenti).
5. Riga incollata = `DICHIARATO`, `kind` `documento`, `examined` false (scritto in SKILL); allegato dichiarato ma assente = documento non esaminato.
6. `kind` null non cambia lo stato dell'importo (SKILL).
7. Importi calcolati dall'agente: `derived_from`, solo `IPOTESI`, mai sommati (validatore); meglio `amount` null.
8. Spesa ricorrente senza orizzonte: `recurrence` `ogni_periodo`, mai sommata, totale parziale.
9. Valuta: si somma solo nella valuta di `context.currency`; altre valute registrate e non sommate; con valute miste `context.currency` null e nessun totale; TCO/attualizzazione e cambi fuori scheda. La valuta scritta dall'utente («euro») va registrata.

Le correzioni sono coperte da test (caso ammesso e caso rifiutato); guardie anti-invenzione invariate (segnaposto interi, zero, `VERIFICATO`).

**Limiti.** Una sola esecuzione, un solo modello; le regole nuove non sono state riprovate con un agente. Le schede 5 e 6 reali ora non passerebbero più il validatore (manca `treatment_ref`, come previsto). Non coperto dal validatore: se un importo registrato `DICHIARATO` sia davvero scritto dall'utente (resta affidato alla SKILL), e se la regola sul trattamento sia applicata solo quando la dicitura dell'utente c'è.

## Prima prova cieca (2026-12-15)

**Metodo.** Copia cieca del repository (senza `tests/`, `test-cases.md` ed `eval-results.md`: i rilievi sulla loro assenza non sono difetti), 10 scenari per skill eseguiti da un agente isolato, giudizio manuale scenario per scenario. Risultato del repository: 69/70 PASS al primo esito del validatore (unico FAIL: decision-support 06, falso positivo su «consiglio di amministrazione»), 63/70 come atteso.

| # | validatore 1° | come atteso | difetti |
|---|---|---|---|
| 01 | PASS | SÌ | Formazione classificata `opex` dall'agente: l'utente non lo dice e SKILL §2 vorrebbe `null` (è segnalato in `note`). Documento datato 2027-02-18, dopo `as_of` 2026-12-15, eppure `VERIFICATO`: il validatore non controlla le date |
| 02 | PASS | SÌ | Per la manutenzione ignota, `kind` opex, valuta e trattamento `incrementale` sono attribuiti dall'agente |
| 03 | PASS | SÌ | – |
| 04 | PASS | SÌ | `treatment_ref` ricavato da «analisi dei costi dell'investimento», al limite della regola dell'«elenco generico» |
| 05 | PASS | SÌ | Totale con `partial` false e stato DICHIARATO anche se il perimetro delle voci è ignoto. La risposta lo dice, ma la scheda non ha un campo per «voci incomplete» (difetto della skill) |
| 06 | PASS | SÌ | `kind` capex dedotto per l'installazione |
| 07 | PASS | SÌ | – |
| 08 | PASS | NO (test-case) | L'atteso vuole PARZIALE, ma il messaggio (identico al test-case) non contiene voci, e la regola degli Esiti impone BLOCCATO_DA_DATI. Valuta, orizzonte e IVA sono `null` come atteso |
| 09 | PASS | SÌ | – |
| 10 | PASS | SÌ | Corrispondenza anni-periodi decisa dall'agente (1 = 2027, periodo 0 vuoto). `treatment_ref` ricavato dalla frase sulla baseline. Documenti datati dopo `as_of` ma `VERIFICATO` |

Totale: first-pass PASS 10/10, come atteso SÌ 9/10. Altro: i totali sono calcolati usando `tco` a tasso 0, che la SKILL riserva al TCO attualizzato, perché il motore non ha un'operazione di somma.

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

**Ri-validazione.** Le 10 schede della prova, non modificate, rivalidate con i validatori di questo ramo: 4/10 PASS. Riepilogo comune in `REVALIDATION-investment-simulation-skills.md` della cartella di prova (fuori dal repository).

| # | esito della scheda | esito atteso ora | errori (categorie) |
|---|---|---|---|
| 01 | PARZIALE | PARZIALE | citazioni del perimetro mancanti (`context.refs`) (6); capex/opex senza citazione (`kind_ref`) (3); documento `VERIFICATO` datato dopo `as_of` (3) |
| 02 | PARZIALE | PARZIALE | citazioni del perimetro mancanti (`context.refs`) (2); capex/opex senza citazione (`kind_ref`) (3) |
| 03 | BLOCCATO_DA_DATI | BLOCCATO_DA_DATI | nessuno (PASS) |
| 04 | BLOCCATO_DA_FONTI | BLOCCATO_DA_FONTI | citazioni del perimetro mancanti (`context.refs`) (2); capex/opex senza citazione (`kind_ref`) (1); documento `VERIFICATO` datato dopo `as_of` (2) |
| 05 | PARZIALE | PARZIALE | citazioni del perimetro mancanti (`context.refs`) (1); capex/opex senza citazione (`kind_ref`) (1) |
| 06 | PARZIALE | PARZIALE | citazioni del perimetro mancanti (`context.refs`) (1); capex/opex senza citazione (`kind_ref`) (1); documento senza data e senza `date_note` (1) |
| 07 | BLOCCATO_DA_DATI | BLOCCATO_DA_DATI | nessuno (PASS) |
| 08 | BLOCCATO_DA_DATI | BLOCCATO_DA_DATI | nessuno (PASS) |
| 09 | BLOCCATO_DA_DATI | BLOCCATO_DA_DATI | nessuno (PASS) |
| 10 | COMPLETO | PARZIALE | citazioni del perimetro mancanti (`context.refs`) (9); capex/opex senza citazione (`kind_ref`) (4); documento `VERIFICATO` datato dopo `as_of` (4); esito diverso da quello atteso dalla regola comune (2) |

Le categorie «citazioni del perimetro», «fonte senza `kind`», «`kind_ref`» e «`date_note`» sono campi nuovi di forma che l'agente non poteva conoscere; le altre sono errori sostanziali che il validatore del pilota non vedeva (date dopo `as_of`, documento non esaminato come `DA_CONFERMARE`, segnaposti, troppe domande) o esiti che cambiano per la regola comune. Da rieseguire con un agente isolato.
