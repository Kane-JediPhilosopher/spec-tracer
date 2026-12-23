"""Run 19: Enum members bound by one-line unpacking, and members reached through the object or class.
Every expectation below was written by hand from reading tests/fixtures/enums/."""
import os
import unittest
from pathlib import Path
from unittest import mock

from spectracer.behaviour import state_machines
from spectracer.check import SubjectNotFound, check

HERE = Path(__file__).parent
FIXTURES = HERE / "fixtures"
ENUMS = FIXTURES / "enums"
OLDER = [FIXTURES / name for name in ("shop", "flows", "nested_state", "outcomes", "values")]
REAL = HERE.parent / ".external" / "survey" / "projects"


def setUpModule():
    """These tests describe the default; a switch left set in the shell must not change them."""
    global _environment
    _environment = mock.patch.dict(os.environ)
    _environment.start()
    os.environ.pop("SPECTRACER_STATE_VALUES", None)
    os.environ.pop("SPECTRACER_STATE_ENUMS", None)


def tearDownModule():
    _environment.stop()


def machine(cls, enums=None):
    found = [m for m in state_machines(ENUMS, enums=enums) if m["class"].endswith("." + cls)]
    assert len(found) == 1, found
    return found[0]


def moves(m):
    return {(t["from"], t["to"], t["method"]) for t in m["transitions"]}


def unknowns(m):
    return {(u["kind"], u["method"], u["line"]) for u in m["unknown"]}


def diagram(name):
    return (FIXTURES / f"enums.{name}.mmd").read_text(encoding="utf-8")


# class -> (field, Enum, states in order, initial, transitions, diagram file, one false transition)
EXPECTED = {
    # members bound by unpacking
    "Lamp": ("mode", "enums.unpacked.Mode", ["OFF", "DIM", "BRIGHT"], ["OFF"], {          # A, B, C = range(3)
        ("OFF", "DIM", "up"), ("DIM", "BRIGHT", "up"),
        ("OFF", "OFF", "off"), ("DIM", "OFF", "off"), ("BRIGHT", "OFF", "off"),
    }, "lamp-mode", "BRIGHT --> DIM"),
    "Door": ("gate", "enums.unpacked.Gate", ["SHUT", "AJAR"], ["SHUT"], {                 # A, B = 1, 2
        ("SHUT", "AJAR", "open"), ("AJAR", "SHUT", "close"),
    }, "door-gate", "SHUT --> SHUT"),
    "Paper": ("phase", "enums.unpacked.Phase", ["DRAFT", "REVIEW", "FINAL"], ["DRAFT"], {  # (A, B, C) = range(1, 4)
        ("DRAFT", "REVIEW", "submit"), ("REVIEW", "FINAL", "accept"), ("REVIEW", "DRAFT", "revise"),
    }, "paper-phase", "DRAFT --> FINAL"),
    "Seat": ("slot", "enums.unpacked.Slot", ["FREE", "HELD", "TAKEN"], ["FREE"], {         # [A, B] = "fh", then C = "t"
        ("FREE", "HELD", "hold"), ("HELD", "TAKEN", "take"),
        ("FREE", "FREE", "release"), ("HELD", "FREE", "release"), ("TAKEN", "FREE", "release"),
    }, "seat-slot", "FREE --> TAKEN"),
    "Plan": ("tier", "enums.unpacked.Tier", ["BASIC", "PLUS", "EXTRAS"], ["BASIC"], {      # A, B, *C = range(4)
        ("BASIC", "PLUS", "upgrade"), ("PLUS", "EXTRAS", "upgrade"),
        ("PLUS", "BASIC", "cancel"), ("EXTRAS", "BASIC", "cancel"),
    }, "plan-tier", "BASIC --> EXTRAS"),
    # members reached through the object or the class
    "Pool": ("status", "enums.reached.Pool.Status", ["IDLE", "STARTED", "STOPPED"], ["IDLE"], {       # self.Status.X, nested Enum
        ("IDLE", "STARTED", "start"), ("STARTED", "STARTED", "start"),      # == STOPPED raises
        ("STARTED", "STOPPED", "stop"),                                     # != STARTED returns
    }, "pool-status", "STOPPED --> STARTED"),
    "Scheduler": ("_status", "enums.reached.JobStatus", ["QUEUED", "RUNNING", "DONE"], ["QUEUED"], {   # self.Status.X, Status = JobStatus
        ("QUEUED", "RUNNING", "run"), ("RUNNING", "DONE", "finish"), ("DONE", "QUEUED", "requeue"),
    }, "scheduler-status", "QUEUED --> DONE"),
    "Printer": ("status", "enums.reached.Printer.Status", ["READY", "PRINTING", "JAMMED"], ["READY"], {  # type(self).Status.X, self.__class__.Status.X
        ("READY", "PRINTING", "print_"), ("PRINTING", "READY", "done"),
        ("READY", "JAMMED", "jam"), ("PRINTING", "JAMMED", "jam"), ("JAMMED", "JAMMED", "jam"),
        ("JAMMED", "READY", "clear"),
    }, "printer-status", "PRINTING --> PRINTING"),
    "Sensor": ("status", "enums.reached.Sensor.Status", ["COLD", "WARM"], ["COLD"], {      # cls.Status.X, cls = type(self)
        ("COLD", "WARM", "heat"), ("COLD", "COLD", "cool"), ("WARM", "COLD", "cool"),
    }, "sensor-status", "WARM --> WARM"),
    "Radio": ("power", "enums.reached.Device.Power", ["OFF", "ON", "SLEEP"], ["OFF"], {    # Owner.Power.X and self.Power.X, Power from an ancestor
        ("OFF", "ON", "switch_on"), ("ON", "SLEEP", "sleep"),
        ("OFF", "OFF", "switch_off"), ("ON", "OFF", "switch_off"), ("SLEEP", "OFF", "switch_off"),
    }, "radio-power", "OFF --> SLEEP"),
    "Ticket": ("status", "enums.reached.Ticket.Status", ["NEW", "CLOSED"], ["NEW"], {      # class-body default Status.X
        ("NEW", "CLOSED", "close"),
    }, "ticket-status", "CLOSED --> NEW"),
}
TRAPS = {("Brush", "colour"), ("Swap", "colour"), ("Shape", "fill"), ("Crossing", "signal"), ("Clock", "beat"), ("Dial", "notch")}


class Forms(unittest.TestCase):
    def test_states_initial_and_transitions_equal_the_hand_lists(self):
        for cls, (field, enum, states, initial, transitions, _, _) in EXPECTED.items():
            with self.subTest(cls=cls):
                m = machine(cls)
                self.assertEqual((m["field"], m["enum"], m["states"], m["initial"]), (field, enum, states, initial))
                self.assertEqual(moves(m), transitions)
                self.assertEqual(m["unknown"], [])

    def test_exactly_these_classes_have_state_fields(self):
        got = {(m["class"].split(".")[-1], m["field"]) for m in state_machines(ENUMS)}
        self.assertEqual(got, {(cls, e[0]) for cls, e in EXPECTED.items()} | TRAPS)


class Diagrams(unittest.TestCase):
    def test_matching_diagram_conforms(self):
        for cls, (_, _, states, _, _, name, _) in EXPECTED.items():
            with self.subTest(cls=cls):
                r = check(diagram(name), ENUMS)
                self.assertTrue(r["conforms"], r)
                self.assertEqual(r["decided_by"], "lean")
                self.assertEqual(r["hallucinations"], {"states": [], "transitions": [], "labels": []})
                self.assertEqual(r["omissions"]["transitions"], [])
                self.assertEqual(r["cannot_confirm"]["transitions"], [])
                self.assertEqual((r["coverage"]["drawn"], r["coverage"]["total"]), (len(states), len(states)))

    def test_one_false_transition_fails(self):
        for cls, (_, _, _, _, transitions, name, false) in EXPECTED.items():
            with self.subTest(cls=cls):
                a, b = false.split(" --> ")
                self.assertNotIn((a, b), {t[:2] for t in transitions})       # the planted arrow really is false
                r = check(diagram(name) + "    " + false + "\n", ENUMS)
                self.assertFalse(r["conforms"])
                self.assertEqual(r["hallucinations"]["transitions"], [[a, b]])

    def test_removed_transition_is_an_omission(self):
        r = check(diagram("pool-status").replace("    STARTED --> STOPPED : stop\n", "    STOPPED\n"), ENUMS)
        self.assertFalse(r["conforms"])
        self.assertEqual(r["omissions"]["transitions"], [{"edge": ["STARTED", "STOPPED"], "at": "enums/reached.py:28", "by": ["stop"]}])


class NoOverReach(unittest.TestCase):
    def test_unpacking_in_a_class_that_is_not_an_enum_creates_no_states(self):
        for m in state_machines(ENUMS):
            self.assertNotEqual(m["class"].split(".")[-1], "Tank")
            self.assertNotEqual(m["field"], "level")
            self.assertNotIn("Levels", str(m["enum"]))
            self.assertFalse({"LOW", "MID", "HIGH"} & set(m["states"]))

    def test_self_x_y_where_x_is_not_an_enum_is_an_unknown_write_not_a_state(self):
        m = machine("Brush")
        self.assertEqual((m["enum"], m["states"], m["initial"]), ("enums.traps.Colour", ["RED", "BLUE"], ["RED"]))
        self.assertEqual(moves(m), {("RED", "BLUE", "dip"), ("BLUE", "BLUE", "dip")})
        # an instance attribute, a class-level name bound to a class that is not an Enum, a name bound nowhere
        self.assertEqual(unknowns(m), {("write", "borrow", 44), ("write", "reset", 47), ("write", "guess", 50)})

    def test_name_also_assigned_on_the_object_is_not_read(self):
        m = machine("Swap")
        self.assertEqual((m["states"], m["initial"], moves(m)), (["RED", "BLUE"], ["RED"], set()))
        self.assertEqual(unknowns(m), {("write", "paint", 64)})

    def test_name_bound_again_in_a_subclass_is_not_read(self):
        m = machine("Shape")
        self.assertEqual((m["enum"], m["states"], m["initial"]), ("enums.traps.Shape.Fill", ["EMPTY", "SOLID"], ["EMPTY"]))
        self.assertEqual(moves(m), {("EMPTY", "EMPTY", "wipe"), ("SOLID", "EMPTY", "wipe")})
        self.assertEqual(unknowns(m), {("write", "paint", 78)})

    def test_member_bound_by_an_expression_that_cannot_be_read_is_unknown_not_guessed(self):
        m = machine("Crossing")
        self.assertEqual((m["states"], m["initial"]), (["STOP"], ["STOP"]))          # GO and WAIT are not states
        self.assertEqual(moves(m), {("STOP", "STOP", "halt")})
        self.assertEqual(unknowns(m), {("enum-member", None, 96), ("write", "release", 106)})
        self.assertEqual([u["text"] for u in m["unknown"] if u["kind"] == "enum-member"], ["GO, WAIT = _codes()"])

    def test_enum_with_no_readable_member_gives_a_field_with_no_states_and_every_write_unknown(self):
        m = machine("Clock")
        self.assertEqual((m["enum"], m["states"], m["initial"], m["transitions"]), ("enums.traps.Beat", [], [], []))
        self.assertEqual(unknowns(m), {("enum-member", None, 113), ("write", "__init__", 120), ("write", "swing", 123),
                                       ("initial", "__init__", 116)})

    def test_other_unpackings_that_are_not_read(self):
        # range() of an expression, a nested target, a starred value
        m = machine("Dial")
        self.assertEqual((m["states"], m["initial"]), (["ZERO"], ["ZERO"]))
        self.assertEqual(moves(m), {("ZERO", "ZERO", "back")})                       # the test against FIVE narrows nothing
        self.assertEqual(unknowns(m), {("enum-member", None, 132), ("enum-member", None, 133), ("enum-member", None, 134),
                                       ("write", "turn", 144)})

    def test_names_that_were_not_read_are_kept_apart_and_reach_the_check(self):
        self.assertEqual(machine("Crossing")["unread_members"], ["GO", "WAIT"])
        self.assertEqual(machine("Dial")["unread_members"], ["ONE", "TWO", "THREE", "FOUR", "FIVE", "SIX", "SEVEN"])
        self.assertNotIn("unread_members", machine("Lamp"))
        text = "---\ntitle: Crossing.signal\n---\nstateDiagram-v2\n    [*] --> STOP\n    STOP --> STOP : halt\n"
        r = check(text, ENUMS)
        self.assertTrue(r["conforms"], r)
        self.assertEqual({u["kind"] for u in r["unknown"]}, {"enum-member", "write"})


class Switch(unittest.TestCase):
    def fields(self, **kw):
        return {(m["class"].split(".")[-1], m["field"]) for m in state_machines(ENUMS, **kw)}

    def test_plain_reads_enums_as_run_18_did(self):
        # by hand: only a member on its own line, written as Enum.MEMBER or Owner.Nested.MEMBER, is read
        self.assertEqual(self.fields(enums="plain"), {("Seat", "slot"), ("Radio", "power"), ("Brush", "colour"), ("Swap", "colour"),
                                                      ("Shape", "fill"), ("Crossing", "signal"), ("Dial", "notch")})
        seat = machine("Seat", "plain")
        self.assertEqual(seat["states"], ["TAKEN"])
        self.assertEqual({(u["kind"], u["line"]) for u in seat["unknown"]}, {("write", 78), ("write", 82), ("write", 89)})
        radio = machine("Radio", "plain")
        self.assertEqual(moves(radio), {("OFF", "OFF", "switch_off"), ("ON", "OFF", "switch_off"), ("SLEEP", "OFF", "switch_off")})
        self.assertEqual({(u["kind"], u["line"]) for u in radio["unknown"]}, {("write", 114), ("write", 118), ("write", 122)})
        self.assertEqual(unknowns(machine("Crossing", "plain")), {("write", "release", 106)})      # no "enum-member" entry

    def test_environment_variable_and_argument(self):
        with mock.patch.dict(os.environ, {"SPECTRACER_STATE_ENUMS": "plain"}):
            self.assertEqual(state_machines(ENUMS), state_machines(ENUMS, enums="plain"))
            self.assertEqual(len(state_machines(ENUMS, enums="full")), 17)       # the argument wins over the environment
            with self.assertRaises(SubjectNotFound):
                check(diagram("pool-status"), ENUMS)
        with mock.patch.dict(os.environ, {"SPECTRACER_STATE_ENUMS": "full"}):
            self.assertEqual(len(state_machines(ENUMS)), 17)
        self.assertEqual(state_machines(ENUMS), state_machines(ENUMS, enums="full"))       # the default
        self.assertEqual(len(state_machines(ENUMS, enums="plain")), 7)

    def test_unknown_setting_is_refused(self):
        with self.assertRaises(ValueError):
            state_machines(ENUMS, enums="everything")
        with mock.patch.dict(os.environ, {"SPECTRACER_STATE_ENUMS": "all"}):
            with self.assertRaises(ValueError):
                state_machines(ENUMS)

    def test_no_effect_under_the_enum_only_values_switch(self):
        self.assertEqual(state_machines(ENUMS, "enum", "full"), state_machines(ENUMS, "enum", "plain"))
        with mock.patch.dict(os.environ, {"SPECTRACER_STATE_VALUES": "enum"}):
            self.assertEqual(state_machines(ENUMS), state_machines(ENUMS, "enum", "plain"))

    def test_older_fixtures_give_the_same_result_either_way(self):
        for package in OLDER:
            with self.subTest(package=package.name):
                self.assertEqual(state_machines(package, enums="full"), state_machines(package, enums="plain"))


WEBSOCKETS = REAL / "websockets" / "websockets-17.4" / "src" / "websockets"
RQ = REAL / "rq" / "rq-3.1" / "rq"


@unittest.skipUnless(WEBSOCKETS.exists() and RQ.exists(), "websockets and rq are not fetched")
class RealCode(unittest.TestCase):
    """The fields the Run 19 bar named before the run. Source is read, never imported."""

    def fields(self, package, **kw):
        return {(m["class"], m["field"]) for m in state_machines(package, **kw)}

    def test_websockets_state_fields_are_found(self):
        self.assertEqual(self.fields(WEBSOCKETS, enums="plain"), set())
        found = self.fields(WEBSOCKETS)
        self.assertIn(("websockets.protocol.Protocol", "state"), found)
        self.assertIn(("websockets.legacy.protocol.WebSocketCommonProtocol", "state"), found)

    def test_rq_state_fields_are_found(self):
        new = self.fields(RQ) - self.fields(RQ, enums="plain")
        self.assertEqual(new, {("rq.scheduler.RQScheduler", "_status"), ("rq.worker_pool.WorkerPool", "status")})


if __name__ == "__main__":
    unittest.main()
