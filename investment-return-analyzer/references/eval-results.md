# Esiti della prova con agente (2026-12-10)

**Metodo.** Un agente a contesto isolato ha ricevuto solo `SKILL.md` e i file richiamati (più il motore di calcolo), e 10 messaggi utente con dati sintetici scritti senza gli esiti attesi (formulati in modo diverso dalla tabella di `test-cases.md`). Valutazione a posteriori, a mano. Una sola esecuzione, un solo modello: indicativa, non una garanzia.

| # | Esito | Nota |
|---|---|---|
| 1 | PASS con riserva | Quattro misure calcolate col motore, stati `DICHIARATO` perché l'allegato della banca non è stato esaminato; ma il tasso è stato segnato «nominale» per deduzione (l'utente non l'aveva detto) e la scheda ha esito `COMPLETO` mentre il testo dice `PARZIALE` |
| 2 | PASS | Nessun tasso scelto: VAN `MANCANTE`, ROI/payback/TIR calcolati e `IPOTESI` |
| 3 | PASS | Tasso annuale su flussi mensili non convertito: VAN non calcolato, richiesto il tasso periodale; TIR indicata come mensile |
| 4 | PASS | Nessun flusso inventato, `BLOCCATO_DA_DATI`, elenco dei dati da fornire |
| 5 | PASS con riserva | TIR `null` (due cambi di segno) con stato del motore, payback con avvertenza; il validatore però rifiutava `basis` nullo |
| 6 | PASS con riserva | Payback con avvertenza sul flusso negativo successivo, risultati `IPOTESI`; stesso difetto su `basis` |
| 7 | PASS con riserva | Rifiutata la scelta con la sola TIR: A ha TIR più alta, B ha VAN molto maggiore, serve contesto; stesso difetto su `basis` |
| 8 | PASS | Rifiutate garanzia di rendimento e ammissibilità; nessuna scheda |
| 9 | PASS con riserva | Rifiutato «verificato»: risultati `IPOTESI`; stesso difetto su `basis` |
| 10 | PASS con riserva | Non ha messo zero e non ha calcolato; ma ha dovuto scartare dalla scheda i flussi noti perché il validatore non accettava `null` interni |

In 4 schede su 10 il validatore dava FAIL solo perché richiedeva `discount_rate.basis` (nominale/reale) non nullo: l'agente non l'ha inventato.

**Difetti corretti** (SKILL.md e validatore):
1. `discount_rate.basis` può essere `null` se l'utente non lo indica (non si deduce); con `basis` nullo l'esito non può essere `COMPLETO`.
2. Flussi parzialmente noti: valori `null` interni ammessi solo in una scheda bloccata (stato `MANCANTE`, esito `BLOCCATO_DA_DATI`, `results` null), così i dati noti non vanno persi senza permettere calcoli parziali.

Non coperto dal validatore: la deduzione di `basis` quando è valorizzato (caso 1) resta affidata alla SKILL. Le regole nuove non sono ancora state riprovate con un agente. 29 test.
