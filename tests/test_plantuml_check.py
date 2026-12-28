"""Run 16: check() and the report command accept PlantUML text, recognised by '@startuml'.

A PlantUML diagram gives the result of its Mermaid equivalent plus two keys, "notation" and "ignored";
line numbers are PlantUML lines; Mermaid input is read exactly as before. The fixture pairs are Run 14's
(see test_plantuml.py). Checks of class diagrams use the default source of class links, and the same
tests run with the extractor in the classes made at the end of this file.
"""
import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from spectracer.check import AmbiguousName, SubjectNotFound, check, is_plantuml, main as check_main
from spectracer.mermaid import DiagramError
from spectracer.mypy_facts import PINNED, available
from spectracer.plantuml import ignored_counts, to_mermaid
from spectracer.report import main as report_main, render

from default_source import setUpModule, tearDownModule, under_ast      # without mypy: tests that need the default source are skipped
import test_plantuml
from test_plantuml import rewrite, wrap

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"
PUML = FIXTURES / "plantuml"
EXTERNAL = ROOT / ".external"
SHOP = FIXTURES / "shop"


def run(main, *argv, env=None):
    """A command line's exit code, standard output and standard error."""
    out, err = io.StringIO(), io.StringIO()
    with mock.patch.dict(os.environ, env or {}), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main([str(a) for a in argv])
    return code, out.getvalue(), err.getvalue()


class SameResultAsTheMermaidEquivalent(unittest.TestCase):
    def same(self, puml: str, mmd: str, package: Path, options: dict) -> None:
        self.assertTrue(is_plantuml(puml))
        self.assertFalse(is_plantuml(mmd))
        try:
            theirs = check(mmd, package, **options)
        except (AmbiguousName, SubjectNotFound) as error:          # the PlantUML text is refused for the same reason
            with self.assertRaises(type(error)):
                check(puml, package, **options)
            return
        ours = check(puml, package, **options)
        self.assertEqual(list(ours)[-2:], ["notation", "ignored"])
        self.assertEqual(ours.pop("notation"), "plantuml")
        self.assertEqual(ours.pop("ignored"), ignored_counts(puml))
        self.assertEqual(json.dumps(ours), json.dumps(theirs))      # every other key, in the same order, byte for byte
        self.assertNotIn("notation", theirs)
        self.assertNotIn("ignored", theirs)

    def test_hand_written_pairs(self):
        for puml, mmd, package in test_plantuml.HandWrittenEquivalents.PAIRS:
            with self.subTest(diagram=puml):
                self.same((PUML / puml).read_text(encoding="utf-8"), (FIXTURES / mmd).read_text(encoding="utf-8"), FIXTURES / package, {})

    def test_inline_diagrams(self):
        for mmd, package, options in test_plantuml.MechanicalEquivalents.INLINE:
            with self.subTest(diagram=mmd, options=options):
                self.same(rewrite(mmd), mmd, FIXTURES / package, options)

    def test_fixture_files_through_the_rewriter(self):
        for name, package in (("shop.correct.mmd", "shop"), ("shop.order-status.mmd", "shop"), ("flows.ticket-phase.mmd", "flows")):
            with self.subTest(diagram=name):
                mmd = (FIXTURES / name).read_text(encoding="utf-8")
                self.same(rewrite(mmd), mmd, FIXTURES / package, {})

    def test_own_class_diagram(self):
        mmd = (ROOT / "docs" / "diagrams" / "spectracer.classes.mmd").read_text(encoding="utf-8")
        self.same(rewrite(mmd), mmd, ROOT / "src" / "spectracer", {})

    def test_real_repo_class_diagrams(self):
        for name, package in test_plantuml.MechanicalEquivalents.REAL:
            with self.subTest(diagram=name):
                if not (EXTERNAL / package).exists():
                    self.skipTest(f"{package.split('/')[0]} is not fetched")
                mmd = (FIXTURES / "real" / name).read_text(encoding="utf-8")
                self.same(rewrite(mmd), mmd, EXTERNAL / package, {})

    def test_ignored_counts_of_the_dressed_fixture_are_in_the_result(self):
        r = check((PUML / "shop.correct.dressed.puml").read_text(encoding="utf-8"), SHOP)
        self.assertEqual(r["ignored"], {"abstract/interface": 2, "blank name": 1, "colour": 1, "direction": 1, "group": 2, "hidden arrow": 1,
                                        "hide/show": 1, "member": 3, "note": 2, "skinparam": 1, "stereotype": 1, "title": 1})
        self.assertEqual(check((PUML / "shop.correct.puml").read_text(encoding="utf-8"), SHOP)["ignored"], {})


class LineNumbersArePlantUMLLines(unittest.TestCase):
    """These need no mypy: state diagrams, and errors raised before any fact is read."""

    SHORT = wrap("[*] --> NEW", "title Order.status", "NEW --> PAID : when the customer pays", "PAID --> [*]")

    def test_short_state_diagram_no_longer_shifts(self):
        r = check(self.SHORT, SHOP)
        self.assertEqual([(l["line"], l["label"]) for l in r["unchecked_labels"]], [(4, "when the customer pays"), (5, "end state")])
        # through the conversion, the way before Run 16, the same labels were reported three lines down
        shifted = check(to_mermaid(self.SHORT), SHOP)
        self.assertEqual([l["line"] for l in shifted["unchecked_labels"]], [7, 8])
        self.assertIn('"when the customer pays" (diagram line 4)', render(r, self.SHORT, "short.puml", SHOP))

    def test_refusal_names_the_plantuml_line(self):
        text = "' one\n\n@startuml\n\nclass A {\n  x\n}\n' six\nA *-- B\n@enduml\n"
        with self.assertRaises(DiagramError) as caught:
            check(text, SHOP)
        self.assertEqual(caught.exception.line_no, 9)
        self.assertIn("composition", caught.exception.reason)

    def test_both_command_lines_print_the_plantuml_line_and_exit_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.puml"
            path.write_text(wrap("class A", "", "A --> B"), encoding="utf-8")
            for main in (check_main, report_main):
                code, out, err = run(main, path, SHOP)
                self.assertEqual((code, out), (2, ""))
                self.assertIn("spectracer: line 4: association (-->) is not checked", err)

    def test_missing_subject_is_explained_in_plantuml_terms(self):
        with self.assertRaises(SubjectNotFound) as caught:
            check(wrap("[*] --> NEW"), SHOP)
        self.assertIn("'title Class.field'", str(caught.exception))
        with self.assertRaises(SubjectNotFound) as caught:
            check("stateDiagram-v2\n    [*] --> NEW\n", SHOP)
        self.assertIn("'title: Class.field'", str(caught.exception))             # Mermaid: as before

    def test_module_diagrams_are_not_part_of_the_plantuml_subset(self):
        with self.assertRaises(DiagramError) as caught:
            check(wrap("[check] --> [core]"), SHOP)
        self.assertEqual(caught.exception.line_no, 2)


class LabelsAndNames(unittest.TestCase):
    def test_label_line_in_a_class_diagram(self):
        text = "' drawn by hand\n@startuml\nnote as N\n  words\nend note\nclass Order {\n  x\n}\n\nOrderService ..> Order : reads\n@enduml\n"
        r = check(text, SHOP)
        self.assertEqual(r["unchecked_labels"], [{"line": 10, "from": "OrderService", "to": "Order", "label": "reads"}])
        self.assertEqual(r["ignored"], {"member": 1, "note": 1})

    def test_ambiguous_name_is_explained_in_plantuml_terms(self):
        with self.assertRaises(AmbiguousName) as caught:
            check(wrap("class Item"), FIXTURES / "dupes")
        self.assertIn('class "dupes.a.Item" as Item', str(caught.exception))
        with self.assertRaises(AmbiguousName) as caught:
            check("classDiagram\n    class Item\n", FIXTURES / "dupes")
        self.assertIn('Item["dupes.a.Item"]', str(caught.exception))               # Mermaid: as before


class ReportShowsNotationAndIgnored(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.puml = (PUML / "shop.correct.dressed.puml").read_text(encoding="utf-8")
        cls.mmd = (FIXTURES / "shop.correct.mmd").read_text(encoding="utf-8")
        cls.text = render(check(cls.puml, SHOP), cls.puml, "shop.puml", SHOP)
        cls.mermaid = render(check(cls.mmd, SHOP), cls.mmd, "shop.puml", SHOP)

    def test_names_the_notation_and_counts_what_was_ignored_by_kind(self):
        self.assertIn("**Notation:** PlantUML; line numbers in this report are lines of the PlantUML text. Read in the diagram but not "
                      "checked, by kind: 2 abstract/interface, 1 blank name, 1 colour, 1 direction, 2 group, 1 hidden arrow, 1 hide/show, "
                      "3 member, 2 note, 1 skinparam, 1 stereotype, 1 title.", self.text)

    def test_shows_the_plantuml_text_as_plantuml(self):
        self.assertIn("~~~plantuml\n" + self.puml.strip() + "\n~~~", self.text)
        self.assertNotIn("~~~mermaid", self.text)

    def test_the_rest_of_the_report_is_the_mermaid_report(self):
        cut = lambda text: [l for l in text.replace("~~~plantuml", "~~~mermaid").split("\n## Coverage")[1].splitlines()]
        self.assertEqual(cut(self.text), cut(self.mermaid))
        head = lambda text: text.split("\n## Diagram")[0].splitlines()
        self.assertEqual([l for l in head(self.text) if not l.startswith("**Notation:**")][:-1], head(self.mermaid))

    def test_nothing_ignored_says_nothing(self):
        plain = (PUML / "shop.correct.puml").read_text(encoding="utf-8")
        self.assertIn("not checked, by kind: nothing.", render(check(plain, SHOP), plain, "shop.puml"))

    def test_report_command_takes_a_puml_file(self):
        code, out, err = run(report_main, PUML / "shop.correct.dressed.puml", SHOP)
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(out, render(check(self.puml, SHOP), self.puml, "shop.correct.dressed.puml", SHOP) + "\n")
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "report.md"
            self.assertEqual(run(report_main, PUML / "shop.order-status.puml", SHOP, "-o", target)[0], 0)
            self.assertIn("**Notation:** PlantUML", target.read_text(encoding="utf-8"))
            self.assertIn("by kind: 1 hide/show.", target.read_text(encoding="utf-8"))

    def test_check_command_takes_a_puml_file(self):
        code, out, _ = run(check_main, PUML / "shop.correct.dressed.puml", SHOP)
        self.assertEqual(code, 0)
        self.assertEqual((json.loads(out)["notation"], json.loads(out)["ignored"]["member"]), ("plantuml", 3))


class MermaidAsBefore(unittest.TestCase):
    def test_mermaid_result_and_report_have_nothing_new(self):
        mmd = (FIXTURES / "shop.order-status.mmd").read_text(encoding="utf-8")
        r = check(mmd, SHOP)
        self.assertNotIn("notation", r)
        self.assertNotIn("ignored", r)
        text = render(r, mmd, "order.mmd", SHOP)
        self.assertNotIn("Notation", text)
        self.assertIn("~~~mermaid", text)

    def test_the_switch_goes_back_to_mermaid_only(self):
        puml = (PUML / "shop.order-status.puml").read_text(encoding="utf-8")
        for options, env in (({"notations": "mermaid"}, {}), ({}, {"SPECTRACER_NOTATIONS": "mermaid"})):
            with mock.patch.dict(os.environ, env), self.assertRaises(DiagramError) as caught:
                check(puml, SHOP, **options)
            self.assertEqual(str(caught.exception),          # the Mermaid parser's refusal, word for word as before Run 16
                             "line 1: the first line must be 'classDiagram', 'flowchart' or 'stateDiagram-v2': '@startuml'")
        mmd = (FIXTURES / "shop.order-status.mmd").read_text(encoding="utf-8")
        self.assertEqual(json.dumps(check(mmd, SHOP, notations="mermaid")), json.dumps(check(mmd, SHOP)))
        with self.assertRaises(ValueError):
            check(mmd, SHOP, notations="uml")


PYPARSING = EXTERNAL / "pyparsing"


@unittest.skipUnless((PYPARSING / "docs" / "pyparsing_class_diagram.puml").exists(), "pyparsing is not fetched")
class PyparsingThroughTheReportCommand(unittest.TestCase):
    """pyparsing's own published .puml, unchanged, through python -m spectracer.report."""

    def counts(self, env: dict):
        code, out, err = run(report_main, PYPARSING / "docs" / "pyparsing_class_diagram.puml", PYPARSING / "pyparsing", env=env)
        self.assertEqual((code, err), (1, ""))
        section = lambda name: out.split(f"\n## {name}\n")[1].split("\n## ")[0]
        wrong = section("In the diagram, not in the code")
        return (next(l for l in out.splitlines() if l.startswith("**Drawn arrows:**")),
                wrong.count("\n- class: "), wrong.count("\n- link: "),
                section("In the code, not in the diagram").count("\n- "), out)

    def test_with_the_extractor_it_gives_the_counts_of_run_14(self):
        # Pinned to the reading before Run 27, which lists two more classes (see the next test).
        arrows, classes, links, omissions, out = self.counts({"SPECTRACER_FACTS": "ast", "SPECTRACER_STATE_TYPES": "off"})
        self.assertEqual(arrows, "**Drawn arrows:** 52 confirmed, 8 not found, 3 could not be confirmed (unverified).")
        self.assertEqual((classes, links, omissions), (2, 8, 71))
        self.assertIn("by kind: 1 blank name, 7 colour, 1 direction, 3 group, 3 hidden arrow, 2 hide/show, 153 member, 1 note, 1 skinparam.", out)
        self.assertIn("64 of 104 classes drawn.", out)

    def test_with_the_extractor_since_run_27(self):
        # the same outcomes; one class written under a try and one written inside a function are now among the classes
        arrows, classes, links, omissions, out = self.counts({"SPECTRACER_FACTS": "ast"})
        self.assertEqual(arrows, "**Drawn arrows:** 52 confirmed, 8 not found, 3 could not be confirmed (unverified).")
        self.assertEqual((classes, links, omissions), (2, 8, 71))
        self.assertIn("64 of 106 classes drawn.", out)

    @unittest.skipUnless(available(), f"the pinned pure-Python mypy {PINNED} is not installed")
    def test_with_the_default_source(self):
        # Pinned to the facts of Run 22: Run 23 adds 8 links read from the results of calls (111 becomes 119, see test_helpers.RealCode).
        # Pinned also to the reading before Run 27, which lists one more class (see the next test).
        arrows, classes, links, omissions, out = self.counts({"SPECTRACER_CALL_RESULTS": "off", "SPECTRACER_STATE_TYPES": "off"})
        self.assertEqual(arrows, "**Drawn arrows:** 55 confirmed, 8 not found, 0 could not be confirmed (unverified).")
        self.assertEqual((classes, links, omissions), (2, 8, 111))
        self.assertIn("64 of 105 classes drawn.", out)

    @unittest.skipUnless(available(), f"the pinned pure-Python mypy {PINNED} is not installed")
    def test_with_the_default_source_since_run_27(self):
        arrows, classes, links, omissions, out = self.counts({"SPECTRACER_CALL_RESULTS": "off"})
        self.assertEqual(arrows, "**Drawn arrows:** 55 confirmed, 8 not found, 0 could not be confirmed (unverified).")
        self.assertEqual((classes, links, omissions), (2, 8, 111))
        self.assertIn("64 of 106 classes drawn.", out)        # the class written inside a function


for _cls in (SameResultAsTheMermaidEquivalent, LabelsAndNames, ReportShowsNotationAndIgnored):
    _made = under_ast(_cls, __name__)
    globals()[_made.__name__] = _made
del _cls, _made


if __name__ == "__main__":
    unittest.main()
