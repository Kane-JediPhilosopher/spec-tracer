"""The link side: faults 6, 7, 9 and 15."""
from . import parts
from .parts import Engine, Wheel


class Base:
    def __init__(self):
        self.count = 0

    def go(self):
        return 1


class Car(Base):
    factory = None
    kind: type = object

    def __init__(self, maker):
        Base.__init__(self)
        self.maker = maker

    @property
    def size(self):
        return self._size

    @size.setter                                    # at: setter
    def size(self, value):
        self._size = value

    def go(self):
        super(Car, self).__init__()                 # at: super
        super(Car, self).go()
        a = self.factory()                          # at: stored-none
        b = self.kind()                             # at: stored-type
        return a, b


class Holder:
    factory = Wheel


class User(Holder):
    """Names neither Wheel nor parts; the class it builds is kept in an attribute by its parent."""

    def make(self):
        return self.factory()                       # at: stored-typed


class ByName:
    def fixed(self):
        return getattr(parts, "Engine")             # at: getattr-constant

    def nested(self):
        return getattr(Wheel, "Rim")                # at: getattr-nested


class Computed:
    def any(self, name):
        return getattr(parts, name)                 # at: getattr-computed


class Plain:
    """getattr with a computed name on an object whose class holds no class: nothing to list."""

    def read(self, name):
        return getattr(self, name)


def build():
    class Inner(Base):                              # at: local-class
        def use(self):
            return Engine()

    class Deeper(Inner):
        pass

    return Deeper


def rebinding(flag):
    class Twice:                                    # at: local-twice
        pass

    Twice = flag or Twice

    class Leans(Twice):                             # the name is bound twice here: not the class for sure
        pass

    return Leans
