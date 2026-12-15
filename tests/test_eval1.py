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


if __name__ == "__main__":
    unittest.main()
