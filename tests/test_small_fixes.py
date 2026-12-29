"""Run 30: four small fixes, each behind its own switch, on by default.

  13  the scope check (Run 22) no longer counts a module-level "del Name" as a binding, nor judges "self.Name" by "self"
      (SPECTRACER_SCOPE_FIXES); fixture "alarms"
  15  super().m() and super(Class, self).m() resolved to the parent's method (SPECTRACER_SUPER_CALLS); fixture "supers"
  17  an outside write or subclass write makes uncertain only the labels it could be behind
      (SPECTRACER_STATE_LABEL_DOUBT); fixture "narrow"
  18  the report says when nothing was confirmed, lists the states that could not be confirmed and marks an
      unvouched omission (SPECTRACER_REPORT_WORDING); fixture "narrow"

The expectations for the fixtures were written from reading the fixture files. Each test of the new behaviour has a
counterpart with the switch off that shows the behaviour before Run 30."""
import os
import unittest
from pathlib import Path
from unittest import mock

from spectracer.behaviour import state_machines
from spectracer.check import _could_be, check
from spectracer.modules import extract_modules
from spectracer.mypy_facts import INSTALL, PINNED, available, mypy_facts
from spectracer.report import render

FIXTURES = Path(__file__).parent / "fixtures"
ALARMS, SUPERS, NARROW = FIXTURES / "alarms", FIXTURES / "supers", FIXTURES / "narrow"
NEEDS_MYPY = f"needs the pinned pure-Python mypy {PINNED} (install: {INSTALL})"
SWITCHES = ("SPECTRACER_SCOPE_FIXES", "SPECTRACER_SUPER_CALLS", "SPECTRACER_STATE_LABEL_DOUBT", "SPECTRACER_REPORT_WORDING",
            "SPECTRACER_SCOPE_CHECK", "SPECTRACER_CALL_RESULTS", "SPECTRACER_STATE_TYPES", "SPECTRACER_STATE_SAFETY_NET",
            "SPECTRACER_STATE_CANNOT_CONFIRM", "SPECTRACER_STATE_VALUES", "SPECTRACER_STATE_ENUMS", "SPECTRACER_STATE_PROPERTIES",
            "SPECTRACER_FACTS", "SPECTRACER_CANNOT_CONFIRM", "SPECTRACER_USES")


def setUpModule():
    """These tests describe the defaults; a switch left set in the shell must not change them."""
    global _environment
    _environment = mock.patch.dict(os.environ)
    _environment.start()
    for name in SWITCHES:
        os.environ.pop(name, None)


def tearDownModule():
    _environment.stop()


def state_diagram(subject, *lines):
    return f"---\ntitle: {subject}\n---\nstateDiagram-v2\n" + "".join(f"    {line}\n" for line in lines)


def machine(cls, **kw):
    found = [m for m in state_machines(NARROW, **kw) if m["class"] == "narrow.machine." + cls]
    assert len(found) == 1, found
    return found[0]


def labels(result, where):
    """The labels of a result in one place, as "A --> B : m"."""
    return {f"{arrow} : {method}" for arrow, method in where(result)}


WRONG = lambda r: r["hallucinations"]["labels"]
UNSURE = lambda r: r["cannot_confirm"]["labels"]

# ---------------------------------------------------------------------------------------------------------------------
# 17. Written before the run from the fixture: label -> its outcome under the narrow rule. Under "any" every label that
# is not confirmed is "cannot confirm", as before Run 30.
JOB = {
    "IDLE --> RUNNING : start": "confirmed",
    "RUNNING --> PAUSED : pause": "confirmed",
    "RUNNING --> FAILED : pause": "cannot confirm",     # the outside write leaves FAILED: it could be this very change
    "RUNNING --> IDLE : settle": "cannot confirm",      # TRUE: the outside write happens inside settle, whose own code then writes IDLE
    "RUNNING --> PAUSED : relay": "cannot confirm",     # relay calls code that is not read
    "RUNNING --> DONE : relay": "cannot confirm",       # the same
    "RUNNING --> DONE : nobody": "cannot confirm",      # no such method was read, and one method of the class has unread code
    "RUNNING --> DONE : pause": "not found",            # planted: the write leaves FAILED, and pause's own code writes only PAUSED
    "IDLE --> RUNNING : pause": "not found",            # planted: the same, on an arrow that another method does make
}
DOOR = {
    "SHUT --> OPEN : open": "confirmed",
    "OPEN --> SHUT : shut": "confirmed",
    "OPEN --> SEALED : seal": "cannot confirm",         # TRUE: made by the subclass write itself
    "SHUT --> SEALED : open": "cannot confirm",         # the write leaves SEALED; which method leads to it is not known
    "SHUT --> OPEN : seal": "cannot confirm",           # seal is not read in Door, and Door's own code can write OPEN after the write
    "OPEN --> BROKEN : seal": "not found",              # planted: nothing read writes BROKEN, and the write leaves SEALED
    "OPEN --> BROKEN : open": "not found",              # planted
}
# Where the written state cannot be read, every label stays "cannot confirm", as before: the planted false ones too.
BLUNT = {
    "Valve.flow": {"CLOSED --> FULL : open": "confirmed", "CLOSED --> HALF : open": "cannot confirm", "FULL --> HALF : nobody": "cannot confirm"},
    "Gauge.reading": {"CLOSED --> FULL : rise": "confirmed", "CLOSED --> HALF : rise": "cannot confirm", "FULL --> CLOSED : rise": "cannot confirm"},
    "Dial._level": {"FULL --> CLOSED : close": "confirmed", "CLOSED --> FULL : close": "cannot confirm", "CLOSED --> HALF : close": "cannot confirm"},
}


def outcomes(subject, expected, **kw):
    result = check(state_diagram(subject, *expected), NARROW, **kw)
    got = {}
    for label in expected:
        got[label] = "not found" if label in labels(result, WRONG) else "cannot confirm" if label in labels(result, UNSURE) else "confirmed"
    counted = result["label_outcomes"]
    assert counted["confirmed"] == sum(v == "confirmed" for v in got.values()), (counted, got)
    return got, result


class TheNarrowFixtureIsWhatTheTestsAssume(unittest.TestCase):
    def test_the_written_state_is_read_only_where_it_can_be(self):
        written = lambda cls: [(u["kind"], u.get("writes")) for u in machine(cls)["unknown"] if u["kind"] in ("outside-write", "subclass-write")]
        self.assertEqual(written("Job"), [("outside-write", "FAILED")])
        self.assertEqual(written("Door"), [("subclass-write", "SEALED"), ("subclass-write", "SEALED")])     # Latch.SEALED, and the name SEALED
        self.assertEqual(written("Valve"), [("outside-write", None)])       # a call: not read
        self.assertEqual(written("Gauge"), [("outside-write", None)])       # the Enum's name is also a parameter in that file
        self.assertEqual(written("Dial"), [("outside-write", None)])        # through a property whose setter is more than a store

    def test_what_each_method_may_write(self):
        own = machine("Job")["own_writes"]
        self.assertEqual(own["pause"], {"states": ["PAUSED"], "any": False})
        self.assertEqual(own["settle"], {"states": ["IDLE"], "any": False})
        self.assertEqual(own["relay"], {"states": [], "any": True})
        self.assertEqual(machine("Dial")["own_writes"]["level"], {"states": [], "any": True})
        self.assertEqual(machine("Lamp")["own_writes"]["poke"], {"states": ["ON"], "any": False})      # through self._set()

    def test_with_the_switch_off_a_machine_has_neither_key(self):
        for kw in ({"label_doubt": "any"}, {"safety_net": "off"}, {"values": "enum"}):
            for m in state_machines(NARROW, **kw):
                self.assertNotIn("own_writes", m)
                self.assertFalse([u for u in m["unknown"] if "writes" in u])
        with mock.patch.dict(os.environ, {"SPECTRACER_STATE_LABEL_DOUBT": "any"}):
            self.assertNotIn("own_writes", machine("Job"))


class NarrowerLabelDoubt(unittest.TestCase):
    def test_job_one_outside_write(self):
        got, result = outcomes("Job.phase", JOB)
        self.assertEqual(got, JOB)
        self.assertFalse(result["conforms"])
        self.assertEqual(result["state_label_doubt"]["rule"], "narrow")
        self.assertTrue(result["state_label_doubt"]["in_use"])

    def test_door_one_subclass_write(self):
        got, result = outcomes("Door.state", DOOR)
        self.assertEqual(got, DOOR)
        self.assertFalse(result["conforms"])

    def test_a_write_whose_state_is_not_read_affects_every_label_as_before(self):
        for subject, expected in BLUNT.items():
            with self.subTest(subject=subject):
                got, result = outcomes(subject, expected)
                self.assertEqual(got, expected)
                self.assertTrue(result["conforms"])

    def test_the_reason_given_for_a_label_is_only_an_entry_that_could_be_behind_it(self):
        _, result = outcomes("Job.phase", JOB)
        why = {f'{w["label"][0]} : {w["label"][1]}': w["because"] for w in result["cannot_confirm_why"]["labels"]}
        self.assertEqual(set(why), {label for label, outcome in JOB.items() if outcome == "cannot confirm"})
        for because in why.values():
            self.assertEqual(len(because), 1)
            self.assertIn("outside-write 'job.phase = Phase.FAILED'", because[0])

    def test_no_planted_false_label_is_confirmed_under_either_rule(self):
        for subject, expected in [("Job.phase", JOB), ("Door.state", DOOR), *BLUNT.items()]:
            for rule in ("narrow", "any"):
                with self.subTest(subject=subject, rule=rule):
                    got, _ = outcomes(subject, expected, state_label_doubt=rule)
                    self.assertEqual({l for l, o in got.items() if o == "confirmed"}, {l for l, o in expected.items() if o == "confirmed"})

    def test_the_saved_diagram(self):
        result = check((FIXTURES / "narrow.job-phase.mmd").read_text(encoding="utf-8"), NARROW)
        self.assertEqual(labels(result, WRONG), {"RUNNING --> DONE : pause"})
        self.assertEqual(labels(result, UNSURE), {"RUNNING --> FAILED : pause", "RUNNING --> IDLE : settle"})
        self.assertEqual(result["label_outcomes"], {"confirmed": 2, "not_found": 1, "cannot_confirm": 2})


class LabelDoubtAsBeforeRun30(unittest.TestCase):
    """The counterparts: with the switch at "any" every label with no fact behind it is "cannot confirm"."""

    def expect_old(self, subject, expected, **kw):
        got, result = outcomes(subject, expected, **kw)
        self.assertEqual(got, {label: ("confirmed" if outcome == "confirmed" else "cannot confirm") for label, outcome in expected.items()})
        self.assertTrue(result["conforms"])
        self.assertNotIn("state_label_doubt", result)
        self.assertFalse([u for u in result["unknown"] if "writes" in u])

    def test_by_argument(self):
        self.expect_old("Job.phase", JOB, state_label_doubt="any")
        self.expect_old("Door.state", DOOR, state_label_doubt="any")

    def test_by_environment(self):
        with mock.patch.dict(os.environ, {"SPECTRACER_STATE_LABEL_DOUBT": "any"}):
            self.expect_old("Job.phase", JOB)
            self.expect_old("Door.state", DOOR)

    def test_with_the_safety_net_off_the_narrow_rule_is_not_in_use(self):
        got, result = outcomes("Job.phase", JOB, state_safety_net="off")
        self.assertEqual({o for o in got.values()}, {"confirmed", "cannot confirm"})
        self.assertFalse(result["state_label_doubt"]["in_use"])

    def test_under_the_arrows_rule_nothing_changes(self):
        text = state_diagram("Job.phase", *JOB)
        self.assertEqual(check(text, NARROW, state_cannot_confirm="arrows"),
                         check(text, NARROW, state_cannot_confirm="arrows", state_label_doubt="any"))

    def test_a_wrong_value_is_refused(self):
        with self.assertRaises(ValueError):
            check(state_diagram("Job.phase", *JOB), NARROW, state_label_doubt="some")
        with self.assertRaises(ValueError):
            state_machines(NARROW, label_doubt="some")


class TheRuleItself(unittest.TestCase):
    """_could_be, on entries written out by hand."""
    OWN = {"a": {"states": ["X"], "any": False}, "b": {"states": [], "any": False}, "c": {"states": [], "any": True}}
    KNOWN = {"kind": "outside-write", "method": None, "writes": "Y"}
    BLIND = {"kind": "subclass-write", "method": None}

    def could(self, entry, label, to, own):
        return bool(_could_be(label, [entry], to, own))

    def test_a_write_of_the_state_the_label_ends_in(self):
        self.assertTrue(self.could(self.KNOWN, "b", "Y", self.OWN))

    def test_a_write_of_another_state(self):
        self.assertFalse(self.could(self.KNOWN, "b", "X", self.OWN))        # b writes nothing
        self.assertTrue(self.could(self.KNOWN, "a", "X", self.OWN))         # a's own code may write X afterwards
        self.assertFalse(self.could(self.KNOWN, "a", "Z", self.OWN))
        self.assertTrue(self.could(self.KNOWN, "c", "Z", self.OWN))         # c has code that is not read

    def test_a_method_that_was_not_read_is_judged_by_every_method(self):
        self.assertTrue(self.could(self.KNOWN, "elsewhere", "Z", self.OWN))             # because of c
        tidy = {k: v for k, v in self.OWN.items() if k != "c"}
        self.assertFalse(self.could(self.KNOWN, "elsewhere", "Z", tidy))
        self.assertTrue(self.could(self.KNOWN, "elsewhere", "X", tidy))                 # a may write X

    def test_a_write_whose_state_is_not_known_counts_for_everything(self):
        self.assertTrue(self.could(self.BLIND, "b", "X", self.OWN))
        for kind in ("property-not-linked", "unreadable-file", "a-kind-not-yet-invented"):
            self.assertTrue(self.could({"kind": kind, "method": None, "writes": "Y"}, "b", "X", self.OWN))

    def test_without_the_table_the_rule_is_the_old_one(self):
        self.assertTrue(self.could(self.KNOWN, "b", "X", None))
        self.assertEqual(_could_be("b", [self.KNOWN, {"kind": "write", "method": "a"}, {"kind": "initial", "method": None}]), [self.KNOWN])


# ---------------------------------------------------------------------------------------------------------------------
# 18
def as_before(machines):
    """The machines without what Run 30 adds: "own_writes", and "writes" on an entry (a set-aside entry too)."""
    bare = lambda entries: [{k: v for k, v in entry.items() if k != "writes"} for entry in entries]
    return [{k: bare(v) if k in ("unknown", "set_aside") else v for k, v in m.items() if k != "own_writes"} for m in machines]


class TheFactsUnderTheNarrowRule(unittest.TestCase):
    """Counterparts of the tests in test_safety_net.py and test_values.py that Run 30 pinned to the label rule of before.
    Those say: two readings of a fixture are the same. Under the narrow rule one of the two readings carries
    the two new keys, which only the safety net's reading has; apart from those keys the readings are still the same."""

    OTHERS = ("flows", "shop", "values", "enums", "doubt", "nested_state", "props", "outcomes")
    FREE = (("Plain", "mode"), ("Stored", "stage"), ("CallForm", "_mode"), ("Gate", "pos"), ("Relay", "mode"), ("Feed", "mode"))

    def test_the_other_fixtures_differ_only_in_the_new_keys_with_the_net_on_or_off(self):
        carried = 0
        for name in self.OTHERS:
            with self.subTest(package=name):
                on, off = state_machines(FIXTURES / name, safety_net="on"), state_machines(FIXTURES / name, safety_net="off")
                self.assertEqual(as_before(on), off)
                self.assertEqual(as_before(off), off)                                   # without the net there is nothing new to carry
                self.assertEqual(state_machines(FIXTURES / name, safety_net="on", label_doubt="any"), off)
                carried += sum("own_writes" in m for m in on)
        self.assertGreater(carried, 0)

    def test_the_free_cases_of_the_safety_net_differ_only_in_the_new_keys(self):
        unvouched = FIXTURES / "unvouched"
        on, off = state_machines(unvouched), state_machines(unvouched, safety_net="off")
        for cls, field in self.FREE:
            with self.subTest(cls=cls):
                pick = lambda machines: [m for m in machines if m["class"].endswith("." + cls) and m["field"] == field]
                self.assertEqual(len(pick(on)), 1)
                self.assertIn("own_writes", pick(on)[0])
                self.assertEqual(as_before(pick(on)), pick(off))

    def test_older_fixtures_differ_only_in_the_new_keys_between_named_values_and_enum_only(self):
        for name in ("shop", "flows", "nested_state", "outcomes"):
            with self.subTest(package=name):
                named, enum = state_machines(FIXTURES / name, "named"), state_machines(FIXTURES / name, "enum")
                self.assertEqual(as_before(named), enum)
                self.assertEqual(as_before(enum), enum)
                self.assertEqual(state_machines(FIXTURES / name, "named", label_doubt="any"), enum)


LAMP_ALONE = state_diagram("Lamp.glow", "OFF --> DIM : poke")
LAMP_WITH_ON = state_diagram("Lamp.glow", "OFF --> DIM : poke", "ON --> [*]")
NOTHING = "**Nothing was confirmed.**"


class ReportWording(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.alone = check(LAMP_ALONE, NARROW)
        cls.with_on = check(LAMP_WITH_ON, NARROW)

    def test_the_diagram_is_one_where_everything_is_cannot_confirm(self):
        for result in (self.alone, self.with_on):
            self.assertEqual(result["outcomes"], {"confirmed": 0, "not_found": 0, "cannot_confirm": 1})
            self.assertEqual(result["label_outcomes"], {"confirmed": 0, "not_found": 0, "cannot_confirm": 1})
            self.assertEqual(result["cannot_confirm_states"], ["DIM"])
            self.assertEqual(result["hallucinations"], {"states": [], "transitions": [], "labels": []})
        self.assertTrue(self.alone["conforms"])
        self.assertEqual(self.alone["omissions"]["transitions"], [])
        self.assertEqual([(o["edge"], o.get("unvouched")) for o in self.with_on["omissions"]["transitions"]],
                         [(["OFF", "ON"], True), (["ON", "ON"], True)])

    def test_conforms_with_nothing_confirmed_is_said_in_words(self):
        text = render(self.alone, LAMP_ALONE, "lamp.mmd")
        self.assertIn("**conforms**", text)
        self.assertIn(NOTHING, text)
        self.assertIn("1 arrow, 1 method label and 1 state could not be checked at all", text)
        self.assertIn("not evidence that the diagram matches the code", text)
        self.assertLess(text.index("**Verdict:**"), text.index(NOTHING))
        self.assertLess(text.index(NOTHING), text.index("**Drawn arrows:**"))

    def test_labels_and_states_are_counted_and_the_states_listed(self):
        text = render(self.alone, LAMP_ALONE, "lamp.mmd")
        self.assertIn("**Drawn method labels:** 0 confirmed, 0 not found, 1 could not be confirmed (unverified).", text)
        self.assertIn("**Drawn states:** 1 state could not be confirmed (unverified): DIM.", text)
        self.assertIn("- state: DIM — unverified; it is bound in the Enum by a statement the tool could not read: "
                      "enum-member 'DIM, BRIGHT = pair()' (narrow/states.py:32)", text)
        self.assertIn('listed under "Could not be confirmed" (3 here)', text)

    def test_an_unvouched_omission_is_marked(self):
        text = render(self.with_on, LAMP_WITH_ON, "lamp.mmd")
        self.assertIn("- OFF --> ON by poke (narrow/machine.py:102) — unvouched: found only on a path the tool cannot vouch for", text)
        self.assertIn('An omission marked "unvouched" rests only on a state change the tool cannot vouch for', text)
        self.assertIn("**does not conform**", text)
        self.assertNotIn(NOTHING, text)                 # said only of a diagram that conforms

    def test_not_said_when_something_was_confirmed_and_a_sure_omission_is_not_marked(self):
        text = state_diagram("Job.phase", "[*] --> IDLE", "IDLE --> RUNNING : start", "PAUSED --> [*]")
        result = check(text, NARROW)
        report = render(result, text, "job.mmd")
        self.assertNotIn(NOTHING, report)
        self.assertIn("- RUNNING --> PAUSED by pause (narrow/machine.py:16)", report)
        self.assertNotIn("unvouched", report)
        self.assertNotIn("**Drawn states:**", report)

    def test_a_class_diagram_with_nothing_confirmed(self):
        result = {"kind": "class", "conforms": True, "outcomes": {"confirmed": 0, "not_found": 0, "cannot_confirm": 2},
                  "hallucinations": {"classes": [], "inherits": [], "uses": []}, "cannot_confirm": {"inherits": [], "uses": [["a.A", "a.B"], ["a.A", "a.C"]]},
                  "cannot_confirm_because": {"inherits": {}, "uses": {}}, "omissions": {"inherits": [], "uses": []}, "unknown": [],
                  "unchecked_labels": [], "coverage": {"drawn": 3, "total": 3, "not_drawn": []}}
        text = render(result, "classDiagram\n", "x.mmd")
        self.assertIn(NOTHING, text)
        self.assertIn("No drawn arrow has a matching fact in the code: 2 arrows could not be checked at all.", text)
        self.assertNotIn(NOTHING, render(dict(result, outcomes={"confirmed": 1, "not_found": 0, "cannot_confirm": 2}), "classDiagram\n", "x.mmd"))
        self.assertNotIn(NOTHING, render(dict(result, outcomes={"confirmed": 0, "not_found": 0, "cannot_confirm": 0}), "classDiagram\n", "x.mmd"))


class AnUnreadDrawnState(unittest.TestCase):
    """Counterpart of test_state_doubt.Report.test_the_report_can_be_written_when_a_drawn_state_is_an_unread_member,
    which Run 30 pinned to the wording of before: the state is now listed, under "Could not be confirmed", not as an error."""

    def test_it_is_listed_as_unverified_and_not_as_an_error(self):
        text = (FIXTURES / "doubt.crossing-signal.mmd").read_text(encoding="utf-8")
        result = check(text, FIXTURES / "doubt")
        report = render(result, text, "Crossing.signal")
        line = "- state: GO — unverified; it is bound in the Enum by a statement the tool could not read: enum-member 'GO, WAIT = _codes()' (doubt/machines.py:10)"
        self.assertIn(line, report)
        self.assertIn("**Drawn states:** 1 state could not be confirmed (unverified): GO.", report)
        errors, unsure, after = (report.index(heading) for heading in ("## In the diagram, not in the code", "## Could not be confirmed (unverified)",
                                                                       "## In the code, not in the diagram"))
        self.assertTrue(errors < unsure < report.index(line) < after)
        self.assertEqual(report[errors:unsure].split("\n\n")[1], "None.")              # nothing is listed as an error
        self.assertEqual(result["hallucinations"]["states"], [])
        self.assertNotIn("- state: GO", render(result, text, "Crossing.signal", wording="off"))


class ReportAsBeforeRun30(unittest.TestCase):
    """The counterparts: with the wording switch off none of the new words appear."""
    NEW = (NOTHING, "**Drawn method labels:**", "**Drawn states:**", "- state:", "unvouched", "method labels and states listed")

    def test_by_argument_and_by_environment(self):
        for text in (LAMP_ALONE, LAMP_WITH_ON):
            result = check(text, NARROW)
            old = render(result, text, "lamp.mmd", wording="off")
            for words in self.NEW:
                self.assertNotIn(words, old)
            self.assertIn('This label does not cover the arrows listed under "Could not be confirmed" (1 here)', old)
            with mock.patch.dict(os.environ, {"SPECTRACER_REPORT_WORDING": "off"}):
                self.assertEqual(render(result, text, "lamp.mmd"), old)
            self.assertNotEqual(render(result, text, "lamp.mmd"), old)

    def test_a_report_with_nothing_to_add_is_the_same_under_both(self):
        text = (FIXTURES / "shop.correct.mmd").read_text(encoding="utf-8")
        result = check(text, FIXTURES / "shop", facts="ast")
        self.assertEqual(render(result, text, "shop.mmd"), render(result, text, "shop.mmd", wording="off"))

    def test_a_wrong_value_is_refused(self):
        with self.assertRaises(ValueError):
            render(check(LAMP_ALONE, NARROW), LAMP_ALONE, "lamp.mmd", wording="loud")


# ---------------------------------------------------------------------------------------------------------------------
# 13. Written from the fixture "alarms": the links that are true, and the alarms that must still fire.
A = "alarms."
FALSE_ALARMS = [    # (class, kind, text of the unknown entry with the switch off, its reason, the class the true link goes to)
    ("cases.Compat", "inherits", "Flags", "name bound more than once", "parts.Flags"),                  # del Flags at the end of the module
    ("cases.ReadsDeleted", "uses", "Wheel", "name bound more than once", "parts.Wheel"),               # del Wheel
    ("cases.Holder", "uses", "self.Actions", "local name, not the class", "cases.Holder.Actions"),      # judged by "self"
    ("cases.Holder", "uses", "self.Plain", "local name, not the class", "cases.Holder.Plain"),
]
TRUE_ALARMS = [     # still unknown under the default, and no link
    ("cases.Rebound", "uses", "Flags2", "name bound more than once", "cases.Flags2"),                   # a class and then an assignment
    ("cases.Swapper", "uses", "self.Plain", "local name, not the class", "cases.Swapper.Plain"),        # "self" is assigned to in the method
]
ALARMS_DIAGRAM = (FIXTURES / "alarms.classes.mmd").read_text(encoding="utf-8")


def links(facts):
    return {(e["from"], e["to"]) for e in facts["inherits"] + facts["uses"]}


def listed(facts):
    return {(u["from"], u["kind"], u["text"], u["why"]) for u in facts["unknown"]}


@unittest.skipUnless(available(), NEEDS_MYPY)
class ScopeFalseAlarms(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.on = mypy_facts(ALARMS)
        cls.off = mypy_facts(ALARMS, scope_fixes="off")

    def test_the_false_alarms_no_longer_fire_and_the_links_are_back(self):
        for src, kind, text, why, dst in FALSE_ALARMS:
            with self.subTest(src=src, text=text):
                self.assertNotIn((A + src, kind, text, why), listed(self.on))
                self.assertIn((A + src, A + dst), links(self.on))

    def test_they_fired_before(self):
        for src, kind, text, why, dst in FALSE_ALARMS:
            with self.subTest(src=src, text=text):
                self.assertIn((A + src, kind, text, why), listed(self.off))
                self.assertNotIn((A + src, A + dst), links(self.off))

    def test_true_alarms_still_fire_under_both_settings(self):
        for facts in (self.on, self.off):
            for src, kind, text, why, dst in TRUE_ALARMS:
                with self.subTest(src=src, text=text):
                    self.assertIn((A + src, kind, text, why), listed(facts))
                    self.assertNotIn((A + src, A + dst), links(facts))
            self.assertNotIn((A + "cases.Shadowed", A + "parts.Engine"), links(facts))       # a parameter under the class's name

    def test_nothing_else_is_unknown_under_the_default(self):
        self.assertEqual({(u[0], u[2]) for u in listed(self.on)},
                         {(A + "cases.Rebound", "Flags2"), (A + "cases.Swapper", "self.Plain"), (A + "cases.Shadowed", "Engine"),
                          (A + "cases.Nested", "self.Plain")})      # in a function inside a method mypy itself does not read self.Plain as the class

    def test_the_arrows_are_confirmed_again_and_the_true_alarms_are_not(self):
        on, off = check(ALARMS_DIAGRAM, ALARMS), check(ALARMS_DIAGRAM, ALARMS, facts="mypy")
        self.assertEqual(on, off)
        short = lambda edges: {(a.rpartition(".")[2], b.rpartition(".")[2]) for a, b in edges}
        self.assertEqual(on["outcomes"], {"confirmed": 3, "not_found": 0, "cannot_confirm": 2})
        self.assertEqual(short(on["cannot_confirm"]["uses"]), {("Swapper", "Plain"), ("Rebound", "Flags2")})
        self.assertEqual(on["cannot_confirm"]["inherits"], [])
        with mock.patch.dict(os.environ, {"SPECTRACER_SCOPE_FIXES": "off"}):
            old = check(ALARMS_DIAGRAM, ALARMS)
        self.assertEqual(old["outcomes"], {"confirmed": 0, "not_found": 0, "cannot_confirm": 5})
        self.assertEqual(short(old["cannot_confirm"]["inherits"]), {("Compat", "Flags")})

    def test_the_switch_by_environment_and_a_wrong_value(self):
        with mock.patch.dict(os.environ, {"SPECTRACER_SCOPE_FIXES": "off"}):
            self.assertEqual(mypy_facts(ALARMS), self.off)
        with self.assertRaises(ValueError):
            mypy_facts(ALARMS, scope_fixes="maybe")

    def test_with_the_scope_check_off_the_switch_changes_nothing(self):
        self.assertEqual(mypy_facts(ALARMS, scope_check="off"), mypy_facts(ALARMS, scope_check="off", scope_fixes="off"))


# ---------------------------------------------------------------------------------------------------------------------
# 15. Written from the fixture "supers". Lines of supers/cases.py.
K, UNTYPED, UNKNOWN_TYPE = "supers.cases.Kid", "call with untyped result", "call on unknown type"
RETURNS_NOTHING = [("super().stop", 36), ("super().stop", 37), ("super().tidy", 38), ("super().stop", 39)]     # each form, parent in the package
RETURNS_A_VALUE = [("super().go", 46), ("super().go", 49), ("super().stream", 52)]                             # still listed: it could be any class
OUTSIDE = {("supers.away.Far", "super().go", 6, UNKNOWN_TYPE), ("supers.away.Far", "super().halt", 7, UNKNOWN_TYPE),     # parent outside the package
           ("supers.cases.Lost", "super().missing", 60, UNKNOWN_TYPE)}                                         # no parent defines it


def supers_listed(facts):
    return {(u["from"], u["text"], u["line"], u["why"]) for u in facts["unknown"]}


@unittest.skipUnless(available(), NEEDS_MYPY)
class SuperCalls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.default = mypy_facts(SUPERS)
        cls.results = mypy_facts(SUPERS, call_results="on")
        cls.results_before = mypy_facts(SUPERS, call_results="on", super_calls="off")

    def test_under_the_defaults_no_entry_for_a_method_the_parent_defines(self):
        self.assertEqual(supers_listed(self.default), OUTSIDE)

    def test_with_call_results_a_parent_method_that_returns_nothing_is_not_listed(self):
        got = supers_listed(self.results)
        for text, line in RETURNS_NOTHING:
            self.assertNotIn((K, text, line, UNTYPED), got)
        self.assertEqual(got, OUTSIDE | {(K, text, line, UNTYPED) for text, line in RETURNS_A_VALUE})

    def test_before_run_30_each_was_listed(self):
        self.assertEqual(supers_listed(self.results_before),
                         OUTSIDE | {(K, text, line, UNTYPED) for text, line in RETURNS_NOTHING + RETURNS_A_VALUE})
        with mock.patch.dict(os.environ, {"SPECTRACER_SUPER_CALLS": "off", "SPECTRACER_CALL_RESULTS": "on"}):
            self.assertEqual(mypy_facts(SUPERS), self.results_before)

    def test_the_entry_stays_when_the_parent_is_outside_the_package(self):
        for facts in (self.default, self.results, self.results_before):
            self.assertLessEqual(OUTSIDE, supers_listed(facts))

    def test_links_are_the_same_under_both_settings(self):
        self.assertEqual(self.results["uses"], self.results_before["uses"])
        self.assertIn((K, "supers.parts.Helper", "result"), {(e["from"], e["to"], e["via"]) for e in self.results["uses"]})
        self.assertEqual(self.default, mypy_facts(SUPERS, super_calls="off"))       # without call results the switch changes nothing in mypy's facts

    def test_a_wrong_value_is_refused(self):
        with self.assertRaises(ValueError):
            mypy_facts(SUPERS, super_calls="maybe")

    def test_the_parents_init_called_through_super_in_the_typed_fixture(self):
        # counterpart of test_types.SetterAndSuper.test_init_through_super_under_call_results, which Run 30 pinned to super_calls="off":
        # with types="off" the entry used to be listed; the parent's __init__ is in the package and hands nothing back
        typed = FIXTURES / "typed"
        line = [number for number, text in enumerate((typed / "links.py").read_text(encoding="utf-8").splitlines(), 1) if text.rstrip().endswith("# at: super")]
        self.assertEqual(len(line), 1)
        at_line = lambda facts: [(u["kind"], u["text"], u["why"]) for u in facts["unknown"] if u["from"] == "typed.links.Car" and u["line"] == line[0]]
        self.assertEqual(at_line(mypy_facts(typed, call_results="on", types="off")), [])
        self.assertEqual(at_line(mypy_facts(typed, call_results="on", types="off", super_calls="off")),
                         [("uses", "super().__init__", "call with untyped result")])
        self.assertEqual(at_line(mypy_facts(typed, call_results="on")), [])


class SuperCallsInTheCallFacts(unittest.TestCase):
    """extract_modules needs no mypy."""

    def calls(self, **kw):
        facts = extract_modules(SUPERS, **kw)
        return {(c["from"].rpartition(".")[2], c["line"]): c["to"] for c in facts["calls"]}, facts

    def test_each_form_is_resolved_to_the_parent_method(self):
        calls, facts = self.calls()
        self.assertEqual(calls[("stop", 36)], "supers.cases.Base.stop")
        self.assertEqual(calls[("again", 46)], "supers.cases.Base.go")
        self.assertEqual(calls[("twice", 49)], "supers.cases.Base.go")          # super(Kid, self): Kid is the class itself
        self.assertEqual(calls[("stop", 39)], "supers.cases.Grand.stop")        # super(Base, self): looked for above Base
        self.assertEqual([(u["text"], u["line"]) for u in facts["unresolved_calls"]], [("super().missing", 60)])

    def test_before_run_30_the_first_argument_was_not_read(self):
        for kw in ({"super_calls": "off"},):
            calls, facts = self.calls(**kw)
            self.assertNotIn(("stop", 39), calls)           # read as Base.stop again, the call already listed from line 36
            self.assertNotIn("supers.cases.Grand.stop", calls.values())
            self.assertEqual([(u["text"], u["line"]) for u in facts["unresolved_calls"]], [("super().missing", 60)])
        with mock.patch.dict(os.environ, {"SPECTRACER_SUPER_CALLS": "off"}):
            self.assertEqual(extract_modules(SUPERS), extract_modules(SUPERS, super_calls="off"))
        with self.assertRaises(ValueError):
            extract_modules(SUPERS, super_calls="maybe")


if __name__ == "__main__":
    unittest.main()
