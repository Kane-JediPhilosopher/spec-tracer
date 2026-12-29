"""Run 34: the stricter rule, "everything must be drawn" (check(..., complete="on") or SPECTRACER_COMPLETE=on)."""
import os
import unittest
from pathlib import Path
from unittest import mock

from spectracer import check as check_module
from spectracer import generate
from spectracer.behaviour import state_machines
from spectracer.check import check
from spectracer.mypy_facts import PINNED, available
from spectracer.report import render

FIXTURES = Path(__file__).parent / "fixtures"
SHOP = FIXTURES / "shop"
PACKAGES = ["shop", "flows", "enums", "values", "props"]
NEEDS_MYPY = f"the pinned pure-Python mypy {PINNED} is not installed"
MODULES = generate.module_diagram(SHOP)
STATES = generate.state_diagram(SHOP, "Order.status")


def without(text: str, word: str) -> str:
    return "\n".join(line for line in text.splitlines() if word not in line.replace(",", " ").split() and f"{word}[" not in line) + "\n"


def plantuml(mermaid: str) -> str:
    """The same class or state diagram in PlantUML: the arrow lines are written alike in the two notations."""
    lines = [l for l in mermaid.splitlines() if l.strip() and not l.strip().startswith(("%%", "classDiagram", "stateDiagram", "---"))]
    lines = [("title " + l.split(":", 1)[1].strip()) if l.startswith("title:") else l for l in lines]
    return "@startuml\n" + "\n".join(lines) + "\n@enduml\n"


class Off(unittest.TestCase):
    def test_off_is_the_default_and_adds_no_key(self):
        for text in (MODULES, STATES, without(MODULES, "tricky")):
            result = check(text, SHOP)
            self.assertNotIn("not_drawn", result)
            self.assertNotIn("complete", result)
            self.assertEqual(result, check(text, SHOP, complete="off"))

    def test_off_hands_the_lean_checker_what_it_always_did(self):
        seen = []
        real = check_module._lean
        with mock.patch.object(check_module, "_lean", lambda payload: seen.append(payload) or real(payload)):
            check(MODULES, SHOP)
            check(MODULES, SHOP, complete="on")
        self.assertEqual(sorted(seen[0]), ["code", "diagram", "uncertain"])
        self.assertEqual(sorted(seen[1]), ["code", "diagram", "required", "uncertain"])
        self.assertEqual({k: v for k, v in seen[1].items() if k != "required"}, seen[0])

    def test_a_bad_value_is_refused(self):
        with self.assertRaises(ValueError):
            check(MODULES, SHOP, complete="mostly")


class On(unittest.TestCase):
    def left_out(self, whole: str, cut: str, root: Path, names: list[str], **kw) -> None:
        full = check(whole, root, complete="on", **kw)
        self.assertEqual((full["conforms"], full["not_drawn"], full["complete"]["rule"], full["complete"]["decided_by"]), (True, [], "on", "lean"))
        self.assertTrue(check(cut, root, **kw)["conforms"], "the cut diagram must pass under the rule as it was")
        strict = check(cut, root, complete="on", **kw)
        self.assertEqual((strict["conforms"], strict["not_drawn"]), (False, names))
        self.assertEqual(strict["not_drawn"], strict["coverage"]["not_drawn"])
        self.assertEqual({k: v for k, v in strict.items() if k not in ("conforms", "not_drawn", "complete")},
                         {k: v for k, v in check(cut, root, **kw).items() if k != "conforms"})     # nothing else moves

    def test_a_module_left_out(self):
        self.left_out(MODULES, without(MODULES, "tricky"), SHOP, ["shop.tricky"])

    def test_a_state_left_out(self):
        self.left_out(STATES, without(STATES, "SHIPPED"), SHOP, ["SHIPPED"])

    def test_a_class_left_out_with_our_own_reader(self):
        whole = generate.class_diagram(SHOP, facts="ast")
        self.left_out(whole, without(whole, "Dynamic"), SHOP, ["shop.tricky.Dynamic"], facts="ast")

    @unittest.skipUnless(available(), NEEDS_MYPY)
    def test_a_class_left_out_with_mypy(self):
        whole = generate.class_diagram(SHOP)
        self.left_out(whole, without(whole, "Dynamic"), SHOP, ["shop.tricky.Dynamic"])

    def test_plantuml_class_and_state_diagrams(self):
        whole = generate.class_diagram(SHOP, facts="ast")
        self.left_out(plantuml(whole), plantuml(without(whole, "Dynamic")), SHOP, ["shop.tricky.Dynamic"], facts="ast")
        self.left_out(plantuml(STATES), plantuml(without(STATES, "SHIPPED")), SHOP, ["SHIPPED"])

    def test_several_left_out_are_all_named(self):
        part = "flowchart LR\n    service\n    audit\n    service --> audit\n"
        self.assertEqual(check(part, SHOP, complete="on")["not_drawn"], ["shop", "shop.gateway", "shop.models", "shop.tricky"])

    def test_the_start_marker_is_not_asked_for(self):
        no_start = "\n".join(l for l in STATES.splitlines() if "[*]" not in l) + "\n"
        result = check(no_start, SHOP, complete="on")
        self.assertEqual(result["not_drawn"], [])

    def test_something_made_up_still_fails_and_is_not_listed_as_left_out(self):
        result = check(MODULES + "    audit --> gateway\n", SHOP, complete="on")
        self.assertEqual((result["conforms"], result["not_drawn"], result["outcomes"]["not_found"]), (False, [], 1))

    def test_the_environment_variable(self):
        cut = without(MODULES, "tricky")
        with mock.patch.dict(os.environ, {"SPECTRACER_COMPLETE": "on"}):
            self.assertEqual(check(cut, SHOP)["not_drawn"], ["shop.tricky"])
            self.assertNotIn("not_drawn", check(cut, SHOP, complete="off"))


class Generated(unittest.TestCase):
    """Every diagram the generator writes holds everything, so it conforms under the stricter rule too."""

    def whole(self, text: str, root: Path, **kw) -> None:
        result = check(text, root, complete="on", **kw)
        self.assertEqual((result["conforms"], result["not_drawn"]), (True, []), result)

    def test_module_and_state_diagrams_of_the_fixtures(self):
        machines_with_unread = 0
        for name in PACKAGES:
            root = FIXTURES / name
            with self.subTest(package=name):
                self.whole(generate.module_diagram(root), root)
            machines_with_unread += sum(1 for m in state_machines(root) if m.get("unread_members"))
            for subject in generate.state_subjects(root):
                with self.subTest(package=name, subject=subject["subject"]):
                    try:
                        text = generate.state_diagram(root, subject["subject"])
                    except generate.CannotWrite:
                        continue
                    self.whole(text, root)
        self.assertGreater(machines_with_unread, 0)      # an Enum member the tool could not read is not asked for

    @unittest.skipUnless(available(), NEEDS_MYPY)
    def test_class_diagrams_of_the_fixtures(self):
        for name in PACKAGES:
            with self.subTest(package=name):
                self.whole(generate.class_diagram(FIXTURES / name), FIXTURES / name)


class Lean(unittest.TestCase):
    PAYLOAD = {"diagram": {"classes": ["A", "B"], "inherits": [], "uses": [["A", "B"]]},
               "code": {"classes": ["A", "B", "C"], "inherits": [], "uses": [["A", "B"], ["A", "C"]]},
               "uncertain": {"inherits": [], "uses": []}}

    def test_without_required_the_answer_is_what_it_always_was(self):
        answer = check_module._lean(self.PAYLOAD)
        self.assertEqual(answer["conforms"], True)
        self.assertNotIn("notDrawn", answer)

    def test_with_required_the_checker_lists_what_is_not_drawn_and_decides(self):
        answer = check_module._lean({**self.PAYLOAD, "required": ["A", "B", "C"]})
        self.assertEqual((answer["conforms"], answer["notDrawn"]), (False, ["C"]))
        self.assertEqual(check_module._lean({**self.PAYLOAD, "required": ["A", "B"]})["conforms"], True)
        self.assertEqual(check_module._lean({**self.PAYLOAD, "required": []})["notDrawn"], [])

    def test_the_proof_is_there_and_has_no_gap(self):
        text = (Path(__file__).resolve().parents[1] / "lean" / "SpecTracer" / "Complete.lean").read_text(encoding="utf-8")
        self.assertIn("theorem cleanComplete_iff", text)
        self.assertNotIn("sorry", text)


class Report(unittest.TestCase):
    def test_the_report_names_the_rule_and_what_is_left_out(self):
        cut = without(MODULES, "tricky")
        strict = render(check(cut, SHOP, complete="on"), cut, "shop.modules.mmd", SHOP)
        self.assertIn("does not conform", strict)
        self.assertIn("everything the tool read in the code must be drawn", strict)
        self.assertIn("each is an error (1):\n- shop.tricky", strict)
        whole = render(check(MODULES, SHOP, complete="on"), MODULES, "shop.modules.mmd", SHOP)
        self.assertIn("Nothing is left out.", whole)
        plain = render(check(cut, SHOP), cut, "shop.modules.mmd", SHOP)
        self.assertNotIn("must be drawn", plain)
        self.assertIn("Not drawn, so not checked:\n- shop.tricky", plain)


if __name__ == "__main__":
    unittest.main()
