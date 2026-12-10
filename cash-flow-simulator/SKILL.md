---
name: cash-flow-simulator
description: Costruisce flussi di cassa incrementali e fabbisogno cumulato per scenario.
---

# cash-flow-simulator

## Scopo e perimetro
Costruisce flussi di cassa incrementali e fabbisogno cumulato per scenario. La metodologia è indipendente dal programma di finanziamento. Non certifica ammissibilità, merito creditizio o rendimento.

## Input
Identificativo scenario, fonte e data dei dati, valuta, unità, periodicità, orizzonte, prospettiva, baseline e ipotesi. Chiedere solo i dati necessari; distinguere MANCANTE da zero.

## Procedura
Usa incassi e pagamenti per periodo, capitale circolante e valore residuo, separando risultato contabile da cassa. Distingui flussi di progetto non finanziati da flussi dell'investitore dopo finanziamento. Registra saldo iniziale esplicito, minimi cumulati, ritardi e ipotesi fiscali. Non trasformare contributi potenziali in entrate certe.

## Calcoli e output
Usare [contratto comune](../references/calculation-contract.md) e il motore Python `scripts/investment.py` dalla radice del repository. Restituire input, formula, risultato, unità, periodo, fonte e limiti; conservare i valori non arrotondati per i calcoli successivi. Non inventare input per completare un risultato.

## Guardrail
Stati: VERIFICATO, DICHIARATO, IPOTESI, PROPOSTA, DECISIONE_APPROVATA, MANCANTE, NON_APPLICABILE. Non elevare stati per inferenza. Separare output finanziario da analisi socioeconomica e da regole specifiche del bando. Nessun invio, acquisto o impegno esterno. Esiti: COMPLETO, PARZIALE, BLOCCATO_DA_DATI. Una simulazione non garantisce rendimento o finanziamento.
