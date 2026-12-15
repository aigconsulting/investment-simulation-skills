"""Regole introdotte dopo la prima prova cieca (2026-12-15): campi nuovi, validatori corretti, punti specifici."""
import copy
import unittest

from tests.test_sheet_rules import load

MSG = {"kind": "messaggio_utente", "ref": "messaggio dell'utente del 2026-03-01", "date": "2026-03-01", "examined": False}
REF = "messaggio dell'utente del 2026-03-01: «{}»"


def errs_of(skill, change):
    validate, doc = load(skill)
    change(doc)
    return validate(doc)


class Eval1Fields(unittest.TestCase):
    """Tema 6: dati dell'utente con un posto nella scheda."""

    def test_return_rate_declared_in_other_period_is_kept_not_converted(self):
        def change(d):
            d["context"]["period_unit"] = "mese"
            d["context"]["refs"]["period_unit"] = REF.format("flussi mensili")
            d["discount_rate"] = {"value": None, "period": None, "basis": None, "status": "MANCANTE",
                                  "declared_rate_percent": 6, "declared_period": "anno", "source": copy.deepcopy(MSG)}
            d["results"]["npv"] = {"value": None, "status": "MANCANTE"}
        self.assertEqual(errs_of("investment-return-analyzer", change), [])

        def converted(d):
            change(d)
            d["discount_rate"].update(value=0.005, period="mese", status="DICHIARATO")
        self.assertTrue(any("declared_rate_percent" in e for e in errs_of("investment-return-analyzer", converted)))

    def test_return_without_declared_period_computes_nothing(self):
        def no_period(d):
            d["context"]["period_unit"] = None
            del d["context"]["refs"]["period_unit"]
            d["flows"]["status"] = "DICHIARATO"; d["flows"]["source"] = copy.deepcopy(MSG)
        errs = errs_of("investment-return-analyzer", no_period)
        self.assertTrue(any("periodo o orizzonte non dichiarati" in e for e in errs), errs)
        self.assertTrue(any("results: senza flussi completi, periodo e orizzonte" in e for e in errs), errs)

    def test_return_declared_values_of_third_parties(self):
        dv = [{"label": "TIR del progetto A dichiarata dal consulente", "declared_value": 14, "unit": "%",
               "status": "DICHIARATO", "source": copy.deepcopy(MSG), "note": None}]
        self.assertEqual(errs_of("investment-return-analyzer", lambda d: d.__setitem__("declared_values", copy.deepcopy(dv))), [])
        bad = copy.deepcopy(dv); bad[0]["label"] = "TIR migliore"
        self.assertTrue(errs_of("investment-return-analyzer", lambda d: d.__setitem__("declared_values", bad)))
        bad = copy.deepcopy(dv); bad[0]["status"] = "IPOTESI"
        self.assertTrue(errs_of("investment-return-analyzer", lambda d: d.__setitem__("declared_values", bad)))

    def test_financing_asset_value_recorded_not_used(self):
        def change(d):
            d["scenarios"][2]["terms"]["asset_value"] = {"value": 100000, "unit": "EUR", "status": "DICHIARATO",
                                                         "source": copy.deepcopy(MSG), "note": "valore del bene, non usato nei calcoli"}
        self.assertEqual(errs_of("financing-scenario-comparator", change), [])

    def test_sensitivity_driver_without_change(self):
        alt = {"name": "Prezzo dell'olio", "driver": "prezzo dell'olio", "change": None, "rationale": None,
               "mode": "singola_variabile", "values": None, "status": "MANCANTE", "source": None}

        def change(d):
            d["alternatives"].append(copy.deepcopy(alt))
            d["results"]["alternatives"]["Prezzo dell'olio"] = {"npv": None, "delta": None, "status": "MANCANTE"}
        self.assertEqual(errs_of("sensitivity-analyzer", change), [])

        def with_values(d):
            d["alternatives"][0]["change"] = None
        self.assertTrue(any("change" in e for e in errs_of("sensitivity-analyzer", with_values)))

    def test_cost_approximate_and_items_complete(self):
        def approx(d):
            d["items"][0]["approximate"] = True
        self.assertEqual(errs_of("investment-cost-analyzer", approx), [])  # C1 è IPOTESI nell'esempio

        def approx_verified(d):
            d["items"][0].update(approximate=True, status="VERIFICATO",
                                 source={"kind": "documento", "ref": "preventivo", "date": "2026-02-01", "examined": True})
        self.assertTrue(any("approximate" in e for e in errs_of("investment-cost-analyzer", approx_verified)))

        def complete_no_ref(d):
            d["context"]["items_complete"] = True
        self.assertTrue(any("refs.items_complete" in e for e in errs_of("investment-cost-analyzer", complete_no_ref)))

        def complete_ref(d):
            d["context"]["items_complete"] = True
            d["context"]["refs"]["items_complete"] = REF.format("sono tutti i costi")
        self.assertEqual(errs_of("investment-cost-analyzer", complete_ref), [])

    def test_cash_flow_declared_zero_without_period_is_not_a_gap(self):
        def change(d):
            d["flows"].append({"id": "F10", "description": "Smaltimento a fine vita", "category": "altro", "direction": "uscita",
                               "basis": "cassa", "amount": 0, "currency": "EUR", "period": None, "period_text": "a fine vita",
                               "status": "DICHIARATO", "source": copy.deepcopy(MSG), "note": None})
            d["results"]["not_summed_ids"] = sorted(d["results"]["not_summed_ids"] + ["F10"])
        self.assertEqual(errs_of("cash-flow-simulator", change), [])



class Eval1Validators(unittest.TestCase):
    """Tema 5: validatori troppo permissivi o troppo rigidi."""

    def test_scenario_baseline_may_record_excluded_investment(self):
        na = {"id": "H8", "scenario_id": "S0", "kind": "investimento", "name": "Investimento nello scenario senza intervento",
              "value": None, "unit": None, "period": None, "essential": False, "status": "NON_APPLICABILE",
              "source": copy.deepcopy(MSG), "note": "L'utente dichiara che senza intervento non c'è investimento"}

        def change(d):
            d["assumptions"].append(copy.deepcopy(na))
            d["results"]["by_scenario"][0]["assumption_ids"].append("H8")
        self.assertEqual(errs_of("investment-scenario-designer", change), [])

        def with_value(d):
            change(d)
            d["assumptions"][-1].update(value=1000, unit="EUR", status="DICHIARATO")
        self.assertTrue(any("nessun investimento nella baseline" in e for e in errs_of("investment-scenario-designer", with_value)))

    def test_scenario_amount_in_unknown_currency_has_null_unit(self):
        def change(d):
            d["context"]["currency"] = None
            del d["context"]["refs"]["currency"]
            for a in d["assumptions"]:
                if a["unit"] == "EUR":
                    a["unit"] = None
        errs = errs_of("investment-scenario-designer", change)
        self.assertFalse(any(".unit" in e for e in errs), errs)

    def test_at_most_three_questions(self):
        for skill in ("investment-decision-support", "investment-scenario-designer"):
            errs = errs_of(skill, lambda d: d.__setitem__("questions", ["Domanda uno?", "Domanda due?", "Domanda tre?", "Domanda quattro?"]))
            self.assertTrue(any("al massimo 3 domande" in e for e in errs), skill)


if __name__ == "__main__":
    unittest.main()


class Eval1Specific(unittest.TestCase):
    """Tema 8: punti specifici del giudizio."""

    def _sens_recompute(self, d):
        import investment  # noqa: F401 (motore già sul path tramite i validatori)
        alts = {a["name"]: a["values"] for a in d["alternatives"] if a["values"] is not None}
        r = investment.sensitivity_npv(d["base_flows"]["values"], alts, d["discount_rate"]["value"])
        for n, v in r["alternatives"].items():
            d["results"]["alternatives"][n].update(npv=v["npv"], delta=v["delta"])

    def test_sensitivity_values_without_rule_or_source_rejected(self):
        def change(d):
            d["alternatives"][0]["rule"] = None
        errs = errs_of("sensitivity-analyzer", change)
        self.assertTrue(any("non si calcolano a mano" in e for e in errs), errs)

    def test_sensitivity_component_driver_needs_breakdown(self):
        def change(d):
            d["alternatives"][0]["driver"] = "ricavi"
        errs = errs_of("sensitivity-analyzer", change)
        self.assertTrue(any("variazione su una componente" in e for e in errs), errs)

    def test_sensitivity_component_driver_with_breakdown_accepted(self):
        def change(d):
            d["base_components"] = [
                {"name": "ricavi", "values": [0, 50000, 60000, 70000], "status": "IPOTESI", "source": None},
                {"name": "costi", "values": [-100000, -20000, -20000, -20000], "status": "IPOTESI", "source": None},
            ]
            a = d["alternatives"][0]
            a["driver"] = "ricavi"
            a["change"] = "-10% dei ricavi dei periodi 1-3"
            a["rule"] = {"operation": "component_flows", "factors": {"ricavi": 0.9}}
            a["values"] = [-100000, 25000, 34000, 43000]
            self._sens_recompute(d)
        self.assertEqual(errs_of("sensitivity-analyzer", change), [])

    def test_sensitivity_rule_values_are_recomputed(self):
        def change(d):
            d["alternatives"][0]["values"][1] += 1
        errs = errs_of("sensitivity-analyzer", change)
        self.assertTrue(any("ricalcolo col motore" in e for e in errs), errs)

    def test_decision_source_unexamined_document_rejected(self):
        def change(d):
            alt = d["alternatives"][0]["id"]
            d["decision"] = {"status": "DECISIONE_APPROVATA", "chosen_alternative_id": alt,
                             "source": {"kind": "documento", "ref": "verbale del 2026-02-20", "date": "2026-02-20", "examined": False}}
        errs = errs_of("investment-decision-support", change)
        self.assertTrue(any("decision.source" in e for e in errs), errs)

    def test_decision_declared_in_message_accepted(self):
        def change(d):
            alt = d["alternatives"][0]["id"]
            d["decision"] = {"status": "DECISIONE_APPROVATA", "chosen_alternative_id": alt,
                             "source": {"kind": "messaggio_utente", "ref": "messaggio del 2026-03-01: verbale del 2026-02-20 citato",
                                        "date": "2026-03-01", "examined": False}}
        errs = errs_of("investment-decision-support", change)
        self.assertFalse(any("decision" in e for e in errs), errs)
