"""Run 23: links through helper functions, read from mypy's type for the result of a call.

The fixture package "helpers" has one class per form. USES_BEFORE, GAINED, UNTYPED and the arrows in the
tests below were written by hand before the tool was run on the fixture (and before the change existed).
"""
import contextlib
import io
import os
import unittest
from pathlib import Path
from unittest import mock

from spectracer.check import check
from spectracer.mypy_facts import PINNED, available, mypy_facts
from spectracer.report import main as report_main

PACKAGE = Path(__file__).parent / "fixtures" / "helpers"
C, P = "helpers.cases.", "helpers.parts."
WHEEL, ENGINE, AXLE, GEAR, BOLT, GARAGE = (P + name for name in ("Wheel", "Engine", "Axle", "Gear", "Bolt", "Garage"))
OFF = {"SPECTRACER_CALL_RESULTS": "off"}

_BEFORE = None


def setUpModule():
    """Since Run 24 the default is "off". These tests were written when it was "on", so the module is pinned to "on"."""
    global _BEFORE
    _BEFORE = os.environ.get("SPECTRACER_CALL_RESULTS")
    os.environ["SPECTRACER_CALL_RESULTS"] = "on"


def tearDownModule():
    if _BEFORE is None:
        os.environ.pop("SPECTRACER_CALL_RESULTS", None)
    else:
        os.environ["SPECTRACER_CALL_RESULTS"] = _BEFORE
NEEDS_MYPY = f"the pinned pure-Python mypy {PINNED} is not installed"
UNTYPED_RESULT = "call with untyped result"

# Written before the run. The links the fixture has without Run 23 (names in annotations and in code):
USES_BEFORE = {
    (C + "ThirdClassMethod", GARAGE): "annotation", (C + "UntypedMethod", GARAGE): "annotation",
    (GARAGE, WHEEL): "annotation", (GARAGE, ENGINE): "reference",
}
# Written before the run. The links Run 23 must add, all read from the type of a call's result, and no other:
GAINED = {
    (C + "SameModuleHelper", WHEEL),            # a helper in the same module returning Wheel
    (C + "OtherModuleHelper", AXLE),            # a helper in another module
    (C + "ThirdClassMethod", WHEEL),            # a method of a third class
    (C + "OptionalResult", ENGINE),             # a result that contains the class: Engine | None
    (C + "ListResult", BOLT),                   # list[Bolt]
    (C + "NestedResult", WHEEL), (C + "NestedResult", AXLE),        # dict[str, tuple[Wheel, Axle]]
    (C + "Chained", GARAGE), (C + "Chained", WHEEL),                # make_garage().wheel(): both calls
    (C + "Child", C + "Base"),                  # its own parent: counted, marked "redundant"
}
# Written before the run. mypy has no type for the result: no link, and the call is listed. class, the call, what it really returns.
UNTYPED = [
    ("UntypedHelper", "make_untyped", GEAR),        # a helper with no annotations
    ("UntypedMethod", "garage.anything", ENGINE),   # a method with no annotations
    ("ExplicitAny", "make_any", GEAR),              # a helper that declares Any
]


def links(facts: dict) -> dict:
    return {(e["from"], e["to"]): e["via"] for e in facts["uses"]}


def arrow(start: str, end: str) -> str:
    return f"classDiagram\n    {start} ..> {end.rpartition('.')[2]}\n"


@unittest.skipUnless(available(), NEEDS_MYPY)
class Links(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.facts = mypy_facts(PACKAGE, call_results="on")

    def test_the_links_are_exactly_the_hand_list(self):
        self.assertEqual(links(self.facts), {**USES_BEFORE, **{edge: "result" for edge in GAINED}})
        self.assertEqual([(e["from"], e["to"]) for e in self.facts["inherits"]], [(C + "Child", C + "Base")])

    def test_each_link_through_a_call_says_where(self):
        for e in self.facts["uses"]:
            if e["via"] == "result":
                self.assertTrue(e["file"] == "helpers/cases.py" and e["line"] > 0, e)

    def test_a_result_of_the_class_s_own_parent_is_marked_as_shown_by_the_inheritance(self):
        marked = [(e["from"], e["to"]) for e in self.facts["uses"] if e.get("redundant")]
        self.assertEqual(marked, [(C + "Child", C + "Base")])

    def test_where_mypy_has_no_type_nothing_is_counted_and_the_call_is_listed(self):
        listed = [(u["from"], u["kind"], u["why"], u["text"]) for u in self.facts["unknown"]]
        self.assertEqual(listed, [(C + name, "uses", UNTYPED_RESULT, text) for name, text, _ in sorted(UNTYPED)])       # these and nothing else
        for name, _, returned in UNTYPED:
            self.assertNotIn((C + name, returned), links(self.facts))
        for u in self.facts["unknown"]:
            self.assertTrue(u["file"] == "helpers/cases.py" and u["line"] > 0, u)

    def test_the_facts_say_that_results_were_read(self):
        self.assertEqual(self.facts["source"]["call_results"], "mypy")


@unittest.skipUnless(available(), NEEDS_MYPY)
class Arrows(unittest.TestCase):
    def test_every_true_arrow_is_confirmed(self):
        text = "classDiagram\n    Base <|-- Child\n" + "".join(
            f"    {a.rpartition('.')[2]} ..> {b.rpartition('.')[2]}\n" for a, b in sorted(set(USES_BEFORE) | GAINED))
        r = check(text, PACKAGE)
        self.assertTrue(r["conforms"], r)
        self.assertEqual(r["outcomes"], {"confirmed": len(USES_BEFORE) + len(GAINED) + 1, "not_found": 0, "cannot_confirm": 0})

    def test_an_arrow_through_an_untyped_result_cannot_be_confirmed(self):
        # The code does return that class. mypy has no type for the call, so the tool does not say so: never confirmed, never an error.
        for name, text, returned in UNTYPED:
            with self.subTest(case=name):
                r = check(arrow(name, returned), PACKAGE)
                self.assertEqual(r["outcomes"], {"confirmed": 0, "not_found": 0, "cannot_confirm": 1}, r)
                reasons = r["cannot_confirm_because"]["uses"][C + name]
                self.assertTrue(any(reason.startswith(f"{UNTYPED_RESULT} {text!r}") for reason in reasons), reasons)
                self.assertTrue(r["conforms"])

    def test_a_false_arrow_from_a_class_with_typed_calls_only_is_not_found(self):
        # Confirmed through a helper only when mypy's type for the result names that class.
        for start, end in (("SameModuleHelper", ENGINE), ("OptionalResult", WHEEL), ("ListResult", GEAR), ("Chained", AXLE),
                           ("OutsideAny", WHEEL), ("Plain", WHEEL)):
            with self.subTest(case=start):
                r = check(arrow(start, end), PACKAGE)
                self.assertEqual(r["outcomes"], {"confirmed": 0, "not_found": 1, "cannot_confirm": 0}, r)
                self.assertFalse(r["conforms"])

    def test_a_link_through_a_helper_that_is_not_drawn_is_reported(self):
        line = (PACKAGE / "cases.py").read_text(encoding="utf-8").splitlines().index("        return new_wheel()") + 1
        r = check("classDiagram\n    class SameModuleHelper\n    class Wheel\n", PACKAGE)
        self.assertFalse(r["conforms"])
        self.assertEqual(r["omissions"]["uses"], [{"edge": [C + "SameModuleHelper", WHEEL], "at": f"helpers/cases.py:{line}"}])

    def test_a_result_of_the_class_s_own_parent_need_not_be_drawn(self):
        r = check("classDiagram\n    Base <|-- Child\n", PACKAGE)
        self.assertTrue(r["conforms"], r)
        self.assertEqual(r["omissions"], {"inherits": [], "uses": []})

    def test_under_the_annotations_rule_results_do_not_count(self):
        r = check(arrow("SameModuleHelper", WHEEL), PACKAGE, uses="annotations")
        self.assertEqual(r["outcomes"], {"confirmed": 0, "not_found": 1, "cannot_confirm": 0})
        r = check(arrow("UntypedHelper", GEAR), PACKAGE, uses="annotations")        # an untyped call hides no annotation
        self.assertEqual(r["outcomes"], {"confirmed": 0, "not_found": 1, "cannot_confirm": 0})
        self.assertTrue(check(arrow("ThirdClassMethod", GARAGE), PACKAGE, uses="annotations")["conforms"])


@unittest.skipUnless(available(), NEEDS_MYPY)
class Switch(unittest.TestCase):
    """SPECTRACER_CALL_RESULTS=off: the facts as they were after Run 22."""

    def test_off_gives_the_links_there_were_before_and_lists_nothing(self):
        facts = mypy_facts(PACKAGE, call_results="off")
        self.assertEqual(links(facts), USES_BEFORE)
        self.assertEqual(facts["unknown"], [])
        self.assertNotIn("call_results", facts["source"])

    def test_off_the_link_through_a_helper_is_missed_without_a_trace_as_before(self):
        with mock.patch.dict(os.environ, OFF):
            r = check("classDiagram\n    class SameModuleHelper\n    class Wheel\n", PACKAGE)
            self.assertTrue(r["conforms"])
            self.assertEqual((r["omissions"]["uses"], r["unknown"]), ([], []))
            self.assertEqual(check(arrow("SameModuleHelper", WHEEL), PACKAGE)["outcomes"], {"confirmed": 0, "not_found": 1, "cannot_confirm": 0})

    def test_the_environment_variable_sets_the_default(self):
        with mock.patch.dict(os.environ, OFF):
            self.assertEqual(mypy_facts(PACKAGE), mypy_facts(PACKAGE, call_results="off"))
            self.assertEqual(mypy_facts(PACKAGE, call_results="on")["source"]["call_results"], "mypy")      # the argument wins
        with mock.patch.dict(os.environ):
            os.environ.pop("SPECTRACER_CALL_RESULTS", None)
            self.assertEqual(mypy_facts(PACKAGE), mypy_facts(PACKAGE, call_results="off"))                   # nothing set: off (since Run 24; it was on in Run 23)

    def test_another_value_is_rejected(self):
        with self.assertRaises(ValueError):
            mypy_facts(PACKAGE, call_results="sometimes")
        with mock.patch.dict(os.environ, {"SPECTRACER_CALL_RESULTS": "maybe"}):
            with self.assertRaises(ValueError):
                mypy_facts(PACKAGE)


SHADOWED = PACKAGE.parent / "helpers_shadowed"
SC, SP = "helpers_shadowed.cases.", "helpers_shadowed.parts."


@unittest.skipUnless(available(), NEEDS_MYPY)
class ResultsOfRefusedNames(unittest.TestCase):
    """Added after the first full test run of Run 23, which failed four of Run 22's tests: mypy's type for a call
    rests on mypy's reading of the names in it, so a link Run 22 refuses came back through the type of the call.
    The expectations below were written before the fix was run on this fixture."""

    @classmethod
    def setUpClass(cls):
        cls.facts = mypy_facts(SHADOWED)

    def test_only_the_control_has_links(self):
        self.assertEqual(links(self.facts), {(SC + "PlainCall", SP + "Wheel"): "reference", (SC + "PlainCall", SP + "Axle"): "result",
                                             (SP + "Wheel", SP + "Axle"): "annotation"})

    def test_no_false_arrow_is_confirmed(self):
        for name, ends in (("CalledBeforeBound", ["Wheel"]), ("ReadThenCalled", ["Wheel"]), ("CalledThenDeleted", ["Wheel"]),
                           ("MethodOfARefusedName", ["Wheel", "Axle"])):
            for end in ends:
                with self.subTest(case=name, end=end):
                    r = check(f"classDiagram\n    {name} ..> {end}\n", SHADOWED)
                    self.assertEqual(r["outcomes"], {"confirmed": 0, "not_found": 0, "cannot_confirm": 1}, r)

    def test_the_control_is_confirmed(self):
        r = check("classDiagram\n    PlainCall ..> Wheel\n    PlainCall ..> Axle\n    Wheel ..> Axle\n", SHADOWED)
        self.assertTrue(r["conforms"], r)
        self.assertEqual(r["outcomes"], {"confirmed": 3, "not_found": 0, "cannot_confirm": 0})

    def test_the_same_holds_with_the_scope_check_off_for_the_older_guard(self):
        # "used before definition" (Run 13) refuses the name in the first two cases whatever Run 22's switch says.
        facts = mypy_facts(SHADOWED, scope_check="off")
        for name in ("CalledBeforeBound", "ReadThenCalled"):
            self.assertNotIn((SC + name, SP + "Wheel"), links(facts))


EXTERNAL = PACKAGE.parents[2] / ".external"
REAL = PACKAGE.parent / "real"
ITSDANGEROUS = EXTERNAL / "itsdangerous" / "src" / "itsdangerous"
TINYDB = EXTERNAL / "tinydb" / "tinydb"
PYPARSING = EXTERNAL / "pyparsing"
I = "itsdangerous."


@unittest.skipUnless(available(), NEEDS_MYPY)
class RealCode(unittest.TestCase):
    """What the default gives since Run 23 on the real packages, where six older tests are now pinned to the facts
    of Run 22 with SPECTRACER_CALL_RESULTS=off (four in test_real, one in test_default_source, one in
    test_plantuml_check). The values were recorded from the run; they are not expectations written beforehand."""

    @unittest.skipUnless(ITSDANGEROUS.exists(), "itsdangerous is not fetched")
    def test_itsdangerous_the_corrected_diagram_now_lacks_one_link(self):
        good = (REAL / "itsdangerous.mmd").read_text(encoding="utf-8")
        r = check(good, ITSDANGEROUS)
        self.assertFalse(r["conforms"])
        self.assertEqual(r["hallucinations"], {"classes": [], "inherits": [], "uses": []})
        self.assertEqual(r["outcomes"], {"confirmed": 30, "not_found": 0, "cannot_confirm": 0})
        # timed.py:180: TimedSerializer calls its parent's iter_unsigners(), which is declared to give Signer objects
        self.assertEqual(r["omissions"], {"inherits": [], "uses": [{"edge": [I + "timed.TimedSerializer", I + "signer.Signer"], "at": "itsdangerous/timed.py:180"}]})
        listed = sorted({(u["from"].rpartition(".")[2], u["why"], u["text"]) for u in r["unknown"]})
        self.assertEqual(listed, [("Serializer", UNTYPED_RESULT, "self.load_payload"), ("Serializer", UNTYPED_RESULT, "self.loads"),
                                  ("Serializer", UNTYPED_RESULT, "use_serializer.loads"), ("Signer", "call on unknown type", "self.digest_method"),
                                  ("TimedSerializer", UNTYPED_RESULT, "self.load_payload"), ("URLSafeSerializerMixin", UNTYPED_RESULT, "super().load_payload")])
        drawn = check(good + "    TimedSerializer ..> Signer\n", ITSDANGEROUS)
        self.assertTrue(drawn["conforms"], drawn)
        self.assertEqual(drawn["outcomes"], {"confirmed": 31, "not_found": 0, "cannot_confirm": 0})

    @unittest.skipUnless(ITSDANGEROUS.exists(), "itsdangerous is not fetched")
    def test_itsdangerous_first_draft_has_eleven_omissions(self):
        r = check((REAL / "itsdangerous.first-draft.mmd").read_text(encoding="utf-8"), ITSDANGEROUS)
        self.assertEqual(r["hallucinations"], {"classes": [], "inherits": [], "uses": []})
        self.assertEqual((len(r["omissions"]["uses"]), r["omissions"]["inherits"]), (11, []))

    @unittest.skipUnless(ITSDANGEROUS.exists(), "itsdangerous is not fetched")
    def test_itsdangerous_a_planted_omission_is_reported_beside_the_new_link(self):
        good = (REAL / "itsdangerous.mmd").read_text(encoding="utf-8") + "    TimedSerializer ..> Signer\n"
        for fragment, expected in (("Serializer ..> Signer", [I + "serializer.Serializer", I + "signer.Signer"]),
                                   ("URLSafeSerializerMixin ..> _CompactJSON", [I + "url_safe.URLSafeSerializerMixin", I + "_json._CompactJSON"])):
            with self.subTest(removed=fragment):
                kept = [l for l in good.splitlines() if not l.strip().startswith(fragment)]
                self.assertEqual(len(kept), len(good.splitlines()) - 1)
                r = check("\n".join(kept) + "\n" + "".join(f"    class {name}\n" for name in fragment.replace("..>", " ").split()), ITSDANGEROUS)
                self.assertEqual([o["edge"] for o in r["omissions"]["uses"]], [expected])

    @unittest.skipUnless(TINYDB.exists(), "tinydb is not fetched")
    @mock.patch.dict(os.environ, {"SPECTRACER_STATE_TYPES": "off"})      # the facts before Run 27; what the default gives now: test_types.py (class Repinned)
    def test_tinydb_same_verdict_more_listed(self):
        r = check((REAL / "tinydb.classes.first-draft.mmd").read_text(encoding="utf-8"), TINYDB)
        self.assertTrue(r["conforms"])
        self.assertEqual(r["outcomes"], {"confirmed": 14, "not_found": 0, "cannot_confirm": 1})
        self.assertEqual(r["omissions"], {"inherits": [], "uses": []})
        others = [u for u in r["unknown"] if u["kind"] != "inherits"]
        self.assertEqual(sorted({u["why"] for u in others}), ["call on unknown type", UNTYPED_RESULT, "unresolved annotation"])
        self.assertEqual((len(others), len({u["from"] for u in others})), (55, 8))       # with the switch off: 19 on 5 classes
        self.assertEqual(len([u for u in others if u["why"] == UNTYPED_RESULT]), 36)

    @unittest.skipUnless((PYPARSING / "docs" / "pyparsing_class_diagram.puml").exists(), "pyparsing is not fetched")
    def test_pyparsing_published_diagram_has_eight_more_omissions(self):
        puml = PYPARSING / "docs" / "pyparsing_class_diagram.puml"
        r = check(puml.read_text(encoding="utf-8"), PYPARSING / "pyparsing")
        self.assertEqual(r["outcomes"], {"confirmed": 55, "not_found": 8, "cannot_confirm": 0})
        self.assertEqual({k: len(v) for k, v in r["omissions"].items()}, {"inherits": 0, "uses": 119})      # with the switch off: 111
        through_results = sorted(o["edge"][0].rpartition(".")[2] for o in r["omissions"]["uses"] if o["edge"][1] == "pyparsing.results.ParseResults")
        for name in ("And", "FollowedBy", "Forward", "MatchFirst", "Or", "ParseElementEnhance", "PrecededBy", "_MultipleMatch"):
            self.assertIn(name, through_results)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(report_main([str(puml), str(PYPARSING / "pyparsing")]), 1)
        self.assertEqual(out.getvalue().split("\n## In the code, not in the diagram\n")[1].split("\n## ")[0].count("\n- "), 119)


if __name__ == "__main__":
    unittest.main()
