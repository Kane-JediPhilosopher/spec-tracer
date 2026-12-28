"""Run 23, added after the first full test run showed Runs 22 and 23 working against each other: mypy types
a call from its own reading of the names in it. Where that reading is refused (the name is local to the
function when the program runs), the type of the call must not bring the link back. What each case must
give is written in tests/test_helpers.py (class ResultsOfRefusedNames), before the fix was run on this fixture."""
from .parts import Wheel


class CalledBeforeBound:
    def run(self):
        made = Wheel()      # UnboundLocalError when run: the assignment below makes Wheel local
        Wheel = made
        return made


class ReadThenCalled:
    def run(self):
        first = Wheel       # the same, with the call one step away from the name
        made = first()
        Wheel = made
        return made


class CalledThenDeleted:
    def run(self):
        made = Wheel()      # local because of the "del" below
        del Wheel
        return made


class MethodOfARefusedName:
    def run(self):
        axle = Wheel.spare()        # local Wheel again: neither Wheel nor what spare() returns is known
        del Wheel
        return axle


class PlainCall:
    """Control: the name is the class, and the call hands back an Axle."""

    def run(self):
        return Wheel.spare()
