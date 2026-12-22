"""Two faults found on cachetools in Run 5: classes inside classes, and a subclass naming its parent."""
import unittest
from pathlib import Path

from spectracer.check import check
from spectracer.extract import extract

HERE = Path(__file__).parent
NESTING = HERE / "fixtures" / "nesting"
B, C, N = "nesting.things.Base", "nesting.things.Chain", "nesting.things.Chain.Node"


class Nesting(unittest.TestCase):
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
        r = check("classDiagram\n    Base <|-- Chain\n    Chain ..> Node\n", NESTING)
        self.assertTrue(r["conforms"], r)
        self.assertEqual(r["coverage"]["total"], 3)

    def test_diagram_with_the_redundant_link_also_conforms(self):
        self.assertTrue(check("classDiagram\n    Base <|-- Chain\n    Chain ..> Node\n    Chain ..> Base\n", NESTING)["conforms"])

    def test_real_omission_is_still_reported(self):
        r = check("classDiagram\n    Base <|-- Chain\n    class Node\n", NESTING)
        self.assertEqual([o["edge"] for o in r["omissions"]["uses"]], [[C, N]])

    def test_old_rule_can_be_switched_back_on(self):
        # annotations only: the fixture has no annotated links, so drawing one is an error and leaving it out is fine
        self.assertTrue(check("classDiagram\n    Base <|-- Chain\n    class Node\n", NESTING, uses="annotations")["conforms"])
        r = check("classDiagram\n    Base <|-- Chain\n    Chain ..> Node\n", NESTING, uses="annotations")
        self.assertEqual((r["uses_rule"], r["hallucinations"]["uses"]), ("annotations", [[C, N]]))

    def test_link_drawn_backwards_is_still_caught(self):
        r = check("classDiagram\n    Base <|-- Chain\n    Chain ..> Node\n    Base ..> Chain\n", NESTING)
        self.assertEqual(r["hallucinations"]["uses"], [[B, C]])


if __name__ == "__main__":
    unittest.main()
