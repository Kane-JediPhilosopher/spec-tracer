"""Run 25 fixture: state changes the tool cannot vouch for. Every class is small enough to read at a glance;
the comment on a line says what really happens when the code runs."""
from enum import Enum


class Mode(Enum):
    A = 1
    B = 2
    C = 3


class Status(Enum):
    STOPPED = 1
    STARTED = 2
    WORKING = 3


# ---- fault 1: setters that do not simply store the value ----

class CallForm:
    """property(get, set) in call form; the setter ignores the value it is given."""

    def __init__(self):
        self._mode = Mode.A

    def _get(self):
        return self._mode

    def _set(self, value):
        self._mode = Mode.A

    mode = property(_get, _set)

    def go(self):
        self._mode = Mode.B

    def odd(self):
        self.mode = Mode.C            # the object is never in C


class Refuser:
    """A property the tool does not link (its getter computes); the setter refuses C."""

    def __init__(self):
        self._level = Mode.A

    @property
    def level(self):
        return self._level or Mode.A

    @level.setter
    def level(self, value):
        if value is Mode.C:
            return
        self._level = value

    def go(self):
        self._level = Mode.B

    def odd(self):
        self.level = Mode.C           # refused: never C


class Latch:
    """__setattr__ turns C into A."""

    def __init__(self):
        self.z = Mode.A

    def __setattr__(self, name, value):
        if name == "z" and value is Mode.C:
            value = Mode.A
        object.__setattr__(self, name, value)

    def go(self):
        self.z = Mode.B

    def odd(self):
        self.z = Mode.C               # stored as A: never C


class ChildLatch(Latch):
    """Inherits the __setattr__ of Latch; its own field passes through it too."""

    def flip(self):
        self.k = Mode.B

    def back(self):
        self.k = Mode.A


class GearBase:
    def __init__(self):
        self._gear = Mode.A

    @property
    def gear(self):
        return self._gear or Mode.A

    @gear.setter
    def gear(self, value):
        if value is Mode.C:
            return
        self._gear = value


class Car(GearBase):
    """Writes through a property defined in its base class, whose setter refuses C."""

    def shift(self):
        self.gear = Mode.B

    def jam(self):
        self.gear = Mode.C            # refused: never C


# ---- controls for fault 1: nothing here is odd ----

class Plain:
    mode = Mode.A                     # a plain default in the class body

    def go(self):
        self.mode = Mode.B

    def back(self):
        self.mode = Mode.A


class Stored:
    """A property that only stores: linked by the Run 20 rules, read as before."""

    def __init__(self):
        self._stage = Mode.A

    @property
    def stage(self):
        return self._stage

    @stage.setter
    def stage(self, value):
        self._stage = value

    def go(self):
        self.stage = Mode.B

    def back(self):
        self.stage = Mode.A


# ---- fault 2: a path that an argument switches off ----

class Sched:
    """The shape seen in rq: work() calls acquire() with the default, so it never reaches start()."""

    def __init__(self):
        self.status = Status.STOPPED
        self.alive = False

    def start(self):
        self.status = Status.STARTED

    def stop(self):
        self.status = Status.STOPPED

    def acquire(self, auto_start=False):
        if auto_start:
            if not self.alive:
                self.start()

    def tick(self):
        self.status = Status.WORKING
        self.status = Status.STARTED

    def work(self):
        self.acquire()                # auto_start is False: start() is not reached from here
        self.tick()


class Valve:
    """The only write of C sits under a parameter that no caller sets."""

    def __init__(self):
        self.pos = Mode.A

    def open(self):
        self.pos = Mode.B

    def shut(self):
        self._settle()                # vent is False: never C
        self.pos = Mode.A

    def _settle(self, vent=False):
        if vent:
            self.pos = Mode.C


class Alarm:
    """An early return on a parameter switches off the write after it."""

    def __init__(self):
        self.level = Mode.A

    def _arm(self, force):
        if not force:
            return
        self.level = Mode.B

    def test(self):
        self._arm(False)              # returns at once: never B from here

    def reset(self):
        self.level = Mode.A


class Boot:
    """The initial state: __init__ calls a helper with its default, so B is never the first state."""

    def __init__(self):
        self.temp = Mode.A
        self._warm()

    def _warm(self, fast=False):
        if fast:
            self.temp = Mode.B

    def cool(self):
        self.temp = Mode.A


# ---- controls for fault 2 ----

class Gate:
    """A parameter of the entry method itself: some caller may pass either value, so both writes count."""

    def __init__(self):
        self.pos = Mode.A

    def move(self, wide=False):
        if wide:
            self.pos = Mode.B
        else:
            self.pos = Mode.C


class Relay:
    """A followed call whose parameter decides nothing about the state."""

    def __init__(self):
        self.mode = Mode.A

    def _set(self, why):
        if why:
            print(why)
        self.mode = Mode.B

    def fire(self):
        self._set("fired")

    def clear(self):
        self.mode = Mode.A


class Feed:
    """A followed call that is given a run-time value: either branch may be taken."""

    def __init__(self):
        self.mode = Mode.A

    def _handle(self, frame):
        if frame is None:
            self.mode = Mode.C
        else:
            self.mode = Mode.B

    def push(self, frame):
        self._handle(frame)

    def clear(self):
        self.mode = Mode.A
