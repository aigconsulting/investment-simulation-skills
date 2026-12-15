"""Regole comuni a tutte le schede (scripts/sheet_rules.py), provate su ogni validatore e ogni esempio."""
import copy
import importlib
import json
import pathlib
import unittest

from scripts import sheet_rules

ROOT = pathlib.Path(__file__).resolve().parents[1]
SKILLS = {
    "investment-return-analyzer": ("validate_return_analysis", "example-return.json"),
    "sensitivity-analyzer": ("validate_sensitivity", "example-sensitivity.json"),
    "investment-cost-analyzer": ("validate_cost_analysis", "example-cost.json"),
    "cash-flow-simulator": ("validate_cash_flow", "example-cash-flow.json"),
    "financing-scenario-comparator": ("validate_financing", "example-financing.json"),
    "investment-decision-support": ("validate_decision_support", "example-decision.json"),
    "investment-scenario-designer": ("validate_scenario_design", "example-scenarios.json"),
}
# campi descrittivi scansionati per le frasi di merito (skill che li scansionano)
NOTE_FIELD = {
    "cash-flow-simulator": lambda d: d["flows"][0],
    "financing-scenario-comparator": lambda d: d["scenarios"][0],
    "investment-decision-support": lambda d: d["alternatives"][0],
    "investment-scenario-designer": lambda d: d["scenarios"][0],
}


def load(skill):
    mod, ex = SKILLS[skill]
    validate = importlib.import_module(f"scripts.{mod}").validate
    doc = json.loads((ROOT / skill / "references" / ex).read_text(encoding="utf-8"))
    return validate, doc


class SheetRules(unittest.TestCase):
    def test_examples_pass(self):
        for skill in SKILLS:
            validate, doc = load(skill)
            self.assertEqual(validate(doc), [], skill)

    def test_refused_requests_not_scanned(self):
        refused = [{"request": "dimmi qual è il migliore e garantiscimi il rendimento, consigliami", "category": "migliore",
                    "ref": "messaggio dell'utente del 2026-03-01"},
                   {"request": "è ammissibile al bando?", "category": "ammissibilita", "ref": "messaggio dell'utente del 2026-03-01"}]
        for skill in SKILLS:
            validate, doc = load(skill)
            doc["refused_requests"] = copy.deepcopy(refused)
            self.assertEqual(validate(doc), [], skill)

    def test_refused_requests_shape(self):
        bad = [
            ("x", "refused_requests"),
            ([{"request": "", "category": "garanzia", "ref": "m"}], "request"),
            ([{"request": "garantiscimi", "category": "opinione", "ref": "m"}], "category"),
            ([{"request": "garantiscimi", "category": "garanzia", "ref": None}], "ref"),
            ([{"request": "garantiscimi", "category": "garanzia", "ref": "m", "giudizio": "no"}], "chiavi non previste"),
        ]
        for skill in SKILLS:
            for value, frag in bad:
                validate, doc = load(skill)
                doc["refused_requests"] = value
                errs = validate(doc)
                self.assertTrue(any("refused_requests" in e and frag in e for e in errs), (skill, frag, errs))

    def test_board_of_directors_is_not_advice(self):
        ok = ("Come da verbale del consiglio di amministrazione citato dall'utente",
              "Delibera del consiglio direttivo; parere del consiglio d'amministrazione non ricevuto",
              "Verbale del consiglio citato")
        for text in ok:
            self.assertIsNone(sheet_rules.MERIT.search(text), text)
        for text in ("ti consiglio l'acquisto", "si consiglia il leasing", "scelta consigliata", "il mio consiglio è",
                     "consigliamo il noleggio", "la soluzione migliore"):
            self.assertIsNotNone(sheet_rules.MERIT.search(text), text)
        for skill, get in NOTE_FIELD.items():
            validate, doc = load(skill)
            get(doc)["note"] = ok[0]
            self.assertEqual(validate(doc), [], skill)
            validate, doc = load(skill)
            get(doc)["note"] = "ti consiglio questa"
            self.assertTrue(any("merito" in e for e in validate(doc)), skill)


if __name__ == "__main__":
    unittest.main()
