---
name: investment-cost-analyzer
description: Analizza CAPEX, OPEX e costo totale di proprietà su orizzonte comune.
---

# investment-cost-analyzer

## Scopo e perimetro
Analizza CAPEX, OPEX e costo totale di proprietà su orizzonte comune. La metodologia è indipendente dal programma di finanziamento. Non certifica ammissibilità, merito creditizio o rendimento.

## Input
Identificativo scenario, fonte e data dei dati, valuta, unità, periodicità, orizzonte, prospettiva, baseline e ipotesi. Chiedere solo i dati necessari; distinguere MANCANTE da zero.

## Procedura
Classifica acquisto, installazione, formazione, manutenzione, energia, sostituzioni e dismissione. Distingui costi incrementali, sunk cost, IVA recuperabile e valore residuo. Evita doppio conteggio fra acquisto e ammortamento. Calcola TCO con costi per periodo e residuo esplicito, distingui TCO nominale e attualizzato.

## Calcoli e output
Usare [contratto comune](../references/calculation-contract.md) e il motore Python `scripts/investment.py` dalla radice del repository. Restituire input, formula, risultato, unità, periodo, fonte e limiti; conservare i valori non arrotondati per i calcoli successivi. Non inventare input per completare un risultato.

## Guardrail
Stati: VERIFICATO, DICHIARATO, IPOTESI, PROPOSTA, DECISIONE_APPROVATA, MANCANTE, NON_APPLICABILE. Non elevare stati per inferenza. Separare output finanziario da analisi socioeconomica e da regole specifiche del bando. Nessun invio, acquisto o impegno esterno. Esiti: COMPLETO, PARZIALE, BLOCCATO_DA_DATI. Una simulazione non garantisce rendimento o finanziamento.
