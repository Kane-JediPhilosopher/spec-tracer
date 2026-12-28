from enum import Enum


def _codes():
    return 1, 2


class Signal(Enum):
    STOP = 0
    GO, WAIT = _codes()


class Crossing:
    """GO and WAIT are bound by a call the tool cannot read: unread members, not states."""

    def __init__(self):
        self.signal = Signal.STOP

    def halt(self):
        self.signal = Signal.STOP

    def release(self):
        self.signal = Signal.GO


class Phase(Enum):
    IDLE = 1
    OPEN = 2
    SHUT = 3


class Channel:
    """The transition IDLE to OPEN is made only in a subclass."""

    def __init__(self):
        self.phase = Phase.IDLE

    def shut(self):
        if self.phase is Phase.OPEN:
            self.phase = Phase.SHUT


class Client(Channel):
    def handshake(self):
        self.phase = Phase.OPEN


class Door:
    """Everything is read: no unknown entry."""

    def __init__(self):
        self.leaf = Phase.SHUT

    def open(self):
        if self.leaf is Phase.SHUT:
            self.leaf = Phase.OPEN

    def close(self):
        if self.leaf is Phase.OPEN:
            self.leaf = Phase.SHUT


class Tap:
    """One unknown entry, and it belongs to restore."""

    def __init__(self):
        self.flow = Phase.SHUT

    def open(self):
        if self.flow is Phase.SHUT:
            self.flow = Phase.OPEN

    def close(self):
        if self.flow is Phase.OPEN:
            self.flow = Phase.SHUT

    def restore(self, saved):
        self.flow = saved


class Lazy:
    """The only unknown entry is about the state at creation."""

    def start(self):
        self.gear = Phase.OPEN

    def stop(self):
        if self.gear is Phase.OPEN:
            self.gear = Phase.SHUT


class Pump:
    """The field is also written from outside the class."""

    def __init__(self):
        self.valve = Phase.IDLE

    def run(self):
        if self.valve is Phase.IDLE:
            self.valve = Phase.OPEN


def trip(pump):
    pump.valve = Phase.SHUT
