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
2. **Flussi base e tasso.** Servono i flussi base incrementali dal periodo 0 all'orizzonte (`orizzonte + 1` valori) e il tasso di sconto, frazione **per lo stesso periodo** dei flussi, fornito o approvato dall'utente: non sceglierlo né convertirlo da annuale a periodale. Senza flussi base o senza tasso la scheda resta `BLOCCATO_DA_DATI`, senza calcoli. Un dato ignoto è `null` con stato `MANCANTE`, mai un segnaposto né zero. Registrare se il tasso è nominale o reale solo se l'utente lo dice (altrimenti `null`).
3. **Driver e intervalli.** Per ogni variazione registrare il driver, la variazione e la motivazione fornita dall'utente. Non inventare intervalli: se mancano, chiederli. Modalità `singola_variabile` (una variabile per volta, le altre invariate e coerenti) oppure `congiunto` (scenario con più variazioni esplicite).
4. **Flussi alternativi.** Chiedere (o costruire solo con regole dichiarate dall'utente) i flussi di ogni alternativa, con lo stesso numero di periodi della base. Alternative con flussi ignoti: `values` null, stato `MANCANTE`, nessun risultato.
5. **Calcolo.** Usare il motore `scripts/investment.py` (operazione `sensitivity_npv`): VAN base, VAN di ogni alternativa e differenza rispetto alla base. Non calcolare a mano né in prosa; conservare i valori non arrotondati.
6. **Stati dei risultati.** Un risultato non ha stato migliore del più debole fra i dati da cui discende (flussi base, flussi alternativi, tasso): flussi `IPOTESI` danno risultati `IPOTESI`. I numeri verificano la matematica, non le fonti.
7. **Lettura.** Mostrare base, variazioni, VAN e differenze; segnalare dove il VAN cambia segno solo se emerge dai numeri. Analisi deterministica: nessuna probabilità, valore atteso, classifica o «scenario migliore» senza dati e metodo dichiarati. Una simulazione probabilistica è un'altra analisi, fuori da questa scheda.
8. **Validare** con `python3 scripts/validate_sensitivity.py <scheda.json>` (ricalcola con il motore) e riportare l'esito (`COMPLETO`, `PARZIALE`, `BLOCCATO_DA_DATI`, `BLOCCATO_DA_FONTI`) con il motivo. `COMPLETO` non è ammesso con perimetro, tasso nominale/reale o alternative incompleti.

## Output
Scheda come in [sensitivity-template.md](references/sensitivity-template.md), con esempio sintetico in [example-sensitivity.json](references/example-sensitivity.json). Usare il [contratto comune](../references/calculation-contract.md) e il motore Python `scripts/investment.py` dalla radice del repository. Restituire input, formula, risultato, unità, periodo, fonte e limiti. Casi di prova: [test-cases.md](references/test-cases.md).

## Guardrail
Non inventare flussi, tassi, intervalli o fonti per completare un risultato. Non elevare stati per inferenza: `VERIFICATO` solo con fonte esaminata e datata, `DICHIARATO` con riferimento alla fonte. Separare output finanziario da analisi socioeconomica e da regole specifiche del bando. Nessun invio, acquisto o impegno esterno. Esiti: COMPLETO, PARZIALE, BLOCCATO_DA_DATI, BLOCCATO_DA_FONTI. Una simulazione non garantisce rendimento o finanziamento.
