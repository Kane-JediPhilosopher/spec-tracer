"""Run 17: a false "uses" arrow A to B is "cannot confirm" only if a doubt in A could hide a link to B.

The fixture package "hiding" has one class per kind of doubt (cases.py) and classes that are used by
none of them (parts.py), so every arrow drawn here is false. Each kind is tested in both directions
(could hide; could not), with both sources of class links. The coarse rule, behind its switch, is
tested here and, on the older tests, in test_coarse_rule.py.
"""
import json
import os
import subprocess
import unittest
from pathlib import Path
from unittest import mock

from spectracer import check as check_module
from spectracer import hiding
from spectracer.check import _checker_path, check
from spectracer.modules import extract_modules
from spectracer.mypy_facts import PINNED, available, mypy_facts
from spectracer.report import render

from default_source import setUpModule, tearDownModule, under_ast      # without mypy: tests that need the default source are skipped

HERE = Path(__file__).parent
PACKAGE = HERE / "fixtures" / "hiding"
OUTCOMES = HERE / "fixtures" / "outcomes"
C, P = "hiding.cases.", "hiding.parts."
NOTE = "worked out by unproved Python"


def arrow(start: str, end: str) -> str:
    return f"classDiagram\n    {start} ..> {end}\n"


class EachKindInBothDirections(unittest.TestCase):
    """With the default source of class links; the same tests run with the extractor (class at the end)."""

    def outcome(self, start: str, end: str, **options) -> str:
        r = check(arrow(start, end), PACKAGE, **options)
        self.assertEqual(r["outcomes"]["confirmed"], 0)                    # nothing here is a real link
        self.assertEqual(r["cannot_confirm_rule"], options.get("cannot_confirm", "fine"))
        self.assertEqual(r["conforms"], r["outcomes"]["not_found"] == 0)
        if r["outcomes"]["cannot_confirm"]:
            self.assertEqual(r["cannot_confirm"]["uses"], [[C + start, P + end]])
            return "cannot confirm"
        self.assertEqual(r["hallucinations"]["uses"], [[C + start, P + end]])
        return "not found"

    def reasons(self, start: str, end: str) -> list[dict]:
        r = check(arrow(start, end), PACKAGE)
        self.assertEqual([w["edge"] for w in r["cannot_confirm_why"]["uses"]], [[C + start, P + end]])
        self.assertIn("unproved Python", r["cannot_confirm_why"]["worked_out_by"])
        return r["cannot_confirm_why"]["uses"][0]["because"]

    # kind 1: an unresolved name
    def test_unresolved_name_could_hide_a_link_to_any_class(self):
        for end in ("Engine", "Wheel", "Gear", "Base", "Leaf", "Lonely"):
            with self.subTest(end=end):
                self.assertEqual(self.outcome("UnresolvedName", end), "cannot confirm")
        found = self.reasons("UnresolvedName", "Lonely")
        self.assertEqual([(f["doubt"], f["could_hide"]) for f in found], [("unresolved name 'Missing' (hiding/cases.py:8)", "any link")])
        self.assertIn("could stand for any class", found[0]["why"])

    def test_unresolved_name_cannot_hide_a_link_to_a_class_that_is_not_in_the_code(self):
        r = check("classDiagram\n    UnresolvedName ..> Spoiler\n", PACKAGE)
        self.assertEqual(r["hallucinations"]["uses"], [[C + "UnresolvedName", "Spoiler"]])
        self.assertEqual(r["cannot_confirm"]["uses"], [])

    # kind 2: a call of an unknown object
    def test_call_of_an_unknown_object_could_hide_a_link_to_any_class(self):
        for start in ("CallsParameter", "CallsAttribute"):
            for end in ("Engine", "Wheel", "Leaf", "Lonely"):
                with self.subTest(start=start, end=end):
                    self.assertEqual(self.outcome(start, end), "cannot confirm")
        for start, text in (("CallsParameter", "'factory' (hiding/cases.py:16)"), ("CallsAttribute", "'self.factory' (hiding/cases.py:26)")):
            found = self.reasons(start, "Lonely")
            self.assertTrue(found and all(f["could_hide"] == "any link" and "could construct any class" in f["why"] for f in found), found)
            self.assertTrue(all(f["doubt"].endswith(text) for f in found), found)

    def test_call_of_an_unknown_object_cannot_hide_an_annotation(self):
        # under the older "annotations" rule for uses, calls were never a doubt; that has not changed
        for start in ("CallsParameter", "CallsAttribute", "CallsSpin"):
            with self.subTest(start=start):
                self.assertEqual(self.outcome(start, "Wheel", uses="annotations"), "not found")
        self.assertEqual(self.outcome("UnresolvedName", "Wheel", uses="annotations"), "cannot confirm")

    # kind 3: a call x.m() on a value of unknown type
    COULD = [("CallsSpin", "Wheel", "spin", "Wheel"),             # a method
             ("CallsSize", "Wheel", "size", "Wheel"),             # a class attribute
             ("CallsTeeth", "Gear", "teeth", "Gear"),             # an attribute assigned on self
             ("CallsPing", "Base", "ping", "Base"),               # the class itself
             ("CallsPing", "Middle", "ping", "Base"),             # an ancestor defines it
             ("CallsPing", "Leaf", "ping", "Base"),               # an ancestor's ancestor
             ("CallsPing", "Sibling", "ping", "Base"),
             ("CallsPong", "Leaf", "pong", "Leaf"),
             ("CallsPong", "Middle", "pong", "Leaf"),             # a descendant defines it
             ("CallsPong", "Base", "pong", "Leaf"),               # a descendant's descendant
             ("CallsOnAny", "Wheel", "spin", "Wheel"),
             ("CallsThroughAttribute", "Engine", "start", "Engine")]
    COULD_NOT = [("CallsSpin", "Engine"), ("CallsSpin", "Gear"), ("CallsSpin", "Base"), ("CallsSpin", "Lonely"),
                 ("CallsSize", "Engine"), ("CallsSize", "Gear"),
                 ("CallsTeeth", "Wheel"), ("CallsTeeth", "Lonely"),
                 ("CallsPing", "Wheel"), ("CallsPing", "Lonely"),
                 ("CallsPong", "Sibling"),                         # a sibling is neither an ancestor nor a descendant of Leaf
                 ("CallsPong", "Wheel"), ("CallsPong", "Lonely"),
                 ("CallsOnAny", "Engine"), ("CallsOnAny", "Lonely"),
                 ("CallsThroughAttribute", "Wheel"), ("CallsThroughAttribute", "Lonely")]

    def test_call_on_an_unknown_value_could_hide_a_link_to_a_class_whose_family_defines_the_member(self):
        for start, end, member, definer in self.COULD:
            with self.subTest(start=start, end=end):
                self.assertEqual(self.outcome(start, end), "cannot confirm")
                found = self.reasons(start, end)
                self.assertTrue(found and all((f["could_hide"], f["member"], f["defined_by"]) == ("this link", member, [P + definer]) for f in found), found)
                self.assertIn(f"{P}{definer} defines a member named {member!r}", found[0]["why"])

    def test_call_on_an_unknown_value_cannot_hide_a_link_to_any_other_class(self):
        for start, end in self.COULD_NOT:
            with self.subTest(start=start, end=end):
                self.assertEqual(self.outcome(start, end), "not found")

    def test_class_with_no_doubt_gives_not_found(self):
        for end in ("Engine", "Wheel", "Lonely"):
            self.assertEqual(self.outcome("Plain", end), "not found")

    def test_one_diagram_with_both_outcomes_from_one_class(self):
        r = check("classDiagram\n    CallsPong ..> Middle\n    CallsPong ..> Sibling\n    CallsPong ..> Lonely\n", PACKAGE)
        self.assertFalse(r["conforms"])
        self.assertEqual(r["cannot_confirm"]["uses"], [[C + "CallsPong", P + "Middle"]])
        self.assertEqual(r["hallucinations"]["uses"], [[C + "CallsPong", P + "Sibling"], [C + "CallsPong", P + "Lonely"]])
        self.assertEqual(r["outcomes"], {"confirmed": 0, "not_found": 2, "cannot_confirm": 1})
        self.assertEqual(list(r["cannot_confirm_because"]["uses"]), [C + "CallsPong"])

    # the switch
    def test_the_coarse_rule_is_restored_by_argument_and_by_environment(self):
        for start, end in self.COULD_NOT:
            with self.subTest(start=start, end=end):
                self.assertEqual(self.outcome(start, end, cannot_confirm="coarse"), "cannot confirm")
        self.assertEqual(self.outcome("Plain", "Wheel", cannot_confirm="coarse"), "not found")
        with mock.patch.dict(os.environ, {"SPECTRACER_CANNOT_CONFIRM": "coarse"}):
            by_environment = check(arrow("CallsSpin", "Engine"), PACKAGE)
        by_argument = check(arrow("CallsSpin", "Engine"), PACKAGE, cannot_confirm="coarse")
        self.assertEqual(json.dumps(by_environment), json.dumps(by_argument))
        self.assertEqual(by_argument["cannot_confirm_rule"], "coarse")
        self.assertNotIn("cannot_confirm_why", by_argument)
        with self.assertRaises(ValueError):
            check(arrow("CallsSpin", "Engine"), PACKAGE, cannot_confirm="medium")

    def test_written_the_old_way_the_coarse_result_has_no_new_key(self):
        named = check(arrow("CallsSpin", "Engine"), PACKAGE, cannot_confirm="coarse")
        old = check(arrow("CallsSpin", "Engine"), PACKAGE, cannot_confirm="coarse", record="legacy")
        self.assertNotIn("cannot_confirm_rule", old)
        named.pop("cannot_confirm_rule")
        if old.get("facts_source", {}).get("tool") != "mypy":       # written the old way, the extractor is not named either
            named.pop("facts_source")
        self.assertEqual(json.dumps(named), json.dumps(old))
        self.assertEqual(check(arrow("CallsSpin", "Engine"), PACKAGE, record="legacy")["cannot_confirm_rule"], "fine")   # the new rule is always named

    def test_both_rules_agree_on_everything_but_the_split(self):
        diagram = "classDiagram\n" + "".join(f"    {a} ..> {b}\n" for a, b in self.COULD_NOT + [(a, b) for a, b, _, _ in self.COULD])
        fine, coarse = check(diagram, PACKAGE), check(diagram, PACKAGE, cannot_confirm="coarse")
        self.assertEqual(len(coarse["cannot_confirm"]["uses"]), len(self.COULD) + len(self.COULD_NOT))
        self.assertEqual(len(fine["cannot_confirm"]["uses"]), len(self.COULD))
        self.assertEqual(len(fine["hallucinations"]["uses"]), len(self.COULD_NOT))
        for key in ("kind", "uses_rule", "decided_by", "omissions", "unknown", "unchecked_labels", "coverage", "facts_source"):
            self.assertEqual(fine[key], coarse[key], key)
        self.assertEqual(fine["cannot_confirm"]["inherits"], coarse["cannot_confirm"]["inherits"])


class WhatPythonSendsAndLeanDecides(unittest.TestCase):
    def sent(self, diagram: str, package: Path, **options):
        seen = {}
        real = check_module._lean

        def spy(payload):
            seen.update(json.loads(json.dumps(payload)))
            return real(payload)

        with mock.patch.object(check_module, "_lean", spy):
            result = check(diagram, package, **options)
        return seen, result, real

    def test_python_sends_the_classes_that_could_hide_anything_and_the_single_links(self):
        sent, r, real = self.sent(arrow("CallsPong", "Middle") + "    CallsPong ..> Sibling\n    UnresolvedName ..> Lonely\n", PACKAGE)
        uncertain = sent["uncertain"]
        self.assertEqual(uncertain["uses"], [C + "CallsAttribute", C + "CallsParameter", C + "UnresolvedName"])
        pairs = [tuple(p) for p in uncertain["usesPairs"]]
        self.assertEqual([b for a, b in pairs if a == C + "CallsPong"], [P + "Base", P + "Leaf", P + "Middle"])      # in the order of the code's classes
        self.assertEqual([b for a, b in pairs if a == C + "CallsSpin"], [P + "Wheel"])
        self.assertEqual([b for a, b in pairs if a == C + "CallsPing"], [P + "Base", P + "Leaf", P + "Middle", P + "Sibling"])
        self.assertEqual({a for a, b in pairs}, {C + name for name in ("CallsSpin", "CallsSize", "CallsTeeth", "CallsPing", "CallsPong", "CallsOnAny", "CallsThroughAttribute")})
        self.assertEqual(sent["diagram"]["uses"], [[C + "CallsPong", P + "Middle"], [C + "CallsPong", P + "Sibling"], [C + "UnresolvedName", P + "Lonely"]])   # sent unsplit
        answer = real(sent)                             # the split in the result is Lean's
        self.assertEqual(r["cannot_confirm"]["uses"], answer["cannotConfirmUses"])
        self.assertEqual(r["hallucinations"]["uses"], answer["hallucinatedUses"])
        self.assertEqual(answer["cannotConfirmUses"], [[C + "CallsPong", P + "Middle"], [C + "UnresolvedName", P + "Lonely"]])
        self.assertEqual(answer["hallucinatedUses"], [[C + "CallsPong", P + "Sibling"]])

    def test_under_the_coarse_rule_python_sends_what_it_sent_before(self):
        sent, _, _ = self.sent(arrow("CallsPong", "Middle"), PACKAGE, cannot_confirm="coarse")
        self.assertEqual(sorted(sent["uncertain"]), ["inherits", "uses"])               # no single links
        self.assertEqual(sent["uncertain"]["uses"], [C + name for name in ("CallsAttribute", "CallsOnAny", "CallsParameter", "CallsPing", "CallsPong", "CallsSize",
                                                                          "CallsSpin", "CallsTeeth", "CallsThroughAttribute", "UnresolvedName")])

    def test_everything_listed_for_the_finer_rule_is_uncertain_under_the_coarse_rule(self):
        # the condition of the Lean lemma hallucinatedUses_finer
        fine, _, _ = self.sent(arrow("CallsPong", "Middle"), PACKAGE)
        coarse, _, _ = self.sent(arrow("CallsPong", "Middle"), PACKAGE, cannot_confirm="coarse")
        self.assertLessEqual(set(fine["uncertain"]["uses"]), set(coarse["uncertain"]["uses"]))
        self.assertLessEqual({a for a, b in fine["uncertain"]["usesPairs"]}, set(coarse["uncertain"]["uses"]))
        self.assertEqual(fine["uncertain"]["inherits"], coarse["uncertain"]["inherits"])

    def test_the_outcomes_fixture_under_the_finer_rule(self):
        # the diagram of test_outcomes.DecidedInLean, which is pinned to the coarse rule there
        h, p = "outcomes.hidden.", "outcomes.parts."
        sent, r, _ = self.sent("classDiagram\n    Car ..> Engine\n    Garage ..> Car\n    Car ..> Wheel\n    Car <|-- Kit\n    Depot ..> Wheel\n", OUTCOMES)
        self.assertEqual(sent["uncertain"], {"inherits": [h + "Kit"], "uses": [h + "Catalogue"], "usesPairs": [[h + "Garage", p + "Car"]]})
        self.assertEqual(r["cannot_confirm"], {"inherits": [[h + "Kit", p + "Car"]], "uses": [[h + "Garage", p + "Car"]]})    # Car defines go
        self.assertEqual(r["hallucinations"]["uses"], [[p + "Car", p + "Wheel"], [h + "Depot", p + "Wheel"]])     # nothing defines assemble
        self.assertEqual(r["omissions"]["uses"], [{"edge": [h + "Depot", p + "Engine"], "at": "outcomes/hidden.py:30"}])   # still an error


class TheLeanProgram(unittest.TestCase):
    """The checker itself, given the lists. These need neither mypy nor the fixture."""

    PAYLOAD = {
        "diagram": {"classes": ["A", "B", "C", "D", "Ghost"], "inherits": [["C", "A"]],
                    "uses": [["A", "B"], ["A", "C"], ["B", "C"], ["B", "D"], ["D", "A"], ["B", "Ghost"], ["Ghost", "C"]]},
        "code": {"classes": ["A", "B", "C", "D"], "inherits": [], "uses": [["A", "B"]]},
        "uncertain": {"inherits": ["C"], "uses": ["A"], "usesPairs": [["B", "C"], ["B", "Ghost"], ["Ghost", "C"], ["C", "A"], ["A", "B"]]},
    }

    def run_checker(self, payload):
        done = subprocess.run([str(_checker_path())], input=json.dumps(payload), capture_output=True, text=True)
        return done.returncode, json.loads(done.stdout) if done.stdout else None

    def test_a_single_link_makes_that_link_cannot_confirm_and_no_other(self):
        code, f = self.run_checker(self.PAYLOAD)
        self.assertEqual(code, 1)
        self.assertEqual(f["confirmedUses"], [["A", "B"]])                          # a fact wins over any list
        self.assertEqual(f["cannotConfirmUses"], [["A", "C"], ["B", "C"]])          # A: could hide anything; (B, C): listed
        # (B, D): B is not uncertain and the link is not listed. (D, A): neither. Ghost is not in the code, listed or not.
        self.assertEqual(f["hallucinatedUses"], [["B", "D"], ["D", "A"], ["B", "Ghost"], ["Ghost", "C"]])
        self.assertEqual(f["cannotConfirmInherits"], [["C", "A"]])                  # inheritance: the coarse rule, by its own list

    def test_single_links_do_not_reach_inheritance_arrows(self):
        payload = json.loads(json.dumps(self.PAYLOAD))
        payload["uncertain"]["inherits"] = []
        _, f = self.run_checker(payload)
        self.assertEqual((f["cannotConfirmInherits"], f["hallucinatedInherits"]), ([], [["C", "A"]]))       # (C, A) is listed for uses only

    def test_without_single_links_it_is_the_coarse_rule(self):
        payload = json.loads(json.dumps(self.PAYLOAD))
        del payload["uncertain"]["usesPairs"]                                       # an input as written before Run 17
        code, f = self.run_checker(payload)
        self.assertEqual(f["cannotConfirmUses"], [["A", "C"]])
        self.assertEqual(f["hallucinatedUses"], [["B", "C"], ["B", "D"], ["D", "A"], ["B", "Ghost"], ["Ghost", "C"]])
        payload["uncertain"]["usesPairs"] = []
        self.assertEqual(self.run_checker(payload), (code, f))

    def test_a_single_link_alone_does_not_fail_the_diagram(self):
        payload = {"diagram": {"classes": ["A", "C"], "inherits": [], "uses": [["A", "C"]]},
                   "code": {"classes": ["A", "C"], "inherits": [], "uses": []},
                   "uncertain": {"inherits": [], "uses": [], "usesPairs": [["A", "C"]]}}
        code, f = self.run_checker(payload)
        self.assertEqual((code, f["conforms"], f["cannotConfirmUses"]), (0, True, [["A", "C"]]))
        payload["uncertain"]["usesPairs"] = [["C", "A"]]
        code, f = self.run_checker(payload)
        self.assertEqual((code, f["conforms"], f["hallucinatedUses"]), (1, False, [["A", "C"]]))

    def test_malformed_single_links_are_refused(self):
        payload = json.loads(json.dumps(self.PAYLOAD))
        payload["uncertain"]["usesPairs"] = ["B"]
        self.assertEqual(self.run_checker(payload)[0], 2)


class Kinds(unittest.TestCase):
    """How each doubt is classed, by source. The first tests need no mypy."""

    def test_our_own_reading_of_call_sites(self):
        calls = {(u["from"].rsplit(".", 2)[1], u["text"]): (u["hide"], u.get("member")) for u in extract_modules(PACKAGE)["unresolved_calls"]}
        self.assertEqual(calls, {
            ("CallsParameter", "factory"): ("object", None),
            ("CallsAttribute", "self.factory"): ("object", None),
            ("CallsSpin", "thing.spin"): ("member", "spin"),
            ("CallsSize", "thing.size"): ("member", "size"),
            ("CallsTeeth", "thing.teeth"): ("member", "teeth"),
            ("CallsPing", "thing.ping"): ("member", "ping"),
            ("CallsPong", "thing.pong"): ("member", "pong"),
            ("CallsOnAny", "thing.spin"): ("member", "spin"),
            ("CallsThroughAttribute", "self.thing.start"): ("member", "start")})

    def test_other_shapes_of_call(self):
        import ast
        import tempfile
        source = (
            "from . import helpers\nfrom .helpers import registry\n\n\nclass Known:\n    pass\n\n\n"
            "class Shapes(Missing):\n"
            "    def __init__(self, known: Known, table):\n        self.known = known\n        self.table = table\n\n"
            "    def run(self, known: Known, make, table):\n"
            "        super().setup()\n"                    # a method of an unknown parent
            "        make()()\n"                           # the result of a call, called
            "        table[0]()\n"
            "        table[0].go()\n"
            "        make().go()\n"
            "        known.build()\n"                      # an attribute the known class does not define
            "        self.known.build()\n"
            "        self.table.row.go()\n"
            "        helpers.Alias()\n"                    # a name of a module of the package that is not a function or class
            "        registry.add()\n"
            "        local = make\n        local.go()\n")
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp) / "shapes"
            package.mkdir()
            (package / "__init__.py").write_text(source, encoding="utf-8")
            (package / "helpers.py").write_text("Alias = int\nregistry = []\n", encoding="utf-8")
            calls = {u["text"]: (u["hide"], u.get("member")) for u in extract_modules(package)["unresolved_calls"]}
        self.assertEqual(calls, {
            "super().setup": ("member", "setup"), "make()": ("object", None), "make": ("object", None), "table[0]": ("object", None),
            "table[0].go": ("member", "go"), "make().go": ("member", "go"), "known.build": ("object", None), "self.known.build": ("object", None),
            "self.table.row.go": ("member", "go"), "helpers.Alias": ("object", None), "registry.add": ("member", "add"), "local.go": ("member", "go")})

    def test_entries_of_the_unknown_lists(self):
        self.assertEqual(hiding.kind_of({"kind": "uses", "text": "Missing"}), {"hide": "name"})                 # the extractor's entries
        for why in ("unresolved name", "unresolved annotation", "unresolved import", "used before definition"):
            self.assertEqual(hiding.kind_of({"why": why}), {"hide": "name"})
        for why in ("block skipped by mypy", "mypy error", "own mypy options", "file not analysed by mypy", "class not analysed by mypy",
                    "class in a block mypy skipped", "something new"):
            self.assertEqual(hiding.kind_of({"why": why}), {"hide": "unread"})          # anything not known to be narrower could hide any link
        self.assertEqual(hiding.kind_of({"why": "call on unknown type", "hide": "member", "member": "go"}), {"hide": "member", "member": "go"})
        self.assertEqual(hiding.kind_of({"why": "call on unknown type", "hide": "object"}), {"hide": "object"})

    def test_members_of_a_class(self):
        defined = hiding.members(PACKAGE)
        self.assertEqual(defined[P + "Wheel"], {"size", "spin"})
        self.assertEqual(defined[P + "Gear"], {"__init__", "teeth"})
        self.assertEqual(defined[P + "Middle"], set())
        self.assertEqual(defined[C + "CallsAttribute"], {"__init__", "factory", "run"})

    def test_family_and_a_class_whose_body_cannot_be_read(self):
        split = hiding.Split({"A": [{"doubt": "d", "hide": "member", "member": "go"}]}, ["A", "B", "C", "D", "E"], [("C", "B"), ("D", "C")],
                             {"A": set(), "B": set(), "C": set(), "D": set()})
        self.assertEqual(split.family("C"), ["C", "B", "D"])
        self.assertEqual((split.anything, split.pairs), ([], [["A", "E"]]))            # E's body is unknown: it may define anything
        self.assertIn("could not be read", split.reasons("A", "E")[0]["why"])

    @unittest.skipUnless(available(), f"the pinned pure-Python mypy {PINNED} is not installed")
    def test_calls_mypy_could_not_type(self):
        calls = {(u["from"].rsplit(".", 1)[1], u["text"]): (u["hide"], u.get("member")) for u in mypy_facts(PACKAGE)["unknown"] if u["why"] == "call on unknown type"}
        self.assertEqual(calls, {
            ("CallsParameter", "factory"): ("object", None),                # a name typed Any
            ("CallsAttribute", "self.factory"): ("object", None),           # an attribute typed Any of a value whose type is known
            ("CallsSpin", "thing.spin"): ("member", "spin"),                # a method of a value typed Any
            ("CallsSize", "thing.size"): ("member", "size"),
            ("CallsTeeth", "thing.teeth"): ("member", "teeth"),
            ("CallsPing", "thing.ping"): ("member", "ping"),
            ("CallsPong", "thing.pong"): ("member", "pong"),
            ("CallsOnAny", "thing.spin"): ("member", "spin"),
            ("CallsThroughAttribute", "self.thing.start"): ("member", "start")})
        other = [(u["from"].rsplit(".", 1)[1], u["why"]) for u in mypy_facts(PACKAGE)["unknown"] if u["why"] != "call on unknown type"]
        self.assertEqual(other, [("UnresolvedName", "unresolved name")])

    @unittest.skipUnless(available(), f"the pinned pure-Python mypy {PINNED} is not installed")
    def test_the_new_keys_stay_out_of_the_result(self):
        r = check(arrow("CallsSpin", "Wheel"), PACKAGE, facts="mypy")
        self.assertEqual([sorted(u) for u in r["unknown"]], [["file", "from", "kind", "line", "text", "via", "why"]])

    @unittest.skipUnless(available(), f"the pinned pure-Python mypy {PINNED} is not installed")
    def test_what_mypy_does_not_analyse_could_hide_anything(self):
        # the mypy_unknowns fixture: every kind of unknown but the call keeps a false arrow at "cannot confirm"
        unknowns = HERE / "fixtures" / "mypy_unknowns"
        for start, end in (("SkippedBlock", "Wheel"), ("UndefinedAnnotation", "Wheel"), ("UndefinedName", "Wheel"), ("LostImport", "Wheel"),
                           ("UsedBeforeDefinition", "Wheel"), ("Broken", "Wheel"), ("Quiet", "Engine")):
            with self.subTest(start=start):
                r = check(arrow(start, end), unknowns, facts="mypy")
                self.assertEqual(r["outcomes"], {"confirmed": 0, "not_found": 0, "cannot_confirm": 1})
                self.assertTrue(all(f["could_hide"] == "any link" for f in r["cannot_confirm_why"]["uses"][0]["because"]))
        # the call thing.build() on a value typed Any: no class of that fixture defines "build"
        r = check(arrow("AnyName", "Wheel"), unknowns, facts="mypy")
        self.assertEqual(r["outcomes"], {"confirmed": 0, "not_found": 1, "cannot_confirm": 0})
        self.assertEqual(check(arrow("AnyName", "Wheel"), unknowns, facts="mypy", cannot_confirm="coarse")["outcomes"], {"confirmed": 0, "not_found": 0, "cannot_confirm": 1})


class ReportSaysWhoWorkedItOut(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.diagram = "classDiagram\n    CallsPong ..> Middle\n    CallsPong ..> Sibling\n    UnresolvedName ..> Lonely\n    CallsParameter ..> Lonely\n"
        cls.text = render(check(cls.diagram, PACKAGE), cls.diagram, "hiding.mmd", PACKAGE)
        cls.section = cls.text.split("\n## Could not be confirmed (unverified)\n")[1].split("\n## ")[0]
        cls.coarse = render(check(cls.diagram, PACKAGE, cannot_confirm="coarse"), cls.diagram, "hiding.mmd", PACKAGE)

    def line(self, start: str, end: str) -> str:
        return next(l for l in self.section.splitlines() if l.startswith(f"- link: {C}{start} uses {P}{end} "))

    def test_the_section_says_the_split_is_worked_out_by_unproved_python(self):
        self.assertIn("Which links a doubt could hide is worked out by Python code that is not proved; the Lean checker takes that list as given.", self.section)
        self.assertIn("they are not checked", self.section)

    def test_each_reason_says_so_too(self):
        middle = self.line("CallsPong", "Middle")
        self.assertIn("it could be hiding at: ", middle)
        self.assertIn("'thing.pong' (hiding/cases.py:61)", middle)
        self.assertIn(f"[could hide this link: a call of 'pong' on a value of unknown type, and {P}Leaf defines a member named 'pong'; {NOTE}]", middle)
        self.assertIn(f"[could hide any link: a name that could not be resolved could stand for any class; {NOTE}]", self.line("UnresolvedName", "Lonely"))
        self.assertIn(f"[could hide any link: a call of an unknown object could construct any class; {NOTE}]", self.line("CallsParameter", "Lonely"))

    def test_the_arrow_the_doubt_cannot_hide_is_an_error(self):
        self.assertNotIn("Sibling", self.section)
        self.assertIn(f"- link: {C}CallsPong uses {P}Sibling", self.text.split("\n## In the diagram, not in the code\n")[1].split("\n## ")[0])
        self.assertIn("**Drawn arrows:** 0 confirmed, 1 not found, 3 could not be confirmed (unverified).", self.text)

    def test_the_coarse_report_is_worded_as_before(self):
        section = self.coarse.split("\n## Could not be confirmed (unverified)\n")[1].split("\n## ")[0]
        self.assertNotIn("unproved", section)
        self.assertNotIn("finer", section)
        self.assertIn(f"- link: {C}CallsPong uses {P}Sibling — unverified; it could be hiding at: ", section)
        self.assertIn("**Drawn arrows:** 0 confirmed, 0 not found, 4 could not be confirmed (unverified).", self.coarse)

    def test_module_and_state_reports_have_no_such_text(self):
        modules = "flowchart LR\n    hidden --> parts\n    plugins --> parts\n    legacy\n    lamp\n"
        r = check(modules, OUTCOMES)
        self.assertNotIn("cannot_confirm_rule", r)
        self.assertNotIn("unproved", render(r, modules, "modules.mmd", OUTCOMES))
        dimmer = "---\ntitle: Dimmer.level\n---\nstateDiagram-v2\n    [*] --> OFF\n    OFF --> ON : switch_on\n    ON --> BROKEN\n"
        r = check(dimmer, OUTCOMES)
        self.assertNotIn("cannot_confirm_rule", r)
        self.assertEqual(r["cannot_confirm"]["transitions"], [["ON", "BROKEN"]])           # the coarse rule, as before
        self.assertNotIn("unproved", render(r, dimmer, "dimmer.mmd", OUTCOMES))


for _cls in (EachKindInBothDirections, WhatPythonSendsAndLeanDecides, ReportSaysWhoWorkedItOut):
    _made = under_ast(_cls, __name__)
    globals()[_made.__name__] = _made
del _cls, _made


if __name__ == "__main__":
    unittest.main()
