"""Run 20: a property that only returns one attribute, and that attribute, are one state field.
Every expectation below was written by hand from reading tests/fixtures/props/, before the tool was
run on that fixture."""
import copy
import json
import os
import unittest
from pathlib import Path
from unittest import mock

from spectracer.behaviour import state_machines
from spectracer.check import SubjectNotFound, check

HERE = Path(__file__).parent
FIXTURES = HERE / "fixtures"
PROPS = FIXTURES / "props"
OLDER = [FIXTURES / name for name in ("shop", "flows", "nested_state", "outcomes", "values", "enums")]
REAL = HERE.parent / ".external" / "survey" / "projects"


def setUpModule():
    """These tests were written when "strict" was the default setter rule and are pinned to it; a switch
    left set in the shell must not change them. The default since then ("loose") is tested in
    tests/test_property_default.py."""
    global _environment
    _environment = mock.patch.dict(os.environ)
    _environment.start()
    for name in ("SPECTRACER_STATE_VALUES", "SPECTRACER_STATE_ENUMS", "SPECTRACER_STATE_PROPERTIES"):
        os.environ.pop(name, None)
    os.environ["SPECTRACER_STATE_PROPERTIES"] = "strict"


def tearDownModule():
    _environment.stop()


def machines(cls, **kw):
    return [m for m in state_machines(PROPS, **kw) if m["class"].endswith("." + cls)]


def machine(cls, **kw):
    found = machines(cls, **kw)
    assert len(found) == 1, found
    return found[0]


def moves(m):
    return {(t["from"], t["to"], t["method"]) for t in m["transitions"]}


def unknowns(m):
    return {(u["kind"], u["method"], u["line"]) for u in m["unknown"]}


def diagram(name):
    return (FIXTURES / f"props.{name}.mmd").read_text(encoding="utf-8")


def to_all(target, method):
    return {(state, target, method) for state in ("NEW", "ACTIVE", "DONE")}


S = ["NEW", "ACTIVE", "DONE"]
# class -> (name listed, other name, setter, states, initial, transitions, diagram file, one false transition)
FORMS = {
    # getter only, every write and test on the attribute
    "Vault": ("_stage", "stage", "none", S, ["NEW"], {("NEW", "ACTIVE", "open")} | to_all("DONE", "close"),
              "vault-stage", "ACTIVE --> NEW"),
    # getter and plain setter, every write and test through the property
    "Ticket": ("stage", "_stage", "plain", S, ["NEW"], {("NEW", "ACTIVE", "start"), ("ACTIVE", "DONE", "finish")},
               "ticket-stage", "NEW --> DONE"),
    # tests on the property, writes on the attribute
    "Gate": ("_stage", "stage", "none", S, ["NEW"], {("NEW", "ACTIVE", "lift"), ("ACTIVE", "DONE", "drop")},
             "gate-stage", "NEW --> DONE"),
    # tests on the attribute, writes through the property
    "Link": ("stage", "_stage", "plain", S, ["NEW"],
             {("NEW", "ACTIVE", "connect"), ("NEW", "DONE", "hang_up"), ("ACTIVE", "DONE", "hang_up")},
             "link-stage", "DONE --> ACTIVE"),
    # state values written under both names
    "Relay": ("stage", "_stage", "plain", S, ["NEW"], {("NEW", "DONE", "trip")} | to_all("NEW", "reset"),
              "relay-stage", "ACTIVE --> DONE"),
    # a field of strings
    "Player": ("_mode", "mode", "none", ["stopped", "playing"], ["stopped"],
               {("stopped", "playing", "play"), ("stopped", "stopped", "stop"), ("playing", "stopped", "stop")},
               "player-mode", "playing --> playing"),
}
# every other state field of the fixture, under the default
TRAPS = {("Meter", "_stage"), ("Tally", "_stage"), ("Proxy", "_stage"), ("Memo", "_stage"), ("Valve", "stage"), ("Coerce", "stage"),
         ("Line", "stage"), ("Chatty", "stage"), ("Sealed", "stage"), ("Twin", "_stage"), ("Trunk", "_rank"), ("Branch", "_rank"),
         ("Plain", "_level")}
# with the switch off: one field for each name that state values are written under
OFF = {("Vault", "_stage"), ("Ticket", "stage"), ("Gate", "_stage"), ("Link", "stage"), ("Relay", "_stage"), ("Relay", "stage"),
       ("Player", "_mode"), ("Meter", "_stage"), ("Tally", "_stage"), ("Proxy", "_stage"), ("Memo", "_stage"),
       ("Valve", "_stage"), ("Valve", "stage"), ("Coerce", "_stage"), ("Coerce", "stage"), ("Line", "stage"),
       ("Chatty", "_stage"), ("Chatty", "stage"), ("Sealed", "_stage"), ("Sealed", "stage"), ("Twin", "_stage"),
       ("Trunk", "_rank"), ("Branch", "_rank"), ("Plain", "_level")}


class Forms(unittest.TestCase):
    def test_states_initial_and_transitions_equal_the_hand_lists(self):
        for cls, (field, other, setter, states, initial, transitions, _, _) in FORMS.items():
            with self.subTest(cls=cls):
                m = machine(cls)
                self.assertEqual((str(m["field"]), m["states"], m["initial"]), (field, states, initial))
                self.assertEqual(moves(m), transitions)
                self.assertEqual(m["unknown"], [])
                prop, attribute = (field, other) if other.startswith("_") else (other, field)
                self.assertEqual(m["property"], {"property": prop, "attribute": attribute, "setter": setter})

    def test_exactly_these_classes_have_state_fields(self):
        got = sorted((m["class"].split(".")[-1], str(m["field"])) for m in state_machines(PROPS))
        self.assertEqual(got, sorted({(cls, e[0]) for cls, e in FORMS.items()} | TRAPS))      # each field once

    def test_the_field_answers_to_both_names_and_is_written_out_under_the_first(self):
        m = machine("Link")
        self.assertTrue(m["field"] == "stage" and m["field"] == "_stage" and "_stage" == m["field"])
        self.assertFalse(m["field"] != "_stage")
        self.assertFalse(m["field"] == "stag")
        self.assertEqual(json.loads(json.dumps(m))["field"], "stage")
        self.assertEqual(hash(m["field"]), hash("stage"))
        self.assertEqual(json.loads(json.dumps(machine("Vault")))["field"], "_stage")
        again = copy.deepcopy(m)
        self.assertTrue(again["field"] == "stage" and again["field"] == "_stage" and again == m)


class Diagrams(unittest.TestCase):
    def test_matching_diagram_conforms_under_either_name(self):
        for cls, (field, other, _, states, _, _, name, _) in FORMS.items():
            for title in (field, other):
                with self.subTest(cls=cls, title=title):
                    text = diagram(name).replace(f"title: {cls}.{field}", f"title: {cls}.{title}")
                    self.assertIn(f"title: {cls}.{title}\n", text)
                    r = check(text, PROPS)
                    self.assertTrue(r["conforms"], r)
                    self.assertEqual(r["decided_by"], "lean")
                    self.assertEqual(r["hallucinations"], {"states": [], "transitions": [], "labels": []})
                    self.assertEqual(r["omissions"]["transitions"], [])
                    self.assertEqual(r["cannot_confirm"]["transitions"], [])
                    self.assertEqual((r["coverage"]["drawn"], r["coverage"]["total"]), (len(states), len(states)))

    def test_one_false_transition_fails(self):
        for cls, (field, other, _, _, _, transitions, name, false) in FORMS.items():
            for title in (field, other):
                with self.subTest(cls=cls, title=title):
                    a, b = false.split(" --> ")
                    self.assertNotIn((a, b), {t[:2] for t in transitions})       # the planted arrow really is false
                    text = diagram(name).replace(f"title: {cls}.{field}", f"title: {cls}.{title}")
                    r = check(text + "    " + false + "\n", PROPS)
                    self.assertFalse(r["conforms"])
                    self.assertEqual(r["hallucinations"]["transitions"], [[a, b]])

    def test_removed_transition_is_an_omission(self):
        r = check(diagram("link-stage").replace("    NEW --> DONE : hang_up\n", ""), PROPS)
        self.assertFalse(r["conforms"])
        self.assertEqual(r["omissions"]["transitions"], [{"edge": ["NEW", "DONE"], "at": "props/forms.py:98", "by": ["hang_up"]}])

    def test_a_wrong_method_label_fails(self):
        r = check(diagram("gate-stage").replace("ACTIVE --> DONE : drop", "ACTIVE --> DONE : lift"), PROPS)
        self.assertFalse(r["conforms"])
        self.assertEqual(r["hallucinations"]["labels"], [["ACTIVE --> DONE", "lift"]])


class NoOverReach(unittest.TestCase):
    def assert_not_linked(self, cls, field="_stage", prop="stage"):
        m = machine(cls)
        self.assertEqual(str(m["field"]), field)
        self.assertNotIn("property", m)
        self.assertFalse(m["field"] == prop)
        with self.assertRaises(SubjectNotFound):
            check(f"---\ntitle: {cls}.{prop}\n---\nstateDiagram-v2\n    NEW --> ACTIVE\n", PROPS)
        return m

    def test_a_getter_that_computes_its_value_is_not_linked(self):
        m = self.assert_not_linked("Meter")
        # the test of self.stage narrows nothing, so bump is read as possible from every state
        self.assertEqual(moves(m), to_all("ACTIVE", "bump") | to_all("DONE", "end"))
        self.assertEqual(m["unknown"], [])

    def test_other_getters_that_are_not_linked(self):
        for cls in ("Tally", "Proxy", "Memo"):          # does something first; another object's attribute; not @property
            with self.subTest(cls=cls):
                m = self.assert_not_linked(cls)
                self.assertEqual(moves(m), to_all("ACTIVE", "bump"))
                self.assertEqual(m["unknown"], [])

    def test_a_setter_that_does_more_makes_writes_through_the_property_unknown(self):
        valve = machine("Valve")                        # the setter assigns only under a condition
        self.assertEqual(valve["property"], {"property": "stage", "attribute": "_stage", "setter": "other"})
        self.assertEqual(unknowns(valve), {("write", "stage", 91), ("property-write", "open", 95)})
        self.assertEqual(moves(valve), to_all("DONE", "shut"))              # nothing is recorded for open
        self.assertEqual(valve["initial"], ["NEW"])
        coerce = machine("Coerce")                      # the setter converts the value
        self.assertEqual(coerce["property"]["setter"], "other")
        self.assertEqual(unknowns(coerce), {("write", "stage", 113), ("property-write", "advance", 116)})
        self.assertEqual(moves(coerce), set())
        chatty = machine("Chatty")                      # the setter also calls a method of the object
        self.assertEqual(chatty["property"]["setter"], "other")
        self.assertEqual(unknowns(chatty), {("write", "stage", 159), ("property-write", "advance", 166)})
        self.assertEqual(moves(chatty), set())

    def test_a_setter_that_also_records_the_change_is_not_a_plain_setter(self):
        line = machine("Line")
        self.assertEqual(line["property"], {"property": "stage", "attribute": "_stage", "setter": "other"})
        self.assertEqual(unknowns(line), {("property-write", "__init__", 126), ("write", "stage", 136),
                                          ("property-write", "dial", 141), ("property-write", "drop", 144)})
        self.assertEqual(moves(line), set())
        self.assertEqual(line["initial"], S)            # the write in __init__ is unknown: any state

    def test_a_false_transition_through_such_a_setter_is_cannot_confirm_not_confirmed(self):
        # open() assigns ACTIVE through the conditional setter; a plain-write reading would confirm NEW --> ACTIVE
        r = check("---\ntitle: Valve.stage\n---\nstateDiagram-v2\n    [*] --> NEW\n    NEW --> ACTIVE\n    NEW --> DONE\n", PROPS)
        self.assertEqual(r["cannot_confirm"]["transitions"], [["NEW", "ACTIVE"]])
        self.assertEqual(r["hallucinations"]["transitions"], [])
        self.assertEqual(r["outcomes"], {"confirmed": 2, "not_found": 0, "cannot_confirm": 1})

    def test_a_write_through_a_property_with_no_setter_is_unknown(self):
        m = machine("Sealed")
        self.assertEqual(m["property"], {"property": "stage", "attribute": "_stage", "setter": "none"})
        self.assertEqual(unknowns(m), {("property-write", "force", 180)})
        self.assertEqual(moves(m), to_all("ACTIVE", "step"))

    def test_two_properties_on_one_attribute_are_not_merged_and_the_machine_says_so(self):
        m = self.assert_not_linked("Twin")
        self.assertFalse(m["field"] == "phase")
        self.assertEqual(unknowns(m), {("property-not-linked", None, 197)})
        self.assertEqual(m["unknown"][0]["text"], "properties stage, phase all return self._stage")
        self.assertEqual(moves(m), to_all("ACTIVE", "go"))                  # the test of self.stage narrows nothing

    def test_a_property_defined_again_in_a_subclass_is_not_linked(self):
        m = self.assert_not_linked("Plain", "_level", "level")
        self.assertEqual(moves(m), to_all("ACTIVE", "climb"))
        self.assertEqual(machines("Odd"), [])

    def test_writes_from_a_subclass_and_from_outside_are_listed_under_both_names(self):
        m = machine("Trunk")
        self.assertEqual((str(m["field"]), m["property"]["setter"]), ("_rank", "none"))
        self.assertEqual(moves(m), {("NEW", "ACTIVE", "begin")})
        self.assertEqual(unknowns(m), {("subclass-write", None, 222), ("outside-write", None, 226), ("outside-write", None, 230)})
        # the subclass inherits the property; its own field is read as before
        branch = machine("Branch")
        self.assertNotIn("property", branch)
        self.assertEqual(unknowns(branch), {("initial", None, 220), ("outside-write", None, 226)})


class Loose(unittest.TestCase):
    """The setting that is not the default: a setter that also holds statements that write nothing."""

    def test_a_setter_that_also_records_the_change_is_read_as_a_plain_write(self):
        line = machine("Line", properties="loose")
        self.assertEqual(line["property"], {"property": "stage", "attribute": "_stage", "setter": "quiet"})
        self.assertEqual(moves(line), {("NEW", "ACTIVE", "dial")} | to_all("DONE", "drop"))
        self.assertEqual((line["initial"], line["unknown"]), (["NEW"], []))

    def test_every_other_class_reads_as_under_strict(self):
        strict = [m for m in state_machines(PROPS, properties="strict") if not m["class"].endswith(".Line")]
        loose = [m for m in state_machines(PROPS, properties="loose") if not m["class"].endswith(".Line")]
        self.assertEqual(strict, loose)
        self.assertEqual(json.dumps(strict), json.dumps(loose))
        for cls in ("Valve", "Coerce", "Chatty"):       # conditional, converting, calling a method of self
            self.assertEqual(machine(cls, properties="loose")["property"]["setter"], "other")


class Switch(unittest.TestCase):
    def fields(self, **kw):
        return sorted((m["class"].split(".")[-1], str(m["field"])) for m in state_machines(PROPS, **kw))

    def test_off_reads_the_two_names_apart_as_before_run_20(self):
        self.assertEqual(self.fields(properties="off"), sorted(OFF))
        for m in state_machines(PROPS, properties="off"):
            self.assertIs(type(m["field"]), str)
            self.assertNotIn("property", m)
            self.assertNotIn("property-write", {u["kind"] for u in m["unknown"]})
            self.assertNotIn("property-not-linked", {u["kind"] for u in m["unknown"]})
        # by hand: the test of self._stage does not narrow the field "stage", so connect is read as possible from every state
        link = machine("Link", properties="off")
        self.assertEqual(moves(link), to_all("ACTIVE", "connect") | to_all("DONE", "hang_up"))
        # and the write made outside under the property's name is not listed for the attribute
        self.assertEqual(unknowns(machine("Trunk", properties="off")), {("subclass-write", None, 222), ("outside-write", None, 226)})
        with self.assertRaises(SubjectNotFound):
            with mock.patch.dict(os.environ, {"SPECTRACER_STATE_PROPERTIES": "off"}):
                check(diagram("vault-stage").replace("Vault._stage", "Vault.stage"), PROPS)

    def test_environment_variable_and_argument(self):
        for setting in ("off", "strict", "loose"):
            with mock.patch.dict(os.environ, {"SPECTRACER_STATE_PROPERTIES": setting}):
                self.assertEqual(json.dumps(state_machines(PROPS)), json.dumps(state_machines(PROPS, properties=setting)))
                self.assertEqual(self.fields(properties="off"), sorted(OFF))       # the argument wins over the environment
        self.assertEqual(json.dumps(state_machines(PROPS)), json.dumps(state_machines(PROPS, properties="strict")))    # this module is pinned to "strict"
        with mock.patch.dict(os.environ, {"SPECTRACER_STATE_PROPERTIES": "off"}):
            r = check(diagram("link-stage") + "    DONE --> ACTIVE\n", PROPS)       # the false arrow passes again, as before Run 20
            self.assertEqual(r["hallucinations"]["transitions"], [])

    def test_unknown_setting_is_refused(self):
        with self.assertRaises(ValueError):
            state_machines(PROPS, properties="on")
        with mock.patch.dict(os.environ, {"SPECTRACER_STATE_PROPERTIES": "linked"}):
            with self.assertRaises(ValueError):
                state_machines(PROPS)

    def test_no_effect_under_the_enum_only_values_switch(self):
        self.assertEqual(json.dumps(state_machines(PROPS, "enum", properties="strict")), json.dumps(state_machines(PROPS, "enum", properties="off")))
        self.assertEqual(json.dumps(state_machines(PROPS, "enum", properties="loose")), json.dumps(state_machines(PROPS, "enum", properties="off")))

    def test_older_fixtures_give_the_same_result_every_way(self):
        for package in OLDER:
            with self.subTest(package=package.name):
                off = state_machines(package, properties="off")
                for m in off:
                    self.assertIs(type(m["field"]), str)
                self.assertEqual(json.dumps(off), json.dumps(state_machines(package, properties="strict")))
                self.assertEqual(json.dumps(off), json.dumps(state_machines(package, properties="loose")))


WEBSOCKETS = REAL / "websockets" / "websockets-17.4" / "src" / "websockets"
RQ = REAL / "rq" / "rq-3.1" / "rq"


@unittest.skipUnless(WEBSOCKETS.exists() and RQ.exists(), "websockets and rq are not fetched")
class RealCode(unittest.TestCase):
    """Written from reading the two classes, before the tool was run on them. Source is read, never imported."""

    def one(self, package, cls, **kw):
        found = [m for m in state_machines(package, **kw) if m["class"] == cls]
        self.assertEqual(len(found), 1, found)
        return found[0]

    def test_websockets_protocol_state_is_linked_to_the_attribute_behind_it(self):
        m = self.one(WEBSOCKETS, "websockets.protocol.Protocol")
        self.assertEqual(str(m["field"]), "state")
        self.assertTrue(m["field"] == "_state")
        # its setter writes a debug line before the assignment: not one plain assignment
        self.assertEqual(m["property"], {"property": "state", "attribute": "_state", "setter": "other"})
        self.assertEqual(self.one(WEBSOCKETS, "websockets.protocol.Protocol", properties="loose")["property"]["setter"], "quiet")
        off = self.one(WEBSOCKETS, "websockets.protocol.Protocol", properties="off")
        self.assertNotIn("property", off)
        self.assertFalse(off["field"] == "_state")

    def test_rq_scheduler_status_is_linked_and_still_listed_under_the_attribute(self):
        m = self.one(RQ, "rq.scheduler.RQScheduler")
        self.assertEqual(str(m["field"]), "_status")
        self.assertTrue(m["field"] == "status")
        self.assertEqual(m["property"], {"property": "status", "attribute": "_status", "setter": "none"})


if __name__ == "__main__":
    unittest.main()
