"""Forms that must not be read as one field, or whose writes must be listed as unknown."""
import functools
from enum import Enum


class Stage(Enum):
    NEW = 1
    ACTIVE = 2
    DONE = 3


class Meter:
    """The getter computes its value: not linked."""

    def __init__(self):
        self._stage = Stage.NEW

    @property
    def stage(self):
        return self._stage or Stage.NEW

    def bump(self):
        if self.stage is Stage.NEW:
            self._stage = Stage.ACTIVE

    def end(self):
        self._stage = Stage.DONE


class Tally:
    """The getter does something before it returns: not linked."""

    def __init__(self):
        self._stage = Stage.NEW
        self.reads = 0

    @property
    def stage(self):
        self.reads += 1
        return self._stage

    def bump(self):
        if self.stage is Stage.NEW:
            self._stage = Stage.ACTIVE


class Proxy:
    """The getter returns an attribute of another object: not linked."""

    def __init__(self, inner):
        self.inner = inner
        self._stage = Stage.NEW

    @property
    def stage(self):
        return self.inner._stage

    def bump(self):
        if self.stage is Stage.NEW:
            self._stage = Stage.ACTIVE


class Memo:
    """Not @property: a cached value is not the attribute. Not linked."""

    def __init__(self):
        self._stage = Stage.NEW

    @functools.cached_property
    def stage(self):
        return self._stage

    def bump(self):
        if self.stage is Stage.NEW:
            self._stage = Stage.ACTIVE


class Valve:
    """The setter writes only under a condition: a write through the property is unknown."""

    def __init__(self):
        self._stage = Stage.NEW

    @property
    def stage(self):
        return self._stage

    @stage.setter
    def stage(self, value):
        if value is not None:
            self._stage = value

    def open(self):
        if self._stage is Stage.NEW:
            self.stage = Stage.ACTIVE

    def shut(self):
        self._stage = Stage.DONE


class Coerce:
    """The setter changes the value on its way in: a write through the property is unknown."""

    def __init__(self):
        self._stage = Stage.NEW

    @property
    def stage(self):
        return self._stage

    @stage.setter
    def stage(self, value):
        self._stage = Stage(value)

    def advance(self):
        self.stage = Stage.ACTIVE


class Line:
    """The setter records the change, then makes one plain assignment. Under the default rule that is
    more than one plain assignment, so writes through the property are unknown; under "loose" they are
    plain writes."""

    def __init__(self, log):
        self.log = log
        self.stage = Stage.NEW

    @property
    def stage(self):
        return self._stage

    @stage.setter
    def stage(self, value):
        if self.log is not None:
            self.log.append(value)
        self._stage = value

    def dial(self):
        if self._stage is not Stage.NEW:
            raise RuntimeError("busy")
        self.stage = Stage.ACTIVE

    def drop(self):
        self.stage = Stage.DONE


class Chatty:
    """The setter calls a method of the object beside its assignment: unknown under both rules."""

    def __init__(self):
        self._stage = Stage.NEW

    @property
    def stage(self):
        return self._stage

    @stage.setter
    def stage(self, value):
        self._stage = value
        self.changed()

    def changed(self):
        pass

    def advance(self):
        self.stage = Stage.ACTIVE


class Sealed:
    """No setter, yet a method assigns through the property: listed as unknown, not dropped."""

    def __init__(self):
        self._stage = Stage.NEW

    @property
    def stage(self):
        return self._stage

    def force(self):
        self.stage = Stage.DONE

    def step(self):
        self._stage = Stage.ACTIVE


class Twin:
    """Two properties return the same attribute: neither is linked, and the machine says so."""

    def __init__(self):
        self._stage = Stage.NEW

    @property
    def stage(self):
        return self._stage

    @property
    def phase(self):
        return self._stage

    def go(self):
        if self.stage is Stage.NEW:
            self._stage = Stage.ACTIVE


class Trunk:
    """Linked (getter only). Its field is also written from a subclass and from outside, under both names."""

    def __init__(self):
        self._rank = Stage.NEW

    @property
    def rank(self):
        return self._rank

    def begin(self):
        if self.rank is Stage.NEW:
            self._rank = Stage.ACTIVE


class Branch(Trunk):
    def skip(self):
        self._rank = Stage.DONE


def demote(thing):
    thing._rank = Stage.NEW


def promote(thing):
    thing.rank = Stage.DONE


class Plain:
    """A subclass defines the property again: not linked."""

    def __init__(self):
        self._level = Stage.NEW

    @property
    def level(self):
        return self._level

    def climb(self):
        if self.level is Stage.NEW:
            self._level = Stage.ACTIVE


class Odd(Plain):
    @property
    def level(self):
        return Stage.DONE
