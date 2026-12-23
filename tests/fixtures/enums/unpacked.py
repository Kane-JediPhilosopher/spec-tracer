"""Enum members bound by unpacking on one line. One Enum and one class per form."""
from enum import Enum, IntEnum


class Mode(IntEnum):
    OFF, DIM, BRIGHT = range(3)


class Lamp:
    """A, B, C = range(3)"""

    def __init__(self):
        self.mode = Mode.OFF

    def up(self):
        if self.mode is Mode.OFF:
            self.mode = Mode.DIM
        elif self.mode is Mode.DIM:
            self.mode = Mode.BRIGHT

    def off(self):
        self.mode = Mode.OFF


class Gate(Enum):
    SHUT, AJAR = 1, 2


class Door:
    """A, B = 1, 2"""

    def __init__(self):
        self.gate = Gate.SHUT

    def open(self):
        if self.gate != Gate.SHUT:
            raise ValueError("already open")
        self.gate = Gate.AJAR

    def close(self):
        if self.gate == Gate.AJAR:
            self.gate = Gate.SHUT


class Phase(Enum):
    (DRAFT, REVIEW, FINAL) = range(1, 4)


class Paper:
    """(A, B, C) = range(1, 4): a parenthesised target"""

    def __init__(self):
        self.phase = Phase.DRAFT

    def submit(self):
        if self.phase is not Phase.DRAFT:
            return
        self.phase = Phase.REVIEW

    def accept(self):
        if self.phase in (Phase.REVIEW,):
            self.phase = Phase.FINAL

    def revise(self):
        if self.phase not in (Phase.DRAFT, Phase.FINAL):
            self.phase = Phase.DRAFT


class Slot(Enum):
    [FREE, HELD] = "fh"
    TAKEN = "t"


class Seat:
    """[A, B] = "fh": a list target and a string, next to a member on its own line"""

    def __init__(self):
        self.slot = Slot.FREE

    def hold(self):
        if self.slot is Slot.FREE:
            self.slot = Slot.HELD

    def take(self):
        if self.slot is Slot.HELD:
            self.slot = Slot.TAKEN

    def release(self):
        self.slot = Slot.FREE


class Tier(Enum):
    BASIC, PLUS, *EXTRAS = range(4)


class Plan:
    """A, B, *C = range(4): C is one member (its value is the list [2, 3])"""

    def __init__(self):
        self.tier = Tier.BASIC

    def upgrade(self):
        if self.tier is Tier.BASIC:
            self.tier = Tier.PLUS
        elif self.tier is Tier.PLUS:
            self.tier = Tier.EXTRAS

    def cancel(self):
        if self.tier is Tier.BASIC:
            return
        self.tier = Tier.BASIC
