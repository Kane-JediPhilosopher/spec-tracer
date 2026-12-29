"""Run 21: the state check says "cannot confirm" for a drawn state that is an unread member of the Enum,
and for a method label that an unknown entry of the state machine could explain. Everything else is still
an error. Every expectation below was written by hand from reading tests/fixtures/doubt/, before the tool
was run on that fixture."""
import json
import os
import unittest
from pathlib import Path
from unittest import mock

from spectracer.behaviour import state_machines
from spectracer.check import _could_be, check
from spectracer.report import render

HERE = Path(__file__).parent
FIXTURES = HERE / "fixtures"
DOUBT = FIXTURES / "doubt"
OUTCOMES = FIXTURES / "outcomes"
LAMP = "---\ntitle: Lamp.mode\n---\nstateDiagram-v2\n    [*] --> OFF\n    OFF --> ON : switch_on\n    ON --> OFF : switch_off\n"
DIMMER = "---\ntitle: Dimmer.level\n---\nstateDiagram-v2\n    [*] --> OFF\n    OFF --> ON : switch_on\n"
REAL = HERE.parent / ".external" / "survey" / "projects"
NEW_KEYS = ("cannot_confirm_states", "cannot_confirm_states_because", "label_outcomes", "cannot_confirm_why", "state_cannot_confirm_rule")
NONE = {"states": [], "transitions": [], "labels": []}


def setUpModule():
    """These tests describe the default; a switch left set in the shell must not change them."""
    global _environment
    _environment = mock.patch.dict(os.environ)
    _environment.start()
    for name in ("SPECTRACER_STATE_VALUES", "SPECTRACER_STATE_ENUMS", "SPECTRACER_STATE_PROPERTIES", "SPECTRACER_STATE_CANNOT_CONFIRM"):
        os.environ.pop(name, None)


def tearDownModule():
    _environment.stop()


def diagram(name, *more):
    return (FIXTURES / f"doubt.{name}.mmd").read_text(encoding="utf-8") + "".join(f"    {line}\n" for line in more)


def unknowns(cls):
    found = [m for m in state_machines(DOUBT) if m["class"].endswith("." + cls)]
    assert len(found) == 1, found
    return {(u["kind"], u["method"], u["line"]) for u in found[0]["unknown"]}


class TheFixtureIsWhatTheTestsAssume(unittest.TestCase):
    def test_unknown_entries(self):
        self.assertEqual(unknowns("Crossing"), {("enum-member", None, 10), ("write", "release", 23)})
        self.assertEqual(unknowns("Channel"), {("subclass-write", None, 45)})
        self.assertEqual(unknowns("Door"), set())
        self.assertEqual(unknowns("Tap"), {("write", "restore", 78)})
        self.assertEqual(unknowns("Lazy"), {("initial", None, 81)})
        self.assertEqual(unknowns("Pump"), {("outside-write", None, 104)})


class UnreadMembers(unittest.TestCase):
    def test_a_drawn_unread_member_is_cannot_confirm(self):
        r = check(diagram("crossing-signal"), DOUBT)
        self.assertTrue(r["conforms"], r)
        self.assertEqual(r["decided_by"], "lean")
        self.assertEqual(r["hallucinations"], NONE)
        self.assertEqual(r["cannot_confirm_states"], ["GO"])
        self.assertEqual(r["cannot_confirm_states_because"], {"GO": ["enum-member 'GO, WAIT = _codes()' (doubt/machines.py:10)"]})
        # the state may exist, so the arrow to it and its label follow the ordinary rules
        self.assertEqual(r["cannot_confirm"], {"transitions": [["STOP", "GO"]], "labels": [["STOP --> GO", "release"]]})
        self.assertEqual(r["outcomes"], {"confirmed": 2, "not_found": 0, "cannot_confirm": 1})
        self.assertEqual(r["label_outcomes"], {"confirmed": 1, "not_found": 0, "cannot_confirm": 1})
        self.assertEqual(r["cannot_confirm_why"]["labels"], [{"label": ["STOP --> GO", "release"],
                                                              "because": ["write 'self.signal = Signal.GO' (doubt/machines.py:23)"]}])
        self.assertEqual((r["coverage"]["drawn"], r["coverage"]["total"]), (1, 1))       # an unread member is not counted as a state

    def test_a_drawn_state_that_is_no_member_at_all_is_still_an_error(self):
        r = check(diagram("crossing-signal", "STOP --> AMBER : release"), DOUBT)
        self.assertFalse(r["conforms"])
        self.assertEqual(r["hallucinations"], {"states": ["AMBER"], "transitions": [["STOP", "AMBER"]], "labels": [["STOP --> AMBER", "release"]]})
        self.assertEqual(r["cannot_confirm_states"], ["GO"])
        alone = check("---\ntitle: Crossing.signal\n---\nstateDiagram-v2\n    STOP\n    AMBER\n", DOUBT)
        self.assertFalse(alone["conforms"])
        self.assertEqual((alone["hallucinations"]["states"], alone["cannot_confirm_states"]), (["AMBER"], []))

    def test_a_label_on_the_arrow_to_an_unread_member_is_judged_by_its_method(self):
        # halt has no unknown entry of its own; "enum-member" never makes a label uncertain
        r = check(diagram("crossing-signal").replace("STOP --> GO : release", "STOP --> GO : halt"), DOUBT)
        self.assertFalse(r["conforms"])
        self.assertEqual(r["hallucinations"], {"states": [], "transitions": [], "labels": [["STOP --> GO", "halt"]]})
        self.assertEqual((r["cannot_confirm"]["transitions"], r["cannot_confirm_states"]), ([["STOP", "GO"]], ["GO"]))

    def test_before_run_21_all_three_were_errors(self):
        r = check(diagram("crossing-signal"), DOUBT, state_cannot_confirm="arrows")
        self.assertFalse(r["conforms"])
        self.assertEqual(r["hallucinations"], {"states": ["GO"], "transitions": [["STOP", "GO"]], "labels": [["STOP --> GO", "release"]]})
        self.assertEqual(r["cannot_confirm"], {"transitions": []})


class Labels(unittest.TestCase):
    def test_a_label_for_a_transition_made_in_a_subclass_is_cannot_confirm(self):
        r = check(diagram("channel-phase"), DOUBT)
        self.assertTrue(r["conforms"], r)
        self.assertEqual(r["hallucinations"], NONE)
        self.assertEqual(r["cannot_confirm"], {"transitions": [["IDLE", "OPEN"]], "labels": [["IDLE --> OPEN", "handshake"]]})
        self.assertEqual(r["cannot_confirm_because"]["labels"],
                         {"IDLE --> OPEN": ["subclass-write 'self.phase = Phase.OPEN' (doubt/machines.py:45)"]})
        self.assertEqual(r["label_outcomes"], {"confirmed": 1, "not_found": 0, "cannot_confirm": 1})
        self.assertEqual(r["cannot_confirm_states"], [])
        old = check(diagram("channel-phase"), DOUBT, state_cannot_confirm="arrows")
        self.assertFalse(old["conforms"])
        self.assertEqual(old["hallucinations"]["labels"], [["IDLE --> OPEN", "handshake"]])

    def test_a_write_from_outside_makes_a_label_cannot_confirm(self):
        r = check(diagram("pump-valve"), DOUBT)
        self.assertTrue(r["conforms"], r)
        self.assertEqual(r["cannot_confirm"], {"transitions": [["OPEN", "SHUT"]], "labels": [["OPEN --> SHUT", "trip"]]})
        self.assertEqual(r["label_outcomes"], {"confirmed": 1, "not_found": 0, "cannot_confirm": 1})

    def test_a_wrong_label_in_a_class_with_no_unknown_entry_is_still_an_error(self):
        r = check(diagram("door-leaf").replace("SHUT --> OPEN : open", "SHUT --> OPEN : close"), DOUBT)
        self.assertFalse(r["conforms"])
        self.assertEqual(r["hallucinations"], {"states": [], "transitions": [], "labels": [["SHUT --> OPEN", "close"]]})
        self.assertEqual(r["cannot_confirm"], {"transitions": [], "labels": []})
        self.assertEqual(r["label_outcomes"], {"confirmed": 1, "not_found": 1, "cannot_confirm": 0})

    def test_a_wrong_label_is_still_an_error_when_the_only_unknown_entry_belongs_to_another_method(self):
        r = check(diagram("tap-flow", "SHUT --> OPEN : close", "SHUT --> OPEN : restore"), DOUBT)
        self.assertFalse(r["conforms"])
        self.assertEqual(r["hallucinations"], {"states": [], "transitions": [], "labels": [["SHUT --> OPEN", "close"]]})
        self.assertEqual(r["cannot_confirm"], {"transitions": [], "labels": [["SHUT --> OPEN", "restore"]]})       # restore writes a value that is not read
        self.assertEqual(r["label_outcomes"], {"confirmed": 2, "not_found": 1, "cannot_confirm": 1})
        self.assertEqual(r["cannot_confirm_why"]["labels"], [{"label": ["SHUT --> OPEN", "restore"],
                                                              "because": ["write 'self.flow = saved' (doubt/machines.py:78)"]}])

    def test_a_wrong_label_is_still_an_error_when_the_only_unknown_entry_is_about_creation(self):
        self.assertTrue(check(diagram("lazy-gear"), DOUBT)["conforms"])
        r = check(diagram("lazy-gear", "OPEN --> SHUT : start"), DOUBT)
        self.assertFalse(r["conforms"])
        self.assertEqual(r["hallucinations"], {"states": [], "transitions": [], "labels": [["OPEN --> SHUT", "start"]]})
        self.assertEqual(r["cannot_confirm"]["labels"], [])

    def test_a_label_on_an_arrow_to_a_state_that_does_not_exist_is_an_error_whatever_is_unknown(self):
        r = check(diagram("channel-phase", "OPEN --> GONE : handshake"), DOUBT)
        self.assertFalse(r["conforms"])
        self.assertEqual(r["hallucinations"], {"states": ["GONE"], "transitions": [["OPEN", "GONE"]], "labels": [["OPEN --> GONE", "handshake"]]})

    def test_a_write_the_tool_did_not_follow_can_stand_for_any_method(self):
        # the cost of the rule: shut does not make IDLE --> OPEN, but the write in the subclass could be reached from any method
        r = check(diagram("channel-phase", "IDLE --> OPEN : shut"), DOUBT)
        self.assertTrue(r["conforms"], r)
        self.assertEqual(r["cannot_confirm"]["labels"], [["IDLE --> OPEN", "handshake"], ["IDLE --> OPEN", "shut"]])

    def test_a_confirmed_label_stays_confirmed_and_a_false_transition_is_never_confirmed(self):
        r = check(diagram("tap-flow", "OPEN --> IDLE : restore", "SHUT --> SHUT"), DOUBT)
        self.assertEqual(r["outcomes"], {"confirmed": 3, "not_found": 0, "cannot_confirm": 2})
        self.assertEqual(r["cannot_confirm"], {"transitions": [["OPEN", "IDLE"], ["SHUT", "SHUT"]], "labels": [["OPEN --> IDLE", "restore"]]})
        self.assertEqual(r["label_outcomes"], {"confirmed": 2, "not_found": 0, "cannot_confirm": 1})

    def test_which_unknown_entries_can_stand_for_a_label(self):
        entry = lambda kind, method=None: {"kind": kind, "method": method}
        for kind in ("write", "setattr", "nested-write", "recursion", "property-write"):
            self.assertEqual(_could_be("go", [entry(kind, "go"), entry(kind, "stop"), entry(kind, "__init__")]), [entry(kind, "go")])
        for kind in ("subclass-write", "outside-write", "property-not-linked", "a-kind-added-later"):
            self.assertEqual(_could_be("go", [entry(kind)]), [entry(kind)])
        self.assertEqual(_could_be("go", [entry("initial", "__init__"), entry("initial"), entry("enum-member")]), [])


class OlderTestsPinnedToTheOldRule(unittest.TestCase):
    """The new outcome of the two tests in test_outcomes.py that hold only under the rule of before Run 21."""

    def test_confirmed_transitions_new_result(self):
        # was: cannot_confirm == {"transitions": []}; the result now lists labels beside transitions
        for text in (LAMP, DIMMER):
            r = check(text, OUTCOMES)
            self.assertTrue(r["conforms"], r)
            self.assertEqual(r["outcomes"]["not_found"] + r["outcomes"]["cannot_confirm"], 0)
            self.assertEqual(r["cannot_confirm"], {"transitions": [], "labels": []})
            self.assertEqual(r["cannot_confirm_states"], [])
        self.assertEqual(check(LAMP, OUTCOMES)["label_outcomes"], {"confirmed": 2, "not_found": 0, "cannot_confirm": 0})

    def test_label_of_a_method_with_an_unknown_write_is_cannot_confirm(self):
        # was an error: restore(saved) assigns a value the tool cannot read (outcomes/lamp.py:36), so it could make ON --> BROKEN
        r = check(DIMMER + "    ON --> BROKEN : restore\n", OUTCOMES)
        self.assertTrue(r["conforms"], r)
        self.assertEqual(r["cannot_confirm"], {"transitions": [["ON", "BROKEN"]], "labels": [["ON --> BROKEN", "restore"]]})
        self.assertEqual(r["hallucinations"], NONE)
        self.assertEqual(r["cannot_confirm_why"]["labels"], [{"label": ["ON --> BROKEN", "restore"],
                                                              "because": ["write 'self.level = saved' (outcomes/lamp.py:36)"]}])
        # the label of a method with no unknown entry of its own is still an error on the same arrow
        wrong = check(DIMMER + "    ON --> BROKEN : switch_on\n", OUTCOMES)
        self.assertFalse(wrong["conforms"])
        self.assertEqual(wrong["hallucinations"]["labels"], [["ON --> BROKEN", "switch_on"]])


class Switch(unittest.TestCase):
    def test_arrows_gives_the_result_of_before_run_21(self):
        for name in ("crossing-signal", "channel-phase", "door-leaf", "tap-flow", "lazy-gear", "pump-valve"):
            with self.subTest(diagram=name):
                r = check(diagram(name), DOUBT, state_cannot_confirm="arrows")
                for key in NEW_KEYS:
                    self.assertNotIn(key, r)
                self.assertEqual(list(r["cannot_confirm"]), ["transitions"])
                self.assertEqual(list(r["cannot_confirm_because"]), ["transitions"])

    def test_environment_variable_and_argument(self):
        with mock.patch.dict(os.environ, {"SPECTRACER_STATE_CANNOT_CONFIRM": "arrows"}):
            self.assertEqual(json.dumps(check(diagram("channel-phase"), DOUBT)),
                             json.dumps(check(diagram("channel-phase"), DOUBT, state_cannot_confirm="arrows")))
            self.assertTrue(check(diagram("channel-phase"), DOUBT, state_cannot_confirm="all")["conforms"])      # the argument wins
        with mock.patch.dict(os.environ, {"SPECTRACER_STATE_CANNOT_CONFIRM": "all"}):
            self.assertEqual(check(diagram("channel-phase"), DOUBT)["state_cannot_confirm_rule"], "all")
        self.assertEqual(check(diagram("channel-phase"), DOUBT)["state_cannot_confirm_rule"], "all")             # the default

    def test_unknown_setting_is_refused(self):
        with self.assertRaises(ValueError):
            check(diagram("door-leaf"), DOUBT, state_cannot_confirm="none")
        with mock.patch.dict(os.environ, {"SPECTRACER_STATE_CANNOT_CONFIRM": "everything"}):
            with self.assertRaises(ValueError):
                check(diagram("door-leaf"), DOUBT)

    def test_a_diagram_with_nothing_uncertain_reads_the_same_under_both_rules(self):
        new, old = check(diagram("door-leaf"), DOUBT), check(diagram("door-leaf"), DOUBT, state_cannot_confirm="arrows")
        self.assertTrue(new["conforms"] and old["conforms"])
        self.assertEqual(new["cannot_confirm"], {"transitions": [], "labels": []})
        self.assertEqual((new["cannot_confirm_states"], new["label_outcomes"]), ([], {"confirmed": 2, "not_found": 0, "cannot_confirm": 0}))
        for key in ("hallucinations", "omissions", "outcomes", "unknown", "coverage", "code_transitions", "subject"):
            self.assertEqual(new[key], old[key])


class Report(unittest.TestCase):
    def test_the_report_lists_an_uncertain_label_as_unverified(self):
        text = diagram("channel-phase")
        report = render(check(text, DOUBT), text, "Channel.phase")
        self.assertIn("- link: IDLE --> OPEN is made by handshake — unverified; it could be hiding at: "
                      "subclass-write 'self.phase = Phase.OPEN' (doubt/machines.py:45)", report)
        self.assertNotIn("- link: IDLE --> OPEN is made by handshake\n", report)        # not listed as an error

    def test_the_report_can_be_written_when_a_drawn_state_is_an_unread_member(self):
        text = diagram("crossing-signal")
        report = render(check(text, DOUBT), text, "Crossing.signal", wording="off")      # Run 30: pinned to the wording of before; counterpart in test_small_fixes.py (ReportWording)
        self.assertIn("- link: STOP --> GO — unverified", report)                        # the arrow to the unread member
        self.assertNotIn("- state: GO", report)                                          # not listed as an error


WEBSOCKETS = REAL / "websockets" / "websockets-17.4" / "src" / "websockets"
FIRST_DRAFT = FIXTURES / "real" / "websockets.protocol-state.first-draft.mmd"


@unittest.skipUnless(WEBSOCKETS.exists(), "websockets is not fetched")
class RealCode(unittest.TestCase):
    """Predicted from the Run 20 results and the rule, before the tool was run with the Run 21 change."""

    def test_first_draft_with_the_setter_read_as_a_plain_write(self):
        with mock.patch.dict(os.environ, {"SPECTRACER_STATE_PROPERTIES": "loose"}):
            r = check(FIRST_DRAFT.read_text(encoding="utf-8"), WEBSOCKETS)
        self.assertEqual(r["hallucinations"], NONE)
        self.assertEqual(r["outcomes"], {"confirmed": 4, "not_found": 0, "cannot_confirm": 3})
        self.assertEqual(r["cannot_confirm"]["labels"], [["CONNECTING --> OPEN", "parse"], ["CONNECTING --> OPEN", "send_response"]])
        self.assertEqual(r["label_outcomes"], {"confirmed": 6, "not_found": 0, "cannot_confirm": 2})
        self.assertEqual([o["edge"] for o in r["omissions"]["transitions"]], [["CLOSED", "CLOSED"]])
        self.assertFalse(r["conforms"])                      # the one true omission

    def test_first_draft_under_the_strict_setter_rule(self):
        # written when "strict" was the default, and pinned to it: that rule makes every write through the property
        # unknown, so nothing is confirmed and nothing is an error
        with mock.patch.dict(os.environ, {"SPECTRACER_STATE_PROPERTIES": "strict"}):
            r = check(FIRST_DRAFT.read_text(encoding="utf-8"), WEBSOCKETS)
        self.assertEqual(r["hallucinations"], NONE)
        self.assertEqual(r["outcomes"], {"confirmed": 0, "not_found": 0, "cannot_confirm": 7})
        self.assertEqual(r["label_outcomes"], {"confirmed": 0, "not_found": 0, "cannot_confirm": 8})
        self.assertEqual(r["omissions"]["transitions"], [])
        self.assertTrue(r["conforms"])


if __name__ == "__main__":
    unittest.main()
