"""Run 18: a state field may hold string literals, constants and aliases of Enum members.
Every expectation below was written by hand from reading tests/fixtures/values/."""
import os
import unittest
from pathlib import Path
from unittest import mock

from spectracer.behaviour import state_machines
from spectracer.check import SubjectNotFound, check

HERE = Path(__file__).parent
FIXTURES = HERE / "fixtures"
VALUES = FIXTURES / "values"
OLDER = [FIXTURES / name for name in ("shop", "flows", "nested_state", "outcomes")]


def setUpModule():
    """These tests describe the default; a SPECTRACER_STATE_VALUES left set in the shell must not change them."""
    global _environment
    _environment = mock.patch.dict(os.environ)
    _environment.start()
    os.environ.pop("SPECTRACER_STATE_VALUES", None)


def tearDownModule():
    _environment.stop()


def machine(cls, values=None):
    found = [m for m in state_machines(VALUES, values) if m["class"].endswith("." + cls)]
    assert len(found) == 1, found
    return found[0]


def moves(m):
    return {(t["from"], t["to"], t["method"]) for t in m["transitions"]}


def diagram(name):
    return (FIXTURES / f"values.{name}.mmd").read_text(encoding="utf-8")


# class -> (field, states in order, initial, transitions, diagram file, one false transition)
EXPECTED = {
    "Download": ("status", ["idle", "running", "done", "failed"], ["idle"], {
        ("idle", "running", "start"),                                       # != "idle" raises
        ("running", "done", "finish"), ("running", "failed", "finish"),     # == "running", then either branch
        ("failed", "idle", "retry"),
    }, "download-status", "done --> idle"),
    "Motor": ("state", ["STOPPED", "STARTING", "RUNNING", "FAULT"], ["STOPPED"], {
        ("STOPPED", "STARTING", "start"),
        ("STARTING", "RUNNING", "ready"),                                   # is not STARTING returns
        ("STARTING", "STOPPED", "stop"), ("RUNNING", "STOPPED", "stop"),    # in (STARTING, RUNNING)
        ("STOPPED", "FAULT", "trip"), ("STARTING", "FAULT", "trip"), ("RUNNING", "FAULT", "trip"), ("FAULT", "FAULT", "trip"),
        ("FAULT", "STOPPED", "reset"),
    }, "motor-state", "RUNNING --> STARTING"),
    "Fan": ("speed", ["OFF", "LOW", "HIGH"], ["OFF"], {
        ("OFF", "LOW", "up"), ("LOW", "HIGH", "up"),
        ("OFF", "OFF", "off"), ("LOW", "OFF", "off"), ("HIGH", "OFF", "off"),
    }, "fan-speed", "OFF --> HIGH"),
    "Account": ("status", ["PENDING", "SUSPENDED", "ACTIVE", "CLOSED"], ["PENDING"], {
        ("PENDING", "ACTIVE", "activate"), ("SUSPENDED", "ACTIVE", "activate"),
        ("ACTIVE", "SUSPENDED", "suspend"),
        ("PENDING", "CLOSED", "close"), ("ACTIVE", "CLOSED", "close"), ("SUSPENDED", "CLOSED", "close"),
    }, "account-status", "CLOSED --> ACTIVE"),
    "Signal": ("light", ["RED", "AMBER", "GREEN"], ["RED"], {
        ("RED", "GREEN", "advance"), ("GREEN", "AMBER", "advance"), ("AMBER", "RED", "advance"),
        ("GREEN", "AMBER", "fail"),                                         # not in (RED, AMBER)
    }, "signal-light", "RED --> AMBER"),
    "Parcel": ("stage", ["packed", "sent", "arrived", "LOST", "returned"], ["packed"], {
        ("packed", "sent", "send"),                                         # ==
        ("sent", "arrived", "arrive"),                                      # != raises
        ("sent", "LOST", "lose"), ("arrived", "LOST", "lose"),              # in (...)
        ("LOST", "sent", "find"),                                           # is not LOST returns
        ("sent", "returned", "give_back"), ("arrived", "returned", "give_back"),    # not in (...), "lost" is LOST
    }, "parcel-stage", "packed --> arrived"),
}


class Forms(unittest.TestCase):
    def test_states_initial_and_transitions_equal_the_hand_lists(self):
        for cls, (field, states, initial, transitions, _, _) in EXPECTED.items():
            with self.subTest(cls=cls):
                m = machine(cls)
                self.assertEqual((m["field"], m["states"], m["initial"]), (field, states, initial))
                self.assertEqual(moves(m), transitions)
                self.assertEqual(m["unknown"], [])

    def test_exactly_these_classes_have_state_fields(self):
        got = {(m["class"].split(".")[-1], m["field"]) for m in state_machines(VALUES)}
        self.assertEqual(got, {(cls, e[0]) for cls, e in EXPECTED.items()}
                         | {("Shadow", "way"), ("Grade", "grade"), ("Valve", "position"), ("Task", "state")})

    def test_how_states_are_named(self):
        parcel = machine("Parcel")["values"]
        self.assertEqual(parcel["kind"], "str")
        # a constant and its literal are one state, named after the constant
        self.assertEqual(parcel["names"]["LOST"], {"value": "lost", "constants": ["values.mixed.LOST"], "literal": True})
        self.assertEqual(parcel["names"]["sent"], {"value": "sent", "constants": [], "literal": True})
        motor = machine("Motor")
        self.assertEqual(motor["values"]["kind"], "int")
        self.assertEqual({n: v["value"] for n, v in motor["values"]["names"].items()}, {"STOPPED": 0, "STARTING": 1, "RUNNING": 2, "FAULT": -1})
        self.assertEqual((motor["enum"], machine("Download")["enum"]), ("integer constants", "string values"))
        # an alias of an Enum member is that member: Enum field, Enum names, no "values" entry
        signal = machine("Signal")
        self.assertEqual(signal["enum"], "values.aliases.Light")
        self.assertNotIn("values", signal)
        self.assertNotIn("GO", signal["states"])

    def test_string_that_is_not_a_plain_word_keeps_its_text_and_is_listed(self):
        m = machine("Task")
        self.assertEqual(m["states"], ["to do", "in-progress", "done"])
        self.assertEqual(moves(m), {("to do", "in-progress", "begin"), ("in-progress", "done", "end")})
        self.assertEqual(m["values"]["not_plain_words"], ["to do", "in-progress"])
        self.assertEqual(machine("Download")["values"]["not_plain_words"], [])
        # such a state cannot be drawn in Mermaid: the check shows it as not drawn, it does not hide it
        r = check("---\ntitle: Task.state\n---\nstateDiagram-v2\n    done\n", VALUES)
        self.assertTrue(r["conforms"], r)
        self.assertEqual(sorted(r["coverage"]["not_drawn"]), ["in-progress", "to do"])


class Diagrams(unittest.TestCase):
    def test_matching_diagram_conforms(self):
        for cls, (_, states, _, _, name, _) in EXPECTED.items():
            with self.subTest(cls=cls):
                r = check(diagram(name), VALUES)
                self.assertTrue(r["conforms"], r)
                self.assertEqual(r["decided_by"], "lean")
                self.assertEqual(r["hallucinations"], {"states": [], "transitions": [], "labels": []})
                self.assertEqual(r["omissions"]["transitions"], [])
                self.assertEqual(r["cannot_confirm"]["transitions"], [])
                self.assertEqual((r["coverage"]["drawn"], r["coverage"]["total"]), (len(states), len(states)))

    def test_one_false_transition_fails(self):
        for cls, (_, _, _, transitions, name, false) in EXPECTED.items():
            with self.subTest(cls=cls):
                a, b = false.split(" --> ")
                self.assertNotIn((a, b), {t[:2] for t in transitions})       # the planted arrow really is false
                r = check(diagram(name) + "    " + false + "\n", VALUES)
                self.assertFalse(r["conforms"])
                self.assertEqual(r["hallucinations"]["transitions"], [[a, b]])

    def test_removed_transition_is_an_omission(self):
        r = check(diagram("download-status").replace("    failed --> idle : retry\n", "    failed\n"), VALUES)
        self.assertFalse(r["conforms"])
        self.assertEqual(r["omissions"]["transitions"], [{"edge": ["failed", "idle"], "at": "values/strings.py:22", "by": ["retry"]}])


class NoFalseStateFields(unittest.TestCase):
    def fields(self, values=None):
        return {(m["class"].split(".")[-1], m["field"]) for m in state_machines(VALUES, values)}

    def test_boolean_flag_is_not_a_state_field(self):
        self.assertNotIn("Flag", {c for c, _ in self.fields()})

    def test_none_or_a_value_is_not_a_state_field(self):
        self.assertNotIn("Session", {c for c, _ in self.fields()})         # token: None or an object; owner: None or one string

    def test_other_shapes_that_are_not_state_fields(self):
        classes = {c for c, _ in self.fields()}
        for cls in ("Settings", "Mixed", "Counter", "SafeValve"):           # set once at construction; two kinds; bare integers; one value
            self.assertNotIn(cls, classes)

    def test_writes_from_outside_the_set_stay_under_unknown(self):
        # a parameter, a call result, an arbitrary expression, a value read from another object
        m = machine("Valve")
        writes = {(u["method"], u["line"]) for u in m["unknown"] if u["kind"] == "write"}
        self.assertEqual(writes, {("restore", 121), ("read", 124), ("label", 127), ("copy", 130)})
        self.assertEqual(m["states"], ["open", "shut"])

    def test_every_kind_of_unknown_write_is_kept(self):
        m = machine("Valve")
        self.assertEqual({(u["kind"], u["method"], u["line"]) for u in m["unknown"]}, {
            ("initial", "__init__", 106),            # set only on one branch of __init__
            ("write", "restore", 121), ("write", "read", 124), ("write", "label", 127), ("write", "copy", 130),
            ("setattr", "force", 133),
            ("nested-write", "later", 136),
            ("recursion", "spin", 142),
            ("subclass-write", None, 148),
            ("outside-write", None, 152),
        })
        self.assertEqual(m["initial"], ["open"])
        # by hand: open needs "shut"; shut and spin write "shut" from anywhere
        self.assertEqual(moves(m), {("shut", "open", "open"), ("open", "shut", "shut"), ("shut", "shut", "shut"),
                                    ("open", "shut", "spin"), ("shut", "shut", "spin")})

    def test_unknown_writes_make_the_check_say_cannot_confirm_not_wrong(self):
        text = "---\ntitle: Valve.position\n---\nstateDiagram-v2\n    [*] --> open\n    shut --> open : open\n    open --> open\n"
        r = check(text, VALUES)
        self.assertEqual(r["hallucinations"]["transitions"], [])
        self.assertIn(["open", "open"], r["cannot_confirm"]["transitions"])
        self.assertEqual({u["kind"] for u in r["unknown"]},
                         {"initial", "write", "setattr", "nested-write", "recursion", "subclass-write", "outside-write"})

    def test_parameter_hiding_a_constant_is_an_unknown_write(self):
        m = machine("Shadow")
        self.assertEqual((m["states"], m["initial"]), (["DOWN", "UP"], ["DOWN"]))
        self.assertEqual(moves(m), {("DOWN", "UP", "up"), ("DOWN", "DOWN", "down"), ("UP", "DOWN", "down")})
        self.assertEqual([(u["kind"], u["method"], u["line"]) for u in m["unknown"]], [("write", "set", 82)])

    def test_name_bound_twice_is_not_a_constant(self):
        m = machine("Grade")
        self.assertEqual(m["states"], ["low", "high"])
        self.assertEqual(moves(m), {("low", "high", "raise_")})
        self.assertEqual([(u["kind"], u["method"], u["line"]) for u in m["unknown"]], [("write", "default", 103)])


class Switch(unittest.TestCase):
    def test_enum_only_finds_only_the_enum_written_field(self):
        got = state_machines(VALUES, "enum")
        self.assertEqual([(m["class"], m["field"]) for m in got], [("values.aliases.Signal", "light")])
        # as before Run 18: the aliases are not understood, so those writes are unknown
        self.assertEqual({(u["kind"], u["line"]) for u in got[0]["unknown"]}, {("write", 19), ("write", 23), ("write", 25), ("write", 31)})
        self.assertEqual(moves(got[0]), {("RED", "RED", "advance"), ("AMBER", "RED", "advance"), ("GREEN", "RED", "advance")})

    def test_environment_variable_and_argument(self):
        with mock.patch.dict(os.environ, {"SPECTRACER_STATE_VALUES": "enum"}):
            self.assertEqual(state_machines(VALUES), state_machines(VALUES, "enum"))
            self.assertEqual(len(state_machines(VALUES, "named")), 10)       # the argument wins over the environment
            with self.assertRaises(SubjectNotFound):
                check(diagram("download-status"), VALUES)
        with mock.patch.dict(os.environ, {"SPECTRACER_STATE_VALUES": "named"}):
            self.assertEqual(len(state_machines(VALUES)), 10)
        with mock.patch.dict(os.environ):
            os.environ.pop("SPECTRACER_STATE_VALUES", None)
            self.assertEqual(state_machines(VALUES), state_machines(VALUES, "named"))     # the default

    def test_unknown_setting_is_refused(self):
        with self.assertRaises(ValueError):
            state_machines(VALUES, "everything")
        with mock.patch.dict(os.environ, {"SPECTRACER_STATE_VALUES": "strings"}):
            with self.assertRaises(ValueError):
                state_machines(VALUES)

    @mock.patch.dict(os.environ, {"SPECTRACER_STATE_LABEL_DOUBT": "any"})      # Run 30: pinned to the label rule of before; counterpart in test_small_fixes.py (TheFactsUnderTheNarrowRule)
    def test_older_fixtures_give_the_same_result_either_way(self):
        for package in OLDER:
            with self.subTest(package=package.name):
                self.assertEqual(state_machines(package, "named"), state_machines(package, "enum"))


if __name__ == "__main__":
    unittest.main()
