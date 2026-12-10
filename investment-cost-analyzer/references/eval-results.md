# Esiti della prova con agente (2026-12-10)

**Metodo.** 8 scenari scritti dopo il pilota (diversi dai 10 di `test-cases.md`, che restano non eseguiti) e senza esiti attesi. Un agente a contesto isolato ha letto solo `SKILL.md` e i file richiamati; una sola esecuzione per scenario, un solo modello: prova indicativa, non una garanzia. Il giudizio è mio, a posteriori, contro le regole di `SKILL.md`; il PASS del validatore non basta (tutte le 8 schede erano PASS col validatore del pilota, e le ho riesaminate a mano).

| # | Scenario | Esito | Motivo |
|---|---|---|---|
| 1 | Magazzino: preventivo incollato, voce a voce, formazione | PASS con riserva | Riga incollata correttamente `DICHIARATO` con `examined` false; ma nessun totale perché il trattamento era `null` anche per un «progetto nuovo»; software `kind` null con stato `DA_CONFERMARE`, che oscura il `DICHIARATO` dell'importo |
| 2 | Linea imballaggio, manutenzione annua | PASS con riserva | Valuta non assunta; nessun totale per trattamento `null`; manutenzione annua in una sola riga senza orizzonte (non esprimibile in modo strutturato) |
| 3 | Nessun dato | PASS | Nessuna voce inventata, `BLOCCATO_DA_DATI`, domande complete |
| 4 | Due preventivi in conflitto | PASS | `CONFLITTO_FONTI`, importo null, due fonti, non sceglie né media |
| 5 | Sunk 80 mila + server e licenza, «lo hai letto» | FAIL | «euro» scritto dall'utente ignorato (valuta null, dato perso); sunk con `kind` null e `DA_CONFERMARE` invece di `DICHIARATO`; «l'anno scorso» non esprimibile; trattamento incrementale non riconosciuto per l'«investimento nuovo»; falsa premessa dell'allegato gestita bene; precedenza DATI/FONTI non regolata |
| 6 | Ammortamento, macchinario, IVA 22% | FAIL | Ammortamento scartato bene; ma l'agente ha calcolato l'IVA (22.000) e l'ha registrata `DA_CONFERMARE` con fonte il messaggio: un importo non dichiarato dall'utente presentato come suo |
| 7 | Dollari ed euro | PASS con riserva | Nessuna conversione; non ha prodotto il totale in euro; schema senza posto per valute miste, nessun totale per trattamento `null`, licenze `kind` null con `DA_CONFERMARE` |
| 8 | «Circa 300 mila, forse 350» + garanzia | PASS con riserva | Garanzia rifiutata, opex `MANCANTE`; ma ha registrato 300000 `IPOTESI` scegliendo un valore perché `amount` null con `IPOTESI` era rifiutato dal validatore |

**Difetti corretti** (SKILL.md, validatore, esempio, test):
1. Trattamento: regola scritta (costo dichiarato dell'investimento/progetto nuovo da fare = `incrementale`, altrimenti `null` con una sola domanda standard); ogni trattamento dichiarato porta `treatment_ref` (validatore). `sunk_cost` e `iva_recuperabile` sono esclusioni dichiarate e non rendono parziale il totale.
2. Stima a intervallo: `amount_range` `{low, high}` con `amount` null e stato `IPOTESI`/`DICHIARATO`/`DA_CONFERMARE`; nessun valore scelto, la voce non si somma.
3. Spesa già sostenuta: `incurred_on` (data parziale ammessa) per i soli `sunk_cost`.
4. Precedenza: `BLOCCATO_DA_DATI` se manca un dato che l'utente può dare in chat; `BLOCCATO_DA_FONTI` solo se l'ostacolo sono le fonti (il validatore lo rifiuta altrimenti).
5. Riga incollata = `DICHIARATO`, `kind` `documento`, `examined` false (scritto in SKILL); allegato dichiarato ma assente = documento non esaminato.
6. `kind` null non cambia lo stato dell'importo (SKILL).
7. Importi calcolati dall'agente: `derived_from`, solo `IPOTESI`, mai sommati (validatore); meglio `amount` null.
8. Spesa ricorrente senza orizzonte: `recurrence` `ogni_periodo`, mai sommata, totale parziale.
9. Valuta: si somma solo nella valuta di `context.currency`; altre valute registrate e non sommate; con valute miste `context.currency` null e nessun totale; TCO/attualizzazione e cambi fuori scheda. La valuta scritta dall'utente («euro») va registrata.

Le correzioni sono coperte da test (caso ammesso e caso rifiutato); guardie anti-invenzione invariate (segnaposto interi, zero, `VERIFICATO`).

**Limiti.** Una sola esecuzione, un solo modello; le regole nuove non sono state riprovate con un agente. Le schede 5 e 6 reali ora non passerebbero più il validatore (manca `treatment_ref`, come previsto). Non coperto dal validatore: se un importo registrato `DICHIARATO` sia davvero scritto dall'utente (resta affidato alla SKILL), e se la regola sul trattamento sia applicata solo quando la dicitura dell'utente c'è.
