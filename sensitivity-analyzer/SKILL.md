---
name: sensitivity-analyzer
description: Valuta la sensibilità dei risultati alle variazioni delle ipotesi.
---

# sensitivity-analyzer

## Scopo e perimetro
Valuta la sensibilità dei risultati alle variazioni delle ipotesi. La metodologia è indipendente dal programma di finanziamento. Non certifica ammissibilità, merito creditizio o rendimento.

## Input
Identificativo scenario, fonte e data dei dati, valuta, unità, periodicità, orizzonte, prospettiva, baseline e ipotesi. Chiedere solo i dati necessari; distinguere MANCANTE da zero.

## Procedura
Identifica driver e intervalli motivati; modifica una variabile per volta mantenendo coerenti le altre oppure definisci scenari congiunti espliciti. Usa sensitivity_npv per flussi alternativi già costruiti. Mostra base, variazioni, VAN e differenze; non attribuire probabilità senza dati. Distingui analisi deterministica da simulazione probabilistica.

## Calcoli e output
Usare [contratto comune](../references/calculation-contract.md) e il motore Python `scripts/investment.py` dalla radice del repository. Restituire input, formula, risultato, unità, periodo, fonte e limiti; conservare i valori non arrotondati per i calcoli successivi. Non inventare input per completare un risultato.

## Guardrail
Stati: VERIFICATO, DICHIARATO, IPOTESI, PROPOSTA, DECISIONE_APPROVATA, MANCANTE, NON_APPLICABILE. Non elevare stati per inferenza. Separare output finanziario da analisi socioeconomica e da regole specifiche del bando. Nessun invio, acquisto o impegno esterno. Esiti: COMPLETO, PARZIALE, BLOCCATO_DA_DATI. Una simulazione non garantisce rendimento o finanziamento.
