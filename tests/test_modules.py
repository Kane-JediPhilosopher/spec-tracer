import unittest
from pathlib import Path

from spectracer.check import check
from spectracer.mermaid import DiagramError, ModuleDiagram, parse
from spectracer.modules import extract_modules
from spectracer.summary import checkability

SHOP = Path(__file__).parent / "fixtures" / "shop"
CORRECT = """flowchart LR
    shop
    gateway
    service --> audit
    service --> gateway
    service -->|reads orders| models
    tricky --> models
    t2["shop.tricky"] --> audit
"""


class ModuleFacts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.facts = extract_modules(SHOP)

    def test_modules(self):
        self.assertEqual([m["id"] for m in self.facts["modules"]],
                         ["shop", "shop.audit", "shop.gateway", "shop.models", "shop.service", "shop.tricky"])

    def test_imports_equal_the_hand_written_list(self):
        # written by hand from reading the fixture files
        expected = {
            ("shop.service", "shop.audit"), ("shop.service", "shop.gateway"), ("shop.service", "shop.models"),
            ("shop.tricky", "shop.models"),      # "from shop import models"
            ("shop.tricky", "shop.audit"),       # imported under another name
        }
        self.assertEqual({(e["from"], e["to"]) for e in self.facts["imports"]}, expected)

    def test_external_imports_are_kept_apart(self):
        self.assertEqual({(e["from"], e["to"]) for e in self.facts["external_imports"]},
                         {("shop.gateway", "abc"), ("shop.models", "enum")})

    def test_calls_resolved_through_annotations(self):
        from_checkout = {e["to"] for e in self.facts["calls"] if e["from"] == "shop.service.OrderService.checkout"}
        self.assertEqual(from_checkout, {"shop.gateway.PaymentGateway.charge", "shop.audit.AuditLog.record", "shop.models.Order.pay"})

    def test_unresolved_calls_are_counted_not_dropped(self):
        sites = self.facts["call_sites"]
        self.assertEqual(sites["unresolved"], len(self.facts["unresolved_calls"]))
        self.assertGreaterEqual(sites["unresolved"], 1)

    def test_checkability_summary(self):
        s = checkability(SHOP)
        self.assertEqual((s["modules"], s["classes"], s["internal_imports"]), (6, 8, 5))
        self.assertEqual(s["parameters_annotated_share"], 1.0)
        self.assertTrue(0 < s["calls_resolved_share"] < 1)


class ModuleDiagramCheck(unittest.TestCase):
    def test_parse(self):
        d = parse(CORRECT)
        self.assertIsInstance(d, ModuleDiagram)
        self.assertIn(("service", "models"), d.imports)
        self.assertEqual(d.full_names, {"t2": "shop.tricky"})
        self.assertEqual([l["label"] for l in d.unchecked_labels], ["reads orders"])

    def test_correct_diagram_passes(self):
        r = check(CORRECT.replace("tricky --> models", 't2 --> models'), SHOP)
        self.assertTrue(r["conforms"], r)
        self.assertEqual(r["coverage"], {"drawn": 6, "total": 6, "not_drawn": []})

    def test_one_module_under_two_names_is_seen_as_one(self):
        self.assertTrue(check(CORRECT, SHOP)["conforms"])

    def test_invented_module_and_false_import(self):
        r = check(CORRECT + "    billing --> models\n    audit --> service\n", SHOP)
        self.assertFalse(r["conforms"])
        self.assertEqual(r["hallucinations"]["modules"], ["billing"])
        self.assertIn(["shop.audit", "shop.service"], r["hallucinations"]["imports"])

    def test_removed_import_is_an_omission_with_location(self):
        r = check(CORRECT.replace("    service --> gateway\n", ""), SHOP)
        self.assertEqual(r["omissions"]["imports"], [{"edge": ["shop.service", "shop.gateway"], "at": "shop/service.py:2"}])

    def test_module_left_out_is_not_reported_but_lowers_coverage(self):
        text = "flowchart LR\n    service --> audit\n    service --> gateway\n"
        r = check(text, SHOP)
        self.assertTrue(r["conforms"])
        self.assertEqual(r["coverage"]["drawn"], 3)
        self.assertIn("shop.models", r["coverage"]["not_drawn"])

    def test_rejects_unsupported_flowchart_syntax(self):
        for bad in ["flowchart LR\n    a --- b\n", "flowchart LR\n    subgraph x\n", "flowchart LR\n    a --> \n", "flowchart XX\n    a\n"]:
            with self.assertRaises(DiagramError):
                parse(bad)

    def test_error_names_the_line(self):
        with self.assertRaises(DiagramError) as caught:
            parse("classDiagram\n    class A\n    A o-- B\n")
        self.assertEqual(caught.exception.line_no, 3)


if __name__ == "__main__":
    unittest.main()
