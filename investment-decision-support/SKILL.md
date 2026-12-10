---
name: investment-decision-support
description: Confronta alternative e condizioni di fattibilità senza sostituire la decisione dell'impresa.
---

# investment-decision-support

## Scopo e perimetro
Confronta alternative e condizioni di fattibilità senza sostituire la decisione dell'impresa. La metodologia è indipendente dal programma di finanziamento. Non certifica ammissibilità, merito creditizio o rendimento.

## Input
Identificativo scenario, fonte e data dei dati, valuta, unità, periodicità, orizzonte, prospettiva, baseline e ipotesi. Chiedere solo i dati necessari; distinguere MANCANTE da zero.

## Procedura
Consolida risultati su orizzonte, valuta, tasso e prospettiva comparabili. Evidenzia trade-off, rischio, liquidità, benefici non monetizzati, ipotesi e limiti. Non imporre pesi o soglie non approvati. Se informazioni decisive mancano, restituisci confronto parziale e verifiche necessarie. La decisione resta all'impresa.

## Calcoli e output
Usare [contratto comune](../references/calculation-contract.md) e il motore Python `scripts/investment.py` dalla radice del repository. Restituire input, formula, risultato, unità, periodo, fonte e limiti; conservare i valori non arrotondati per i calcoli successivi. Non inventare input per completare un risultato.

## Guardrail
Stati: VERIFICATO, DICHIARATO, IPOTESI, PROPOSTA, DECISIONE_APPROVATA, MANCANTE, NON_APPLICABILE. Non elevare stati per inferenza. Separare output finanziario da analisi socioeconomica e da regole specifiche del bando. Nessun invio, acquisto o impegno esterno. Esiti: COMPLETO, PARZIALE, BLOCCATO_DA_DATI. Una simulazione non garantisce rendimento o finanziamento.
