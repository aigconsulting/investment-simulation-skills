import copy
import json
import pathlib
import unittest

from tests.complete_fixtures import complete_sensitivity, doc_source, msg

from scripts.validate_sensitivity import validate
from scripts import investment

EXAMPLE = pathlib.Path(__file__).resolve().parents[1] / "sensitivity-analyzer" / "references" / "example-sensitivity.json"


def sample():
    return copy.deepcopy(json.loads(EXAMPLE.read_text(encoding="utf-8")))


def recompute(doc):
    alts = {a["name"]: a["values"] for a in doc["alternatives"] if a["values"] is not None}
    r = investment.sensitivity_npv(doc["base_flows"]["values"], alts, doc["discount_rate"]["value"])
    doc["results"]["base_npv"]["value"] = r["base_npv"]
    for n, v in r["alternatives"].items():
        doc["results"]["alternatives"][n].update(npv=v["npv"], delta=v["delta"])


class ValidateSensitivity(unittest.TestCase):
    def bad(self, doc, fragment):
        errs = validate(doc)
        self.assertTrue(any(fragment in e for e in errs), f"{fragment!r} non trovato in {errs}")

    def test_example_passes(self):
        self.assertEqual(validate(sample()), [])

    def test_results_are_recomputed(self):
        a = sample(); a["results"]["base_npv"]["value"] += 1
        self.bad(a, "results.base_npv.value")
        for k in ("npv", "delta"):
            a = sample(); a["results"]["alternatives"]["Flussi netti -10%"][k] += 1
            self.bad(a, f"[Flussi netti -10%].{k}")

    def test_flows_length_matches_horizon_and_base(self):
        a = sample(); a["context"]["horizon_periods"] = 4
        self.bad(a, "valori attesi")
        a = sample(); a["alternatives"][0]["values"] = [-100000, 1, 2]; a["context"]["horizon_periods"] = None
        self.bad(a, "stesso numero di periodi")

    def test_unknown_flow_is_not_zero_or_null(self):
        a = sample(); a["base_flows"]["values"][2] = None
        self.bad(a, "un flusso ignoto non è zero")
        a = sample(); a["alternatives"][0]["values"][1] = None
        self.bad(a, "un flusso ignoto non è zero")

    def test_missing_base_or_rate_blocks_everything(self):
        a = sample(); a["base_flows"] = {"values": None, "status": "MANCANTE", "source": None}
        self.bad(a, "results null")
        a["results"] = None; a["outcome"] = "BLOCCATO_DA_DATI"
        self.assertEqual(validate(a), [])
        a["outcome"] = "PARZIALE"
        self.bad(a, "BLOCCATO_DA_DATI")
        a = sample(); a["discount_rate"] = {"value": None, "period": None, "basis": None, "status": "MANCANTE", "source": None}
        a["results"] = None; a["outcome"] = "BLOCCATO_DA_DATI"
        self.assertEqual(validate(a), [])
        a["outcome"] = "BLOCCATO_DA_FONTI"
        self.bad(a, "l'esito è BLOCCATO_DA_DATI")

    def test_conflicting_base_flows_block_by_sources(self):
        a = sample()
        a["base_flows"] = {"values": None, "status": "CONFLITTO_FONTI", "source": None,
                           "conflict_sources": [doc_source("piano A"), doc_source("piano B", "2026-02-20")]}
        for alt in a["alternatives"]:
            alt.update(values=None, status="MANCANTE", rule=None)
        a["results"] = None; a["outcome"] = "BLOCCATO_DA_FONTI"
        self.assertEqual(validate(a), [])
        a["discount_rate"] = {"value": None, "period": None, "basis": None, "status": "MANCANTE", "source": None}
        self.bad(a, "l'esito è BLOCCATO_DA_DATI")

    def test_null_requires_mancante(self):
        a = sample(); a["base_flows"] = {"values": None, "status": "IPOTESI", "source": None}
        self.bad(a, "richiedono stato MANCANTE")

    def test_alternative_with_unknown_flows(self):
        a = sample()
        a["alternatives"][1].update(values=None, status="MANCANTE")
        n = a["alternatives"][1]["name"]
        self.bad(a, "devono essere null")
        a["results"]["alternatives"][n] = {"npv": None, "delta": None, "status": "MANCANTE"}
        self.assertEqual(validate(a), [])
        a["outcome"] = "COMPLETO"
        self.bad(a, "flussi ignoti")

    def test_rate_period_must_match_flows_period(self):
        a = sample(); a["context"]["period_unit"] = "mese"
        self.bad(a, "nessuna conversione automatica")

    def test_basis_null_allowed_but_not_for_complete(self):
        a = sample(); a["discount_rate"]["basis"] = None
        self.assertEqual(validate(a), [])
        a["outcome"] = "COMPLETO"
        self.bad(a, "nominale/reale non indicato")

    def test_vocabulary_errors_list_allowed_statuses(self):
        a = sample(); a["base_flows"]["status"] = "STIMATO"
        errs = validate(a)
        self.assertTrue(any("stati ammessi" in e and "CONFLITTO_FONTI" in e and "DECISIONE_APPROVATA" in e for e in errs), errs)
        a = sample(); a["outcome"] = "FATTO"
        self.bad(a, "BLOCCATO_DA_FONTI")

    def test_result_status_not_better_than_inputs(self):
        a = sample(); a["results"]["base_npv"]["status"] = "VERIFICATO"
        self.bad(a, "migliore del più debole")
        a = sample(); a["results"]["alternatives"]["Flussi netti -10%"]["status"] = "DICHIARATO"
        self.bad(a, "migliore del più debole")

    def test_verified_and_declared_need_sources(self):
        a = sample(); a["base_flows"]["status"] = "VERIFICATO"
        self.bad(a, "VERIFICATO richiede un documento esaminato")
        a["base_flows"]["source"] = {"kind": "documento", "ref": "bilancio", "date": "2026-01", "examined": False}
        self.bad(a, "VERIFICATO richiede un documento esaminato")
        a = sample(); a["alternatives"][0]["status"] = "DICHIARATO"
        self.bad(a, "DICHIARATO richiede un riferimento")
        a["alternatives"][0]["source"] = {"kind": "messaggio_utente", "ref": "email utente", "date": None, "examined": False}
        a["results"]["alternatives"]["Flussi netti -10%"]["status"] = "DICHIARATO"
        a["base_flows"]["status"] = "DICHIARATO"; a["base_flows"]["source"] = {"kind": "messaggio_utente", "ref": "x", "date": None, "examined": False}
        a["discount_rate"]["status"] = "DICHIARATO"; a["discount_rate"]["source"] = {"kind": "messaggio_utente", "ref": "x", "date": None, "examined": False}
        a["results"]["base_npv"]["status"] = "DICHIARATO"
        self.assertEqual(validate(a), [])

    def test_forbidden_keys(self):
        for k in ("rendimento_garantito", "ammissibile", "merito_creditizio", "ranking", "best_scenario",
                  "migliore", "probabilita", "probability", "valore_atteso"):
            a = sample(); a["results"][k] = True
            self.bad(a, "campo non ammesso")

    def test_only_deterministic(self):
        a = sample(); a["analysis_type"] = "probabilistica"
        self.bad(a, "deterministica")

    def test_alternative_fields_and_duplicates(self):
        a = sample(); a["alternatives"][0]["mode"] = "mista"
        self.bad(a, "mode")
        a = sample(); a["alternatives"][0]["rationale"] = ""
        self.bad(a, "rationale")
        a = sample(); a["alternatives"][1]["name"] = a["alternatives"][0]["name"]
        self.bad(a, "duplicato")

    def test_result_for_unknown_alternative(self):
        a = sample(); a["results"]["alternatives"]["Fantasma"] = {"npv": 1.0, "delta": 1.0, "status": "IPOTESI"}
        self.bad(a, "non presente in alternatives")

    def test_complete_needs_full_perimeter_and_alternatives(self):
        _, a = complete_sensitivity()
        self.assertEqual(validate(a), [])
        a["context"]["declarations"]["taxes"] = None
        self.bad(a, "perimetro incompleto")
        _, a = complete_sensitivity(); a["alternatives"] = []; a["results"]["alternatives"] = {}
        self.bad(a, "nessuna alternativa")
        _, a = complete_sensitivity(); a["outcome"] = "PARZIALE"; a["outcome_reason"] = "prova"
        self.bad(a, "l'esito è COMPLETO")

    def test_nulls_allowed_for_unknown_perimeter(self):
        a = sample(); a["context"]["perspective"] = None; a["context"]["baseline"] = None
        a["context"]["declarations"]["residual"] = None
        self.assertEqual(validate(a), [])
        a["context"]["perspective"] = "n.d."; a["context"]["baseline"] = ""
        self.bad(a, "context.baseline")

    def test_limits_required_and_outcome_reason(self):
        a = sample(); a["limits"] = []
        self.bad(a, "limits")
        a = sample(); a.pop("outcome_reason")
        self.bad(a, "outcome_reason")

    def test_complete_not_allowed_with_hypotheses_or_declared_facts(self):
        a = sample(); a["outcome"] = "COMPLETO"
        self.bad(a, "flussi base IPOTESI")
        a["outcome"] = "PARZIALE"
        self.assertEqual(validate(a), [])
        # flussi base scritti in chat: dato di fatto non verificato, PARZIALE
        _, a = complete_sensitivity()
        a["base_flows"]["status"] = "DICHIARATO"; a["base_flows"]["source"] = msg()
        self.bad(a, "flussi base DICHIARATO (per COMPLETO serve VERIFICATO)")

    def test_partial_alternative_flows_allowed_only_if_missing_and_not_computed(self):
        a = sample()
        n = a["alternatives"][1]["name"]
        a["alternatives"][1].update(values=[-110000, None, 40000, 50000], status="MANCANTE")
        a["results"]["alternatives"][n] = {"npv": None, "delta": None, "status": "MANCANTE"}
        self.assertEqual(validate(a), [])
        # stato diverso da MANCANTE: rifiutato
        b = copy.deepcopy(a); b["alternatives"][1]["status"] = "IPOTESI"
        self.bad(b, "null interni ammessi solo con stato MANCANTE")
        # risultato calcolato su flussi parziali: rifiutato
        b = copy.deepcopy(a); b["results"]["alternatives"][n] = {"npv": 1.0, "delta": 1.0, "status": "IPOTESI"}
        self.bad(b, "devono essere null")
        # COMPLETO incompatibile
        b = copy.deepcopy(a); b["outcome"] = "COMPLETO"
        self.bad(b, "flussi ignoti")
        # lunghezza diversa dalla base
        b = copy.deepcopy(a); b["alternatives"][1]["values"] = [-110000, None, 40000]
        self.bad(b, "stesso numero di periodi")
        # i flussi base non ammettono null interni
        b = sample(); b["base_flows"]["values"][2] = None
        self.bad(b, "un flusso ignoto non è zero")

    def test_declared_rate_in_other_period_recorded_not_applied(self):
        a = sample()
        a["context"]["period_unit"] = "mese"; a["context"]["horizon_periods"] = 3
        a["discount_rate"] = {"value": None, "period": None, "basis": None, "status": "MANCANTE",
                              "declared_rate_percent": 6, "declared_period": "anno",
                              "source": {"kind": "messaggio_utente", "ref": "messaggio utente 2026-12-10", "date": "2026-12-10", "examined": False}}
        a["results"] = None; a["outcome"] = "BLOCCATO_DA_DATI"
        self.assertEqual(validate(a), [])
        # senza riferimento alla fonte: rifiutato
        b = copy.deepcopy(a); b["discount_rate"]["source"] = None
        self.bad(b, "richiede source.ref")
        # periodo uguale a quello dei flussi: va in value
        b = copy.deepcopy(a); b["discount_rate"]["declared_period"] = "mese"
        self.bad(b, "usare value")
        # non applicato: con calcoli presenti o esito non bloccato rifiutato
        b = copy.deepcopy(a); b["outcome"] = "PARZIALE"
        self.bad(b, "BLOCCATO_DA_DATI")
        # non ammesso accanto a un value
        c = sample(); c["discount_rate"]["declared_rate_percent"] = 6; c["discount_rate"]["declared_period"] = "mese"
        self.bad(c, "solo con value null")
        # stato non MANCANTE
        b = copy.deepcopy(a); b["discount_rate"]["status"] = "DICHIARATO"
        self.bad(b, "value null richiede stato MANCANTE")

    def test_rationale_null_allowed_placeholder_rejected(self):
        a = sample(); a["alternatives"][0]["rationale"] = None
        self.assertEqual(validate(a), [])
        for ph in ("motivazione non fornita", "Variazione richiesta dall'utente; motivazione non fornita",
                   "n.d.", "non indicato", "N/A", "-", "da definire", "nessuna motivazione"):
            b = sample(); b["alternatives"][0]["rationale"] = ph
            self.bad(b, "rationale")
        b = sample(); b["alternatives"][0]["rationale"] = "scenario di stress chiesto dal CFO"
        self.assertEqual(validate(b), [])

    def test_context_placeholders_rejected(self):
        for f in ("currency", "perspective", "baseline"):
            a = sample(); a["context"][f] = "non indicato"
            self.bad(a, f"context.{f}")
        a = sample(); a["context"]["declarations"]["taxes"] = "n.d."
        self.bad(a, "context.declarations.taxes")

    def test_net_flows_percentage_alternative_allowed_with_rationale(self):
        a = sample()
        a["alternatives"][0].update(change="-10% dei flussi netti dei periodi 1-3 (periodo 0 escluso)",
                                    rationale="variazione percentuale sui flussi netti, come chiesto dall'utente")
        self.assertEqual(validate(a), [])

    def test_rate_sensitivity_not_supported_as_alternative(self):
        for drv in ("tasso", "Tasso di sconto", "discount_rate"):
            a = sample(); a["alternatives"][0]["driver"] = drv
            self.bad(a, "variazione del tasso non è supportata")
        a = sample(); a["alternatives"][0]["driver"] = "tasso di utilizzo dell'impianto"
        self.assertEqual(validate(a), [])

    def _blocked_unknown_period(self):
        a = sample()
        a["context"]["period_unit"] = None
        a["base_flows"]["status"] = "DA_CONFERMARE"
        a["discount_rate"] = {"value": None, "period": None, "basis": None, "status": "DA_CONFERMARE",
                              "declared_rate_percent": 7, "declared_period": None,
                              "source": {"kind": "messaggio_utente", "ref": "messaggio utente 2026-12-10", "date": "2026-12-10", "examined": False}}
        a["results"] = None; a["outcome"] = "BLOCCATO_DA_DATI"
        return a

    def test_period_not_declared_blocks_and_is_da_confermare(self):
        a = self._blocked_unknown_period()
        self.assertEqual(validate(a), [])
        # flussi dichiarati senza periodo: DICHIARATO rifiutato
        b = copy.deepcopy(a); b["base_flows"]["status"] = "DICHIARATO"
        b["base_flows"]["source"] = {"kind": "messaggio_utente", "ref": "messaggio utente", "date": None, "examined": False}
        self.bad(b, "DA_CONFERMARE (o IPOTESI)")
        # flussi IPOTESI senza periodo: ammessi (stato non migliore di DA_CONFERMARE)
        b = copy.deepcopy(a); b["base_flows"]["status"] = "IPOTESI"
        self.assertEqual(validate(b), [])
        # tasso dichiarato senza periodo con stato MANCANTE: rifiutato
        b = copy.deepcopy(a); b["discount_rate"]["status"] = "MANCANTE"
        self.bad(b, "DA_CONFERMARE se il periodo")
        # DA_CONFERMARE senza il dato registrato: rifiutato
        b = copy.deepcopy(a); b["discount_rate"]["declared_rate_percent"] = None
        self.bad(b, "richiede declared_rate_percent")
        # esito non bloccato: rifiutato
        b = copy.deepcopy(a); b["outcome"] = "PARZIALE"
        self.bad(b, "BLOCCATO_DA_DATI")

    def test_rate_assumed_in_same_period_when_unit_unknown_is_rejected(self):
        a = sample(); a["context"]["period_unit"] = None; a["discount_rate"]["period"] = None
        self.bad(a, "non si assume lo stesso periodo")
        a = sample(); a["context"]["period_unit"] = None
        self.bad(a, "non si assume lo stesso periodo")

    def test_rate_declared_period_known_but_flows_period_unknown(self):
        a = self._blocked_unknown_period()
        a["discount_rate"]["declared_period"] = "anno"; a["discount_rate"]["declared_rate_percent"] = 8
        self.assertEqual(validate(a), [])
        a["discount_rate"]["status"] = "MANCANTE"
        self.bad(a, "DA_CONFERMARE se il periodo")

    def test_horizon_unknown_blocks_calculation(self):
        a = sample(); a["context"]["horizon_periods"] = None
        self.bad(a, "orizzonte non dichiarato o ambiguo")
        a["base_flows"]["status"] = "DA_CONFERMARE"
        a["results"] = None; a["outcome"] = "BLOCCATO_DA_DATI"
        a["discount_rate"] = {"value": None, "period": None, "basis": None, "status": "MANCANTE", "source": None}
        self.assertEqual(validate(a), [])

    def test_alternative_with_other_length_and_known_flows_not_stored(self):
        a = sample()
        n = a["alternatives"][1]["name"]
        a["alternatives"][1].update(values=None, status="MANCANTE")
        a["results"]["alternatives"][n] = {"npv": None, "delta": None, "status": "MANCANTE"}
        a["limits"].append("Alternativa con 5 valori dichiarati dall'utente (DICHIARATO, messaggio 2026-12-10): -1, 2, 3, 4, 5; non calcolata, orizzonte diverso dalla base")
        self.assertEqual(validate(a), [])
        b = sample(); b["alternatives"][1]["values"] = [-110000, 30000, 40000, 50000, 60000]
        self.bad(b, "stesso numero di periodi")

    def test_recompute_helper_consistent(self):
        a = sample(); a["alternatives"][0]["rule"]["factors"][1] = 0.8
        a["alternatives"][0]["values"][1] = a["base_flows"]["values"][1] * 0.8; recompute(a)
        self.assertEqual(validate(a), [])


if __name__ == "__main__":
    unittest.main()
