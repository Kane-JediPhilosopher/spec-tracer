import unittest
from pathlib import Path

from spectracer.behaviour import effects, slice_field, state_machines
from spectracer.check import SubjectNotFound, check
from spectracer.mermaid import DiagramError, StateDiagram, parse
from spectracer.report import render

HERE = Path(__file__).parent
SHOP, FLOWS = HERE / "fixtures" / "shop", HERE / "fixtures" / "flows"
ORDER = (HERE / "fixtures" / "shop.order-status.mmd").read_text(encoding="utf-8")
TICKET = (HERE / "fixtures" / "flows.ticket-phase.mmd").read_text(encoding="utf-8")


def machine(package, cls):
    found = [m for m in state_machines(package) if m["class"].endswith("." + cls)]
    assert len(found) == 1, found
    return found[0]


def moves(m):
    return {(t["from"], t["to"], t["method"]) for t in m["transitions"]}


class Effects(unittest.TestCase):
    def test_order_reads_and_writes(self):
        # written by hand from reading shop/models.py
        methods = effects(SHOP)["shop.models.Order"]["methods"]
        got = {name: (m["reads"], m["writes"]) for name, m in methods.items()}
        self.assertEqual(got, {
            "__init__": ([], ["amount", "order_id", "status"]),
            "pay": (["status"], ["status"]),
            "ship": (["status"], ["status"]),
            "cancel": (["status"], ["status"]),
        })

    def test_method_call_is_not_a_field_read_and_field_calls_are_listed(self):
        service = effects(SHOP)["shop.service.OrderService"]["methods"]["checkout"]
        self.assertEqual(service["reads"], ["audit", "gateway"])
        self.assertEqual(service["writes"], [])
        self.assertEqual(service["calls_on_fields"], ["audit.record", "gateway.charge"])
        self.assertEqual(effects(SHOP)["shop.audit.AuditLog"]["methods"]["record"]["calls_on_fields"], ["entries.append"])


class Transitions(unittest.TestCase):
    def test_order_status(self):
        m = machine(SHOP, "Order")
        self.assertEqual((m["field"], m["enum"]), ("status", "shop.models.Status"))
        self.assertEqual(m["states"], ["NEW", "PAID", "SHIPPED", "CANCELLED"])
        self.assertEqual(m["initial"], ["NEW"])
        # by hand: pay needs NEW; ship needs PAID; cancel refuses only SHIPPED, so it also
        # accepts an order that is already cancelled.
        self.assertEqual(moves(m), {
            ("NEW", "PAID", "pay"), ("PAID", "SHIPPED", "ship"),
            ("NEW", "CANCELLED", "cancel"), ("PAID", "CANCELLED", "cancel"), ("CANCELLED", "CANCELLED", "cancel"),
        })
        self.assertEqual(m["unknown"], [])
        self.assertEqual({t["line"] for t in m["transitions"]}, {20, 25, 30})

    def test_ticket_or_and_not_in_elif_and_helper(self):
        m = machine(FLOWS, "Ticket")
        self.assertEqual(m["initial"], ["OPEN"])
        self.assertEqual(moves(m), {
            ("OPEN", "ACTIVE", "start"), ("BLOCKED", "ACTIVE", "start"),        # a or b
            ("ACTIVE", "BLOCKED", "block"),                                     # a and (something else)
            ("ACTIVE", "DONE", "finish"), ("BLOCKED", "DONE", "finish"),        # not in (...) then return
            ("DONE", "ARCHIVED", "archive"), ("OPEN", "DONE", "archive"),       # if / elif / else raise
            ("DONE", "OPEN", "reopen"), ("ARCHIVED", "OPEN", "reopen"),         # not (a or b) then a private helper
        })
        self.assertEqual(m["unknown"], [])

    def test_private_helper_is_not_an_entry_point(self):
        self.assertNotIn("_reset", {t["method"] for t in machine(FLOWS, "Ticket")["transitions"]})

    def test_unreadable_and_outside_writes_are_unknown_not_dropped(self):
        m = machine(FLOWS, "Door")
        self.assertEqual(moves(m), {("CLOSED", "OPEN", "open")})
        self.assertEqual({(u["kind"], u["line"]) for u in m["unknown"]}, {("write", 19), ("outside-write", 23)})

    def test_enums_are_not_state_holders_themselves(self):
        self.assertEqual({m["class"] for m in state_machines(FLOWS)}, {"flows.ticket.Ticket", "flows.door.Door"})


class Slice(unittest.TestCase):
    def test_order_status_lines(self):
        # by hand: the class line; in __init__ the def and the write (not order_id, amount);
        # in each other method the def, the guard, its raise, and the write.
        cut = slice_field(SHOP, "Order", "status")
        self.assertEqual(cut["lines"], [11, 12, 15, 17, 18, 19, 20, 22, 23, 24, 25, 27, 28, 29, 30])
        self.assertNotIn("order_id =", cut["text"])
        self.assertIn("...", cut["text"])

    def test_ticket_slice_keeps_guards_and_names_other_fields(self):
        cut = slice_field(FLOWS, "Ticket", "phase")
        self.assertEqual(cut["also_depends_on_fields"], ["urgent"])
        self.assertIn(41, cut["lines"])        # the call to the helper that writes
        self.assertNotIn(14, cut["lines"])     # self.urgent = urgent
        self.assertNotIn(36, cut["lines"])     # a raise in a branch that never writes


class StateDiagramCheck(unittest.TestCase):
    def test_parse(self):
        d = parse(ORDER)
        self.assertIsInstance(d, StateDiagram)
        self.assertEqual((d.subject, d.initial), ("Order.status", ["NEW"]))
        self.assertIn(("CANCELLED", "CANCELLED"), d.transitions)

    def test_correct_diagrams_pass(self):
        for text, package in ((ORDER, SHOP), (TICKET, FLOWS)):
            r = check(text, package)
            self.assertTrue(r["conforms"], r)
            self.assertEqual(r["decided_by"], "lean")
            self.assertEqual(r["hallucinations"], {"states": [], "transitions": [], "labels": []})
            self.assertEqual(r["coverage"]["not_drawn"], [])

    def test_planted_hallucinations(self):
        cases = {
            "SHIPPED --> NEW": ("transitions", ["SHIPPED", "NEW"]),
            "SHIPPED --> CANCELLED : cancel": ("transitions", ["SHIPPED", "CANCELLED"]),
            "[*] --> PAID": ("transitions", ["[*]", "PAID"]),
            "NEW --> PAID : ship": ("labels", ["NEW --> PAID", "ship"]),
        }
        for line, (kind, expected) in cases.items():
            with self.subTest(planted=line):
                r = check(ORDER + "    " + line + "\n", SHOP)
                self.assertFalse(r["conforms"])
                self.assertIn(expected, r["hallucinations"][kind])

    def test_invented_state(self):
        r = check(ORDER + "    PAID --> REFUNDED : refund\n", SHOP)
        self.assertEqual(r["hallucinations"]["states"], ["REFUNDED"])
        self.assertIn(["PAID", "REFUNDED"], r["hallucinations"]["transitions"])

    def test_removed_transition_is_an_omission_with_method_and_place(self):
        r = check(ORDER.replace("    CANCELLED --> CANCELLED : cancel\n", ""), SHOP)
        self.assertFalse(r["conforms"])
        self.assertEqual(r["omissions"]["transitions"], [{"edge": ["CANCELLED", "CANCELLED"], "at": "shop/models.py:30", "by": ["cancel"]}])

    def test_removed_initial_arrow_between_drawn_ends(self):
        r = check(ORDER.replace("[*] --> NEW", "[*] --> NEW\n    NEW").replace("    [*] --> NEW\n", "", 1) + "    [*] --> SHIPPED\n", SHOP)
        self.assertIn(["[*]", "SHIPPED"], r["hallucinations"]["transitions"])
        self.assertIn(["[*]", "NEW"], [o["edge"] for o in r["omissions"]["transitions"]])

    def test_state_left_out_is_not_reported_but_lowers_coverage(self):
        kept = "\n".join(l for l in ORDER.splitlines() if "CANCELLED" not in l) + "\n"
        r = check(kept, SHOP)
        self.assertTrue(r["conforms"], r)
        self.assertEqual((r["coverage"]["drawn"], r["coverage"]["total"]), (3, 4))

    def test_free_text_label_and_end_state_are_unchecked(self):
        r = check(ORDER + "    SHIPPED --> [*]\n" + "    NEW --> PAID : customer pays in full\n", SHOP)
        self.assertTrue(r["conforms"])
        self.assertEqual(len(r["unchecked_labels"]), 2)

    def test_unknowns_reach_the_result(self):
        text = "---\ntitle: Door.lock\n---\nstateDiagram-v2\n    [*] --> CLOSED\n    CLOSED --> OPEN : open\n"
        r = check(text, FLOWS)
        self.assertTrue(r["conforms"])
        self.assertEqual({u["kind"] for u in r["unknown"]}, {"write", "outside-write"})

    def test_subject_is_required_and_must_exist(self):
        for text in ("stateDiagram-v2\n    [*] --> NEW\n", "---\ntitle: Order.colour\n---\nstateDiagram-v2\n    A --> B\n"):
            with self.assertRaises(SubjectNotFound):
                check(text, SHOP)

    def test_rejects_unsupported_syntax_with_line(self):
        with self.assertRaises(DiagramError) as caught:
            parse("---\ntitle: Order.status\n---\nstateDiagram-v2\n    NEW --> PAID\n    state Busy {\n")
        self.assertEqual(caught.exception.line_no, 6)
        self.assertIn("nested states", caught.exception.reason)
        for bad in ("---\nname: x\n---\nstateDiagram-v2\n", "stateDiagram-v2\n    A -> B\n", "---\ntitle: A.b\n---\nclassDiagram\n"):
            with self.assertRaises(DiagramError):
                parse(bad)

    def test_report(self):
        broken = ORDER.replace("    CANCELLED --> CANCELLED : cancel\n", "") + "    SHIPPED --> NEW\n"
        text = render(check(broken, SHOP), broken, "order-status.mmd", SHOP)
        self.assertIn("**does not conform**", text)
        self.assertIn("- link: SHIPPED --> NEW", text)
        self.assertIn("- CANCELLED --> CANCELLED by cancel (shop/models.py:30)", text)
        self.assertIn("| NEW | PAID | pay | shop/models.py:20 |", text)
        self.assertIn("## Code that can affect this field", text)
        self.assertIn("4 of 4 states drawn.", text)


if __name__ == "__main__":
    unittest.main()
