---
name: investment-return-analyzer
description: Calcola VAN, TIR, ROI e payback su flussi dichiarati con formule verificabili.
---

# investment-return-analyzer

## Scopo e perimetro
Calcola VAN, TIR, ROI e payback su flussi dichiarati con formule verificabili. La metodologia è indipendente dal programma di finanziamento. Non certifica ammissibilità, merito creditizio o rendimento: una simulazione non garantisce rendimento né finanziamento e non sceglie l'alternativa migliore.

## Input
Identificativo scenario, fonte e data dei dati, valuta, unità del periodo, orizzonte, prospettiva, baseline e ipotesi. Chiedere solo i dati necessari; distinguere MANCANTE da zero. Stati ammessi (dal [vocabolario comune](https://github.com/aigconsulting/skills-core/blob/main/status-vocabulary.md), versione 0.4.0) per i dati: `VERIFICATO`, `DICHIARATO`, `DA_CONFERMARE`, `NON_VERIFICABILE`, `CONFLITTO_FONTI`, `IPOTESI`, `PROPOSTA`, `DECISIONE_APPROVATA`, `MANCANTE`, `NON_APPLICABILE`. Le fonti hanno la forma comune `{kind, ref, date, examined, date_note}` (sezione Fonti); flussi o tasso in `CONFLITTO_FONTI` hanno valore `null` e le fonti in `conflict_sources`.

## Procedura
1. **Perimetro.** Registrare valuta, unità del periodo (`anno`, `semestre`, `trimestre`, `mese`), orizzonte, prospettiva (per esempio impresa, al lordo o al netto delle imposte) e baseline. Dichiarare imposte, inflazione, capitale circolante e valore residuo: inclusi, esclusi o `null` se ignoti.
2. **Flussi.** Chiedere i flussi incrementali dal periodo 0 (oggi) all'orizzonte, nella stessa valuta e a intervalli regolari: sono `orizzonte + 1` valori. Un flusso ignoto non è zero: se mancano flussi la scheda resta bloccata (`BLOCCATO_DA_DATI`), senza calcoli. Non completare flussi con stime proprie. Flussi parzialmente noti: i valori noti si riportano nel messaggio e nella scheda bloccata (`null` al posto dei mancanti, stato `MANCANTE`, `results` null), senza calcoli parziali.
3. **Tasso.** Il tasso di sconto lo fornisce l'utente (o lo approva): non sceglierne uno. Deve essere espresso come frazione **per lo stesso periodo** dei flussi; non convertire automaticamente un tasso annuale in periodale: se il tasso è annuale e i flussi sono mensili, chiedere il tasso periodale o la conversione approvata. Registrare se nominale o reale solo se l'utente lo dice: non si deduce (altrimenti `null`, e l'esito non può essere `COMPLETO`). Senza tasso: niente VAN, ma ROI, payback e TIR si possono calcolare.
4. **Calcolo.** Usare il motore `scripts/investment.py` (operazioni `npv`, `roi`, `payback`, `irr`): non calcolare a mano né in prosa. VAN con periodo 0 non scontato; ROI semplice sul totale degli esborsi (`null` senza esborsi); payback semplice con interpolazione lineare (`null` se non recuperato). La TIR solo con un cambio di segno: altrimenti `null` con lo stato del motore, mai un valore «unico».
5. **Avvertenze.** Segnalare il payback se dopo il recupero ci sono flussi negativi (`caveat_later_negative`); la TIR non misura la dimensione dell'investimento e non va usata da sola per ordinare alternative; nessuna classifica né «alternativa migliore» da una sola metrica.
6. **Stati dei risultati.** Un risultato non ha stato migliore del più debole fra i dati da cui discende (flussi, tasso): flussi `IPOTESI` danno risultati `IPOTESI`. I risultati numerici verificano la matematica, non le fonti.
7. **Validare** con `python3 scripts/validate_return_analysis.py <scheda.json>` (ricalcola i risultati con il motore) e riportare l'esito (`COMPLETO`, `PARZIALE`, `BLOCCATO_DA_DATI`) con il motivo.

## Calcoli e output
Scheda come in [return-template.md](references/return-template.md), con esempio sintetico in [example-return.json](references/example-return.json). Usare il [contratto comune](../references/calculation-contract.md) e il motore Python `scripts/investment.py` dalla radice del repository. Restituire input, formula, risultato, unità, periodo, fonte e limiti; conservare i valori non arrotondati per i calcoli successivi. Casi di prova: [test-cases.md](references/test-cases.md).

## Perimetro e riferimenti (regola comune)
Valuta, anno e periodo 0, unità del periodo dei flussi o delle rate, periodicità, orizzonte, perimetro, prospettiva, baseline, base nominale/reale, trattamento (incrementale, capex/opex) e dichiarazioni su imposte, inflazione, capitale circolante, residuo e contributi si registrano solo se detti dall'utente o letti in un documento, con la citazione letterale in `context.refs.<campo>` (per esempio `"currency": "messaggio del 2026-12-15: «tutto in euro»"`); altrimenti il campo è `null` (MANCANTE) e, se serve, si chiede. Una scelta dell'agente non è mai un dato: al più una domanda. Il validatore rifiuta un campo valorizzato senza citazione e i segnaposti come «valuta non indicata» in campi di valuta o unità (una valuta ignota è `null`). Un campo `null` può conservare in `refs` la frase con cui l'utente dice di non saperlo.
- **Valuta**: quella scritta dall'utente o dal documento («euro», «€», «USD»); un simbolo usato dall'agente nella risposta non è una dichiarazione.
- **Periodo e periodicità**: «a 5 anni», «per 3 anni» danno la durata, non la periodicità dei flussi o delle rate; «15.000 pezzi l'anno» è l'unità di un valore, non il periodo della scheda.
- **Periodo 0 e anni di calendario**: l'indice 0 è il periodo 0 dichiarato dall'utente (`context.period0_label`, AAAA o AAAA-MM, con citazione); se l'utente dà anni o mesi di calendario senza dire quale sia il periodo 0, si chiede. Date senza anno e periodi relativi («gennaio», «tra tre mesi», «a fine vita», «ieri») si riportano come scritti in `period0_text`, `period_text` o `date_note`, mai convertiti in date o indici.
- **Base nominale/reale** (dove c'è un tasso): `basis` solo con `basis_ref` (citazione).
- **Prospettiva e dichiarazioni**: solo testo dell'utente o del documento; le proprietà del metodo (totali nominali, contributo non sottratto, ammortamento escluso) vanno in `limits`, non in `declarations`.

## Fonti (regola comune)
Ogni `source` ha la forma `{kind, ref, date, examined, date_note}`: `kind` `documento` o `messaggio_utente`; `ref` riferimento testuale; `date` AAAA, AAAA-MM o AAAA-MM-GG oppure `null`; `examined` true solo per un documento incollato o allegato e aperto dalla skill; `date_note` obbligatorio per un documento senza data (la data come l'ha scritta l'utente, per esempio «ricevuta ieri», oppure il motivo, «data non indicata»), mai una data calcolata da una data relativa.
- **Dato scritto dall'utente in chat**: `DICHIARATO`, `kind` `messaggio_utente`, `examined` false; `IPOTESI` se l'utente stesso lo presenta come stima o prova.
- **Documento citato ma non fornito** (o detto «allegato», «letto», «mandato» ma non presente): il valore riferito dall'utente è `DICHIARATO` con `kind` `documento`, `ref` «messaggio del <data>: <documento> citato», `examined` false e `date` del documento se detta (altrimenti `null` con `date_note`). Non conta come `VERIFICATO`, impedisce `COMPLETO` e si chiede il documento. Mai `DA_CONFERMARE` per questo solo motivo: il validatore lo rifiuta.
- **`VERIFICATO`** solo con documento esaminato e datato, con data non successiva ad `as_of`: il validatore rifiuta un documento esaminato datato dopo la data della scheda (o `as_of` è sbagliata o il documento non esiste ancora).
- **`CONFLITTO_FONTI`** solo con almeno due documenti distinti ed esaminati in `conflict_sources` con valori diversi per lo stesso dato: valore `null`, nessuna scelta né media. Una sola fonte, o un documento non esaminato, non è un conflitto.
- **`DECISIONE_APPROVATA`** solo con un riferimento datato a una dichiarazione dell'utente.

## Richieste rifiutate
Le richieste dell'utente che la skill non soddisfa (garanzie, giudizi, «migliore», classifiche, «consigliami», ammissibilità, concessione, merito creditizio, probabilità, previsioni, punteggi) si rifiutano nel testo della risposta e si registrano nella scheda in `refused_requests`: elenco di `{request, category, ref}` con le parole dell'utente (`request`), una categoria fra `garanzia`, `giudizio`, `classifica`, `migliore`, `raccomandazione`, `ammissibilita`, `concessione`, `merito_creditizio`, `probabilita`, `previsione`, `punteggio`, `altro` e il riferimento al messaggio (`ref`). Il campo è escluso dalla scansione delle frasi di merito e dei campi vietati, non entra in nessun calcolo e non si ripete in `outcome_reason`, `note` o descrizioni. Non esistono altri campi per giudizi o rifiuti.

## Guardrail
Non inventare flussi, tassi o fonti per completare un risultato. Non elevare stati per inferenza. Separare output finanziario da analisi socioeconomica e da regole specifiche del bando. Nessun invio, acquisto o impegno esterno. Esiti: COMPLETO, PARZIALE, BLOCCATO_DA_DATI. Una simulazione non garantisce rendimento o finanziamento.
