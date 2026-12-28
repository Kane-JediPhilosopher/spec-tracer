"""Run 22: the name is bound again at module level, in the module that uses it, after the classes."""
from .parts import Wheel, make


class ReadsRebound:
    def run(self):
        return Wheel()      # when run() is called, Wheel is whatever make() gave below


class AnnotatesRebound:
    def run(self, wheel: Wheel) -> None:
        pass


class InheritsRebound(Wheel):       # true when this line runs; the check does not follow the order of statements
    pass


Wheel = make()
