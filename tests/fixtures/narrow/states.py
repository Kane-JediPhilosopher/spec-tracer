from enum import Enum


def pair():
    return 3, 4


class Phase(Enum):
    IDLE = 1
    RUNNING = 2
    PAUSED = 3
    DONE = 4
    FAILED = 5


class Latch(Enum):
    SHUT = 1
    OPEN = 2
    SEALED = 3
    BROKEN = 4


class Flow(Enum):
    CLOSED = 1
    HALF = 2
    FULL = 3


class Glow(Enum):
    OFF = 0
    ON = 1
    DIM, BRIGHT = pair()                # a statement the tool cannot read: DIM and BRIGHT are unread members


SEALED = Latch.SEALED                   # a module-level name for a member
