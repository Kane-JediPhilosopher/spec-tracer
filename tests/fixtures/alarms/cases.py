from typing import NamedTuple

from .parts import Engine, Flags, Wheel


class Compat(Flags):                    # a base whose name is deleted at the end of the module: still Flags here
    pass


class ReadsDeleted:
    def build(self):
        return Wheel()                  # Wheel is deleted at module level below; the name never stood for another class


class Holder:
    class Actions(NamedTuple):          # a class kept in the class body (the shape found in pyparsing)
        first: object
        second: object

    class Plain:
        pass

    def __init__(self) -> None:         # annotated, as in pyparsing: mypy then reads self.Actions as the class itself
        self.actions = self.Actions(None, None)     # reached through the type of self; "self" is a parameter, and mypy agrees
        self.plain = self.Plain()


class Swapper:
    class Plain:
        pass

    def swapped(self, other: "Lookalike") -> None:
        self = other                    # "self" is bound again: by now it is another object, and the alarm is true
        self.kept = self.Plain()        # Lookalike.Plain at run time, which mypy reads as Swapper.Plain


class Nested:
    class Plain:
        pass

    def outer(self, other: "Lookalike") -> None:
        def helper(self) -> None:       # a function inside the method, with a parameter of its own called self
            self.kept = self.Plain()    # whatever helper is called with: here Lookalike.Plain

        helper(other)


class Lookalike:
    class Plain:
        pass


class Shadowed:
    def build(self, Engine):
        return Engine()                 # a parameter under the class's name: a true alarm, must stay unknown


class Rebound:
    def build(self):
        return Flags2()                 # bound twice at module level below: a true alarm


class Flags2:
    pass


Flags2 = Engine                         # a true rebinding
del Flags, Wheel
