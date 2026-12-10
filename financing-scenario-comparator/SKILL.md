---
name: financing-scenario-comparator
description: Confronta autofinanziamento, credito, leasing e finanza agevolata.
---

# financing-scenario-comparator

## Scopo e perimetro
Confronta autofinanziamento, credito, leasing e finanza agevolata. La metodologia è indipendente dal programma di finanziamento. Non certifica ammissibilità, merito creditizio o rendimento.

## Input
Identificativo scenario, fonte e data dei dati, valuta, unità, periodicità, orizzonte, prospettiva, baseline e ipotesi. Chiedere solo i dati necessari; distinguere MANCANTE da zero.

## Procedura
Richiedi termini contrattuali, tasso per periodo, commissioni, anticipo, rate, riscatto, garanzie e calendario. Confronta flussi dell'investitore senza mescolare quelli non finanziati. Per debito a rate costanti usa loan_schedule; per leasing acquisisci pagamenti reali o ipotetici espliciti. Delega ammissibilità e regole di aiuto agli skill funding pertinenti. Non presumere concessione o cumulo.

## Calcoli e output
Usare [contratto comune](../references/calculation-contract.md) e il motore Python `scripts/investment.py` dalla radice del repository. Restituire input, formula, risultato, unità, periodo, fonte e limiti; conservare i valori non arrotondati per i calcoli successivi. Non inventare input per completare un risultato.

## Guardrail
Stati: VERIFICATO, DICHIARATO, IPOTESI, PROPOSTA, DECISIONE_APPROVATA, MANCANTE, NON_APPLICABILE. Non elevare stati per inferenza. Separare output finanziario da analisi socioeconomica e da regole specifiche del bando. Nessun invio, acquisto o impegno esterno. Esiti: COMPLETO, PARZIALE, BLOCCATO_DA_DATI. Una simulazione non garantisce rendimento o finanziamento.
