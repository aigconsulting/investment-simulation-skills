"""Regola comune degli Esiti (tema 1 della prima prova cieca): stesso testo in ogni SKILL.md, esito atteso unico,
COMPLETO raggiungibile in ogni skill."""
import re
import unittest

from scripts import sheet_rules
from tests.complete_fixtures import BUILDERS
from tests.test_sheet_rules import ROOT, SKILLS


def esiti_section(skill):
    text = (ROOT / skill / "SKILL.md").read_text(encoding="utf-8")
    m = re.search(r"^## Esiti\n.*?(?=^## )", text, re.S | re.M)
    return m.group(0) if m else None


class Outcomes(unittest.TestCase):
    def test_esiti_section_identical_in_every_skill(self):
        sections = {skill: esiti_section(skill) for skill in SKILLS}
        for skill, sec in sections.items():
            self.assertIsNotNone(sec, f"{skill}: manca la sezione ## Esiti")
        first = sections["investment-return-analyzer"]
        for skill, sec in sections.items():
            self.assertEqual(sec, first, f"{skill}: la sezione Esiti differisce dal testo comune")
        for skill in SKILLS:
            text = (ROOT / skill / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn("## Applicazione degli esiti", text, skill)

    def test_expected_outcome_rule(self):
        e = sheet_rules.expected_outcome
        self.assertEqual(e(False, False, []), "BLOCCATO_DA_DATI")
        self.assertEqual(e(False, True, []), "BLOCCATO_DA_FONTI")
        self.assertEqual(e(True, False, ["x"]), "PARZIALE")
        self.assertEqual(e(True, False, []), "COMPLETO")

    def test_complete_reachable_in_every_skill(self):
        self.assertEqual(set(BUILDERS), set(SKILLS))
        for skill, build in BUILDERS.items():
            validate, doc = build()
            self.assertEqual(doc["outcome"], "COMPLETO")
            self.assertEqual(validate(doc), [], skill)

    def test_complete_rejected_as_partial_and_vice_versa(self):
        for skill, build in BUILDERS.items():
            validate, doc = build()
            doc["outcome"] = "PARZIALE"
            doc["outcome_reason"] = "motivo di prova"
            errs = validate(doc)
            self.assertTrue(any("l'esito è COMPLETO" in x for x in errs), f"{skill}: {errs}")

    def test_example_outcome_is_the_expected_one(self):
        from tests.test_sheet_rules import load
        for skill in SKILLS:
            validate, doc = load(skill)
            for other in sheet_rules.OUTCOMES:
                if other == doc["outcome"]:
                    continue
                d = dict(doc, outcome=other, outcome_reason="motivo di prova")
                self.assertTrue(any(x.startswith("outcome") for x in validate(d)), f"{skill}: {other} accettato")


if __name__ == "__main__":
    unittest.main()
