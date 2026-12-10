---
name: investment-cost-analyzer
description: Analizza CAPEX, OPEX e costo totale su orizzonte comune con una scheda di voci di costo ricalcolabile e validabile.
---

# investment-cost-analyzer

## Scopo e perimetro
Analizza CAPEX, OPEX e costo totale nominale su orizzonte comune, con una scheda di voci di costo (importo, valuta, periodo, fonte, stato). La metodologia è indipendente dal programma di finanziamento. Non certifica ammissibilità, merito creditizio o rendimento: una simulazione non garantisce rendimento né finanziamento, e la scheda non è un parere né una consulenza legale o finanziaria. Il TCO attualizzato non fa parte della scheda: richiede un tasso fornito o approvato dall'utente e l'operazione `tco` del motore (`scripts/investment.py`), in un passo separato.

## Input
Identificativo scenario, fonte e data dei dati, valuta, unità del periodo, orizzonte, prospettiva, baseline e voci di costo. Chiedere solo i dati necessari; distinguere MANCANTE da zero. Stati ammessi (dal [vocabolario comune](https://github.com/aigconsulting/skills-core/blob/main/status-vocabulary.md), versione 0.4.0) per i dati: `VERIFICATO`, `DICHIARATO`, `DA_CONFERMARE`, `NON_VERIFICABILE`, `CONFLITTO_FONTI`, `IPOTESI`, `PROPOSTA`, `DECISIONE_APPROVATA`, `MANCANTE`, `NON_APPLICABILE`. Esiti ammessi: `COMPLETO`, `PARZIALE`, `BLOCCATO_DA_DATI`, `BLOCCATO_DA_FONTI`.

## Procedura
1. **Perimetro.** `scenario_id`: quello dell'utente, altrimenti lo assegna l'agente nella forma `COST-NN` e lo dice nella risposta. Registrare valuta (`null` se l'utente non la dice: mai «EUR» per abitudine), unità del periodo (`anno`, `semestre`, `trimestre`, `mese`), orizzonte, prospettiva e baseline. Dichiarare imposte (compresa l'IVA), inflazione, costi già sostenuti (sunk) e valore residuo: inclusi, esclusi o `null` se ignoti.
2. **Elenco delle voci.** Una riga per importo e per periodo: un costo ricorrente si registra con una voce per ogni periodo. Categorie: `acquisto`, `installazione`, `formazione`, `manutenzione`, `energia`, `sostituzione`, `dismissione`, `altro`. Ogni voce è `capex` o `opex` (`null` con stato `DA_CONFERMARE` se non determinabile: la voce non entra nei subtotali). L'ammortamento non è una voce di costo: si ha già l'acquisto e il validatore rifiuta la categoria `ammortamento` (doppio conteggio).
3. **Trattamento.** `incrementale` (conta nel totale), `sunk_cost` (già sostenuto, registrato ma escluso) oppure `iva_recuperabile` (esclusa). Se l'utente non lo dice, `null` e la voce non si somma finché non lo conferma. I rimborsi e i contributi non sono costi di questa scheda (importi sempre >= 0): se servono, sono flussi dichiarati per un'altra analisi.
4. **Importi ignoti.** Importo non dato: `amount` `null`, stato `MANCANTE`, mai 0 né un segnaposto («n.d.», «non indicato», «da definire», «TBD», «ignoto», «-»: il validatore li rifiuta). Zero solo se l'utente lo dichiara espressamente (stato `DICHIARATO` con riferimento) o se un documento esaminato lo riporta. Una voce che non esiste per lo scenario (per esempio nessuna dismissione) è `NON_APPLICABILE` con importo `null`, non vale zero e non rende il totale parziale. Valuta della voce ignota: `null`, la voce non si somma. Nessuna conversione di valuta: voci in valute diverse non si sommano.
5. **Fonti e stati.** Chiedere la fonte di ogni importo. Importo scritto dall'utente in chat: `DICHIARATO`, `source` `{kind: «messaggio_utente», ref: «messaggio dell'utente del <data>», date, examined: false}`; mai `VERIFICATO`. `VERIFICATO` solo con documento esaminato e datato (`kind` `documento`, `examined` true, `date`). Documento citato ma non fornito o non aperto: importo `DICHIARATO` (se l'utente lo riporta) con `kind` `documento`, `examined` false; si chiede il documento. Stime o prove dell'utente: `IPOTESI`, senza fonte. Due documenti distinti con importi diversi per la stessa voce: `CONFLITTO_FONTI`, `amount` `null`, entrambe le fonti in `conflict_sources` (almeno due documenti distinti); non si sceglie né si media, si chiede quale prevale.
6. **Totali.** Si sommano solo le voci con importo noto, valuta nota, tipo `capex`/`opex` e trattamento `incrementale`: CAPEX, OPEX e totale nominale. Una voce `MANCANTE` o non sommata rende il totale **parziale** (`partial` true) e va elencata in `missing_ids` o `not_summed_ids`; un totale parziale non supera `DA_CONFERMARE` e non è mai presentato come costo totale completo. Per i calcoli seguenti conservare i valori non arrotondati.
7. **Stati dei risultati.** Un totale non ha stato migliore del più debole fra le voci da cui discende. I numeri verificano la matematica, non le fonti.
8. **Validare** dalla **radice del repository** (non dalla cartella della skill) con `python3 scripts/validate_cost_analysis.py investment-cost-analyzer/references/example-cost.json`, sostituendo il file con la scheda da controllare; riportare l'esito con il motivo (sezione Esiti).

## Esiti
- `BLOCCATO_DA_DATI`: nessuna voce sommabile (nessuna voce con importo, valuta, tipo e trattamento incrementale noti): `results` `null`, nessun totale.
- `BLOCCATO_DA_FONTI`: serve un documento non fornito o non esaminabile, oppure fonti in conflitto o non verificabili, e senza di esso non si può procedere; il validatore lo ammette solo con una voce `CONFLITTO_FONTI` o `NON_VERIFICABILE` o un documento citato e non esaminato; `results` `null`.
- `PARZIALE`: esistono voci sommabili e i totali sono calcolati, con lacune dichiarate (voci `MANCANTE` o non sommate, perimetro incompleto, voci tutte `IPOTESI`). Per `PARZIALE` e per i bloccati `outcome_reason` è obbligatorio.
- `COMPLETO` solo se il validatore lo ammette: tutte le seguenti condizioni insieme. Nessuna voce `MANCANTE`, `DA_CONFERMARE`, `CONFLITTO_FONTI` o `NON_VERIFICABILE` (le `NON_APPLICABILE` sono ammesse); tutte le voci sommate con un periodo; nessun documento citato e non esaminato; voci non tutte `IPOTESI`; perimetro completo (`currency`, `period_unit`, `horizon_periods`, `perspective`, `baseline` e le quattro dichiarazioni imposte, inflazione, costi sunk e residuo non `null`); totale non parziale; `limits` non vuoto.

## Output
Scheda come in [cost-template.md](references/cost-template.md), con esempio sintetico in [example-cost.json](references/example-cost.json) (esito `PARZIALE`: importi `IPOTESI` e una voce `MANCANTE`). Contratto comune: [calculation-contract.md](../references/calculation-contract.md). Percorsi dalla radice del repository: motore `scripts/investment.py` (operazione `tco` per l'attualizzato, fuori dalla scheda), validatore `scripts/validate_cost_analysis.py`, test `tests/`. Casi di prova: [test-cases.md](references/test-cases.md).

Chiavi essenziali della scheda JSON:
- `context`: `scenario_id`, `currency`, `period_unit`, `horizon_periods`, `perspective`, `baseline`, `as_of` (data ISO) e `declarations` con `taxes`, `inflation`, `sunk_costs`, `residual` (testo oppure `null` se ignoto).
- `analysis_type` (sempre `scheda_costi`), `outcome`, `outcome_reason`, `limits` (elenco non vuoto).
- `items`: elenco di voci con `id` (univoco), `description`, `category`, `kind` (`capex`/`opex`/`null`), `amount` (numero >= 0 o `null`), `currency`, `period` (intero >= 0, 0 = oggi, o `null`), `treatment` (`incrementale`/`sunk_cost`/`iva_recuperabile`/`null`), `status`, `source`, `note` (testo o `null`), e `conflict_sources` solo per `CONFLITTO_FONTI`.
- `source`: `null` oppure `{kind, ref, date, examined}` con `kind` `documento` o `messaggio_utente`.
- `results` (`null` se bloccata): `capex_total`, `opex_total`, `total`, ciascuno `{value, status}` (`value` `null` con stato `MANCANTE` se nessuna voce di quel tipo è sommata, mai 0), più `summed_ids`, `missing_ids`, `not_summed_ids` e `partial`.

Restituire input, formula (somma dei soli importi noti), risultato, unità, periodo, fonte e limiti.

## Guardrail
Non inventare importi, valute, periodi o fonti per completare un totale. Non elevare stati per inferenza: `VERIFICATO` solo con fonte esaminata e datata, `DICHIARATO` con riferimento alla fonte. Separare output finanziario da analisi socioeconomica e da regole specifiche del bando; dove servono fonti ufficiali (per esempio il regime IVA o le regole di un bando) indicare la categoria di fonte da consultare, non numeri. Nessun parere, garanzia o consulenza. Nessun invio, acquisto o impegno esterno. Una simulazione non garantisce rendimento o finanziamento.
