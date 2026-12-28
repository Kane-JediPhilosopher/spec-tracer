"""Run 8: the three outcomes for a drawn arrow (confirmed, not found, cannot confirm).

The fixture package "outcomes" has classes, modules and state fields that are read
completely, and others with something the extractor cannot resolve.
"""
import json
import subprocess
import unittest
from pathlib import Path
from unittest import mock

from spectracer import check as check_module
from spectracer.check import _checker_path, check
from spectracer.modules import extract_modules
from spectracer.report import render

from default_source import setUpModule, tearDownModule      # without mypy: tests that need the default source are skipped

PACKAGE = Path(__file__).parent / "fixtures" / "outcomes"
P, H = "outcomes.parts.", "outcomes.hidden."
ENGINE, WHEEL, CAR, TRAILER = P + "Engine", P + "Wheel", P + "Car", P + "Trailer"
GARAGE, CATALOGUE, KIT, DEPOT = H + "Garage", H + "Catalogue", H + "Kit", H + "Depot"

CLASSES = "classDiagram\n    Car ..> Engine\n"
MODULES = "flowchart LR\n    hidden --> parts\n    plugins\n    legacy\n    lamp\n"
LAMP = "---\ntitle: Lamp.mode\n---\nstateDiagram-v2\n    [*] --> OFF\n    OFF --> ON : switch_on\n    ON --> OFF : switch_off\n"
DIMMER = "---\ntitle: Dimmer.level\n---\nstateDiagram-v2\n    [*] --> OFF\n    OFF --> ON : switch_on\n"


class ClassArrows(unittest.TestCase):
    def test_arrow_with_a_fact_is_confirmed(self):
        r = check(CLASSES, PACKAGE)
        self.assertTrue(r["conforms"])
        self.assertEqual(r["outcomes"], {"confirmed": 1, "not_found": 0, "cannot_confirm": 0})
        self.assertEqual(r["hallucinations"], {"classes": [], "inherits": [], "uses": []})
        self.assertEqual(r["cannot_confirm"], {"inherits": [], "uses": []})

    def test_uses_from_a_fully_read_class_is_not_found(self):
        r = check(CLASSES + "    Car ..> Wheel\n", PACKAGE)
        self.assertFalse(r["conforms"])
        self.assertEqual(r["hallucinations"]["uses"], [[CAR, WHEEL]])
        self.assertEqual(r["cannot_confirm"], {"inherits": [], "uses": []})
        self.assertEqual(r["outcomes"], {"confirmed": 1, "not_found": 1, "cannot_confirm": 0})

    def test_inheritance_from_a_fully_read_class_is_not_found(self):
        r = check(CLASSES + "    Car <|-- Trailer\n", PACKAGE)
        self.assertFalse(r["conforms"])
        self.assertEqual(r["hallucinations"]["inherits"], [[TRAILER, CAR]])
        self.assertEqual(r["cannot_confirm"], {"inherits": [], "uses": []})

    def test_uses_from_a_class_with_an_unresolved_call_cannot_be_confirmed(self):
        r = check(CLASSES + "    Garage ..> Car\n", PACKAGE)
        self.assertTrue(r["conforms"], r)                       # not an error by itself
        self.assertEqual(r["cannot_confirm"], {"inherits": [], "uses": [[GARAGE, CAR]]})
        self.assertEqual(r["hallucinations"], {"classes": [], "inherits": [], "uses": []})    # listed apart from errors
        self.assertEqual(r["outcomes"], {"confirmed": 1, "not_found": 0, "cannot_confirm": 1})
        self.assertIn("unresolved call 'vehicle.go' (outcomes/hidden.py:9)", r["cannot_confirm_because"]["uses"][GARAGE])

    def test_uses_from_a_class_with_an_unresolved_name_cannot_be_confirmed(self):
        r = check(CLASSES + "    Catalogue ..> Wheel\n", PACKAGE)
        self.assertTrue(r["conforms"], r)
        self.assertEqual(r["cannot_confirm"]["uses"], [[CATALOGUE, WHEEL]])
        self.assertEqual(r["cannot_confirm_because"]["uses"], {CATALOGUE: ["unresolved name 'Unlisted' (outcomes/hidden.py:15)"]})

    def test_inheritance_from_a_class_with_an_unresolved_base_cannot_be_confirmed(self):
        r = check(CLASSES + "    Car <|-- Kit\n", PACKAGE)
        self.assertTrue(r["conforms"], r)
        self.assertEqual(r["cannot_confirm"], {"inherits": [[KIT, CAR]], "uses": []})
        self.assertEqual(r["hallucinations"]["inherits"], [])

    def test_uncertainty_is_per_kind_of_arrow(self):
        # Kit has an unresolved base but no unresolved name or call; Garage the other way round
        r = check(CLASSES + "    Kit ..> Wheel\n    Car <|-- Garage\n", PACKAGE)
        self.assertFalse(r["conforms"])
        self.assertEqual(r["hallucinations"], {"classes": [], "inherits": [[GARAGE, CAR]], "uses": [[KIT, WHEEL]]})
        self.assertEqual(r["cannot_confirm"], {"inherits": [], "uses": []})

    def test_uncertainty_is_about_the_start_of_the_arrow_not_its_end(self):
        r = check(CLASSES + "    Car ..> Garage\n", PACKAGE)
        self.assertEqual(r["hallucinations"]["uses"], [[CAR, GARAGE]])
        self.assertEqual(r["cannot_confirm"]["uses"], [])

    def test_invented_class_is_still_not_found(self):
        r = check(CLASSES + "    class Spoiler\n", PACKAGE)
        self.assertFalse(r["conforms"])
        self.assertEqual(r["hallucinations"]["classes"], ["Spoiler"])

    def test_arrow_to_or_from_an_invented_class_is_not_found_even_when_the_start_is_uncertain(self):
        r = check(CLASSES + "    Garage ..> Spoiler\n    Spoiler ..> Garage\n    Spoiler <|-- Kit\n", PACKAGE)
        self.assertFalse(r["conforms"])
        self.assertEqual(r["hallucinations"], {"classes": ["Spoiler"], "inherits": [[KIT, "Spoiler"]],
                                               "uses": [[GARAGE, "Spoiler"], ["Spoiler", GARAGE]]})
        self.assertEqual(r["cannot_confirm"], {"inherits": [], "uses": []})

    def test_omissions_behave_as_before(self):
        r = check("classDiagram\n    class Car\n    class Engine\n", PACKAGE)
        self.assertFalse(r["conforms"])
        self.assertEqual(r["omissions"]["uses"], [{"edge": [CAR, ENGINE], "at": "outcomes/parts.py:14"}])

    def test_omission_from_an_uncertain_class_is_still_an_error(self):
        # Pinned to the coarse rule (Run 17). Under the finer rule Depot's only doubt, the call crew.assemble(), cannot
        # hide a link to Wheel, which defines no "assemble", so that arrow is not found: see test_hiding.py.
        r = check("classDiagram\n    class Engine\n    Depot ..> Wheel\n", PACKAGE, cannot_confirm="coarse")
        self.assertFalse(r["conforms"])
        self.assertEqual([o["edge"] for o in r["omissions"]["uses"]], [[DEPOT, ENGINE]])
        self.assertEqual(r["cannot_confirm"]["uses"], [[DEPOT, WHEEL]])
        self.assertEqual(r["hallucinations"]["uses"], [])

    def test_found_link_from_an_uncertain_class_is_confirmed(self):
        # Pinned to the coarse rule (Run 17), for the same reason as the test above.
        r = check("classDiagram\n    Depot ..> Engine\n    Depot ..> Wheel\n", PACKAGE, cannot_confirm="coarse")
        self.assertTrue(r["conforms"], r)
        self.assertEqual(r["outcomes"], {"confirmed": 1, "not_found": 0, "cannot_confirm": 1})
        self.assertEqual(r["cannot_confirm"]["uses"], [[DEPOT, WHEEL]])

    def test_annotations_rule_counts_unresolved_names_but_not_calls(self):
        r = check("classDiagram\n    Garage ..> Car\n    Catalogue ..> Wheel\n", PACKAGE, uses="annotations")
        self.assertEqual(r["hallucinations"]["uses"], [[GARAGE, CAR]])
        self.assertEqual(r["cannot_confirm"]["uses"], [[CATALOGUE, WHEEL]])


class ModuleArrows(unittest.TestCase):
    def test_dynamic_imports_are_listed_in_the_facts(self):
        found = {(d["from"], d["text"], d["line"]) for d in extract_modules(PACKAGE)["dynamic_imports"]}
        self.assertEqual(found, {
            ("outcomes.plugins", "importlib.import_module('outcomes.' + name)", 6),
            ("outcomes.legacy", "__import__(name)", 6),
            ("outcomes.legacy", "fetch(name)", 10),          # import_module under another name
        })

    def test_confirmed_import(self):
        r = check(MODULES, PACKAGE)
        self.assertTrue(r["conforms"], r)
        self.assertEqual(r["outcomes"], {"confirmed": 1, "not_found": 0, "cannot_confirm": 0})
        self.assertEqual(r["cannot_confirm"], {"imports": []})

    def test_import_from_a_fully_read_module_is_not_found(self):
        r = check(MODULES + "    parts --> hidden\n", PACKAGE)
        self.assertFalse(r["conforms"])
        self.assertEqual(r["hallucinations"]["imports"], [["outcomes.parts", "outcomes.hidden"]])
        self.assertEqual(r["cannot_confirm"]["imports"], [])

    def test_import_from_a_module_with_a_dynamic_import_cannot_be_confirmed(self):
        r = check(MODULES + "    plugins --> parts\n    legacy --> lamp\n", PACKAGE)
        self.assertTrue(r["conforms"], r)
        self.assertEqual(r["cannot_confirm"]["imports"], [["outcomes.plugins", "outcomes.parts"], ["outcomes.legacy", "outcomes.lamp"]])
        self.assertEqual(r["hallucinations"], {"modules": [], "imports": []})
        self.assertEqual(r["outcomes"], {"confirmed": 1, "not_found": 0, "cannot_confirm": 2})
        self.assertEqual(r["cannot_confirm_because"]["imports"]["outcomes.plugins"],
                         ["dynamic import \"importlib.import_module('outcomes.' + name)\" (outcomes/plugins.py:6)"])

    def test_import_to_or_from_an_invented_module_is_not_found(self):
        r = check(MODULES + "    plugins --> billing\n    billing --> parts\n", PACKAGE)
        self.assertFalse(r["conforms"])
        self.assertEqual(r["hallucinations"], {"modules": ["billing"], "imports": [["outcomes.plugins", "billing"], ["billing", "outcomes.parts"]]})
        self.assertEqual(r["cannot_confirm"]["imports"], [])

    def test_omitted_import_is_still_an_error(self):
        r = check("flowchart LR\n    hidden\n    parts\n    plugins --> parts\n", PACKAGE)
        self.assertFalse(r["conforms"])
        self.assertEqual([o["edge"] for o in r["omissions"]["imports"]], [["outcomes.hidden", "outcomes.parts"]])


class StateArrows(unittest.TestCase):
    def test_confirmed_transitions(self):
        for text in (LAMP, DIMMER):
            # pinned to the result of before Run 21, which lists transitions only; the result of the new default is in test_state_doubt.py
            r = check(text, PACKAGE, state_cannot_confirm="arrows")
            self.assertTrue(r["conforms"], r)
            self.assertEqual(r["outcomes"]["not_found"] + r["outcomes"]["cannot_confirm"], 0)
            self.assertEqual(r["cannot_confirm"], {"transitions": []})
        self.assertEqual(check(LAMP, PACKAGE)["outcomes"]["confirmed"], 3)       # the start arrow counts as one

    def test_transition_of_a_fully_read_field_is_not_found(self):
        r = check(LAMP + "    ON --> BROKEN\n", PACKAGE)
        self.assertFalse(r["conforms"])
        self.assertEqual(r["hallucinations"]["transitions"], [["ON", "BROKEN"]])
        self.assertEqual(r["cannot_confirm"]["transitions"], [])

    def test_transition_of_a_field_with_an_unknown_write_cannot_be_confirmed(self):
        r = check(DIMMER + "    ON --> BROKEN\n    [*] --> ON\n", PACKAGE)
        self.assertTrue(r["conforms"], r)
        self.assertEqual(r["cannot_confirm"]["transitions"], [["ON", "BROKEN"], ["[*]", "ON"]])
        self.assertEqual(r["hallucinations"], {"states": [], "transitions": [], "labels": []})
        self.assertEqual(r["outcomes"], {"confirmed": 2, "not_found": 0, "cannot_confirm": 2})
        self.assertEqual(r["cannot_confirm_because"]["transitions"]["ON"], ["write 'self.level = saved' (outcomes/lamp.py:36)"])

    def test_transition_to_an_invented_state_is_not_found(self):
        r = check(DIMMER + "    ON --> MELTED\n", PACKAGE)
        self.assertFalse(r["conforms"])
        self.assertEqual(r["hallucinations"]["states"], ["MELTED"])
        self.assertEqual(r["hallucinations"]["transitions"], [["ON", "MELTED"]])
        self.assertEqual(r["cannot_confirm"]["transitions"], [])

    def test_method_label_with_no_fact_is_an_error_even_when_the_transition_cannot_be_confirmed(self):
        # pinned to the rule of before Run 21; the outcome under the new default is in test_state_doubt.py
        r = check(DIMMER + "    ON --> BROKEN : restore\n", PACKAGE, state_cannot_confirm="arrows")
        self.assertFalse(r["conforms"])
        self.assertEqual(r["cannot_confirm"]["transitions"], [["ON", "BROKEN"]])
        self.assertEqual(r["hallucinations"]["labels"], [["ON --> BROKEN", "restore"]])

    def test_omitted_transition_is_still_an_error(self):
        r = check("---\ntitle: Dimmer.level\n---\nstateDiagram-v2\n    [*] --> OFF\n    ON --> BROKEN\n", PACKAGE)
        self.assertFalse(r["conforms"])
        self.assertEqual([o["edge"] for o in r["omissions"]["transitions"]], [["OFF", "ON"]])


class DecidedInLean(unittest.TestCase):
    PAYLOAD = {
        "diagram": {"classes": ["A", "B", "C", "Ghost"], "inherits": [["B", "A"], ["C", "A"]],
                    "uses": [["A", "B"], ["A", "C"], ["B", "C"], ["A", "Ghost"], ["Ghost", "A"], ["A", "Elsewhere"]]},
        "code": {"classes": ["A", "B", "C", "Elsewhere2"], "inherits": [["B", "A"]], "uses": [["A", "B"]]},
        "uncertain": {"inherits": ["C"], "uses": ["A", "Ghost"]},
    }

    def run_checker(self, payload):
        done = subprocess.run([str(_checker_path())], input=json.dumps(payload), capture_output=True, text=True)
        return done.returncode, json.loads(done.stdout) if done.stdout else None

    def test_the_lean_program_makes_the_split(self):
        code, f = self.run_checker(self.PAYLOAD)
        self.assertEqual(code, 1)
        self.assertEqual(f["confirmedInherits"], [["B", "A"]])
        self.assertEqual(f["cannotConfirmInherits"], [["C", "A"]])
        self.assertEqual(f["hallucinatedInherits"], [])
        self.assertEqual(f["confirmedUses"], [["A", "B"]])
        self.assertEqual(f["cannotConfirmUses"], [["A", "C"]])
        # B is not uncertain; Ghost and Elsewhere are not in the code, whatever the uncertain list says
        self.assertEqual(f["hallucinatedUses"], [["B", "C"], ["A", "Ghost"], ["Ghost", "A"], ["A", "Elsewhere"]])
        self.assertEqual(f["hallucinatedClasses"], ["Ghost"])

    def test_cannot_confirm_alone_does_not_fail(self):
        payload = {"diagram": {"classes": ["A", "C"], "inherits": [], "uses": [["A", "C"]]},
                   "code": {"classes": ["A", "C"], "inherits": [], "uses": []},
                   "uncertain": {"inherits": [], "uses": ["A"]}}
        code, f = self.run_checker(payload)
        self.assertEqual((code, f["conforms"], f["cannotConfirmUses"]), (0, True, [["A", "C"]]))
        payload["uncertain"]["uses"] = []
        code, f = self.run_checker(payload)
        self.assertEqual((code, f["conforms"], f["hallucinatedUses"]), (1, False, [["A", "C"]]))

    def test_input_without_the_uncertain_lists_is_refused(self):
        payload = {k: v for k, v in self.PAYLOAD.items() if k != "uncertain"}
        code, _ = self.run_checker(payload)
        self.assertEqual(code, 2)

    def test_python_sends_the_uncertain_elements_and_reports_what_lean_returns(self):
        sent = {}
        real = check_module._lean

        def spy(payload):
            sent.update(payload)
            return real(payload)

        # Pinned to the coarse rule (Run 17): under the finer rule Python sends fewer uncertain classes and, beside
        # them, single links; what it sends then is tested in test_hiding.py.
        with mock.patch.object(check_module, "_lean", spy):
            r = check(CLASSES + "    Garage ..> Car\n    Car ..> Wheel\n    Car <|-- Kit\n", PACKAGE, cannot_confirm="coarse")
        self.assertEqual(sent["uncertain"], {"inherits": [KIT], "uses": [CATALOGUE, DEPOT, GARAGE]})
        self.assertEqual(sent["diagram"]["uses"], [[CAR, ENGINE], [GARAGE, CAR], [CAR, WHEEL]])    # sent unsplit
        answer = real(sent)
        self.assertEqual(r["hallucinations"]["uses"], answer["hallucinatedUses"])
        self.assertEqual(r["cannot_confirm"], {"inherits": answer["cannotConfirmInherits"], "uses": answer["cannotConfirmUses"]})
        self.assertEqual(r["conforms"], answer["conforms"])

    def test_python_follows_lean_even_if_lean_said_otherwise(self):
        fake = {"conforms": True, "hallucinatedClasses": [], "hallucinatedInherits": [], "hallucinatedUses": [],
                "cannotConfirmInherits": [], "cannotConfirmUses": [[CAR, WHEEL]], "confirmedInherits": [],
                "confirmedUses": [[CAR, ENGINE]], "omittedInherits": [], "omittedUses": []}
        with mock.patch.object(check_module, "_lean", lambda payload: fake):
            r = check(CLASSES + "    Car ..> Wheel\n", PACKAGE)
        self.assertEqual((r["conforms"], r["cannot_confirm"]["uses"], r["outcomes"]),
                         (True, [[CAR, WHEEL]], {"confirmed": 1, "not_found": 0, "cannot_confirm": 1}))


class ReportShowsThreeOutcomes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.diagram = CLASSES + "    Garage ..> Car\n    Car ..> Wheel\n"
        cls.text = render(check(cls.diagram, PACKAGE), cls.diagram, "outcomes.mmd", PACKAGE)
        cls.sections = {part.split("\n", 1)[0].strip(): part for part in cls.text.split("\n## ")}

    def test_verdict_line_counts_the_unconfirmed_arrows(self):
        verdict = next(l for l in self.text.splitlines() if l.startswith("**Verdict:**"))
        self.assertIn("**does not conform**", verdict)
        self.assertIn("1 drawn arrow could not be confirmed and is unverified", verdict)

    def test_counts_of_the_three_outcomes(self):
        self.assertIn("**Drawn arrows:** 1 confirmed, 1 not found, 1 could not be confirmed (unverified).", self.text)

    def test_unconfirmed_arrow_has_its_own_section_and_is_labelled_unverified(self):
        section = self.sections["Could not be confirmed (unverified)"]
        # Since Run 15 the wording depends on the source of class links. mypy lists the same call itself, first,
        # as a "call on unknown type"; our own reading of call sites then adds the "unresolved call".
        why = {"spectracer.extract": "unresolved call 'vehicle.go' (outcomes/hidden.py:9)",
               "mypy": "call on unknown type 'vehicle.go' (outcomes/hidden.py:9), and 1 more"}[check(self.diagram, PACKAGE)["facts_source"]["tool"]]
        line = f"- link: {GARAGE} uses {CAR} — unverified; it could be hiding at: {why}"
        self.assertIn(line, section)
        self.assertIn("they are not checked", section)

    def test_arrow_without_a_fact_is_never_shown_as_checked(self):
        # the unconfirmed arrow appears once outside the diagram itself, in the unverified section
        outside = [name for name, part in self.sections.items() if f"{GARAGE} uses {CAR}" in part]
        self.assertEqual(outside, ["Could not be confirmed (unverified)"])
        self.assertNotIn(f"{GARAGE} uses {CAR}", self.sections["In the diagram, not in the code"])
        label = next(l for l in self.text.splitlines() if l.startswith("**Label: statically checked.**"))
        self.assertIn('does not cover the arrows listed under "Could not be confirmed" (1 here)', label)

    def test_not_found_arrow_stays_an_error(self):
        self.assertIn(f"- link: {CAR} uses {WHEEL}", self.sections["In the diagram, not in the code"])
        self.assertNotIn(f"{CAR} uses {WHEEL}", self.sections["Could not be confirmed (unverified)"])

    def test_conforming_report_with_an_unconfirmed_arrow_says_so(self):
        diagram = CLASSES + "    Garage ..> Car\n"
        text = render(check(diagram, PACKAGE), diagram, "outcomes.mmd")
        self.assertIn("the diagram **conforms** to the code (decided by the Lean checker). 1 drawn arrow could not be confirmed and is unverified.", text)

    def test_clean_report_says_none(self):
        text = render(check(CLASSES, PACKAGE), CLASSES, "outcomes.mmd")
        self.assertIn("0 drawn arrows could not be confirmed.", text)
        self.assertIn("## Could not be confirmed (unverified)", text)
        self.assertNotIn("does not cover", text)

    def test_state_and_module_reports(self):
        diagram = DIMMER + "    ON --> BROKEN\n"
        text = render(check(diagram, PACKAGE), diagram, "dimmer.mmd", PACKAGE)
        self.assertIn("- link: ON --> BROKEN — unverified; it could be hiding at: write 'self.level = saved' (outcomes/lamp.py:36)", text)
        diagram = MODULES + "    plugins --> parts\n"
        text = render(check(diagram, PACKAGE), diagram, "modules.mmd", PACKAGE)
        self.assertIn("- link: outcomes.plugins imports outcomes.parts — unverified; it could be hiding at: dynamic import", text)
        self.assertIn("1 drawn arrow could not be confirmed and is unverified", text)


if __name__ == "__main__":
    unittest.main()
