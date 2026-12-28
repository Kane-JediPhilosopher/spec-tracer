"""Run 23: one class per way a class can get hold of another class through a call, without ever
writing that class's name. What each case must give is written in tests/test_helpers.py, and was
written by hand before the tool was run on this fixture."""
import json

from .parts import Garage, Wheel, all_bolts, find_engine, make_any, make_axle, make_garage, make_untyped, pairs


def new_wheel() -> Wheel:
    return Wheel()


class SameModuleHelper:
    def run(self):
        return new_wheel()


class OtherModuleHelper:
    def run(self):
        return make_axle()


class ThirdClassMethod:
    def run(self, garage: Garage):
        return garage.wheel()


class OptionalResult:
    def run(self):
        return find_engine()


class ListResult:
    def run(self):
        return all_bolts()


class NestedResult:
    def run(self):
        return pairs()


class Chained:
    def run(self):
        return make_garage().wheel()


# mypy has no type for the result: nothing may be counted, and the call must be listed.

class UntypedHelper:
    def run(self):
        return make_untyped()


class UntypedMethod:
    def run(self, garage: Garage):
        return garage.anything()


class ExplicitAny:
    def run(self):
        return make_any()


# Controls.

class OutsideAny:
    def run(self):
        return json.loads("1")      # no type either, but what is called is not defined in this package


class Plain:
    def run(self):
        return len("abc")


class Base:
    pass


def make_base() -> Base:
    return Base()


class Child(Base):
    def run(self):
        return make_base()      # its own parent: counted, and marked as already shown by the inheritance
