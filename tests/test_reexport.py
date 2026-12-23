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
        # Pinned to the extractor with facts="ast" (Run 15): this class tests the extractor's own following of
        # re-exports and its list of unknowns. The default source on the same fixture: test_default_source.py.
        r = check(text, PACKAGE, facts="ast")
        self.assertTrue(r["conforms"], r)
        self.assertEqual([u["text"] for u in r["unknown"]], ["Base"])
        # Since Run 8: Odd's base is the variable Base, which the extractor cannot resolve, so an
        # inheritance arrow from Odd is not an error; it is listed as not confirmed.
        unsure = check(text + "    Engine <|-- Odd\n", PACKAGE, facts="ast")
        self.assertTrue(unsure["conforms"])
        self.assertEqual(unsure["hallucinations"]["inherits"], [])
        self.assertEqual(unsure["cannot_confirm"]["inherits"], [[U + "Odd", E]])
        self.assertEqual(unsure["outcomes"], {"confirmed": 3, "not_found": 0, "cannot_confirm": 1})
        # an inheritance arrow from a class whose bases were all resolved is still an error
        wrong = check(text + "    Engine <|-- Shed\n", PACKAGE, facts="ast")
        self.assertEqual(wrong["hallucinations"]["inherits"], [[U + "Shed", E]])


if __name__ == "__main__":
    unittest.main()
