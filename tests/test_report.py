import unittest
from pathlib import Path

from spectracer.check import check
from spectracer.report import render

from default_source import setUpModule, tearDownModule      # without mypy: tests that need the default source are skipped

HERE = Path(__file__).parent
SHOP = HERE / "fixtures" / "shop"
CORRECT = (HERE / "fixtures" / "shop.correct.mmd").read_text(encoding="utf-8")


class Report(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        lines = [l for l in CORRECT.splitlines() if "OrderService ..> AuditLog" not in l]      # planted omission
        cls.diagram = "\n".join(lines) + "\n    Order --|> AuditLog\n    class Invoice\n    class Report\n"   # planted errors
        cls.text = render(check(cls.diagram, SHOP), cls.diagram, "shop.mmd", SHOP)

    def test_verdict_and_label(self):
        self.assertIn("**does not conform**", self.text)
        self.assertIn("decided by the Lean checker", self.text)
        self.assertIn("Label: statically checked", self.text)

    def test_shows_the_diagram(self):
        self.assertIn("~~~mermaid\n" + self.diagram.strip() + "\n~~~", self.text)

    def test_coverage(self):
        self.assertIn("6 of 8 classes drawn.", self.text)
        self.assertIn("- shop.models.Status", self.text)

    def test_findings_with_locations(self):
        self.assertIn("- class: Invoice", self.text)
        self.assertIn("- link: shop.models.Order inherits from shop.audit.AuditLog", self.text)
        self.assertIn("- shop.service.OrderService uses shop.audit.AuditLog (shop/service.py:7)", self.text)

    def test_unknowns_and_labels(self):
        self.assertIn("'Mystery' (shop/tricky.py:7)", self.text)
        self.assertIn('"charges through"', self.text)
        self.assertIn("unverified", self.text)

    def test_checkability_and_coupling_sections(self):
        self.assertIn("## How much of this package is checkable", self.text)
        self.assertIn("Propagation cost:", self.text)

    def test_clean_report(self):
        text = render(check(CORRECT, SHOP), CORRECT, "shop.correct.mmd")
        self.assertIn("**conforms**", text)
        self.assertNotIn("- link:", text)


if __name__ == "__main__":
    unittest.main()
