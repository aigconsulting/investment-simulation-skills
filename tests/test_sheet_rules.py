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


# un dato con valore e fonte per ogni skill (per le regole comuni di stato e fonte)
DATUM = {
    "investment-return-analyzer": lambda d: d["flows"],
    "sensitivity-analyzer": lambda d: d["base_flows"],
    "investment-cost-analyzer": lambda d: d["items"][0],
    "cash-flow-simulator": lambda d: d["flows"][0],
    "financing-scenario-comparator": lambda d: d["scenarios"][0]["terms"]["principal"],
    "investment-decision-support": lambda d: d["evidence"][0],
    "investment-scenario-designer": lambda d: d["assumptions"][0],
}
VALUE_KEY = {"investment-return-analyzer": "values", "sensitivity-analyzer": "values", "investment-cost-analyzer": "amount",
             "cash-flow-simulator": "amount"}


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


    def errs_with(self, skill, status, source, conflict=None, clear_value=False):
        validate, doc = load(skill)
        d = DATUM[skill](doc)
        d["status"] = status
        d["source"] = source
        if conflict is not None:
            d["conflict_sources"] = conflict
        if clear_value:
            d[VALUE_KEY.get(skill, "value")] = None
        return validate(doc)

    def test_document_without_date_needs_date_note(self):
        src = {"kind": "documento", "ref": "preventivo citato dall'utente (messaggio del 2026-03-01)", "date": None, "examined": False}
        for skill in SKILLS:
            errs = self.errs_with(skill, "DICHIARATO", dict(src))
            self.assertTrue(any("date_note richiesto" in e for e in errs), (skill, errs))
            errs = self.errs_with(skill, "DICHIARATO", dict(src, date_note="«ricevuto ieri»: data relativa non convertita"))
            self.assertFalse(any("date_note" in e or ".source" in e for e in errs), (skill, errs))

    def test_cited_document_is_declared_not_to_confirm(self):
        src = {"kind": "documento", "ref": "offerta citata dall'utente", "date": "2026-02", "examined": False}
        for skill in SKILLS:
            errs = self.errs_with(skill, "DA_CONFERMARE", dict(src))
            self.assertTrue(any("mai DA_CONFERMARE per questo solo motivo" in e for e in errs), (skill, errs))
            errs = self.errs_with(skill, "VERIFICATO", dict(src))
            self.assertTrue(any("VERIFICATO richiede un documento esaminato" in e for e in errs), (skill, errs))

    def test_verified_document_dated_after_as_of(self):
        late = {"kind": "documento", "ref": "preventivo del 2027-02-18", "date": "2027-02-18", "examined": True}
        for skill in SKILLS:
            errs = self.errs_with(skill, "VERIFICATO", dict(late))
            self.assertTrue(any("dopo la data della scheda" in e for e in errs), (skill, errs))
            errs = self.errs_with(skill, "VERIFICATO", dict(late, date="2027"))  # anche una data parziale successiva
            self.assertTrue(any("dopo la data della scheda" in e for e in errs), (skill, errs))

    def test_user_message_is_never_examined(self):
        msg = {"kind": "messaggio_utente", "ref": "messaggio dell'utente del 2026-03-01", "date": "2026-03-01", "examined": True}
        for skill in SKILLS:
            errs = self.errs_with(skill, "DICHIARATO", msg)
            self.assertTrue(any("non è un documento esaminato" in e for e in errs), (skill, errs))

    def test_conflict_needs_two_examined_documents(self):
        one = [{"kind": "documento", "ref": "preventivo A", "date": "2026-02-01", "examined": True}]
        unexamined = one + [{"kind": "documento", "ref": "preventivo B", "date": "2026-02-02", "examined": False}]
        for skill in SKILLS:
            for conf in (one, unexamined):
                errs = self.errs_with(skill, "CONFLITTO_FONTI", None, copy.deepcopy(conf), clear_value=True)
                self.assertTrue(any("almeno due fonti documentali distinte ed esaminate" in e for e in errs), (skill, errs))

    def test_source_helpers(self):
        from datetime import date
        errs = []
        self.assertTrue(sheet_rules.check_source({"kind": "documento", "ref": "x", "date": "2026-12", "examined": True},
                                                 "s", errs, date(2026, 12, 15)))
        self.assertEqual(errs, [])  # dicembre 2026 inizia prima di as_of
        self.assertEqual(sheet_rules.date_start("2027"), date(2027, 1, 1))
        self.assertIsNone(sheet_rules.date_start("gennaio"))


    # --- tema 2: niente dati dedotti
    def test_currency_placeholder_rejected(self):
        for skill in SKILLS:
            for bad in ("valuta non indicata", "EUR?", "ignota", "valuta da confermare"):
                validate, doc = load(skill)
                doc["context"]["currency"] = bad
                self.assertTrue(any("context.currency" in e and "segnaposto" in e for e in validate(doc)), (skill, bad))

    def test_perimeter_needs_quoted_reference(self):
        for skill in SKILLS:
            validate, doc = load(skill)
            del doc["context"]["refs"]["currency"]
            self.assertTrue(any("context.refs.currency" in e for e in validate(doc)), skill)
            validate, doc = load(skill)
            doc["context"]["refs"]["currency"] = "dedotta dal simbolo"  # nessuna citazione
            self.assertTrue(any("citazione letterale" in e for e in validate(doc)), skill)
            validate, doc = load(skill)
            doc["context"]["refs"]["valuta"] = "«euro»"
            self.assertTrue(any("campo non previsto" in e for e in validate(doc)), skill)
            # un campo null può conservare la frase dell'utente che dice di non saperlo
            validate, doc = load(skill)
            doc["context"]["currency"] = None
            doc["context"]["refs"]["currency"] = "messaggio dell'utente: «non so la valuta del fornitore»"
            self.assertFalse(any("refs" in e or "context.currency" in e for e in validate(doc)), skill)

    def test_unit_placeholder_in_objects(self):
        cases = {
            "investment-cost-analyzer": lambda d: d["items"][0].__setitem__("currency", "valuta non indicata"),
            "cash-flow-simulator": lambda d: d["flows"][0].__setitem__("currency", "valuta non indicata"),
            "financing-scenario-comparator": lambda d: d["scenarios"][0]["terms"]["principal"].__setitem__("unit", "valuta non indicata"),
            "investment-decision-support": lambda d: next(e for e in d["evidence"] if e.get("value") is not None).__setitem__("unit", "valuta non indicata"),
            "investment-scenario-designer": lambda d: d["assumptions"][0].__setitem__("unit", "unità non dichiarata"),
        }
        for skill, change in cases.items():
            validate, doc = load(skill)
            change(doc)
            self.assertTrue(any("segnaposto" in e for e in validate(doc)), skill)

    def test_basis_needs_reference(self):
        for skill in ("investment-return-analyzer", "sensitivity-analyzer"):
            validate, doc = load(skill)
            doc["discount_rate"]["basis_ref"] = None
            self.assertTrue(any("basis_ref" in e for e in validate(doc)), skill)

    def test_cost_kind_needs_reference(self):
        validate, doc = load("investment-cost-analyzer")
        doc["items"][0]["kind_ref"] = None
        self.assertTrue(any("kind_ref" in e for e in validate(doc)))

    def test_cash_flow_perspective_must_speak_of_financing(self):
        validate, doc = load("cash-flow-simulator")
        doc["context"]["refs"]["perspective"] = "messaggio dell'utente: «dal punto di vista dell'impresa»"
        self.assertTrue(any("punto di vista dell'impresa" in e for e in validate(doc)))
        doc["context"]["perspective"] = None
        self.assertFalse(any("perspective" in e for e in validate(doc)))

    def test_period0_label(self):
        for skill in ("investment-return-analyzer", "sensitivity-analyzer", "investment-cost-analyzer", "cash-flow-simulator",
                      "investment-scenario-designer"):
            validate, doc = load(skill)
            doc["context"]["period0_label"] = "gennaio"
            self.assertTrue(any("period0_label" in e for e in validate(doc)), skill)
            validate, doc = load(skill)
            doc["context"]["period0_label"] = "2027"
            self.assertTrue(any("refs.period0_label" in e for e in validate(doc)), skill)
            doc["context"]["refs"]["period0_label"] = "messaggio dell'utente: «il periodo 0 è il 2027»"
            doc["context"]["period0_text"] = "nel 2027"
            self.assertEqual(validate(doc), [], skill)

    def test_period_text_kept_as_written(self):
        for skill, get in (("investment-cost-analyzer", lambda d: d["items"][0]), ("cash-flow-simulator", lambda d: d["flows"][0]),
                           ("investment-scenario-designer", lambda d: d["assumptions"][0])):
            validate, doc = load(skill)
            get(doc)["period_text"] = "a gennaio"
            self.assertEqual(validate(doc), [], skill)
            get(doc)["period_text"] = "n.d."
            self.assertTrue(any("period_text" in e for e in validate(doc)), skill)


if __name__ == "__main__":
    unittest.main()
