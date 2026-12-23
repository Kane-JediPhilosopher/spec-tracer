"""What must not be read as a state, or must be listed as unknown."""
from enum import Enum


class Levels:
    LOW, MID, HIGH = range(3)


class Tank:
    """Unpacking in a class that is not an Enum: no states, no state field."""

    def __init__(self):
        self.level = Levels.LOW

    def fill(self):
        self.level = Levels.HIGH

    def drain(self):
        self.level = Levels.LOW


class Colour(Enum):
    RED = 1
    BLUE = 2


class Config:
    RED = "red"


class Brush:
    """self.X.Y where X is not an Enum: an unknown write."""

    Palette = Config

    def __init__(self, helper):
        self.helper = helper
        self.colour = Colour.RED

    def dip(self):
        self.colour = Colour.BLUE

    def borrow(self):
        self.colour = self.helper.RED

    def reset(self):
        self.colour = self.Palette.RED

    def guess(self):
        self.colour = self.missing.BLUE


class Swap:
    """self.Kind is also assigned on the object, so self.Kind.X cannot be read."""

    Kind = Colour

    def __init__(self, kind=None):
        if kind is not None:
            self.Kind = kind
        self.colour = Colour.RED

    def paint(self):
        self.colour = self.Kind.BLUE


class Shape:
    """A subclass binds Fill again, so self.Fill.X cannot be read here."""

    class Fill(Enum):
        EMPTY = 0
        SOLID = 1

    def __init__(self):
        self.fill = Shape.Fill.EMPTY

    def paint(self):
        self.fill = self.Fill.SOLID

    def wipe(self):
        self.fill = Shape.Fill.EMPTY


class Square(Shape):
    class Fill(Enum):
        EMPTY = 0
        HATCHED = 1


def _codes():
    return 1, 2


class Signal(Enum):
    STOP = 0
    GO, WAIT = _codes()


class Crossing:
    """Two members of the Enum are bound by a call: listed as unknown, not made states."""

    def __init__(self):
        self.signal = Signal.STOP

    def release(self):
        self.signal = Signal.GO

    def halt(self):
        self.signal = Signal.STOP


class Beat(Enum):
    TICK, TOCK = _codes()


class Clock:
    """No member of the Enum can be read: a state field with no states, every write unknown."""

    def __init__(self):
        self.beat = Beat.TICK

    def swing(self):
        self.beat = Beat.TOCK


SIZE = 2
PAIR = (6, 7)


class Notch(Enum):
    ZERO = 0
    ONE, TWO = range(1, 1 + SIZE)
    (THREE, FOUR), FIVE = (3, 4), 5
    SIX, SEVEN = [*PAIR]


class Dial:
    """range() of an expression, a nested target, and a starred value: none is read."""

    def __init__(self):
        self.notch = Notch.ZERO

    def turn(self):
        self.notch = Notch.ONE

    def back(self):
        if self.notch is Notch.FIVE:
            self.notch = Notch.ZERO
