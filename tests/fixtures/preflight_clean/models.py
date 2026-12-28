"""Clean: a state field at the top level, plain setters, lookups with fixed names."""
import enum
import sys

counter = 0


class Phase(enum.Enum):
    NEW = 1
    DONE = 2


class Part:
    pass


class Job:
    def __init__(self, callback):
        self.phase = Phase.NEW
        self.callback = callback
        self.part = Part()
        self._size = 0
        self._name = ""

    def finish(self):
        self.phase = Phase.DONE
        self.callback()
        return self.factory()

    def factory(self):
        return Part()

    @property
    def size(self):
        return self._size

    @size.setter
    def size(self, value):
        self._size = max(0, value)

    def _get_name(self):
        return self._name

    def _set_name(self, value):
        text = str(value)
        self._name = text.strip()

    name = property(_get_name, _set_name)
    shown = property(_get_name)

    def describe(self):
        return getattr(self, "phase"), getattr(self, "missing", None), hasattr(self, "part")


if sys.platform == "win32":
    class Separator:
        def join(self, parts):
            return "\\".join(parts)
else:
    class Separator:
        def join(self, parts):
            return "/".join(parts)


def count():
    global counter
    counter += 1
    return counter


def read_only(job):
    global Part
    return Part()
