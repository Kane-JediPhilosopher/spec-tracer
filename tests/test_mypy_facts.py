"""Run 13: mypy as a source of class links, behind a switch. Since Run 15 mypy is the default
and the switch goes back to the extractor; the tests of that change are in test_default_source.py.

The first class needs no mypy and runs everywhere. The others are skipped when the pinned
pure-Python mypy is not installed (see README: "Class links from mypy").
"""
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from spectracer import mypy_facts as mypy_module
from spectracer.check import check, main as check_main
from spectracer.extract import extract
from spectracer.mypy_facts import INSTALL, PINNED, MypyUnavailable, available, differences, mypy_facts
from spectracer.report import render

HERE = Path(__file__).parent
SHOP = HERE / "fixtures" / "shop"
OUTCOMES = HERE / "fixtures" / "outcomes"
SCOPING = HERE / "fixtures" / "scoping"
PACKAGE = HERE / "fixtures" / "mypy_unknowns"
CORRECT = (HERE / "fixtures" / "shop.correct.mmd").read_text(encoding="utf-8")
C, P, B, Q = "mypy_unknowns.cases.", "mypy_unknowns.parts.", "mypy_unknowns.broken.", "mypy_unknowns.quiet."
WHEEL, ENGINE, BASE = P + "Wheel", P + "Engine", P + "Base"
NO_MYPY = {"mypy": None, "mypy.version": None}        # makes "import mypy" fail, as when it is not installed


def uses(start: str, end: str = "Wheel") -> str:
    return f"classDiagram\n    {start} ..> {end}\n"


def inherits(child: str, parent: str = "Base") -> str:
    return f"classDiagram\n    {parent} <|-- {child}\n"


class Switch(unittest.TestCase):
    """What must hold whether or not mypy is installed."""

    def test_asking_for_mypy_when_it_is_absent_is_an_error_not_a_fall_back(self):
        with mock.patch.dict(sys.modules, NO_MYPY):
            self.assertFalse(available())
            with self.assertRaises(MypyUnavailable) as caught:
                check(CORRECT, SHOP, facts="mypy")
        self.assertIn("mypy is not installed", str(caught.exception))
        self.assertIn(f'"mypy=={PINNED}"', str(caught.exception))
        self.assertIn(INSTALL, str(caught.exception))

    def test_the_environment_variable_asks_the_same_way(self):
        with mock.patch.dict(sys.modules, NO_MYPY), mock.patch.dict(os.environ, {"SPECTRACER_FACTS": "mypy"}):
            with self.assertRaises(MypyUnavailable):
                check(CORRECT, SHOP)

    def test_cross_check_without_mypy_is_an_error_too(self):
        with mock.patch.dict(sys.modules, NO_MYPY):
            with self.assertRaises(MypyUnavailable):
                check(CORRECT, SHOP, cross_check=True)

    def test_command_line_reports_it_and_exits_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            diagram = Path(tmp) / "d.mmd"
            diagram.write_text(CORRECT, encoding="utf-8")
            err = io.StringIO()
            with mock.patch.dict(sys.modules, NO_MYPY), mock.patch.dict(os.environ, {"SPECTRACER_FACTS": "mypy"}), contextlib.redirect_stderr(err):
                self.assertEqual(check_main([str(diagram), str(SHOP)]), 2)
        self.assertIn("mypy is not installed", err.getvalue())

    def test_the_extractor_does_not_need_mypy_and_written_the_old_way_records_nothing_new(self):
        # Until Run 15 this was the default (the test was test_default_does_not_need_mypy_and_records_nothing_new).
        # The old default is now asked for: SPECTRACER_FACTS=ast, and SPECTRACER_RECORD=legacy for the old way of writing.
        with mock.patch.dict(sys.modules, NO_MYPY), mock.patch.dict(os.environ, {"SPECTRACER_FACTS": "ast", "SPECTRACER_RECORD": "legacy"}):
            os.environ.pop("SPECTRACER_CROSS_CHECK", None)
            default = check(CORRECT, SHOP)
            named = check(CORRECT, SHOP, facts="ast", record="legacy")
        self.assertEqual(json.dumps(default), json.dumps(named))
        self.assertNotIn("facts_source", default)       # absent means the extractor
        self.assertNotIn("cross_check", default)
        self.assertNotIn("Class links read by", render(default, CORRECT, "shop.mmd"))

    def test_unknown_source_is_rejected(self):
        with self.assertRaises(ValueError):
            check(CORRECT, SHOP, facts="pyright")

    def test_module_and_state_diagrams_do_not_use_the_switch(self):
        modules = "flowchart LR\n    hidden --> parts\n    plugins\n    legacy\n    lamp\n"
        lamp = "---\ntitle: Lamp.mode\n---\nstateDiagram-v2\n    [*] --> OFF\n    OFF --> ON : switch_on\n    ON --> OFF : switch_off\n"
        with mock.patch.dict(sys.modules, NO_MYPY), mock.patch.dict(os.environ, {"SPECTRACER_FACTS": "mypy"}):
            for text in (modules, lamp):
                self.assertNotIn("facts_source", check(text, OUTCOMES))


@unittest.skipUnless(available(), f"the pinned pure-Python mypy {PINNED} is not installed")
class Install(unittest.TestCase):
    def test_another_version_is_refused(self):
        import mypy.version
        with mock.patch.object(mypy.version, "__version__", "0.0.1"):
            with self.assertRaises(MypyUnavailable) as caught:
                mypy_facts(SHOP)
        self.assertIn(f"pinned to mypy {PINNED}", str(caught.exception))

    def test_the_compiled_build_is_refused(self):
        import mypy.build
        with mock.patch.object(mypy.build, "__file__", "/somewhere/mypy/build.cpython-312-x86_64-linux-gnu.so"):
            with self.assertRaises(MypyUnavailable) as caught:
                mypy_facts(SHOP)
        self.assertIn("compiled build", str(caught.exception))


@unittest.skipUnless(available(), f"the pinned pure-Python mypy {PINNED} is not installed")
class SameFacts(unittest.TestCase):
    """On code with nothing hard in it the two sources give the same classes and links."""

    def test_shape_and_links_agree_on_the_small_fixtures(self):
        for package in (SHOP, OUTCOMES):
            with self.subTest(package=package.name):
                ours, theirs = extract(package), mypy_facts(package)
                self.assertEqual(theirs["root"], ours["root"])
                self.assertEqual(theirs["classes"], ours["classes"])
                edges = lambda facts, kind: sorted((e["from"], e["to"]) for e in facts[kind] if e.get("internal", True))
                self.assertEqual(edges(theirs, "inherits"), edges(ours, "inherits"))
                self.assertEqual(edges(theirs, "uses"), edges(ours, "uses"))
                self.assertEqual({(e["from"], e["to"]): e["via"] for e in theirs["uses"]}, {(e["from"], e["to"]): e["via"] for e in ours["uses"]})
                for e in theirs["inherits"] + theirs["uses"] + theirs["unknown"]:
                    self.assertTrue(e["file"].startswith(package.name + "/") and e["line"] > 0, e)
                empty = {"classes": [], "inherits": [], "uses": []}
                self.assertEqual(differences(ours, theirs), {"only_extractor": empty, "only_mypy": empty})

    def test_the_same_unknowns_on_the_shop(self):
        self.assertEqual([(u["from"], u["kind"], u["text"], u["line"]) for u in mypy_facts(SHOP)["unknown"]],
                         [("shop.tricky.Dynamic", "inherits", "make_base(...)", 16), ("shop.tricky.Report", "uses", "Mystery", 7)])

    def test_result_records_the_source(self):
        r = check(CORRECT, SHOP, facts="mypy")
        self.assertTrue(r["conforms"])
        self.assertEqual(r["decided_by"], "lean")
        self.assertEqual((r["facts_source"]["tool"], r["facts_source"]["version"], r["facts_source"]["build"]), ("mypy", PINNED, "pure-python"))
        self.assertIn("python_version", r["facts_source"])
        self.assertIn(f"**Class links read by:** mypy {PINNED}", render(r, CORRECT, "shop.mmd"))
        with mock.patch.dict(os.environ, {"SPECTRACER_FACTS": "mypy"}):
            self.assertEqual(check(CORRECT, SHOP)["facts_source"], r["facts_source"])

    def test_with_the_switch_off_the_result_is_the_same_as_without_it(self):
        # Since Run 15 "off" (nothing set) means mypy; before, it meant the extractor.
        with mock.patch.dict(os.environ):
            os.environ.pop("SPECTRACER_FACTS", None)
            self.assertEqual(json.dumps(check(CORRECT, SHOP)), json.dumps(check(CORRECT, SHOP, facts="mypy")))
        with mock.patch.dict(os.environ, {"SPECTRACER_FACTS": "ast"}):
            self.assertEqual(json.dumps(check(CORRECT, SHOP)), json.dumps(check(CORRECT, SHOP, facts="ast")))

    def test_facts_are_read_again_when_a_file_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(shutil.copytree(SHOP, Path(tmp) / "shop"))
            before = mypy_facts(package)
            self.assertEqual(mypy_facts(package), before)
            (package / "audit.py").write_text((package / "audit.py").read_text(encoding="utf-8") + "\n\nclass Ledger(AuditLog):\n    pass\n", encoding="utf-8")
            self.assertIn("shop.audit.Ledger", [c["id"] for c in mypy_facts(package)["classes"]])


@unittest.skipUnless(available(), f"the pinned pure-Python mypy {PINNED} is not installed")
class Unknowns(unittest.TestCase):
    """What mypy does not resolve is listed with file and line, and makes an arrow "cannot confirm"."""

    @classmethod
    def setUpClass(cls):
        cls.facts = mypy_facts(PACKAGE)
        cls.unknown = {(u["from"], u["kind"], u["why"]): u for u in cls.facts["unknown"]}

    def listed(self, cid, kind, why, text=None, line=None, file="mypy_unknowns/cases.py"):
        self.assertIn((cid, kind, why), self.unknown, sorted(self.unknown))
        entry = self.unknown[(cid, kind, why)]
        self.assertEqual(entry["file"], file)
        if text is not None:
            self.assertEqual(entry["text"], text)
        if line is not None:
            self.assertEqual(entry["line"], line)

    def unconfirmed(self, diagram, kind, because, **options):
        r = check(diagram, PACKAGE, facts="mypy", **options)
        self.assertEqual(r["outcomes"], {"confirmed": 0, "not_found": 0, "cannot_confirm": 1}, r)
        self.assertEqual(r["hallucinations"], {"classes": [], "inherits": [], "uses": []})
        self.assertTrue(r["conforms"])
        reasons = [reason for found in r["cannot_confirm_because"][kind].values() for reason in found]
        self.assertTrue(any(because in reason for reason in reasons), reasons)
        return r

    def test_block_mypy_skips_as_unreachable(self):
        self.listed(C + "SkippedBlock", "uses", "block skipped by mypy", "unreachable block", 17)
        self.assertNotIn((C + "SkippedBlock", WHEEL), [(e["from"], e["to"]) for e in self.facts["uses"]])     # mypy did not read it
        self.assertIn("mypy_unknowns/cases.py:17", self.facts["notes"]["blocks_skipped"])
        r = self.unconfirmed(uses("SkippedBlock"), "uses", "block skipped by mypy 'unreachable block' (mypy_unknowns/cases.py:17)")
        self.assertIn(C + "SkippedBlock", [u["from"] for u in r["unknown"]])

    def test_base_typed_as_any(self):
        self.listed(C + "AnyBase", "inherits", "unresolved base", "Flexible", 21)
        self.unconfirmed(inherits("AnyBase"), "inherits", "unresolved base 'Flexible' (mypy_unknowns/cases.py:21)")

    def test_base_computed_at_run_time(self):
        self.listed(C + "ComputedBase", "inherits", "unresolved base", "make(...)", 25)
        self.unconfirmed(inherits("ComputedBase"), "inherits", "unresolved base")

    def test_call_on_a_name_typed_as_any(self):
        self.listed(C + "AnyName", "uses", "call on unknown type", "thing.build", 33)
        # Pinned to the coarse rule (Run 17). Under the finer rule the call thing.build() cannot hide a link to Wheel,
        # which defines no "build", so that arrow is not found: see test_hiding.py.
        self.unconfirmed(uses("AnyName"), "uses", "call on unknown type 'thing.build' (mypy_unknowns/cases.py:33)", cannot_confirm="coarse")

    def test_undefined_name_in_an_annotation(self):
        self.listed(C + "UndefinedAnnotation", "uses", "unresolved name", "Missing", 37)
        self.unconfirmed(uses("UndefinedAnnotation"), "uses", "unresolved name 'Missing' (mypy_unknowns/cases.py:37)")

    def test_undefined_name_in_code(self):
        self.listed(C + "UndefinedName", "uses", "unresolved name", "Nowhere", 43)
        self.unconfirmed(uses("UndefinedName"), "uses", "unresolved name 'Nowhere'")

    def test_import_from_inside_the_package_that_mypy_cannot_follow(self):
        self.listed(C + "LostImport", "uses", "unresolved import", "Ghost", 50)
        self.unconfirmed(uses("LostImport"), "uses", "unresolved import 'Ghost'")

    def test_class_name_read_before_the_function_binds_it(self):
        self.listed(C + "UsedBeforeDefinition", "uses", "used before definition", "Wheel", 55)
        self.assertNotIn((C + "UsedBeforeDefinition", WHEEL), [(e["from"], e["to"]) for e in self.facts["uses"]])
        self.unconfirmed(uses("UsedBeforeDefinition"), "uses", "used before definition 'Wheel'")
        r = check('classDiagram\n    class X["BoundAfterUse"]\n    X ..> Wheel\n', SCOPING, facts="mypy")      # Run 11's case
        self.assertEqual(r["outcomes"]["confirmed"], 0)

    def test_file_mypy_cannot_analyse(self):
        self.assertEqual(self.facts["notes"]["files_not_analysed"], {"mypy_unknowns/broken.py": '"break" outside loop'})
        self.assertIn(B + "Broken", [c["id"] for c in self.facts["classes"]])       # the class is still listed
        for kind in ("inherits", "uses"):
            self.listed(B + "Broken", kind, "file not analysed by mypy", '"break" outside loop', 5, "mypy_unknowns/broken.py")
        self.unconfirmed(uses("Broken"), "uses", "file not analysed by mypy")
        self.unconfirmed(inherits("Broken"), "inherits", "file not analysed by mypy")

    def test_class_in_a_block_mypy_skips(self):
        self.assertIn(C + "OtherPlatform", [c["id"] for c in self.facts["classes"]])
        for kind in ("inherits", "uses"):
            self.listed(C + "OtherPlatform", kind, "class in a block mypy skipped", "OtherPlatform", 75)
        self.unconfirmed(inherits("OtherPlatform"), "inherits", "class in a block mypy skipped")

    def test_file_that_sets_its_own_mypy_options(self):
        self.listed(Q + "Quiet", "uses", "own mypy options", line=6, file="mypy_unknowns/quiet.py")
        self.unconfirmed(uses("Quiet", "Engine"), "uses", "own mypy options")

    def test_every_unknown_has_a_file_and_a_line(self):
        self.assertGreaterEqual(len(self.facts["unknown"]), 12)
        for u in self.facts["unknown"]:
            self.assertTrue(u["file"].startswith("mypy_unknowns/") and u["line"] > 0 and u["kind"] in ("inherits", "uses") and u["text"], u)

    def test_fully_read_class_still_gives_not_found(self):
        r = check(uses("Plain"), PACKAGE, facts="mypy")
        self.assertFalse(r["conforms"])
        self.assertEqual(r["hallucinations"]["uses"], [[C + "Plain", WHEEL]])
        self.assertEqual(r["outcomes"], {"confirmed": 0, "not_found": 1, "cannot_confirm": 0})

    def test_true_links_are_confirmed_and_omissions_found(self):
        r = check(uses("Plain", "Engine") + "    ThroughAlias ..> Wheel\n", PACKAGE, facts="mypy")
        self.assertTrue(r["conforms"], r)
        self.assertEqual(r["outcomes"], {"confirmed": 2, "not_found": 0, "cannot_confirm": 0})
        r = check("classDiagram\n    class ThroughAlias\n    class Wheel\n", PACKAGE, facts="mypy")
        self.assertEqual(r["omissions"]["uses"], [{"edge": [C + "ThroughAlias", WHEEL], "at": "mypy_unknowns/cases.py:63"}])

    def test_under_the_annotations_rule_unknowns_in_code_do_not_count(self):
        r = check(uses("AnyName"), PACKAGE, uses="annotations", facts="mypy")
        self.assertEqual(r["hallucinations"]["uses"], [[C + "AnyName", WHEEL]])
        r = check(uses("UndefinedAnnotation"), PACKAGE, uses="annotations", facts="mypy")
        self.assertEqual(r["cannot_confirm"]["uses"], [[C + "UndefinedAnnotation", WHEEL]])


@unittest.skipUnless(available(), f"the pinned pure-Python mypy {PINNED} is not installed")
class CrossCheck(unittest.TestCase):
    @mock.patch.dict(os.environ, {"SPECTRACER_STATE_TYPES": "off"})      # the facts before Run 27; what the default gives now: test_types.py (class Repinned)
    def test_lists_links_only_one_source_has(self):
        r = check(uses("Plain", "Engine"), PACKAGE, facts="ast", cross_check=True)      # verdict from the extractor
        self.assertEqual(r["facts_source"], {"tool": "spectracer.extract"})         # until Run 15: no such key
        self.assertNotIn("facts_source", check(uses("Plain", "Engine"), PACKAGE, facts="ast", cross_check=True, record="legacy"))
        cross = r["cross_check"]
        self.assertEqual(cross["only_mypy"]["uses"], [{"edge": [C + "ThroughAlias", WHEEL], "at": "mypy_unknowns/cases.py:63"}])
        self.assertEqual(cross["only_mypy"]["classes"], [C + "OtherPlatform"])
        self.assertEqual([e["edge"] for e in cross["only_extractor"]["uses"]], [[B + "Broken", WHEEL], [C + "SkippedBlock", WHEEL]])
        self.assertEqual((cross["only_extractor"]["inherits"], cross["only_mypy"]["inherits"]), ([], []))
        text = render(r, uses("Plain", "Engine"), "d.mmd")
        self.assertIn("## Cross-check of the two sources of class links", text)
        self.assertIn(f"- {C}ThroughAlias uses {WHEEL} (mypy_unknowns/cases.py:63)", text)

    def test_same_list_whichever_source_gives_the_verdict(self):
        with mock.patch.dict(os.environ, {"SPECTRACER_CROSS_CHECK": "1"}):
            a, b = check(uses("Plain", "Engine"), PACKAGE, facts="ast"), check(uses("Plain", "Engine"), PACKAGE, facts="mypy")
        self.assertEqual(a["cross_check"], b["cross_check"])
        self.assertIn("facts_source", b)

    def test_not_listed_unless_asked(self):
        self.assertNotIn("cross_check", check(uses("Plain", "Engine"), PACKAGE, facts="mypy"))


@unittest.skipUnless(available(), f"the pinned pure-Python mypy {PINNED} is not installed")
class LeavesNoTrace(unittest.TestCase):
    """Nothing of the analysed package is imported or run, nothing is written beside it, and neither
    configuration files, MYPYPATH nor the current directory change the facts."""

    def test_isolated_from_config_files_mypypath_and_the_current_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp).resolve()
            package = Path(shutil.copytree(PACKAGE, tmp / "code" / "mypy_unknowns", ignore=shutil.ignore_patterns("__pycache__")))
            plain = mypy_facts(package)

            # A second copy of the package that has the module the first lacks. If mypy searched it,
            # LostImport's "Ghost" would resolve and that unknown would vanish.
            lure = tmp / "lure"
            shutil.copytree(package, lure / "mypy_unknowns")
            (lure / "mypy_unknowns" / "nowhere.py").write_text("class Ghost:\n    pass\n", encoding="utf-8")
            settings = "[mypy]\nignore_errors = True\npython_version = 3.9\nalways_true = Flexible\ndisable_error_code = name-defined, used-before-def\n"
            for folder in (lure, tmp / "code", package):
                (folder / "mypy.ini").write_text(settings, encoding="utf-8")
                (folder / "setup.cfg").write_text(settings, encoding="utf-8")
                (folder / "pyproject.toml").write_text('[tool.mypy]\nignore_errors = true\ndisable_error_code = ["name-defined", "used-before-def"]\n', encoding="utf-8")
            before = sorted(str(p.relative_to(tmp)) for p in tmp.rglob("*"))
            here = os.getcwd()
            mypy_module._SEEN.clear()           # so that mypy really runs again
            try:
                os.chdir(lure)
                with mock.patch.dict(os.environ, {"MYPYPATH": str(lure), "MYPY_CACHE_DIR": str(tmp / "cache")}):
                    again = mypy_facts(package)
                    self.assertEqual(os.environ["MYPYPATH"], str(lure))        # put back as it was
            finally:
                os.chdir(here)
            self.assertEqual(again, plain)
            self.assertIn("unresolved import", [u["why"] for u in again["unknown"]])
            self.assertEqual(sorted(str(p.relative_to(tmp)) for p in tmp.rglob("*")), before)      # no cache, no other file

    def test_nothing_written_into_the_fixture_and_nothing_imported(self):
        listing = lambda: sorted((str(p), p.stat().st_mtime_ns) for p in PACKAGE.rglob("*") if "__pycache__" not in p.parts)
        before, cache_here = listing(), Path(".mypy_cache").exists()
        mypy_module._SEEN.clear()
        mypy_facts(PACKAGE)                     # boom.py raises if it is ever imported or run
        self.assertEqual(listing(), before)
        self.assertEqual(Path(".mypy_cache").exists(), cache_here)
        self.assertEqual([name for name in sys.modules if name.split(".")[0] == "mypy_unknowns"], [])
        self.assertFalse(list(PACKAGE.rglob(".mypy_cache")))


if __name__ == "__main__":
    unittest.main()
