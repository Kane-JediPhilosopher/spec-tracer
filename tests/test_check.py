import unittest
from pathlib import Path

from spectracer.check import check
from spectracer.mermaid import DiagramError, parse

from default_source import setUpModule, tearDownModule      # without mypy: tests that need the default source are skipped

HERE = Path(__file__).parent
SHOP = HERE / "fixtures" / "shop"
CORRECT = (HERE / "fixtures" / "shop.correct.mmd").read_text(encoding="utf-8")

S, G = "shop.service.OrderService", "shop.gateway.PaymentGateway"
C, O, A = "shop.gateway.CardGateway", "shop.models.Order", "shop.audit.AuditLog"


def with_line(line):
    return CORRECT + "    " + line + "\n"


def without_line(fragment):
    kept = [l for l in CORRECT.splitlines() if fragment not in l]
    assert len(kept) == len(CORRECT.splitlines()) - 1
    return "\n".join(kept) + "\n"


class CorrectDiagram(unittest.TestCase):
    def test_passes_with_no_findings(self):
        r = check(CORRECT, SHOP)
        self.assertTrue(r["conforms"])
        self.assertEqual(r["decided_by"], "lean")
        self.assertEqual(r["hallucinations"], {"classes": [], "inherits": [], "uses": []})
        self.assertEqual(r["omissions"], {"inherits": [], "uses": []})

    def test_label_is_reported_as_unchecked(self):
        r = check(CORRECT, SHOP)
        self.assertEqual([l["label"] for l in r["unchecked_labels"]], ["charges through"])


class PlantedHallucinations(unittest.TestCase):
    def test_invented_class(self):
        r = check(with_line("class RefundEngine"), SHOP)
        self.assertFalse(r["conforms"])
        self.assertEqual(r["hallucinations"]["classes"], ["RefundEngine"])

    def test_false_inheritance(self):
        r = check(with_line("PaymentGateway <|-- Order"), SHOP)
        self.assertFalse(r["conforms"])
        self.assertEqual(r["hallucinations"]["inherits"], [[O, G]])

    def test_false_uses(self):
        r = check(with_line("CardGateway ..> AuditLog"), SHOP)
        self.assertFalse(r["conforms"])
        self.assertEqual(r["hallucinations"]["uses"], [[C, A]])

    def test_real_arrow_drawn_backwards(self):
        r = check(with_line("Order ..> OrderService"), SHOP)
        self.assertFalse(r["conforms"])
        self.assertEqual(r["hallucinations"]["uses"], [[O, S]])

    def test_inheritance_drawn_backwards(self):
        r = check(without_line("<|--") + "    CardGateway <|-- PaymentGateway\n", SHOP)
        self.assertFalse(r["conforms"])
        self.assertEqual(r["hallucinations"]["inherits"], [[G, C]])
        self.assertEqual([o["edge"] for o in r["omissions"]["inherits"]], [[C, G]])


class PlantedOmissions(unittest.TestCase):
    def test_removed_uses_between_drawn_classes(self):
        r = check(without_line("OrderService ..> AuditLog"), SHOP)
        self.assertFalse(r["conforms"])
        self.assertEqual(r["omissions"]["uses"], [{"edge": [S, A], "at": "shop/service.py:7"}])

    def test_removed_inheritance_between_drawn_classes(self):
        r = check(without_line("<|--") + "    class CardGateway\n", SHOP)
        self.assertFalse(r["conforms"])
        self.assertEqual(r["omissions"]["inherits"], [{"edge": [C, G], "at": "shop/gateway.py:10"}])

    def test_class_left_out_entirely_is_not_reported(self):
        text = "\n".join(l for l in CORRECT.splitlines() if "AuditLog" not in l) + "\n"
        r = check(text, SHOP)
        self.assertTrue(r["conforms"])


class Unknowns(unittest.TestCase):
    def test_unresolved_name_on_a_drawn_class_is_surfaced(self):
        r = check(with_line("Report ..> AuditLog") + "    Report ..> Order\n", SHOP)
        self.assertTrue(r["conforms"])
        self.assertEqual([(u["from"], u["text"]) for u in r["unknown"]], [("shop.tricky.Report", "Mystery")])

    def test_unknowns_on_undrawn_classes_stay_out(self):
        self.assertEqual(check(CORRECT, SHOP)["unknown"], [])


class StrictParser(unittest.TestCase):
    def test_rejects_what_it_does_not_understand(self):
        for bad in ["classDiagram\n    Order o-- Item\n", "classDiagram\n    class Order {\n", "sequenceDiagram\n", "classDiagram\n    Order --> \n"]:
            with self.assertRaises(DiagramError):
                parse(bad)

    def test_arrow_directions(self):
        d = parse("classDiagram\n A <|-- B\n C --|> A\n D ..> A\n A <.. E\n F --> A\n A <-- G\n")
        self.assertEqual(d.inherits, [("B", "A"), ("C", "A")])
        self.assertEqual(d.uses, [("D", "A"), ("E", "A"), ("F", "A"), ("G", "A")])


if __name__ == "__main__":
    unittest.main()
