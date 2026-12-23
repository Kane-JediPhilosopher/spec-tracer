"""Run 11: one class per way a function can bind a name. Each reuses the name Wheel
(a class in parts.py, imported here) for something that is not the class, except the
last group, where Python's rules say the name is still the class."""
import time

from .parts import Wheel, tool


class LocalAssignment:
    def run(self):
        Wheel = "round"
        return Wheel.upper()


class Parameter:
    def run(self, Wheel):
        return Wheel.spin()


class LoopVariable:
    def run(self, items):
        for Wheel in items:
            Wheel.spin()


class WithName:
    def run(self, path):
        with open(path) as Wheel:
            return Wheel.read()


class ExceptName:
    def run(self):
        try:
            return 1
        except ValueError as Wheel:
            return str(Wheel)


class ComprehensionVariable:
    def run(self, items):
        return [Wheel.spin() for Wheel in items]


class NestedFunctionBinds:
    def run(self):
        def inner():
            Wheel = 3
            return Wheel
        return inner()


class NestedFunctionName:
    def run(self):
        def Wheel():
            return 3
        return Wheel()


class EnclosingFunctionBinds:
    def run(self):
        Wheel = "round"

        def inner():
            return Wheel.upper()
        return inner()


class BoundAfterUse:
    def run(self):
        first = Wheel       # UnboundLocalError when run: the assignment below makes Wheel local throughout
        Wheel = first
        return Wheel


class LocalInAnnotation:
    def run(self):
        Wheel = int
        size: Wheel = 3
        return size


class LocalCall:
    """For the call facts: none of these calls reaches the class Wheel, the function tool or the module time."""

    def run(self, time):
        Wheel = make()
        tool = make()
        self.part = Wheel()
        tool()
        time.sleep(1)
        return self.part.spin()


# From here on the name is the class.

class DeclaredGlobal:
    def run(self):
        global Wheel
        Wheel = Wheel
        return Wheel()


class OnlyRead:
    def run(self):
        return Wheel()


class ComprehensionReads:
    def run(self, items):
        return [Wheel() for item in items]


class ParameterAnnotation:
    def run(self, Wheel: Wheel):      # the annotation is read outside the function: it names the class
        return Wheel.spin()


def make():
    return 3
