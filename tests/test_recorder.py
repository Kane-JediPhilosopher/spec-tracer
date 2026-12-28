"""The run-time recorder (Run 29): what it records, what it does not, and how it words it.

The recorder is run only on the fixture tests/fixtures/recorded/machines.py, which is our own code."""
import ast
import importlib.util
import json
import sys
import time
import unittest
from pathlib import Path

from spectracer import recorder
from spectracer.recorder import RecorderUnavailable, Recording, compare, describe, record, render

HERE = Path(__file__).resolve().parent
FIXTURE = HERE / "fixtures" / "recorded"
DIAGRAM = (FIXTURE / "order-status.mmd").read_text(encoding="utf-8")
FORBIDDEN = ("confirmed", "proved", "not found", "impossible")


def _load():
    spec = importlib.util.spec_from_file_location("spectracer_recorded_fixture", FIXTURE / "machines.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module             # dataclasses look the module up by name
    spec.loader.exec_module(module)
    return module


def rows(seen, *keys):
    keys = keys or ("from", "to", "method", "count")
    return [tuple(row[k] for k in keys) for row in seen]


class Unavailable(unittest.TestCase):
    def test_says_so_where_monitoring_is_missing(self):
        kept = recorder.AVAILABLE
        recorder.AVAILABLE = False
        try:
            with self.assertRaises(RecorderUnavailable) as caught:
                with record(int, "real"):
                    pass
            self.assertIn("recording is unavailable", str(caught.exception))
        finally:
            recorder.AVAILABLE = kept

    def test_arguments(self):
        with self.assertRaises(TypeError):
            with record("Order", "status"):
                pass
        with self.assertRaises(TypeError):
            with record(int, "not a name"):
                pass

    def test_imports_only_the_standard_library_and_the_parser(self):
        tree = ast.parse(Path(recorder.__file__).read_text(encoding="utf-8"))
        names = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names |= {alias.name for alias in node.names}
            elif isinstance(node, ast.ImportFrom):
                names.add(node.module)
        self.assertEqual(names - set(sys.stdlib_module_names) - {"__future__"}, {"spectracer.mermaid"})


@unittest.skipUnless(recorder.AVAILABLE, "sys.monitoring is missing on this Python: recording is unavailable")
class Recorded(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = _load()

    def tearDown(self):
        for tool in range(6):
            self.assertNotEqual(sys.monitoring.get_tool(tool), "spectracer.recorder")

    # -- what happened is recorded ------------------------------------------------------------

    def test_every_transition_of_the_scenario(self):
        m = self.m
        with record(m.Order, "status") as seen:
            m.scenario()
        self.assertIsInstance(seen, Recording)
        self.assertEqual(seen.subject, "Order.status")
        self.assertEqual(seen.evidence, "seen in a run")
        self.assertEqual(rows(seen), [("[*]", "NEW", "__init__", 2), ("NEW", "PAID", "pay", 1), ("PAID", "SHIPPED", "ship", 1),
                                      ("NEW", "CANCELLED", "cancel", 1), ("CANCELLED", "CANCELLED", "cancel", 1)])
        for row in seen:
            self.assertEqual(set(row), {"from", "to", "method", "count", "called_from", "written_in"})
            self.assertIsNone(row["called_from"])
            self.assertIsNone(row["written_in"])
        self.assertEqual(seen.unresolved, [])
        self.assertEqual(seen.unchanged, [])

    def test_counts(self):
        m = self.m
        with record(m.Blinker, "status") as seen:
            m.blink(m.Blinker(), 7)
        self.assertEqual(rows(seen), [("[*]", "NEW", "__init__", 1), ("NEW", "PAID", "tick", 4), ("PAID", "NEW", "tick", 3)])

    def test_a_write_of_the_same_value_is_a_self_transition_as_in_the_state_check(self):
        from spectracer.behaviour import state_machines
        machine = next(s for s in state_machines(FIXTURE) if s["class"].endswith(".Order"))
        self.assertIn(("CANCELLED", "CANCELLED", "cancel"), [(t["from"], t["to"], t["method"]) for t in machine["transitions"]])
        m = self.m
        order = m.Order()
        order.cancel()
        with record(m.Order, "status") as seen:
            order.cancel()
            order.cancel()
        self.assertEqual(rows(seen), [("CANCELLED", "CANCELLED", "cancel", 2)])

    def test_a_write_in_a_subclass_method(self):
        m = self.m
        with record(m.Order, "status") as seen:
            order = m.ExpressOrder()
            order.rush()
            order.cancel()
        self.assertEqual(rows(seen), [("[*]", "NEW", "__init__", 1), ("NEW", "SHIPPED", "rush", 1), ("SHIPPED", "CANCELLED", "cancel", 1)])

    def test_a_private_helper_keeps_both_names(self):
        m = self.m
        order = m.Order()
        with record(m.Order, "status") as seen:
            order.refund()
        self.assertEqual(seen, [{"from": "NEW", "to": "REFUNDED", "method": "_set", "count": 1, "called_from": "refund", "written_in": None}])

    def test_a_write_from_outside_the_class(self):
        m = self.m
        order = m.Order()
        with record(m.Order, "status") as seen:
            m.force(order, m.Status.PAID)
            order.status = m.Status.SHIPPED
        self.assertEqual(seen, [
            {"from": "NEW", "to": "PAID", "method": None, "count": 1, "called_from": None, "written_in": "force"},
            {"from": "PAID", "to": "SHIPPED", "method": None, "count": 1, "called_from": None,
             "written_in": "Recorded.test_a_write_from_outside_the_class"}])

    def test_a_write_to_another_object_of_the_class(self):
        m = self.m
        one, other = m.Order(), m.Order()
        one.pay()
        with record(m.Order, "status") as seen:
            one.copy_to(other)
        self.assertEqual(rows(seen), [("NEW", "PAID", "copy_to", 1)])

    def test_owners_reached_through_fields_and_indexes(self):
        m = self.m
        desk = m.Desk()
        with record(m.Order, "status") as seen:
            desk.close()
        self.assertEqual(rows(seen, "from", "to", "method", "written_in", "count"),
                         [("NEW", "CANCELLED", None, "Desk.close", 1), ("NEW", "PAID", None, "Desk.close", 2),
                          ("PAID", "SHIPPED", None, "Desk.close", 1)])
        self.assertEqual(seen.unresolved, [])

    def test_an_owner_that_cannot_be_read_is_listed_and_not_guessed(self):
        m = self.m
        desk = m.Desk()
        with record(m.Order, "status") as seen:
            desk.through_a_call()
        self.assertEqual(seen, [])
        self.assertEqual(len(seen.unresolved), 1)
        entry = seen.unresolved[0]
        self.assertEqual((Path(entry["file"]).name, entry["written_in"], entry["count"]), ("machines.py", "Desk.through_a_call", 1))
        self.assertIn("Call", entry["why"])
        self.assertIs(desk.order.status, m.Status.PAID)           # the program itself ran as usual

    def test_a_generator_method(self):
        m = self.m
        order = m.Order()
        with record(m.Order, "status") as seen:
            for _ in order.steps():
                pass
        self.assertEqual(rows(seen), [("NEW", "PAID", "steps", 1), ("PAID", "SHIPPED", "steps", 1)])

    def test_string_states_and_a_class_level_default(self):
        m = self.m
        with record(m.Download, "status") as seen:
            download = m.Download()
            download.start()
            download.done()
        self.assertEqual(rows(seen), [("idle", "running", "start", 1), ("running", "done", "done", 1)])

    def test_slots(self):
        m = self.m
        with record(m.Slotted, "phase") as seen:
            m.Slotted().go()
        self.assertEqual(rows(seen), [("[*]", "NEW", "__init__", 1), ("NEW", "ACTIVE", "go", 1)])

    def test_code_without_source_a_dataclass_init(self):
        m = self.m
        with record(m.Parcel, "status") as seen:
            m.Parcel().send()
            m.Parcel(m.Status.PAID)
        self.assertEqual(rows(seen), [("NEW", "NEW", "__init__", 1), ("NEW", "SHIPPED", "send", 1), ("NEW", "PAID", "__init__", 1)])

    # -- a property ---------------------------------------------------------------------------

    def test_a_write_through_a_property_setter_recorded_under_the_attribute(self):
        m = self.m
        with record(m.Gate, "_stage") as seen:
            gate = m.Gate()
            gate.lift()
            gate.drop()
            gate.stage = m.Stage.NEW
        self.assertEqual(rows(seen, "from", "to", "method", "called_from", "count"),
                         [("[*]", "NEW", "__init__", None, 1), ("NEW", "ACTIVE", "stage", "lift", 1),
                          ("ACTIVE", "DONE", "stage", "drop", 1), ("DONE", "NEW", "stage", None, 1)])

    def test_a_write_through_a_property_setter_recorded_under_the_property(self):
        m = self.m
        with record(m.Gate, "stage") as seen:
            gate = m.Gate()
            gate.lift()
            gate.drop()
        self.assertEqual(rows(seen), [("NEW", "ACTIVE", "lift", 1), ("ACTIVE", "DONE", "drop", 1)])
        self.assertEqual(seen.unchanged, [])

    def test_a_setter_that_keeps_the_old_value_gives_no_transition(self):
        m = self.m
        picky = m.Picky()
        with record(m.Picky, "stage") as seen:
            picky.finish()
        self.assertEqual(seen, [])
        self.assertEqual(seen.unchanged, [{"value": "NEW", "method": "finish", "called_from": None, "written_in": None, "count": 1}])

    def test_a_setter_that_raises(self):
        m = self.m
        picky = m.Picky()
        with record(m.Picky, "stage") as seen:
            with self.assertRaises(ValueError):
                picky.clear()                    # raises before storing: nothing happened
            with self.assertRaises(ValueError):
                picky.late()                     # stores ACTIVE, then raises: that change happened
        self.assertEqual(rows(seen), [("NEW", "ACTIVE", "late", 1)])
        self.assertEqual(seen.unchanged, [])

    # -- what did not happen is not recorded -----------------------------------------------------

    def test_nothing_happens_nothing_recorded(self):
        m = self.m
        order = m.Order()
        order.pay()
        with record(m.Order, "status") as seen:
            _ = order.status
            with self.assertRaises(ValueError):
                order.pay()                      # refused before the write
            getattr(order, "status")
        self.assertEqual(seen, [])
        self.assertEqual(seen.unresolved, [])

    def test_another_class_with_the_same_field_name(self):
        m = self.m
        with record(m.Order, "status") as seen:
            m.Lamp().switch()
        self.assertEqual(seen, [])
        self.assertEqual(seen.unresolved, [])

    def test_a_store_that_raises_is_not_a_self_transition(self):
        m = self.m
        strict = m.Strict()
        with record(m.Strict, "status") as seen:
            strict.feed(["bad", None, "bad", None, None])
            with self.assertRaises(ValueError):
                strict.feed_once("bad")
        self.assertEqual(seen, [])
        with record(m.Strict, "status") as seen:
            strict.feed(["bad", None, "busy", "bad", "busy", None])
            with self.assertRaises(ValueError):
                strict.feed_once("bad")
            strict.feed_once("idle")
        self.assertEqual(rows(seen), [("idle", "busy", "feed", 1), ("busy", "busy", "feed", 1), ("busy", "idle", "feed_once", 1)])

    def test_writes_before_and_after_the_block_are_not_recorded(self):
        m = self.m
        order = m.Order()
        with record(m.Order, "status") as seen:
            pass
        order.pay()
        self.assertEqual(seen, [])
        with record(m.Order, "status") as again:            # a second recording starts clean and still sees events
            order.ship()
        self.assertEqual(rows(again), [("PAID", "SHIPPED", "ship", 1)])
        self.assertEqual(seen, [])

    # -- stopping -----------------------------------------------------------------------------

    def test_an_exception_in_the_recorded_code(self):
        m = self.m
        order = m.Order()
        before = [sys.monitoring.get_tool(tool) for tool in range(6)]
        with self.assertRaises(RuntimeError):
            with record(m.Order, "status") as seen:
                order.pay_then_fail()
        self.assertEqual(rows(seen), [("NEW", "PAID", "pay_then_fail", 1)])
        self.assertEqual([sys.monitoring.get_tool(tool) for tool in range(6)], before)
        self.assert_nothing_left(m)

    def assert_nothing_left(self, m):
        """Take each tool id the recorder could have used and look: no event is on, anywhere."""
        mon = sys.monitoring
        for tool in (3, 4):
            self.assertIsNone(mon.get_tool(tool))
            mon.use_tool_id(tool, "test")
            try:
                self.assertEqual(mon.get_events(tool), 0)
                for func in (m.Order.pay, m.Order.pay_then_fail, m.Order.__init__, m.force):
                    self.assertEqual(mon.get_local_events(tool, func.__code__), 0)
            finally:
                mon.free_tool_id(tool)

    def test_nothing_is_left_after_a_normal_end(self):
        m = self.m
        with record(m.Order, "status"):
            m.scenario()
            m.force(m.Order(), m.Status.PAID)
        self.assert_nothing_left(m)
        order = m.Order()
        order.pay()                                  # runs unwatched
        self.assertIs(order.status, m.Status.PAID)

    def test_two_recordings_at_once(self):
        m = self.m
        with record(m.Order, "status") as orders, record(m.Gate, "_stage") as gates:
            m.Order().pay()
            m.Gate().lift()
        self.assertEqual(rows(orders), [("[*]", "NEW", "__init__", 1), ("NEW", "PAID", "pay", 1)])
        self.assertEqual(rows(gates), [("[*]", "NEW", "__init__", 1), ("NEW", "ACTIVE", "stage", 1)])

    def test_beside_another_monitoring_tool(self):
        m = self.m
        mon = sys.monitoring
        mon.use_tool_id(1, "test")
        try:
            mon.register_callback(1, mon.events.PY_START, lambda code, offset: None)
            mon.set_events(1, mon.events.PY_START)
            with record(m.Order, "status") as seen:
                m.Order().pay()
            self.assertEqual(mon.get_events(1), mon.events.PY_START)       # the other tool is left as it was
        finally:
            mon.set_events(1, 0)
            mon.register_callback(1, mon.events.PY_START, None)
            mon.free_tool_id(1)
        self.assertEqual(rows(seen), [("[*]", "NEW", "__init__", 1), ("NEW", "PAID", "pay", 1)])

    # -- the comparison and the wording -----------------------------------------------------------

    def recording(self):
        m = self.m
        with record(m.Order, "status") as seen:
            first = m.scenario()
            first.refund()
            m.Desk().through_a_call()
        return seen

    def test_compare_lists_three_groups(self):
        result = compare(DIAGRAM, self.recording())
        self.assertEqual((result["subject"], result["recorded"]), ("Order.status", "Order.status"))
        self.assertEqual(result["drawn_seen"], [
            {"from": "[*]", "to": "NEW", "drawn_methods": [], "seen_methods": ["__init__"], "drawn_method_seen": None,
             "count": 6, "evidence": "seen in a run"},
            {"from": "NEW", "to": "PAID", "drawn_methods": ["pay"], "seen_methods": ["pay"], "drawn_method_seen": True,
             "count": 1, "evidence": "seen in a run"},
            {"from": "PAID", "to": "SHIPPED", "drawn_methods": ["dispatch"], "seen_methods": ["ship"], "drawn_method_seen": False,
             "count": 1, "evidence": "seen in a run"},
            {"from": "SHIPPED", "to": "REFUNDED", "drawn_methods": ["refund"], "seen_methods": ["_set", "refund"],
             "drawn_method_seen": True, "count": 1, "evidence": "seen in a run"}])
        self.assertEqual(result["drawn_not_seen"], [{"from": "PAID", "to": "CANCELLED", "drawn_methods": ["cancel"], "evidence": "not seen"}])
        self.assertEqual(result["seen_not_drawn"], [
            {"from": "NEW", "to": "CANCELLED", "seen_methods": ["cancel"], "count": 1, "evidence": "seen in a run"},
            {"from": "CANCELLED", "to": "CANCELLED", "seen_methods": ["cancel"], "count": 1, "evidence": "seen in a run"}])
        self.assertEqual(result["not_compared"], [{"from": "REFUNDED", "to": "[*]", "why": "an end state is not a write of the field"}])
        self.assertEqual(result["notes"], ["1 store(s) to an object the recorder could not read; they are in no group"])
        self.assertEqual(set(result), {"subject", "recorded", "drawn_seen", "drawn_not_seen", "seen_not_drawn", "not_compared", "notes"})

    def test_compare_with_nothing_seen_and_with_a_plain_list(self):
        result = compare(DIAGRAM, [])
        self.assertEqual(result["drawn_seen"], [])
        self.assertEqual(len(result["drawn_not_seen"]), 5)
        self.assertEqual({row["evidence"] for row in result["drawn_not_seen"]}, {"not seen"})
        self.assertIsNone(result["recorded"])
        result = compare(DIAGRAM, [{"from": "NEW", "to": "PAID", "method": None, "count": 2}])
        self.assertEqual(result["drawn_seen"][0]["seen_methods"], ["(outside the class)"])
        self.assertIs(result["drawn_seen"][0]["drawn_method_seen"], False)

    def test_compare_notes_a_recording_of_something_else(self):
        m = self.m
        with record(m.Gate, "_stage") as seen:
            m.Gate().lift()
        result = compare(DIAGRAM, seen)
        self.assertIn("the diagram is titled Order.status; the recording is of Gate._stage", result["notes"])

    def test_compare_takes_only_a_state_diagram(self):
        with self.assertRaises(ValueError):
            compare("classDiagram\n    class Order\n", [])

    def test_wording(self):
        m = self.m
        seen = self.recording()
        with record(m.Picky, "stage") as picky:
            m.Picky().finish()
        texts = [describe(seen), render(compare(DIAGRAM, seen)), json.dumps(compare(DIAGRAM, seen)), json.dumps(seen),
                 json.dumps(seen.unresolved), describe(picky), json.dumps(picky.unchanged), render(compare(DIAGRAM, [])),
                 render(compare(DIAGRAM, picky)), seen.evidence, describe([])]
        for text in texts:
            for word in FORBIDDEN:
                self.assertNotIn(word, text.lower())
        self.assertIn("seen in a run", describe(seen))
        shown = render(compare(DIAGRAM, seen))
        self.assertIn("NEW --> PAID: seen in a run", shown)
        self.assertIn("PAID --> CANCELLED: not seen", shown)
        self.assertNotIn("PAID --> CANCELLED: seen", shown)
        result = compare(DIAGRAM, seen)
        self.assertEqual({row["evidence"] for row in result["drawn_seen"] + result["seen_not_drawn"]}, {"seen in a run"})
        self.assertEqual({row["evidence"] for row in result["drawn_not_seen"]}, {"not seen"})

    def test_the_recorder_does_not_change_what_the_program_does(self):
        m = self.m
        plain = m.scenario()
        with record(m.Order, "status"):
            watched = m.scenario()
        self.assertIs(plain.status, watched.status)

    def test_a_loop_under_the_recorder_counts_every_pass(self):
        """The overhead figures themselves come from tests/fixtures/recorded/overhead.py (no pass mark)."""
        m = self.m
        blinker = m.Blinker()
        with record(m.Blinker, "status") as seen:
            m.blink(blinker, 2000)
        self.assertEqual(sum(row["count"] for row in seen), 2000)
        self.assertEqual(blinker.ticks, 2000)


if __name__ == "__main__":
    unittest.main()
