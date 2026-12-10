---
name: investment-return-analyzer
description: Calcola VAN, TIR, ROI e payback su flussi dichiarati con formule verificabili.
---

# investment-return-analyzer

## Scopo e perimetro
Calcola VAN, TIR, ROI e payback su flussi dichiarati con formule verificabili. La metodologia è indipendente dal programma di finanziamento. Non certifica ammissibilità, merito creditizio o rendimento.

## Input
Identificativo scenario, fonte e data dei dati, valuta, unità, periodicità, orizzonte, prospettiva, baseline e ipotesi. Chiedere solo i dati necessari; distinguere MANCANTE da zero.

## Procedura
Richiedi tasso periodale coerente e flussi da t0. Usa le funzioni del motore comune; VAN con t0 non scontato, ROI semplice sul totale degli esborsi, payback semplice con interpolazione esplicita, TIR solo per un cambio di segno. Non attribuire TIR unico a flussi non convenzionali. Distingui tasso nominale/reale, prospettiva e orizzonte.

## Calcoli e output
Usare [contratto comune](../references/calculation-contract.md) e il motore Python `scripts/investment.py` dalla radice del repository. Restituire input, formula, risultato, unità, periodo, fonte e limiti; conservare i valori non arrotondati per i calcoli successivi. Non inventare input per completare un risultato.

## Guardrail
Stati: VERIFICATO, DICHIARATO, IPOTESI, PROPOSTA, DECISIONE_APPROVATA, MANCANTE, NON_APPLICABILE. Non elevare stati per inferenza. Separare output finanziario da analisi socioeconomica e da regole specifiche del bando. Nessun invio, acquisto o impegno esterno. Esiti: COMPLETO, PARZIALE, BLOCCATO_DA_DATI. Una simulazione non garantisce rendimento o finanziamento.
