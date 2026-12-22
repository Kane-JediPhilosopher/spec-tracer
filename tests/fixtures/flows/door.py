from enum import Enum


class Lock(Enum):
    OPEN = "open"
    CLOSED = "closed"
    LOCKED = "locked"


class Door:
    def __init__(self) -> None:
        self.lock = Lock.CLOSED

    def open(self) -> None:
        if self.lock is Lock.CLOSED:
            self.lock = Lock.OPEN

    def restore(self, saved) -> None:
        self.lock = saved


def force(door) -> None:
    door.lock = Lock.OPEN
