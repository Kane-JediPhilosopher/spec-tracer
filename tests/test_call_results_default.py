"""Run 24: links through call results (Run 23) are off unless asked for."""
import os
import unittest
from pathlib import Path
from unittest import mock

from spectracer.check import check
from spectracer.mypy_facts import PINNED, available, mypy_facts

PACKAGE = Path(__file__).parent / "fixtures" / "helpers"
ARROW = "classDiagram\n    class SameModuleHelper\n    class Wheel\n    SameModuleHelper ..> Wheel\n"


def nothing_set():
    patch = mock.patch.dict(os.environ)
    patch.start()
    os.environ.pop("SPECTRACER_CALL_RESULTS", None)
    return patch


@unittest.skipUnless(available(), f"the pinned pure-Python mypy {PINNED} is not installed")
class DefaultIsOff(unittest.TestCase):

    def setUp(self):
        self.patch = nothing_set()
        self.addCleanup(self.patch.stop)

    def test_the_default_gives_the_facts_of_off(self):
        facts = mypy_facts(PACKAGE)
        self.assertEqual(facts, mypy_facts(PACKAGE, call_results="off"))
        self.assertNotIn("call_results", facts["source"])
        self.assertEqual(facts["unknown"], [])

    def test_on_is_one_switch_away_by_argument(self):
        self.assertEqual(mypy_facts(PACKAGE, call_results="on")["source"]["call_results"], "mypy")

    def test_on_is_one_switch_away_by_environment(self):
        os.environ["SPECTRACER_CALL_RESULTS"] = "on"
        self.assertEqual(mypy_facts(PACKAGE), mypy_facts(PACKAGE, call_results="on"))
        self.assertEqual(check(ARROW, PACKAGE)["outcomes"], {"confirmed": 1, "not_found": 0, "cannot_confirm": 0})

    def test_by_default_the_link_through_a_helper_is_not_counted(self):
        self.assertEqual(check(ARROW, PACKAGE)["outcomes"], {"confirmed": 0, "not_found": 1, "cannot_confirm": 0})


if __name__ == "__main__":
    unittest.main()
