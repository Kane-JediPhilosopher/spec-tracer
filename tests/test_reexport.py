"""Two faults found on tinydb in Run 6: names re-exported by a package __init__, and dynamic bases."""
import unittest
from pathlib import Path

from spectracer.check import check
from spectracer.extract import extract
from spectracer.modules import extract_modules

PACKAGE = Path(__file__).parent / "fixtures" / "reexport"
E, U = "reexport.core.Engine", "reexport.user."


class ReExport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.facts = extract(PACKAGE)
        cls.calls = {(e["from"], e["to"]) for e in extract_modules(PACKAGE)["calls"]}

    def test_inheritance_through_the_package(self):
        self.assertEqual([(e["from"], e["to"], e["internal"]) for e in self.facts["inherits"]], [(U + "Turbo", E, True)])

    def test_uses_by_annotation_and_by_reference(self):
        self.assertEqual({(e["from"], e["to"], e["via"]) for e in self.facts["uses"]},
                         {(U + "Garage", E, "annotation"), (U + "Shed", E, "reference")})

    def test_calls(self):
        self.assertIn((U + "Garage.test", E + ".run"), self.calls)
        self.assertIn((U + "Garage.test", "reexport.core.start"), self.calls)
        self.assertIn((U + "Shed.build", E), self.calls)

    def test_dynamic_base_is_unknown_not_dropped(self):
        self.assertEqual([(u["from"], u["kind"], u["text"]) for u in self.facts["unknown"]], [(U + "Odd", "inherits", "Base")])

    def test_diagram(self):
        text = "classDiagram\n    Engine <|-- Turbo\n    Garage ..> Engine\n    Shed ..> Engine\n    class Odd\n"
        r = check(text, PACKAGE)
        self.assertTrue(r["conforms"], r)
        self.assertEqual([u["text"] for u in r["unknown"]], ["Base"])
        wrong = check(text + "    Engine <|-- Odd\n", PACKAGE)
        self.assertEqual(wrong["hallucinations"]["inherits"], [[U + "Odd", E]])


if __name__ == "__main__":
    unittest.main()
