from .states import SEALED, Flow, Glow, Latch, Phase


class Job:
    """One outside write (supervisor.abort) leaves the field at FAILED."""

    def __init__(self):
        self.phase = Phase.IDLE

    def start(self):
        if self.phase is Phase.IDLE:
            self.phase = Phase.RUNNING

    def pause(self):
        if self.phase is Phase.RUNNING:
            self.phase = Phase.PAUSED

    def settle(self, hook):
        if self.phase is Phase.RUNNING:
            hook(self)                              # may be supervisor.abort: the outside write, in the middle of settle
            if self.phase is Phase.FAILED:
                self.phase = Phase.IDLE             # so RUNNING --> IDLE by settle is true, and the tool has no fact for it

    def relay(self):
        self.forward()                              # not a method of this class body: code that is not read


class Door:
    """One subclass write (VaultDoor.seal) leaves the field at SEALED. Nothing here is unread."""

    def __init__(self):
        self.state = Latch.SHUT

    def open(self):
        if self.state is Latch.SHUT:
            self.state = Latch.OPEN

    def shut(self):
        if self.state is Latch.OPEN:
            self.state = Latch.SHUT


class VaultDoor(Door):
    def seal(self):
        self.state = Latch.SEALED


class StrongDoor(Door):
    def lock(self):
        self.state = SEALED                         # the same state, written through a module-level name


class Valve:
    """One outside write of a value that cannot be read (supervisor.adjust)."""

    def __init__(self):
        self.flow = Flow.CLOSED

    def open(self):
        if self.flow is Flow.CLOSED:
            self.flow = Flow.FULL


class Gauge:
    """One outside write of Flow.HALF, in a file that binds the name Flow a second time (shadowed.py)."""

    def __init__(self):
        self.reading = Flow.CLOSED

    def rise(self):
        if self.reading is Flow.CLOSED:
            self.reading = Flow.FULL


class Dial:
    """One outside write through a property whose setter changes the value (supervisor.turn)."""

    def __init__(self):
        self._level = Flow.CLOSED

    @property
    def level(self):
        return self._level

    @level.setter
    def level(self, value):
        self._level = Flow.FULL if value is Flow.HALF else value

    def close(self):
        if self._level is Flow.FULL:
            self._level = Flow.CLOSED


class Lamp:
    """Nothing here can be confirmed from a diagram that draws only what the tool is unsure of."""

    def __init__(self):
        self.glow = Glow.OFF

    def _set(self, on=False):
        if on:
            self.glow = Glow.ON

    def poke(self):
        self._set()                                 # the default switches the write off: OFF --> ON by poke is unvouched
