"""Run 22: imports made inside a function, under the name of a class the module also imports."""
from .parts import Wheel


class FunctionImport:
    def run(self):
        from fractions import Fraction as Wheel      # not the class Wheel
        return Wheel(1)


class FunctionImportOfAnotherClass:
    def run(self):
        from .parts import Engine as Wheel      # the class Engine, under Wheel's name
        return Wheel()


class FunctionImportOfTheSameClass:
    def run(self):
        from .parts import Wheel      # the class itself, imported again
        return Wheel()


class ReadsBeside:
    def run(self):
        return Wheel()      # the module's own import: the class
