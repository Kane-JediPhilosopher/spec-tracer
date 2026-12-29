"""Run 25: a safety net for state changes the tool cannot vouch for. Where a state change rests on logic the
tool does not follow (an odd setter, a __setattr__ override, a path an argument can switch off), the state
machine says so in an unknown entry of a new kind, and the check answers "cannot confirm", never "confirmed".
The expectations below were written by hand from reading tests/fixtures/unvouched/machines.py, where a
comment marks each transition that cannot happen."""
import json
import os
import unittest
from pathlib import Path
from unittest import mock

from spectracer.behaviour import START, state_machines
from spectracer.check import check
from spectracer.report import render

HERE = Path(__file__).parent
FIXTURES = HERE / "fixtures"
NET = FIXTURES / "unvouched"
REAL = HERE.parent / ".external" / "survey" / "projects"
RQ = REAL / "rq" / "rq-3.1" / "rq"
WEBSOCKETS = REAL / "websockets" / "websockets-17.4" / "src" / "websockets"
FIRST_DRAFT = FIXTURES / "real" / "websockets.protocol-state.first-draft.mmd"
SWITCHES = ("SPECTRACER_STATE_VALUES", "SPECTRACER_STATE_ENUMS", "SPECTRACER_STATE_PROPERTIES", "SPECTRACER_STATE_CANNOT_CONFIRM",
            "SPECTRACER_STATE_SAFETY_NET")
NEW_KINDS = {"setter-not-read", "setattr-override", "argument-switched"}
NONE = {"states": [], "transitions": [], "labels": []}


def setUpModule():
    """These tests describe the default; a switch left set in the shell must not change them."""
    global _environment
    _environment = mock.patch.dict(os.environ)
    _environment.start()
    for name in SWITCHES:
        os.environ.pop(name, None)


def tearDownModule():
    _environment.stop()


def machine(cls, field, package=NET, **kw):
    found = [m for m in state_machines(package, **kw) if m["class"].endswith("." + cls) and m["field"] == field]
    assert len(found) == 1, found
    return found[0]


def triples(m, key="transitions"):
    return {(t["from"], t["to"], t["method"]) for t in m.get(key, [])}


def drawn(subject, *lines):
    return f"---\ntitle: {subject}\n---\nstateDiagram-v2\n" + "".join(f"    {line}\n" for line in lines)


class OddSetters(unittest.TestCase):
    """Fault 1. Each class makes a write "self.x = Mode.C" that never puts the object in C."""

    CASES = (("CallForm", "mode", "odd", "setter-not-read", "A --> C : odd"),
             ("Refuser", "level", "odd", "setter-not-read", "A --> C : odd"),
             ("Latch", "z", "odd", "setattr-override", "B --> C : odd"),
             ("Car", "gear", "jam", "setter-not-read", "B --> C : jam"))

    def test_before_the_net_the_false_transition_was_a_plain_fact(self):
        for cls, field, method, _, _ in self.CASES:
            with self.subTest(cls=cls):
                old = machine(cls, field, safety_net="off")
                self.assertIn(("A", "C", method), triples(old))
                self.assertFalse(NEW_KINDS & {u["kind"] for u in old["unknown"]})
                self.assertNotIn("unvouched", old)

    def test_the_write_is_an_unknown_entry_that_names_the_reason_and_gives_no_transition(self):
        for cls, field, method, kind, _ in self.CASES:
            with self.subTest(cls=cls):
                m = machine(cls, field)
                self.assertEqual(m["transitions"], [])
                entries = [u for u in m["unknown"] if u["kind"] == kind and u["method"] == method]
                self.assertEqual(len(entries), 1, m["unknown"])
                self.assertIn(f"self.{field} = Mode.C", entries[0]["text"])
                self.assertIn("unvouched/machines.py:", entries[0]["because"])

    def test_the_reasons(self):
        self.assertIn("mode is bound in the body of unvouched.machines.CallForm (unvouched/machines.py:32) by a def or by a call",
                      machine("CallForm", "mode")["unknown"][-1]["because"])
        self.assertIn("level is bound in the body of unvouched.machines.Refuser", machine("Refuser", "level")["unknown"][-1]["because"])
        self.assertIn("unvouched.machines.Latch defines __setattr__ (unvouched/machines.py:70)", machine("Latch", "z")["unknown"][-1]["because"])
        self.assertIn("gear is bound in the body of unvouched.machines.GearBase", machine("Car", "gear")["unknown"][-1]["because"])   # in the base class

    def test_a_setattr_override_covers_every_write_also_in_a_subclass_and_in_init(self):
        self.assertEqual({(u["kind"], u["method"]) for u in machine("Latch", "z")["unknown"]},
                         {("initial", "__init__"), ("setattr-override", "__init__"), ("setattr-override", "go"), ("setattr-override", "odd")})
        self.assertEqual(machine("Latch", "z")["initial"], [])
        child = machine("ChildLatch", "k")
        self.assertEqual(child["transitions"], [])
        self.assertEqual({(u["kind"], u["method"]) for u in child["unknown"]},
                         {("initial", None), ("setattr-override", "flip"), ("setattr-override", "back")})

    def test_the_drawn_false_transition_is_cannot_confirm_not_confirmed(self):
        for cls, field, method, kind, line in self.CASES:
            with self.subTest(cls=cls):
                arrow = line.split(" : ")[0]
                r = check(drawn(f"{cls}.{field}", line), NET)
                self.assertEqual(r["decided_by"], "lean")
                self.assertEqual(r["outcomes"], {"confirmed": 0, "not_found": 0, "cannot_confirm": 1})
                self.assertEqual(r["label_outcomes"], {"confirmed": 0, "not_found": 0, "cannot_confirm": 1})
                self.assertEqual(r["cannot_confirm"], {"transitions": [arrow.split(" --> ")], "labels": [[arrow, method]]})
                self.assertEqual(r["hallucinations"], NONE)
                self.assertTrue(any(u["kind"] == kind and "because" in u for u in r["unknown"]))
                self.assertTrue(any(reason.startswith(kind) for reason in r["cannot_confirm_because"]["transitions"][arrow.split(" --> ")[0]]))

    def test_with_the_switch_off_the_same_drawing_is_confirmed_as_before(self):
        for cls, field, method, _, line in self.CASES:
            with self.subTest(cls=cls):
                r = check(drawn(f"{cls}.{field}", line), NET, state_safety_net="off")
                self.assertEqual(r["outcomes"], {"confirmed": 1, "not_found": 0, "cannot_confirm": 0})
                self.assertEqual(r["label_outcomes"], {"confirmed": 1, "not_found": 0, "cannot_confirm": 0})
                self.assertNotIn("state_safety_net", r)

    def test_a_label_for_another_method_is_still_an_error(self):
        r = check(drawn("CallForm.mode", "A --> C : go"), NET)       # go writes another name; no unknown entry is about go
        self.assertEqual(r["hallucinations"]["labels"], [["A --> C", "go"]])
        self.assertFalse(r["conforms"])

    @mock.patch.dict(os.environ, {"SPECTRACER_STATE_LABEL_DOUBT": "any"})      # Run 30: pinned to the label rule of before; counterpart in test_small_fixes.py (TheFactsUnderTheNarrowRule)
    def test_plain_defaults_and_storing_properties_are_not_odd(self):
        for cls, field in (("Plain", "mode"), ("Stored", "stage"), ("CallForm", "_mode")):
            with self.subTest(cls=cls):
                self.assertEqual(json.dumps(machine(cls, field)), json.dumps(machine(cls, field, safety_net="off")))
        self.assertEqual(machine("Plain", "mode")["unknown"], [])
        self.assertEqual(len(machine("Stored", "stage")["transitions"]), 6)


class ArgumentSwitched(unittest.TestCase):
    """Fault 2. A transition recorded while following a call, on a path a parameter of the callee decides."""

    def test_the_shape_seen_in_rq(self):
        m = machine("Sched", "status")
        self.assertEqual(triples(m, "unvouched"), {("STOPPED", "STARTED", "work"), ("STARTED", "STARTED", "work")})
        self.assertEqual({u["kind"] for u in m["unvouched"]}, {"argument-switched"})
        self.assertEqual(triples(m), triples(machine("Sched", "status", safety_net="off")))          # still listed, as before
        entry, = [u for u in m["unknown"] if u["kind"] == "argument-switched"]
        self.assertEqual((entry["method"], entry["text"]), ("work", "self.status = Status.STARTED"))
        self.assertIn("self.acquire(...)", entry["because"])
        self.assertIn("'auto_start'", entry["because"])
        self.assertIn("the call fixes that parameter (not passed, or passed as a literal)", entry["because"])
        # the same pair made for sure by another route of work (through tick) is a plain fact
        self.assertNotIn(("WORKING", "STARTED", "work"), triples(m, "unvouched"))
        # acquire, analysed as an entry method, may be given any argument: its transitions are plain facts
        self.assertFalse({t for t in triples(m, "unvouched") if t[2] != "work"})

    def test_rq_shape_in_the_check(self):
        text = drawn("Sched.status", "[*] --> STOPPED", "STOPPED --> STARTED : work", "WORKING --> STARTED : work", "STARTED --> WORKING : tick")
        r = check(text, NET)
        self.assertEqual(r["outcomes"], {"confirmed": 4, "not_found": 0, "cannot_confirm": 0})     # start makes STOPPED --> STARTED for sure
        self.assertEqual(r["cannot_confirm"]["labels"], [["STOPPED --> STARTED", "work"]])
        self.assertEqual(r["label_outcomes"], {"confirmed": 2, "not_found": 0, "cannot_confirm": 1})
        self.assertEqual(r["hallucinations"], NONE)
        self.assertEqual(r["cannot_confirm_why"]["labels"][0]["label"], ["STOPPED --> STARTED", "work"])
        self.assertTrue(r["cannot_confirm_why"]["labels"][0]["because"][0].startswith("argument-switched 'self.status = Status.STARTED'"))
        self.assertEqual(r["state_safety_net"]["rule"], "on")
        self.assertEqual(triples(r["state_safety_net"], "unvouched"), {("STOPPED", "STARTED", "work"), ("STARTED", "STARTED", "work")})
        old = check(text, NET, state_safety_net="off")
        self.assertEqual(old["label_outcomes"], {"confirmed": 3, "not_found": 0, "cannot_confirm": 0})      # the false label was confirmed
        self.assertEqual(old["omissions"], r["omissions"])

    def test_a_wrong_label_is_still_an_error(self):
        r = check(drawn("Sched.status", "STOPPED --> WORKING : stop"), NET)        # the only doubt is about work
        self.assertEqual(r["hallucinations"]["labels"], [["STOPPED --> WORKING", "stop"]])

    def test_an_arrow_with_no_sure_transition_behind_it(self):
        m = machine("Valve", "pos")
        # the write of C is switched off; and what follows the call is reached from states that depend on the switch
        self.assertEqual(triples(m, "unvouched"), {(a, b, "shut") for a in "ABC" for b in "AC"})
        self.assertEqual(len([u for u in m["unknown"] if u["kind"] == "argument-switched"]), 2)
        r = check(drawn("Valve.pos", "[*] --> A", "A --> B : open", "B --> C : shut"), NET)
        self.assertEqual(r["cannot_confirm"], {"transitions": [["B", "C"]], "labels": [["B --> C", "shut"]]})
        self.assertEqual(r["outcomes"], {"confirmed": 2, "not_found": 0, "cannot_confirm": 1})
        old = check(drawn("Valve.pos", "[*] --> A", "A --> B : open", "B --> C : shut"), NET, state_safety_net="off")
        self.assertEqual(old["outcomes"], {"confirmed": 3, "not_found": 0, "cannot_confirm": 0})

    def test_omissions_are_reported_as_before_and_marked(self):
        text = drawn("Valve.pos", "[*] --> A", "A --> B : open", "B --> B", "C --> B")
        r, old = check(text, NET), check(text, NET, state_safety_net="off")
        self.assertEqual([o["edge"] for o in r["omissions"]["transitions"]], [o["edge"] for o in old["omissions"]["transitions"]])
        self.assertEqual(len(r["omissions"]["transitions"]), 6)
        self.assertTrue(all(o.get("unvouched") is True for o in r["omissions"]["transitions"]))
        self.assertFalse(r["conforms"])
        self.assertTrue(all("unvouched" not in o for o in old["omissions"]["transitions"]))

    def test_an_early_return_on_a_parameter(self):
        m = machine("Alarm", "level")
        self.assertEqual(triples(m, "unvouched"), {("A", "B", "test"), ("B", "B", "test"), ("C", "B", "test")})
        r = check(drawn("Alarm.level", "[*] --> A", "A --> B : test", "B --> A : reset"), NET)
        self.assertEqual(r["cannot_confirm"], {"transitions": [["A", "B"]], "labels": [["A --> B", "test"]]})
        self.assertEqual(r["outcomes"], {"confirmed": 2, "not_found": 0, "cannot_confirm": 1})

    def test_an_initial_state_that_depends_on_an_argument(self):
        m = machine("Boot", "temp")
        self.assertEqual(m["initial"], ["A", "B"])                                           # listed as before
        self.assertEqual(triples(m, "unvouched"), {(START, "A", "__init__"), (START, "B", "__init__")})
        self.assertEqual({(u["kind"], u["method"]) for u in m["unknown"]}, {("argument-switched", "__init__")})
        r = check(drawn("Boot.temp", "[*] --> B", "B --> A : cool"), NET)
        self.assertEqual(r["cannot_confirm"]["transitions"], [[START, "B"]])
        self.assertEqual(r["outcomes"], {"confirmed": 1, "not_found": 0, "cannot_confirm": 1})
        self.assertEqual(check(drawn("Boot.temp", "[*] --> B", "B --> A : cool"), NET, state_safety_net="off")["outcomes"],
                         {"confirmed": 2, "not_found": 0, "cannot_confirm": 0})

    @mock.patch.dict(os.environ, {"SPECTRACER_STATE_LABEL_DOUBT": "any"})      # Run 30: pinned to the label rule of before; counterpart in test_small_fixes.py (TheFactsUnderTheNarrowRule)
    def test_a_parameter_of_the_entry_method_itself_is_free(self):
        self.assertEqual(json.dumps(machine("Gate", "pos")), json.dumps(machine("Gate", "pos", safety_net="off")))
        r = check(drawn("Gate.pos", "[*] --> A", "A --> B : move", "B --> A"), NET)
        self.assertEqual(r["hallucinations"]["transitions"], [["B", "A"]])                   # a false arrow is still an error
        self.assertEqual(r["outcomes"], {"confirmed": 2, "not_found": 1, "cannot_confirm": 0})

    @mock.patch.dict(os.environ, {"SPECTRACER_STATE_LABEL_DOUBT": "any"})      # Run 30: pinned to the label rule of before; counterpart in test_small_fixes.py (TheFactsUnderTheNarrowRule)
    def test_a_parameter_test_that_does_not_decide_the_state(self):
        self.assertEqual(json.dumps(machine("Relay", "mode")), json.dumps(machine("Relay", "mode", safety_net="off")))

    @mock.patch.dict(os.environ, {"SPECTRACER_STATE_LABEL_DOUBT": "any"})      # Run 30: pinned to the label rule of before; counterpart in test_small_fixes.py (TheFactsUnderTheNarrowRule)
    def test_a_followed_call_given_a_run_time_value_is_free_too(self):
        self.assertEqual(json.dumps(machine("Feed", "mode")), json.dumps(machine("Feed", "mode", safety_net="off")))
        self.assertEqual(len(machine("Feed", "mode")["transitions"]), 9)       # push: any state to B and to C; clear: any state to A

    def test_under_the_arrows_rule_a_label_cannot_be_uncertain_so_it_is_an_error_not_confirmed(self):
        r = check(drawn("Sched.status", "STOPPED --> STARTED : work"), NET, state_cannot_confirm="arrows")
        self.assertEqual(r["hallucinations"]["labels"], [["STOPPED --> STARTED", "work"]])
        self.assertEqual(r["outcomes"], {"confirmed": 1, "not_found": 0, "cannot_confirm": 0})


class NothingFalseIsConfirmed(unittest.TestCase):
    """Every transition the fixture marks as one that cannot happen, drawn alone with its label."""

    FALSE = (("CallForm.mode", "A", "C", "odd"), ("CallForm.mode", "C", "C", "odd"), ("Refuser.level", "B", "C", "odd"),
             ("Latch.z", "A", "C", "odd"), ("Latch.z", "B", "C", "odd"), ("Car.gear", "A", "C", "jam"),
             ("Sched.status", "STARTED", "STARTED", "work"), ("Valve.pos", "A", "C", "shut"), ("Valve.pos", "B", "C", "shut"),
             ("Alarm.level", "A", "B", "test"), ("Alarm.level", "B", "B", "test"))

    def test_none_is_confirmed(self):
        for subject, a, b, method in self.FALSE:
            with self.subTest(subject=subject, arrow=f"{a} --> {b} : {method}"):
                r = check(drawn(subject, f"{a} --> {b} : {method}"), NET)
                self.assertEqual(r["label_outcomes"]["confirmed"], 0, r)
                self.assertEqual(r["cannot_confirm"]["labels"], [[f"{a} --> {b}", method]])
                self.assertTrue(NEW_KINDS & {u["kind"] for u in r["unknown"]})

    def test_arrows_with_no_other_maker_are_not_confirmed_either(self):
        for subject, a, b, method in self.FALSE:
            if subject in ("Sched.status",):          # another method makes this arrow for sure
                continue
            with self.subTest(subject=subject, arrow=f"{a} --> {b}"):
                r = check(drawn(subject, f"{a} --> {b}"), NET)
                self.assertEqual(r["outcomes"], {"confirmed": 0, "not_found": 0, "cannot_confirm": 1})


class Switch(unittest.TestCase):
    def test_on_is_the_default(self):
        self.assertEqual(json.dumps(state_machines(NET)), json.dumps(state_machines(NET, safety_net="on")))
        self.assertNotEqual(json.dumps(state_machines(NET)), json.dumps(state_machines(NET, safety_net="off")))

    def test_environment_variable_and_argument(self):
        with mock.patch.dict(os.environ, {"SPECTRACER_STATE_SAFETY_NET": "off"}):
            self.assertEqual(json.dumps(state_machines(NET)), json.dumps(state_machines(NET, safety_net="off")))
            self.assertIn("unvouched", machine("Sched", "status", safety_net="on"))          # the argument wins
            text = drawn("Sched.status", "STOPPED --> STARTED : work")
            self.assertEqual(json.dumps(check(text, NET)), json.dumps(check(text, NET, state_safety_net="off")))
            self.assertEqual(check(text, NET, state_safety_net="on")["state_safety_net"]["rule"], "on")
        with mock.patch.dict(os.environ, {"SPECTRACER_STATE_SAFETY_NET": "on"}):
            self.assertEqual(json.dumps(state_machines(NET)), json.dumps(state_machines(NET, safety_net="on")))

    def test_unknown_setting_is_refused(self):
        with self.assertRaises(ValueError):
            state_machines(NET, safety_net="maybe")
        with self.assertRaises(ValueError):
            check(drawn("Gate.pos", "[*] --> A"), NET, state_safety_net="maybe")
        with mock.patch.dict(os.environ, {"SPECTRACER_STATE_SAFETY_NET": "1"}):
            with self.assertRaises(ValueError):
                state_machines(NET)

    def test_off_has_no_new_kind_no_new_key(self):
        for m in state_machines(NET, safety_net="off"):
            self.assertNotIn("unvouched", m)
            self.assertFalse(NEW_KINDS & {u["kind"] for u in m["unknown"]})
            self.assertTrue(all("because" not in u for u in m["unknown"]))

    def test_no_effect_when_only_enum_members_are_read(self):
        self.assertEqual(json.dumps(state_machines(NET, "enum", safety_net="on")), json.dumps(state_machines(NET, "enum", safety_net="off")))

    @mock.patch.dict(os.environ, {"SPECTRACER_STATE_LABEL_DOUBT": "any"})      # Run 30: pinned to the label rule of before; counterpart in test_small_fixes.py (TheFactsUnderTheNarrowRule)
    def test_the_other_fixtures_read_the_same_with_the_net_on_or_off(self):
        # none of them holds an odd setter or an argument-switched path
        for name in ("flows", "shop", "values", "enums", "doubt", "nested_state", "props", "outcomes"):
            with self.subTest(package=name):
                self.assertEqual(json.dumps(state_machines(FIXTURES / name, safety_net="on")),
                                 json.dumps(state_machines(FIXTURES / name, safety_net="off")))

    def test_the_report_can_be_written(self):
        text = drawn("Sched.status", "[*] --> STOPPED", "STOPPED --> STARTED : work")
        report = render(check(text, NET), text, "Sched.status")
        self.assertIn("STOPPED --> STARTED is made by work — unverified", report)


@unittest.skipUnless(RQ.exists(), "rq is not fetched")
class RealRq(unittest.TestCase):
    def test_the_two_impossible_transitions_of_the_scheduler_are_unvouched(self):
        m = machine("RQScheduler", "_status", RQ)
        old = machine("RQScheduler", "_status", RQ, safety_net="off")
        self.assertEqual(len(old["transitions"]), 22)
        self.assertEqual(triples(m), triples(old))
        self.assertEqual(triples(m, "unvouched"), {("STARTED", "STARTED", "work"), ("STOPPED", "STARTED", "work")})
        entry, = [u for u in m["unknown"] if u["kind"] == "argument-switched"]
        self.assertEqual(entry["method"], "work")
        self.assertIn("self.acquire_locks(...)", entry["because"])
        self.assertIn("'auto_start'", entry["because"])

    def test_drawn_they_are_cannot_confirm(self):
        text = drawn("RQScheduler._status", "[*] --> STOPPED", "STOPPED --> STARTED : work", "STARTED --> STARTED : work",
                     "STOPPED --> STARTED : start", "WORKING --> STARTED : work")
        r = check(text, RQ)
        self.assertEqual(r["cannot_confirm"]["labels"], [["STOPPED --> STARTED", "work"], ["STARTED --> STARTED", "work"]])
        self.assertEqual(r["label_outcomes"], {"confirmed": 2, "not_found": 0, "cannot_confirm": 2})
        self.assertEqual(r["outcomes"]["not_found"], 0)
        old = check(text, RQ, state_safety_net="off")
        self.assertEqual(old["label_outcomes"], {"confirmed": 4, "not_found": 0, "cannot_confirm": 0})


@unittest.skipUnless(WEBSOCKETS.exists(), "websockets is not fetched")
class RealWebsockets(unittest.TestCase):
    def test_first_draft_under_the_defaults_keeps_the_true_omission(self):
        r = check(FIRST_DRAFT.read_text(encoding="utf-8"), WEBSOCKETS)
        self.assertEqual([o["edge"] for o in r["omissions"]["transitions"]], [["CLOSED", "CLOSED"]])
        self.assertFalse(r["conforms"])
        self.assertEqual(r["hallucinations"], NONE)
        self.assertEqual(r["state_safety_net"]["rule"], "on")


if __name__ == "__main__":
    unittest.main()
