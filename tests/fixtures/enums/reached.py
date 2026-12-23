"""Enum members reached through the object or the class. One class per form."""
from enum import Enum


class JobStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    DONE = "done"


class Pool:
    """self.Status.X, Status an Enum defined in the class (its members unpacked)"""

    class Status(Enum):
        IDLE, STARTED, STOPPED = range(3)

    def __init__(self):
        self.status = self.Status.IDLE

    def start(self):
        if self.status == self.Status.STOPPED:
            raise RuntimeError("stopped for good")
        self.status = self.Status.STARTED

    def stop(self):
        if self.status != self.Status.STARTED:
            return
        self.status = self.Status.STOPPED


class Scheduler:
    """self.Status.X, Status a class-level name bound to an Enum"""

    Status = JobStatus

    def __init__(self):
        self._status = self.Status.QUEUED

    def run(self):
        if self._status is self.Status.QUEUED:
            self._status = self.Status.RUNNING

    def finish(self):
        if self._status in (self.Status.RUNNING,):
            self._status = self.Status.DONE

    def requeue(self):
        if self._status not in (self.Status.QUEUED, self.Status.RUNNING):
            self._status = self.Status.QUEUED


class Printer:
    """type(self).Status.X and self.__class__.Status.X"""

    class Status(Enum):
        READY = 1
        PRINTING = 2
        JAMMED = 3

    def __init__(self):
        self.status = type(self).Status.READY

    def print_(self):
        if self.status is not type(self).Status.READY:
            raise RuntimeError("busy")
        self.status = type(self).Status.PRINTING

    def done(self):
        if self.status is self.__class__.Status.PRINTING:
            self.status = self.__class__.Status.READY

    def jam(self):
        self.status = type(self).Status.JAMMED

    def clear(self):
        if self.status == type(self).Status.JAMMED:
            self.status = type(self).Status.READY


class Sensor:
    """cls.Status.X, with cls = type(self)"""

    class Status(Enum):
        COLD = 0
        WARM = 1

    def __init__(self):
        cls = type(self)
        self.status = cls.Status.COLD

    def heat(self):
        cls = type(self)
        if self.status is cls.Status.COLD:
            self.status = cls.Status.WARM

    def cool(self):
        cls = self.__class__
        self.status = cls.Status.COLD


class Device:
    """Holds the Enum for its subclasses; has no state field of its own."""

    class Power(Enum):
        OFF = 0
        ON = 1
        SLEEP = 2


class Radio(Device):
    """Owner.Status.X and self.Status.X, Status defined in an ancestor"""

    def __init__(self):
        self.power = Radio.Power.OFF

    def switch_on(self):
        if self.power is Radio.Power.OFF:
            self.power = Radio.Power.ON

    def sleep(self):
        if self.power is self.Power.ON:
            self.power = self.Power.SLEEP

    def switch_off(self):
        self.power = Device.Power.OFF


class Ticket:
    """A default in the class body: Status.X, Status bound in that body"""

    class Status(Enum):
        NEW, CLOSED = 1, 2

    status = Status.NEW

    def close(self):
        if self.status is self.Status.NEW:
            self.status = self.Status.CLOSED
