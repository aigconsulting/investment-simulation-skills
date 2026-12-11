# Investment Simulation Skills

Catalogo di Agent Skills indipendenti dalla fonte di finanziamento, per confrontare investimenti d'impresa con dati, ipotesi e formule esplicite.

| Skill | Scopo |
|---|---|
| [Scenario Designer](investment-scenario-designer/SKILL.md) | Alternative e baseline |
| [Cost Analyzer](investment-cost-analyzer/SKILL.md) | CAPEX, OPEX, TCO |
| [Cash Flow Simulator](cash-flow-simulator/SKILL.md) | Flussi e fabbisogno |
| [Return Analyzer](investment-return-analyzer/SKILL.md) | VAN, TIR, ROI, payback |
| [Financing Comparator](financing-scenario-comparator/SKILL.md) | Autofinanziamento, credito, leasing, agevolazioni |
| [Sensitivity Analyzer](sensitivity-analyzer/SKILL.md) | Driver e scenari alternativi |
| [Decision Support](investment-decision-support/SKILL.md) | Confronto e condizioni di fattibilità |

## Utilizzo
Leggere lo SKILL.md pertinente e il [contratto comune](references/calculation-contract.md). Il motore deterministico richiede Python 3.12 (standard library), non chiavi API. Eseguire `python3 scripts/investment.py input.json` e `python3 -m unittest discover -s tests -v`.

Le regole di ammissibilità e concessione restano nei cataloghi [EU Funding](https://github.com/aigconsulting/eu-funding-skills) e [Business Funding](https://github.com/aigconsulting/business-funding-skills). Non duplicare regole specifiche dei bandi.

## Stato
Prima versione proposta 0.1.0; integrazione runtime Lazio Innova e validazione agentica ancora da effettuare. Le simulazioni non garantiscono rendimento, credito o contributi.

## Pilota: investment-return-analyzer
`investment-return-analyzer` è la prima skill rafforzata: procedura in 7 passi, [modello di output](investment-return-analyzer/references/return-template.md), [esempio sintetico](investment-return-analyzer/references/example-return.json) e [casi di prova](investment-return-analyzer/references/test-cases.md) (definiti, non ancora eseguiti con un agente). `scripts/validate_return_analysis.py` ricalcola VAN, ROI, payback e TIR con il motore `scripts/investment.py` e controlla: flussi e tasso mai inventati né sostituiti con zero, tasso e flussi nello stesso periodo (nessuna conversione automatica), stato dei risultati non migliore dei dati di partenza, avvertenza sul payback con flussi negativi successivi, nessun rendimento garantito, ammissibilità, merito creditizio o classifica. Verifica la matematica, non le fonti né la bontà dell'investimento. 

### Pilota: sensitivity-analyzer
`sensitivity-analyzer` applica lo stesso schema: procedura in 8 passi, [modello di output](sensitivity-analyzer/references/sensitivity-template.md), [esempio sintetico](sensitivity-analyzer/references/example-sensitivity.json) e [casi di prova](sensitivity-analyzer/references/test-cases.md) (10 scenari, non ancora eseguiti con un agente). `scripts/validate_sensitivity.py` ricalcola VAN base, VAN delle alternative e differenze con `sensitivity_npv` e controlla: dati ignoti `null` (mai segnaposto né zero), stati dal vocabolario skills-core 0.4.0 (i messaggi li elencano), `VERIFICATO` solo con fonte esaminata e datata, `DICHIARATO` con riferimento, tasso e flussi nello stesso periodo, alternative con lo stesso orizzonte della base, `COMPLETO` incompatibile con perimetro ignoto, analisi solo deterministica, nessuna garanzia, ammissibilità, probabilità, classifica o «migliore». Verifica la matematica, non le fonti. 

### Pilota: investment-cost-analyzer
`investment-cost-analyzer` applica lo stesso schema: procedura in 8 passi, [modello di output](investment-cost-analyzer/references/cost-template.md), [esempio sintetico](investment-cost-analyzer/references/example-cost.json) e [casi di prova](investment-cost-analyzer/references/test-cases.md) (10 scenari, non ancora eseguiti con un agente). `scripts/validate_cost_analysis.py` ricalcola CAPEX, OPEX e totale nominale dalle sole voci con importo, valuta, tipo e trattamento noti e controlla: importi ignoti `null` con `MANCANTE` (mai zero né segnaposto), CAPEX e OPEX distinti, ammortamento rifiutato (doppio conteggio), costi sunk e IVA recuperabile esclusi, nessuna conversione di valuta, stati dal vocabolario skills-core 0.4.0, `VERIFICATO` solo con documento esaminato e datato, `CONFLITTO_FONTI` solo con due documenti distinti, totale parziale mai `COMPLETO`, nessuna garanzia, ammissibilità, parere o consulenza. Verifica la matematica, non le fonti. Le altre quattro skill restano invariate.

### Pilota: cash-flow-simulator
`cash-flow-simulator` applica lo stesso schema: procedura in 9 passi, [modello di output](cash-flow-simulator/references/cash-flow-template.md), [esempio sintetico](cash-flow-simulator/references/example-cash-flow.json) e [casi di prova](cash-flow-simulator/references/test-cases.md) (10 scenari, non ancora eseguiti con un agente isolato). `scripts/validate_cash_flow.py` ricalcola flusso netto per periodo, totale e saldi cumulati con `cumulative` del motore e controlla: dati ignoti `null` (mai segnaposto né zero), si sommano solo i flussi con importo, valuta, periodo, direzione e base di cassa noti (nessuna conversione), risultato contabile e ammortamento fuori dalla cassa, contributi non concessi mai sommati, flussi di finanziamento solo nella prospettiva dell'investitore dopo finanziamento, saldo iniziale esplicito, cumulato fermo al primo periodo incompleto, stati dal vocabolario skills-core 0.4.0, `VERIFICATO` solo con documento esaminato e datato, `CONFLITTO_FONTI` solo con due documenti distinti, risultato parziale o con dati solo `IPOTESI` mai `COMPLETO`, nessuna garanzia, ammissibilità, parere, classifica o conclusione di merito. Verifica la matematica, non le fonti.

### Pilota: financing-scenario-comparator
`financing-scenario-comparator` applica lo stesso schema: procedura in 9 passi, [modello di output](financing-scenario-comparator/references/financing-template.md), [esempio sintetico](financing-scenario-comparator/references/example-financing.json) e [casi di prova](financing-scenario-comparator/references/test-cases.md) (10 scenari, non ancora eseguiti con un agente isolato). Confronta strutture e condizioni dichiarate senza dire quale sia migliore né consigliare. `scripts/validate_financing.py` ricalcola rata e interessi con `loan_schedule` del motore e i pagamenti nominali, e controlla: tassi, durate e condizioni mai inventati (`null` con `MANCANTE`, mai segnaposto né zero), tasso e durata nell'unità del periodo della scheda e importi nella valuta della scheda (nessuna conversione), contributo mai sottratto dai pagamenti, scenari nell'ordine di input, nessun campo né frase di classifica, «migliore», raccomandazione, convenienza, concessione, ammissibilità, merito creditizio, TAEG o TAN, stati dal vocabolario skills-core 0.4.0, `VERIFICATO` solo con documento esaminato e datato, `CONFLITTO_FONTI` solo con due documenti distinti ed esaminati, un solo scenario o condizioni non risolte o solo `IPOTESI` mai `COMPLETO`. Verifica la matematica, non le fonti.

Piloti completati: 5 su 7 skill (return, sensitivity, cost, cash-flow, financing); restano `investment-scenario-designer` e `investment-decision-support`.
