---
name: investment-scenario-designer
description: Definisce alternative di investimento comparabili, inclusa la baseline senza intervento.
---

# investment-scenario-designer

## Scopo e perimetro
Definisce alternative di investimento comparabili, inclusa la baseline senza intervento. La metodologia è indipendente dal programma di finanziamento. Non certifica ammissibilità, merito creditizio o rendimento.

## Input
Identificativo scenario, fonte e data dei dati, valuta, unità, periodicità, orizzonte, prospettiva, baseline e ipotesi. Chiedere solo i dati necessari; distinguere MANCANTE da zero.

## Procedura
Raccogli obiettivi, vincoli, orizzonte, valuta, volumi, baseline e alternative. Separa fatti dichiarati, fonti, ipotesi e decisioni approvate. Definisci flussi incrementali, costi e benefici per periodo; non assumere un contributo pubblico. Produci un registro delle ipotesi e identificativi scenario.

## Calcoli e output
Usare [contratto comune](../references/calculation-contract.md) e il motore Python `scripts/investment.py` dalla radice del repository. Restituire input, formula, risultato, unità, periodo, fonte e limiti; conservare i valori non arrotondati per i calcoli successivi. Non inventare input per completare un risultato.

## Guardrail
Stati: VERIFICATO, DICHIARATO, IPOTESI, PROPOSTA, DECISIONE_APPROVATA, MANCANTE, NON_APPLICABILE. Non elevare stati per inferenza. Separare output finanziario da analisi socioeconomica e da regole specifiche del bando. Nessun invio, acquisto o impegno esterno. Esiti: COMPLETO, PARZIALE, BLOCCATO_DA_DATI. Una simulazione non garantisce rendimento o finanziamento.
