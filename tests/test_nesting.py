"""Two faults found on cachetools in Run 5: classes inside classes, and a subclass naming its parent."""
import unittest
from pathlib import Path

from spectracer.behaviour import state_machines
from spectracer.check import AmbiguousName, check
from spectracer.extract import extract
from spectracer.modules import extract_modules

from default_source import setUpModule, tearDownModule      # without mypy: tests that need the default source are skipped

HERE = Path(__file__).parent
NESTING = HERE / "fixtures" / "nesting"
B, C, N = "nesting.things.Base", "nesting.things.Chain", "nesting.things.Chain.Node"


class Nesting(unittest.TestCase):
    """The checks here are pinned to the extractor with facts="ast" (Run 15): the class tests the extractor's own
    reading of nested classes and of a subclass naming its parent. The default source: test_default_source.py."""

    @classmethod
    def setUpClass(cls):
        cls.facts = extract(NESTING)

    def test_nested_class_is_a_class(self):
        self.assertEqual([c["id"] for c in self.facts["classes"]], [B, C, N])
        self.assertEqual([c["name"] for c in self.facts["classes"]], ["Base", "Chain", "Node"])

    def test_uses(self):
        got = {(e["from"], e["to"], bool(e.get("redundant"))) for e in self.facts["uses"]}
        # Chain builds a Node; Chain names its parent, which inheritance already shows;
        # Node naming itself as Chain.Node is not a use of Chain.
        self.assertEqual(got, {(C, N, False), (C, B, True)})

    def test_diagram_without_the_redundant_link_conforms(self):
        r = check("classDiagram\n    Base <|-- Chain\n    Chain ..> Node\n", NESTING, facts="ast")
        self.assertTrue(r["conforms"], r)
        self.assertEqual(r["coverage"]["total"], 3)

    def test_diagram_with_the_redundant_link_also_conforms(self):
        self.assertTrue(check("classDiagram\n    Base <|-- Chain\n    Chain ..> Node\n    Chain ..> Base\n", NESTING, facts="ast")["conforms"])

    def test_real_omission_is_still_reported(self):
        r = check("classDiagram\n    Base <|-- Chain\n    class Node\n", NESTING, facts="ast")
        self.assertEqual([o["edge"] for o in r["omissions"]["uses"]], [[C, N]])

    def test_old_rule_can_be_switched_back_on(self):
        # annotations only: the fixture has no annotated links, so drawing one is an error and leaving it out is fine
        self.assertTrue(check("classDiagram\n    Base <|-- Chain\n    class Node\n", NESTING, uses="annotations", facts="ast")["conforms"])
        r = check("classDiagram\n    Base <|-- Chain\n    Chain ..> Node\n", NESTING, uses="annotations", facts="ast")
        self.assertEqual((r["uses_rule"], r["hallucinations"]["uses"]), ("annotations", [[C, N]]))

    def test_link_drawn_backwards_is_still_caught(self):
        r = check("classDiagram\n    Base <|-- Chain\n    Chain ..> Node\n    Base ..> Chain\n", NESTING, facts="ast")
        self.assertEqual(r["hallucinations"]["uses"], [[B, C]])


class NestedMethodsAndState(unittest.TestCase):
    def test_methods_of_a_nested_class_are_functions(self):
        facts = extract_modules(NESTING)
        self.assertIn(N + ".clone", {f["id"] for f in facts["functions"]})
        calls = {(e["from"], e["to"]) for e in facts["calls"]}
        self.assertIn((C + ".__init__", B + ".__init__"), calls)      # Base.__init__(self)
        self.assertIn((C + ".__init__", N), calls)                    # Chain.Node()
        self.assertIn((N + ".clone", N), calls)

    def test_state_field_of_a_nested_class(self):
        package = HERE / "fixtures" / "nested_state"
        machines = state_machines(package)
        self.assertEqual([(m["class"], m["field"]) for m in machines], [("nested_state.machine.Machine.Job", "mode")])
        self.assertEqual([(t["from"], t["to"], t["method"]) for t in machines[0]["transitions"]], [("IDLE", "BUSY", "run")])
        self.assertEqual(machines[0]["initial"], ["IDLE"])
        text = "---\ntitle: Job.mode\n---\nstateDiagram-v2\n    [*] --> IDLE\n    IDLE --> BUSY : run\n"
        self.assertTrue(check(text, package)["conforms"])
        calls = {(e["from"], e["to"]) for e in extract_modules(package)["calls"]}
        self.assertIn(("nested_state.machine.Machine.go", "nested_state.machine.Machine.Job.run"), calls)


class SameShortName(unittest.TestCase):
    DUPES = HERE / "fixtures" / "dupes"

    def test_short_name_that_fits_two_classes_is_refused_with_a_hint(self):
        with self.assertRaises(AmbiguousName) as caught:
            check("classDiagram\n    class Item\n", self.DUPES)
        self.assertIn('Item["dupes.a.Item"]', str(caught.exception))

    def test_full_or_partial_dotted_name_picks_one(self):
        text = 'classDiagram\n    class ItemA["dupes.a.Item"]\n    class ItemB["b.Item"]\n    Box ..> ItemA\n    Box ..> ItemB\n'
        r = check(text, self.DUPES)
        self.assertTrue(r["conforms"], r)
        self.assertEqual(r["coverage"], {"drawn": 3, "total": 3, "not_drawn": []})

    def test_omission_and_invented_full_name_are_reported(self):
        r = check('classDiagram\n    class ItemA["dupes.a.Item"]\n    class Box\n    class Ghost["dupes.c.Item"]\n', self.DUPES)
        self.assertEqual(r["hallucinations"]["classes"], ["dupes.c.Item"])
        self.assertEqual([o["edge"] for o in r["omissions"]["uses"]], [["dupes.b.Box", "dupes.a.Item"]])


if __name__ == "__main__":
    unittest.main()
