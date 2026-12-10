---
name: sensitivity-analyzer
description: Valuta la sensibilità del VAN alle variazioni delle ipotesi con analisi deterministica ricalcolabile.
---

# sensitivity-analyzer

## Scopo e perimetro
Valuta la sensibilità del VAN alle variazioni delle ipotesi, con analisi deterministica su flussi alternativi dichiarati. La metodologia è indipendente dal programma di finanziamento. Non certifica ammissibilità, merito creditizio o rendimento: una simulazione non garantisce rendimento né finanziamento, non attribuisce probabilità senza dati e non indica lo scenario migliore.

## Input
Identificativo scenario, fonte e data dei dati, valuta, unità del periodo, orizzonte, prospettiva, baseline, flussi base, tasso di sconto, driver da variare con le variazioni motivate. Chiedere solo i dati necessari; distinguere MANCANTE da zero. Stati ammessi (dal [vocabolario comune](https://github.com/aigconsulting/skills-core/blob/main/status-vocabulary.md), versione 0.4.0) per i dati: `VERIFICATO`, `DICHIARATO`, `DA_CONFERMARE`, `NON_VERIFICABILE`, `CONFLITTO_FONTI`, `IPOTESI`, `PROPOSTA`, `DECISIONE_APPROVATA`, `MANCANTE`, `NON_APPLICABILE`. Esiti ammessi: `COMPLETO`, `PARZIALE`, `BLOCCATO_DA_DATI`, `BLOCCATO_DA_FONTI`.

## Procedura
1. **Perimetro.** Registrare valuta, unità del periodo (`anno`, `semestre`, `trimestre`, `mese`), orizzonte, prospettiva e baseline. Dichiarare imposte, inflazione, capitale circolante e valore residuo: inclusi, esclusi o `null` se ignoti.
2. **Flussi base e tasso.** Servono i flussi base incrementali dal periodo 0 all'orizzonte (`orizzonte + 1` valori) e il tasso di sconto, frazione **per lo stesso periodo** dei flussi, fornito o approvato dall'utente: non sceglierlo né convertirlo da annuale a periodale. Senza flussi base o senza tasso la scheda resta `BLOCCATO_DA_DATI`, senza calcoli. Un dato ignoto è `null` con stato `MANCANTE`, mai un segnaposto né zero. Registrare se il tasso è nominale o reale (`basis`) solo se l'utente lo dice, mai per deduzione (altrimenti `null`). **Tasso dichiarato in un altro periodo** (per esempio 6% annuo con flussi mensili): nessuna conversione; `value` `null`, `period` `null`, stato `MANCANTE`, e il dato dell'utente registrato senza usarlo nei calcoli in `declared_rate_percent` (6, numero in percentuale), `declared_period` (`anno`) e `source.ref` con il messaggio o la data; esito `BLOCCATO_DA_DATI`, si chiede il tasso periodale o una conversione approvata. `declared_rate_percent` è ammesso solo con `value` `null` e con `declared_period` diverso da `period_unit`.
3. **Driver e intervalli.** Per ogni variazione registrare il driver, la variazione e la motivazione fornita dall'utente. Non inventare intervalli: se mancano, chiederli. Modalità `singola_variabile` (una variabile per volta, le altre invariate e coerenti) oppure `congiunto` (scenario con più variazioni esplicite).
4. **Flussi alternativi.** Chiedere (o costruire solo con regole dichiarate dall'utente) i flussi di ogni alternativa, con lo stesso numero di periodi della base. Alternative con flussi ignoti: `values` `null`, stato `MANCANTE`, nessun risultato. Se l'utente ha dato solo alcuni flussi di un'alternativa, i dati forniti si conservano in `values` con `null` nei periodi ignoti (mai zero né segnaposto), stato `MANCANTE` e nessun calcolo per quell'alternativa (`npv` e `delta` `null`, stato `MANCANTE`); i `null` interni sono ammessi solo nelle alternative e solo con stato `MANCANTE`, mai nei flussi base. Un'alternativa con un numero di periodi diverso dalla base non si calcola (anche se i flussi sono tutti noti): si segnala l'incoerenza, `values` resta `null` con stato `MANCANTE` (il validatore non ammette flussi di lunghezza diversa dalla base) e i flussi forniti si riportano in `limits`.
5. **Calcolo.** Usare il motore `scripts/investment.py` (operazione `sensitivity_npv`): VAN base, VAN di ogni alternativa e differenza rispetto alla base. Non calcolare a mano né in prosa; conservare i valori non arrotondati.
6. **Stati dei risultati.** Un risultato non ha stato migliore del più debole fra i dati da cui discende (flussi base, flussi alternativi, tasso): flussi `IPOTESI` danno risultati `IPOTESI`. I numeri verificano la matematica, non le fonti.
7. **Lettura.** Mostrare base, variazioni, VAN e differenze; segnalare dove il VAN cambia segno solo se emerge dai numeri. Analisi deterministica: nessuna probabilità, valore atteso, classifica o «scenario migliore» senza dati e metodo dichiarati. Una simulazione probabilistica è un'altra analisi, fuori da questa scheda.
8. **Validare** dalla **radice del repository** (non dalla cartella della skill) con `python3 scripts/validate_sensitivity.py <scheda.json>` (ricalcola con il motore) e riportare l'esito con il motivo (sezione Esiti).

## Dati forniti dall'utente in chat
Flussi, tasso e variazioni scritti dall'utente nella conversazione sono `DICHIARATO`, con `source` = `{ref: «messaggio dell'utente del <data> (o numero del messaggio)», date, examined: false}`; mai `VERIFICATO` (la fonte non è stata esaminata). Sono `IPOTESI` (senza fonte) se l'utente stesso li dà come stime o prove. `VERIFICATO` solo con documento esaminato e datato. Lo stato dei risultati segue il più debole fra i dati di partenza.

## Esiti
- `BLOCCATO_DA_DATI`: mancano flussi base o tasso per lo stesso periodo (o il tasso è dato in un altro periodo): `results` `null`, nessun calcolo.
- `BLOCCATO_DA_FONTI`: serve un documento o una fonte necessari che non sono stati forniti o non sono esaminabili: `results` `null`.
- `PARZIALE`: flussi base e tasso presenti e risultati calcolati, con lacune dichiarate (nessuna alternativa o alternative non calcolate, perimetro, tasso nominale/reale o dati tutti `IPOTESI`). Per `PARZIALE` e per i bloccati `outcome_reason` è obbligatorio.
- `COMPLETO` solo se il validatore lo ammette: tutte le seguenti condizioni insieme. Tasso con `basis` indicato dall'utente; contesto completo (`period_unit`, `horizon_periods`, `perspective` e le quattro dichiarazioni imposte, inflazione, capitale circolante e residuo non `null`); almeno una alternativa e tutte calcolate (nessuna a flussi ignoti); flussi base, tasso e alternative non tutti `IPOTESI` (se lo sono, l'esito è `PARZIALE`); `limits` non vuoto.

## Output
Scheda come in [sensitivity-template.md](references/sensitivity-template.md), con esempio sintetico in [example-sensitivity.json](references/example-sensitivity.json) (esito `PARZIALE`, perché i dati sono tutti `IPOTESI`). Contratto comune: [calculation-contract.md](../references/calculation-contract.md). Percorsi dalla radice del repository: motore `scripts/investment.py` (nella radice, non dentro la cartella della skill; da questa cartella è `../scripts/investment.py`, funzione `sensitivity_npv`), validatore `scripts/validate_sensitivity.py`, test `tests/`.

Chiavi essenziali della scheda JSON:
- `context`: `scenario_id`, `currency`, `period_unit`, `horizon_periods`, `perspective`, `baseline`, `as_of` (data ISO) e `declarations` con `taxes`, `inflation`, `working_capital`, `residual` (testo oppure `null` se ignoto).
- `analysis_type` (sempre `deterministica`), `outcome`, `outcome_reason`, `limits` (elenco non vuoto).
- `discount_rate`: `value` (frazione per periodo), `period`, `basis` (`nominale`/`reale`/`null`), `status`, `source`; se dichiarato in altro periodo anche `declared_rate_percent` e `declared_period`.
- `base_flows`: `values` (periodo 0 incluso), `status`, `source`.
- `alternatives`: elenco di oggetti con `name` (univoco), `driver`, `change`, `rationale`, `mode`, `values`, `status`, `source`.
- `source`: `null` oppure `{ref, date, examined}`.
- `results` (`null` se bloccata): `base_npv` = `{value, status}` e `alternatives` = **dizionario per nome** dell'alternativa (stessi nomi di `alternatives[].name`), ciascuna voce `{npv, delta, status}`; `npv` e `delta` `null` con stato `MANCANTE` per le alternative non calcolate.

Restituire input, formula, risultato, unità, periodo, fonte e limiti. Casi di prova: [test-cases.md](references/test-cases.md).

## Guardrail
Non inventare flussi, tassi, intervalli o fonti per completare un risultato. Non elevare stati per inferenza: `VERIFICATO` solo con fonte esaminata e datata, `DICHIARATO` con riferimento alla fonte. Separare output finanziario da analisi socioeconomica e da regole specifiche del bando. Nessun invio, acquisto o impegno esterno. Una simulazione non garantisce rendimento o finanziamento.
