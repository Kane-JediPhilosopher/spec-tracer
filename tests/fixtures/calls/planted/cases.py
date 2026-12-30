"""The planted cases, one function or method each."""
from __future__ import annotations

import os

import requests                             # not installed: a module outside the package

from . import helpers
from .helpers import (build, build_base, build_untyped, cached, either, helper, second, twice, wrapped)
from .shapes import Base, Both, Circle, Left, Made, Other, Patched, Sized, Small, Square, Twice

try:
    from .helpers import helper as fallback
except ImportError:
    from .helpers import second as fallback

alias = helper


# ---- the object is rebound before the call ----

def rebound() -> float:
    shape = Square()
    shape = Other()                         # type: ignore[assignment]
    return shape.area()                     # not tied: mypy would say Square.area, the code calls Other.area


def rebound_parameter(shape: Square) -> float:
    shape = Other()                         # type: ignore[assignment]
    return shape.area()                     # not tied


def bound_once() -> float:
    shape = Square()
    return shape.area()                     # Square.area


# ---- inherited method ----

def inherited(circle: Circle) -> str:
    return circle.describe()                # Base.describe, on a Circle


def overridden_below(base: Base) -> float:
    return base.area()                      # not tied: a Square has its own area


def diamond(left: Left) -> str:
    return left.describe()                  # Left.describe (Both does not override it)


# ---- super() ----

def square_super() -> str:
    return Square().describe()              # Square.describe; the super() call is in shapes.py


# ---- a class is called ----

def constructors() -> None:
    Sized(1.0)                              # Sized.__init__; a Sized is made
    Small(1.0)                              # Sized.__init__; a Small is made
    Circle()                                # outside (object.__init__): no class of the package gives Circle an __init__
    Made()                                  # not tied: Made defines __new__


# ---- class method, static method ----

def class_method() -> Base:
    return Base.make()                      # Base.make


def class_method_below() -> Base:
    return Square.make()                    # Base.make, on Square


def static_method() -> int:
    return Base.unit()                      # Base.unit


def static_on_object(base: Base) -> int:
    return base.unit()                      # Base.unit (nothing below overrides it)


# ---- a call on a returned object ----

def on_returned() -> float:
    return build().area()                   # build, then Other.area by build's declared result


def on_returned_untyped() -> float:
    return build_untyped().area()           # build_untyped, then not tied


def on_returned_base() -> float:
    return build_base().area()              # build_base, then not tied (the Base it declares is a Square)


def chained(other: Other) -> float:
    return other.chain().chain().area()     # Other.chain twice, then Other.area


def module_variable() -> None:
    helpers.keeper.area()                   # not tied: helpers binds keeper twice (mypy would say Other.area)
    helpers.single.area()                   # Other.area


# ---- an attribute holding a function ----

class Holder:
    action = helper                         # a class attribute holding a function

    def __init__(self, function) -> None:
        self.handler = function
        self.shape = Other()

    def run(self) -> float:
        self.handler()                      # not tied
        self.action()                       # not tied
        return self.shape.area()            # Other.area

    def through_property(self) -> None:
        self.shape.maker()                  # not tied: a property; what it gives is called


def variable_holding() -> int:
    return alias()                          # not tied


def parameter_holding(helper) -> int:
    return helper()                         # not tied: the parameter, not helpers.helper


def local_holding() -> int:
    second = helper
    return second()                         # not tied: the local, not helpers.second


# ---- a name defined twice ----

def defined_twice() -> int:
    return twice()                          # not tied


def defined_in_two_branches() -> int:
    return either()                         # not tied


def imported_twice() -> int:
    return fallback()                       # not tied


def method_defined_twice(t: Twice) -> int:
    return t.turn()                         # not tied


def through_module() -> int:
    helpers.helper()                        # helpers.helper
    return helpers.twice()                  # not tied


# ---- getattr ----

def by_getattr(other: Other, name: str) -> None:
    getattr(other, "area")()                # not tied
    getattr(other, name)()                  # not tied


# ---- nested functions ----

def nested_never_called() -> int:
    def inner() -> int:
        return helper()                     # helper, inside a nested function
    return 1


def nested_called() -> int:
    def inner() -> int:
        return helper()                     # helper, inside a nested function
    inner()                                 # not tied: a nested function
    return second()                         # second, straight-line


def nested_returned():
    def inner() -> int:
        return helper()                     # helper, inside a nested function
    return inner


def in_lambda():
    return lambda: helper()                 # helper, inside a lambda


def in_comprehension(items: list) -> list:
    return [helper() for _ in sorted(items)]     # helper inside the comprehension; sorted() runs straight away


def class_inside():
    class Local:
        def method(self) -> int:
            return helper()                 # a call of Local.method, not of class_inside

        def again(self) -> int:
            return self.method()            # Local.method
    return Local()                          # the local class


# ---- where a call sits ----

def placed(flag: bool, items: list) -> None:
    helper()                                # straight-line
    if flag:
        second()                            # branch
    for _ in items:
        build()                             # loop
    try:
        cached()                            # try
    finally:
        pass
    with open(os.devnull) as handle:        # open(): straight-line
        handle.read()                       # with
    flag and helper()                       # branch (may not run)
    second() if flag else build()           # branch, twice
    helper()                                # straight-line again


def order() -> None:
    wrapped_result = second()
    print(helper(), build().area())         # runs: helper, build, area, print


# ---- outside the package, decorators, patched methods ----

def outside(items: list) -> None:
    len(items)                              # outside: builtins.len
    os.getcwd()                             # outside: os.getcwd
    items.append(1)                         # outside: builtins.list.append
    requests.get("x")                       # outside: requests.get (not installed; known by its import)


def decorated() -> None:
    wrapped()                               # not tied: an unknown decorator
    cached()                                # helpers.cached


def patch() -> None:
    Patched.spin = helper                   # type: ignore[assignment,method-assign]


def patched(p: Patched) -> int:
    return p.spin()                         # not tied: spin is assigned somewhere


def optional(other: Other | None) -> None:
    if other:
        other.area()                        # Other.area, in a branch


def several(thing: Other | Square) -> None:
    thing.area()                            # not tied: two classes


def both(b: Both) -> str:
    return b.describe()                     # Left.describe
