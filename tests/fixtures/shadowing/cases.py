"""Run 22: one class per way a name can share the spelling of a class and not be that class where
it is written. In the first group the name is bound inside the function; in the second the class's
own name is bound again in parts.py; the last group are controls, where the name is the class.
What each case must give is written in tests/test_shadowing.py, and was written before the check
was run on this fixture."""
import typing as t

from . import parts
from .parts import Engine, Gear, Wheel, make

if t.TYPE_CHECKING:
    from .parts import Axle

Round = Wheel       # an alias, bound once


class LocalAssignment:
    def run(self):
        Wheel = "round"
        return Wheel.upper()


class Parameter:
    def run(self, Wheel):
        return Wheel


class LoopVariable:
    def run(self, items):
        for Wheel in items:
            pass
        return None


class ComprehensionVariable:
    def run(self, items):
        return [Wheel for Wheel in items]


class DeletedInTheFunction:
    def run(self):
        made = Wheel()      # UnboundLocalError when run: the "del" below makes Wheel local to run()
        del Wheel
        return made


class BoundLaterInTheEnclosingFunction:
    def run(self):
        def inner():
            return Wheel()      # the Wheel of run(), bound two lines below; not the class
        Wheel = make
        return inner()


# The class's own name is bound again where it is defined (parts.py).

class ReadsReboundElsewhere:
    def run(self):
        return Gear()


class AnnotatesReboundElsewhere:
    def run(self, part: Gear) -> None:
        pass


class InheritsReboundElsewhere(Gear):
    pass


# Controls: from here on the name is the class, and the link must be counted.

class OnlyRead:
    def run(self):
        return Wheel()


class Dotted:
    def run(self):
        return parts.Wheel()


class ThroughAlias:
    def run(self):
        return Round()


class UnderTypeChecking:
    def run(self, axle: "Axle") -> None:
        pass


class ParameterAnnotation:
    def run(self, Wheel: Wheel):      # the annotation is read outside the function: it names the class
        return Wheel


class Outer:
    class Inner:
        pass

    def run(self):
        return Outer.Inner()


class InheritsPlain(Engine):
    pass
