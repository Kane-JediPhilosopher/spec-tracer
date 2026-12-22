import unittest
from pathlib import Path

from spectracer.metrics import coupling, package_metrics

SHOP = Path(__file__).parent / "fixtures" / "shop"


class Coupling(unittest.TestCase):
    def test_hand_worked_graph(self):
        # A -> B, B -> C, C -> B, and D on its own.
        m = coupling(["A", "B", "C", "D"], [("A", "B"), ("B", "C"), ("C", "B")])
        # incoming: A 0, B 2 (A and C), C 1, D 0.  outgoing: A 1, B 1, C 1, D 0.
        self.assertEqual({n: (v["in"], v["out"]) for n, v in m["nodes"].items()},
                         {"A": (0, 1), "B": (2, 1), "C": (1, 1), "D": (0, 0)})
        # instability = out / (in + out): A 1/1, B 1/3, C 1/2, D undefined.
        self.assertEqual([m["nodes"][n]["instability"] for n in "ABCD"], [1.0, 0.333, 0.5, None])
        self.assertEqual(m["cycles"], [["B", "C"]])
        # reach, counting itself: A {A,B,C} 3, B {B,C} 2, C {B,C} 2, D {D} 1 -> 8 of 16 pairs.
        self.assertEqual(m["propagation_cost"], 0.5)

    def test_no_cycles_in_a_chain(self):
        m = coupling(["A", "B", "C"], [("A", "B"), ("B", "C")])
        self.assertEqual(m["cycles"], [])
        self.assertEqual(m["propagation_cost"], round(6 / 9, 3))

    def test_self_links_and_unknown_nodes_are_ignored(self):
        m = coupling(["A", "B"], [("A", "A"), ("A", "Z"), ("A", "B")])
        self.assertEqual((m["nodes"]["A"]["out"], m["nodes"]["B"]["in"]), (1, 1))

    def test_shop_modules(self):
        m = package_metrics(SHOP)["modules"]
        self.assertEqual((m["nodes"]["shop.service"]["in"], m["nodes"]["shop.service"]["out"]), (0, 3))
        self.assertEqual((m["nodes"]["shop.audit"]["in"], m["nodes"]["shop.audit"]["out"]), (2, 0))
        self.assertEqual(m["cycles"], [])


if __name__ == "__main__":
    unittest.main()
