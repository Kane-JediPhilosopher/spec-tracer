import unittest
from pathlib import Path

from spectracer.extract import extract

FIXTURE = Path(__file__).parent / "fixtures" / "shop"


class ExtractShop(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.facts = extract(FIXTURE)

    def pairs(self, key):
        return {(e["from"], e["to"]) for e in self.facts[key]}

    def test_classes(self):
        self.assertEqual(
            {c["id"] for c in self.facts["classes"]},
            {
                "shop.audit.AuditLog", "shop.gateway.PaymentGateway", "shop.gateway.CardGateway",
                "shop.models.Status", "shop.models.Order", "shop.service.OrderService",
                "shop.tricky.Report", "shop.tricky.Dynamic",
            },
        )

    def test_class_location(self):
        order = next(c for c in self.facts["classes"] if c["id"] == "shop.models.Order")
        self.assertEqual((order["file"], order["line"]), ("shop/models.py", 11))

    def test_inherits(self):
        self.assertEqual(
            self.pairs("inherits"),
            {
                ("shop.gateway.CardGateway", "shop.gateway.PaymentGateway"),
                ("shop.gateway.PaymentGateway", "abc.ABC"),
                ("shop.models.Status", "enum.Enum"),
            },
        )
        internal = {(e["from"], e["to"]) for e in self.facts["inherits"] if e["internal"]}
        self.assertEqual(internal, {("shop.gateway.CardGateway", "shop.gateway.PaymentGateway")})

    def test_uses(self):
        self.assertEqual(
            self.pairs("uses"),
            {
                ("shop.service.OrderService", "shop.gateway.PaymentGateway"),
                ("shop.service.OrderService", "shop.audit.AuditLog"),
                ("shop.service.OrderService", "shop.models.Order"),
                ("shop.tricky.Report", "shop.audit.AuditLog"),   # imported under another name
                ("shop.tricky.Report", "shop.models.Order"),     # quoted and module-qualified
                ("shop.models.Order", "shop.models.Status"),     # by reference in the body, not an annotation
            },
        )

    def test_unresolved_is_reported_not_dropped(self):
        unknown = {(e["from"], e["kind"], e["text"]) for e in self.facts["unknown"]}
        self.assertEqual(
            unknown,
            {
                ("shop.tricky.Report", "uses", "Mystery"),            # name defined nowhere
                ("shop.tricky.Dynamic", "inherits", "make_base()"),   # base computed at run time
            },
        )

    def test_no_false_edges(self):
        self.assertNotIn(("shop.gateway.CardGateway", "shop.audit.AuditLog"), self.pairs("uses"))
        self.assertNotIn(("shop.models.Order", "shop.gateway.PaymentGateway"), self.pairs("inherits"))


if __name__ == "__main__":
    unittest.main()
