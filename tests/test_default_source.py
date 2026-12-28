"""Run 15: mypy is the default source of class links; facts="ast" or SPECTRACER_FACTS=ast goes back to
the extractor. The first two classes need no mypy and run everywhere; the others are skipped without it.
"""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from spectracer.check import check, main as check_main
from spectracer.mypy_facts import INSTALL, PINNED, MypyUnavailable, available
from spectracer.plantuml import to_mermaid
from spectracer.report import main as report_main, render

HERE = Path(__file__).parent
ROOT = HERE.parent
FIXTURES = HERE / "fixtures"
SHOP, OUTCOMES, SCOPING, NESTING, REEXPORT = (FIXTURES / name for name in ("shop", "outcomes", "scoping", "nesting", "reexport"))
CORRECT = (FIXTURES / "shop.correct.mmd").read_text(encoding="utf-8")
MODULES = "flowchart LR\n    hidden --> parts\n    plugins\n    legacy\n    lamp\n"
LAMP = "---\ntitle: Lamp.mode\n---\nstateDiagram-v2\n    [*] --> OFF\n    OFF --> ON : switch_on\n    ON --> OFF : switch_off\n"
NO_MYPY = {"mypy": None, "mypy.version": None}        # makes "import mypy" fail, as when it is not installed
SWITCHES = ("SPECTRACER_FACTS", "SPECTRACER_CROSS_CHECK", "SPECTRACER_RECORD")


def nothing_set():
    """The environment with none of the switches set."""
    return mock.patch.dict(os.environ, {k: v for k, v in os.environ.items() if k not in SWITCHES}, clear=True)


class WithoutMypy(unittest.TestCase):
    """No silent fall-back: a class-diagram check stops with an error that gives both ways out."""

    def test_default_class_check_stops_with_both_ways_out(self):
        with mock.patch.dict(sys.modules, NO_MYPY), nothing_set():
            with self.assertRaises(MypyUnavailable) as caught:
                check(CORRECT, SHOP)
        message = str(caught.exception)
        self.assertIn("mypy is the default source of class links", message)
        self.assertIn("mypy is not installed", message)
        self.assertIn(INSTALL, message)                         # way out 1: the install command
        self.assertIn(f'"mypy=={PINNED}"', message)
        self.assertIn("SPECTRACER_FACTS=ast", message)          # way out 2: the switch, both spellings
        self.assertIn('facts="ast"', message)

    def test_asking_for_mypy_by_name_gives_both_ways_out_too(self):
        with mock.patch.dict(sys.modules, NO_MYPY), nothing_set():
            with self.assertRaises(MypyUnavailable) as caught:
                check(CORRECT, SHOP, facts="mypy")
        self.assertIn(INSTALL, str(caught.exception))
        self.assertIn("SPECTRACER_FACTS=ast", str(caught.exception))
        self.assertNotIn("default source", str(caught.exception))       # it was asked for, not defaulted to

    def test_cross_check_with_the_extractor_names_its_own_way_out(self):
        with mock.patch.dict(sys.modules, NO_MYPY), nothing_set():
            with self.assertRaises(MypyUnavailable) as caught:
                check(CORRECT, SHOP, facts="ast", cross_check=True)
        self.assertIn(INSTALL, str(caught.exception))
        self.assertIn("leave the cross-check out", str(caught.exception))

    def test_both_command_lines_report_it_and_exit_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            diagram = Path(tmp) / "d.mmd"
            diagram.write_text(CORRECT, encoding="utf-8")
            for main in (check_main, report_main):
                err, out = io.StringIO(), io.StringIO()
                with mock.patch.dict(sys.modules, NO_MYPY), nothing_set(), contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
                    self.assertEqual(main([str(diagram), str(SHOP)]), 2)
                self.assertIn(INSTALL, err.getvalue())
                self.assertIn("SPECTRACER_FACTS=ast", err.getvalue())
                self.assertEqual(out.getvalue(), "")            # no result and no report: nothing fell back

    def test_the_switch_works_without_mypy_by_argument_and_by_environment(self):
        with mock.patch.dict(sys.modules, NO_MYPY), nothing_set():
            by_argument = check(CORRECT, SHOP, facts="ast")
            with mock.patch.dict(os.environ, {"SPECTRACER_FACTS": "ast"}):
                by_environment = check(CORRECT, SHOP)
        self.assertTrue(by_argument["conforms"])
        self.assertEqual(json.dumps(by_argument), json.dumps(by_environment))
        self.assertEqual(by_argument["facts_source"], {"tool": "spectracer.extract"})

    def test_module_and_state_diagrams_work_without_mypy(self):
        with mock.patch.dict(sys.modules, NO_MYPY), nothing_set():
            for text in (MODULES, LAMP):
                r = check(text, OUTCOMES)
                self.assertTrue(r["conforms"], r)
                self.assertNotIn("facts_source", r)             # they have one source, our own code, and no switch


class NamesItsSource(unittest.TestCase):
    """Every class-diagram result names where its class links came from. These run without mypy."""

    def test_extractor_result_names_the_extractor(self):
        r = check(CORRECT, SHOP, facts="ast")
        self.assertEqual(r["facts_source"], {"tool": "spectracer.extract"})
        self.assertEqual(list(r)[list(r).index("coverage") + 1], "facts_source")       # written right after the older keys
        self.assertIn("**Class links read by:** Spec Tracer's own extractor (the `ast` source).", render(r, CORRECT, "shop.mmd"))

    def test_written_the_old_way_the_result_is_the_same_without_that_key(self):
        named = check(CORRECT, SHOP, facts="ast")
        old = check(CORRECT, SHOP, facts="ast", record="legacy")
        self.assertNotIn("facts_source", old)
        named.pop("facts_source")
        self.assertEqual(json.dumps(named), json.dumps(old))    # every other key, byte for byte
        self.assertNotIn("Class links read by", render(old, CORRECT, "shop.mmd"))
        with mock.patch.dict(os.environ, {"SPECTRACER_RECORD": "legacy"}):
            self.assertEqual(json.dumps(check(CORRECT, SHOP, facts="ast")), json.dumps(old))

    def test_unknown_way_of_recording_is_rejected(self):
        with self.assertRaises(ValueError):
            check(CORRECT, SHOP, facts="ast", record="sometimes")


@unittest.skipUnless(available(), f"the pinned pure-Python mypy {PINNED} is not installed")
class DefaultIsMypy(unittest.TestCase):
    def test_nothing_set_means_mypy(self):
        with nothing_set():
            r = check(CORRECT, SHOP)
            self.assertEqual(json.dumps(r), json.dumps(check(CORRECT, SHOP, facts="mypy")))
        self.assertTrue(r["conforms"])
        self.assertEqual((r["facts_source"]["tool"], r["facts_source"]["version"]), ("mypy", PINNED))
        self.assertIn(f"**Class links read by:** mypy {PINNED}", render(r, CORRECT, "shop.mmd"))

    def test_the_old_way_of_writing_still_names_mypy(self):
        self.assertEqual(json.dumps(check(CORRECT, SHOP, facts="mypy", record="legacy")), json.dumps(check(CORRECT, SHOP, facts="mypy")))

    def test_the_two_sources_differ_only_in_the_source_on_plain_code(self):
        a, b = check(CORRECT, SHOP, facts="ast"), check(CORRECT, SHOP, facts="mypy")
        a.pop("facts_source"), b.pop("facts_source")
        self.assertEqual(json.dumps(a), json.dumps(b))

    def test_command_line_uses_mypy_by_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            diagram = Path(tmp) / "d.mmd"
            diagram.write_text(CORRECT, encoding="utf-8")
            out = io.StringIO()
            with nothing_set(), contextlib.redirect_stdout(out):
                self.assertEqual(report_main([str(diagram), str(SHOP)]), 0)
            self.assertIn(f"**Class links read by:** mypy {PINNED}", out.getvalue())
            out = io.StringIO()
            with nothing_set(), mock.patch.dict(os.environ, {"SPECTRACER_FACTS": "ast"}), contextlib.redirect_stdout(out):
                self.assertEqual(report_main([str(diagram), str(SHOP)]), 0)
            self.assertIn("Spec Tracer's own extractor", out.getvalue())


@unittest.skipUnless(available(), f"the pinned pure-Python mypy {PINNED} is not installed")
class DefaultSourceOnThePinnedFixtures(unittest.TestCase):
    """What mypy gives where the older tests are now pinned to the extractor (test_scoping, test_nesting,
    test_reexport, and pyparsing's own diagram in test_plantuml)."""

    def test_scoping_true_links(self):
        r = check("classDiagram\n    OnlyRead ..> Wheel\n    DeclaredGlobal ..> Wheel\n    LazyImport ..> Engine\n", SCOPING)
        self.assertTrue(r["conforms"], r)
        self.assertEqual(r["outcomes"], {"confirmed": 3, "not_found": 0, "cannot_confirm": 0})

    def test_scoping_shadowed_names_are_never_confirmed(self):
        for name in ("LocalAssignment", "Parameter", "LoopVariable", "WithName", "ExceptName", "ComprehensionVariable",
                     "NestedFunctionBinds", "NestedFunctionName", "EnclosingFunctionBinds", "imports.FunctionImport", "BoundAfterUse",
                     "LocalInAnnotation"):
            with self.subTest(case=name):
                r = check(f'classDiagram\n    class X["{name}"]\n    X ..> Wheel\n', SCOPING)
                self.assertEqual(r["outcomes"]["confirmed"], 0)
                self.assertEqual(r["outcomes"]["not_found"] + r["outcomes"]["cannot_confirm"], 1)

    def test_the_one_verdict_that_differs_from_the_extractor(self):
        # A class name read before the function binds the same name. The extractor: not found (test_scoping).
        # mypy alone would confirm it; the adapter lists it as unknown, so the arrow cannot be confirmed.
        text = "classDiagram\n    BoundAfterUse ..> Wheel\n"
        r = check(text, SCOPING)
        self.assertEqual(r["outcomes"], {"confirmed": 0, "not_found": 0, "cannot_confirm": 1})
        self.assertEqual(r["cannot_confirm_because"]["uses"], {"scoping.cases.BoundAfterUse": ["used before definition 'Wheel' (scoping/cases.py:71)"]})
        self.assertEqual(check(text, SCOPING, facts="ast")["outcomes"], {"confirmed": 0, "not_found": 1, "cannot_confirm": 0})

    def test_nesting(self):
        b, c, n = "nesting.things.Base", "nesting.things.Chain", "nesting.things.Chain.Node"
        self.assertTrue(check("classDiagram\n    Base <|-- Chain\n    Chain ..> Node\n", NESTING)["conforms"])
        self.assertTrue(check("classDiagram\n    Base <|-- Chain\n    Chain ..> Node\n    Chain ..> Base\n", NESTING)["conforms"])
        self.assertEqual([o["edge"] for o in check("classDiagram\n    Base <|-- Chain\n    class Node\n", NESTING)["omissions"]["uses"]], [[c, n]])
        r = check("classDiagram\n    Base <|-- Chain\n    Chain ..> Node\n", NESTING, uses="annotations")
        self.assertEqual((r["uses_rule"], r["hallucinations"]["uses"]), ("annotations", [[c, n]]))
        self.assertEqual(check("classDiagram\n    Base <|-- Chain\n    Chain ..> Node\n    Base ..> Chain\n", NESTING)["hallucinations"]["uses"], [[b, c]])

    def test_reexport(self):
        e, u = "reexport.core.Engine", "reexport.user."
        text = "classDiagram\n    Engine <|-- Turbo\n    Garage ..> Engine\n    Shed ..> Engine\n    class Odd\n"
        r = check(text, REEXPORT)
        self.assertTrue(r["conforms"], r)
        self.assertEqual([(x["text"], x["why"]) for x in r["unknown"]], [("Base", "unresolved base")])
        unsure = check(text + "    Engine <|-- Odd\n", REEXPORT)
        self.assertEqual(unsure["cannot_confirm"]["inherits"], [[u + "Odd", e]])
        self.assertEqual(unsure["outcomes"], {"confirmed": 3, "not_found": 0, "cannot_confirm": 1})
        self.assertEqual(check(text + "    Engine <|-- Shed\n", REEXPORT)["hallucinations"]["inherits"], [[u + "Shed", e]])

    @unittest.skipUnless((ROOT / ".external" / "pyparsing" / "docs" / "pyparsing_class_diagram.puml").exists(), "pyparsing is not fetched")
    @mock.patch.dict(os.environ, {"SPECTRACER_CALL_RESULTS": "off"})      # the facts of Run 22; since Run 23: test_helpers.RealCode
    @mock.patch.dict(os.environ, {"SPECTRACER_STATE_TYPES": "off"})      # the facts before Run 27; what the default gives now: test_types.py (class Repinned)
    def test_pyparsing_published_diagram(self):
        # Under the extractor (test_plantuml, Run 14): 52 confirmed, 8 not found, 3 cannot confirm, 71 omissions.
        pyparsing = ROOT / ".external" / "pyparsing"
        text = (pyparsing / "docs" / "pyparsing_class_diagram.puml").read_text(encoding="utf-8")
        r = check(to_mermaid(text), pyparsing / "pyparsing")
        self.assertEqual(r["facts_source"]["tool"], "mypy")
        self.assertEqual(r["outcomes"], {"confirmed": 55, "not_found": 8, "cannot_confirm": 0})
        self.assertEqual(r["hallucinations"]["classes"], ["globals", "_PositionToken"])
        self.assertEqual({k: len(v) for k, v in r["omissions"].items()}, {"inherits": 0, "uses": 111})
        self.assertEqual((r["coverage"]["drawn"], r["coverage"]["total"]), (64, 105))


if __name__ == "__main__":
    unittest.main()
