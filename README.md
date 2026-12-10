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
