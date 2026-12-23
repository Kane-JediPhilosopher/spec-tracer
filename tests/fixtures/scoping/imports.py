"""Run 11: imports made inside a function. Such an import binds the name in that function only."""
from .parts import Wheel


class FunctionImport:
    def run(self):
        from decimal import Decimal as Wheel       # not the class Wheel
        return Wheel(1)


class ReadsBeside:
    def run(self):
        return Wheel()      # the module's own import: the class, whatever FunctionImport.run imports


class LazyImport:
    def run(self):
        from .parts import Engine      # an import inside a function is still an import of the class
        return Engine()
