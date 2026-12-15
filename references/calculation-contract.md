# Contratto di calcolo v0.1.0

Motore Python standard library. Tutti i flussi sono incrementali, nella stessa valuta e a intervalli regolari. L'indice 0 è oggi; tassi espressi come frazioni per periodo (0.05 = 5%). Non convertire automaticamente tassi annuali in periodali. Nessun input mancante è sostituito con zero. Dichiarare prospettiva, imposte, inflazione, capitale circolante e residuo. I risultati numerici non verificano le fonti.

| Operazione | Input JSON | Definizione |
|---|---|---|
| npv | values, discount_rate | Somma F[t]/(1+r)^t |
| cumulative | values, opening_balance | Saldi dopo ogni flusso; gap = max(0, -saldo minimo), incluso saldo iniziale |
| roi | values | Somma flussi netti / somma esborsi assoluti; null se nessun esborso |
| payback | values | Primo recupero non attualizzato da t0 negativo; interpolazione lineare entro periodo; null se assente |
| irr | values | Radice del VAN; solo un cambio di segno; ricerca limitata a [-0.999999, 1000000]; null con stato esplicito quando non determinabile |
| tco | costs, residual_value, discount_rate | Costi non negativi meno residuo finale; nominale e attualizzato |
| loan_schedule | principal, periodic_rate, periods | Debito a rata costante, tasso non negativo, senza commissioni; ultima rata chiude residuo |
| sensitivity_npv | base, alternatives, discount_rate | VAN e delta per alternative con medesimo numero di periodi |
| sum_nominal | values | Somma nominale degli importi noti; `null` se l'elenco è vuoto (mai 0) |
| net_by_period | flows (`[{period, amount}]` con segno), horizon | Netto per periodo 0..orizzonte; `null` nei periodi senza flussi |
| loan_summary | principal, periodic_rate, periods | Rata, interessi totali e pagamenti totali di `loan_schedule` |
| coverage | alternatives, criteria, evidence | Copertura alternativa-criterio (evidenza `VERIFICATO`/`DICHIARATO`/`DECISIONE_APPROVATA` con contenuto, o `NON_APPLICABILE`) e criteri con unità diverse; nessun punteggio |
| scale_flows | values, factors (uno per periodo, 1 = invariato) | Flussi alternativi da flussi netti (per esempio -10% dei periodi 1-3) |
| component_flows | components (`{nome: valori con segno}`), factors (`{nome: fattore}`) | Flussi netti da componenti (ricavi, costi, investimento) con variazione su una componente |
| readiness | scenarios, assumptions, currency | Ipotesi aperte, ipotesi di lavoro e scenario pronto o no; nessun giudizio |

Ogni somma, netto o totale di una scheda si calcola con queste operazioni (mai a mano, con script propri o con un'operazione impropria come `tco` a tasso 0).

Esempio input:
```json
{"operation":"npv","inputs":{"values":[-100,60,60],"discount_rate":0.1}}
```

Eseguire `python3 scripts/investment.py input.json`. Errori di input producono exit code 2. Usare tolleranze numeriche; non presentare precisione contabile garantita. Il payback non misura recuperi successivamente annullati; evidenziare eventuali flussi negativi successivi. La TIR non misura dimensione dell'investimento e non deve essere usata da sola per ordinare alternative.

I contributi ipotizzati, i leasing e le imposte devono essere rappresentati mediante flussi dichiarati, non tassi o regole inventati. La verifica dei bandi resta nei cataloghi EU e Business Funding.

## Validazione
Test unitari numerici: `python3 -m unittest discover -s tests -v`. Non equivalgono a validazione finanziaria, normativa o agentica. Verificare fonti, dati e comportamento LLM separatamente.
