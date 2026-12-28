"""The default setter rule for state fields behind a property is "loose" (decided by the user on
2026-12-24, after Runs 20 and 21). tests/test_properties.py and one test of tests/test_state_doubt.py
were written under "strict" and are pinned to it; this file asserts what the default gives now."""
import json
import os
import unittest
from pathlib import Path
from unittest import mock

from spectracer.behaviour import state_machines
from spectracer.check import check

HERE = Path(__file__).parent
FIXTURES = HERE / "fixtures"
PROPS = FIXTURES / "props"
WEBSOCKETS = HERE.parent / ".external" / "survey" / "projects" / "websockets" / "websockets-17.4" / "src" / "websockets"
FIRST_DRAFT = FIXTURES / "real" / "websockets.protocol-state.first-draft.mmd"
SWITCHES = ("SPECTRACER_STATE_VALUES", "SPECTRACER_STATE_ENUMS", "SPECTRACER_STATE_PROPERTIES", "SPECTRACER_STATE_CANNOT_CONFIRM")


def setUpModule():
    """These tests describe the default; a switch left set in the shell must not change them."""
    global _environment
    _environment = mock.patch.dict(os.environ)
    _environment.start()
    for name in SWITCHES:
        os.environ.pop(name, None)


def tearDownModule():
    _environment.stop()


def machine(cls, **kw):
    found = [m for m in state_machines(PROPS, **kw) if m["class"].endswith("." + cls)]
    assert len(found) == 1, found
    return found[0]


class Default(unittest.TestCase):
    def test_with_no_switch_set_the_rule_is_loose(self):
        self.assertEqual(json.dumps(state_machines(PROPS)), json.dumps(state_machines(PROPS, properties="loose")))
        self.assertNotEqual(json.dumps(state_machines(PROPS)), json.dumps(state_machines(PROPS, properties="strict")))

    def test_strict_is_one_switch_away(self):
        with mock.patch.dict(os.environ, {"SPECTRACER_STATE_PROPERTIES": "strict"}):
            self.assertEqual(json.dumps(state_machines(PROPS)), json.dumps(state_machines(PROPS, properties="strict")))
            self.assertEqual(machine("Line")["property"]["setter"], "other")

    def test_a_setter_that_also_records_the_change_is_a_plain_write(self):
        line = machine("Line")
        self.assertEqual(line["property"], {"property": "stage", "attribute": "_stage", "setter": "quiet"})
        self.assertEqual(line["unknown"], [])

    def test_setters_that_may_not_assign_the_value_given_are_still_refused(self):
        for cls in ("Valve", "Coerce", "Chatty"):       # conditional, converting, calling a method of self
            with self.subTest(cls=cls):
                m = machine(cls)
                self.assertEqual(m["property"]["setter"], "other")
                self.assertIn("property-write", {u["kind"] for u in m["unknown"]})


@unittest.skipUnless(WEBSOCKETS.exists(), "websockets is not fetched")
class RealCode(unittest.TestCase):
    def test_websockets_first_draft_under_the_defaults(self):
        r = check(FIRST_DRAFT.read_text(encoding="utf-8"), WEBSOCKETS)
        self.assertEqual(r["hallucinations"], {"states": [], "transitions": [], "labels": []})
        self.assertEqual(r["outcomes"], {"confirmed": 4, "not_found": 0, "cannot_confirm": 3})
        self.assertEqual(r["label_outcomes"], {"confirmed": 6, "not_found": 0, "cannot_confirm": 2})
        self.assertEqual([o["edge"] for o in r["omissions"]["transitions"]], [["CLOSED", "CLOSED"]])
        self.assertFalse(r["conforms"])                      # the one true omission


if __name__ == "__main__":
    unittest.main()
