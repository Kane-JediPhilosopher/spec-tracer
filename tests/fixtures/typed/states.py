"""The state side: faults 8, 9, 11 and 16."""
import enum
import sys

from .parts import Job, Other, Special, Status


class Speed(enum.Enum):
    STOPPED = 0
    QUICK = 1
    FAST = QUICK                # another name for QUICK
    SLOW = CRAWL = 2            # CRAWL is another name for SLOW
    TOP = 7
    MAX = 7                     # the same value as TOP: another name for it


class Fan:
    def __init__(self):
        self.speed = Speed.STOPPED

    def spin(self):
        if self.speed is Speed.QUICK:
            return
        self.speed = Speed.FAST                     # never from QUICK: FAST is QUICK

    def crawl(self):
        self.speed = Speed.CRAWL

    def stop(self):
        if getattr(self, "speed") is getattr(Speed, "SLOW"):
            self.speed = Speed.STOPPED              # only from SLOW

    def top(self):
        if self.speed is Speed.TOP:
            self.speed = Speed.MAX                  # TOP to TOP


class Code(enum.Enum):
    """Its own __new__ decides the values, so equal literals may not make an alias here."""

    def __new__(cls, text):
        member = object.__new__(cls)
        member._value_ = len(cls.__members__) + 1
        return member

    A = "x"
    B = "x"                                         # at: odd-alias


class Dial:
    def __init__(self):
        self.code = Code.A

    def turn(self):
        self.code = Code.B                          # at: odd-write

    def back(self):
        self.code = Code.A


if sys.version_info >= (3, 0):
    class Phase(enum.Enum):
        IDLE = 1
        BUSY = 2

    class Worker:                                   # at: under-if
        def __init__(self):
            self.phase = Phase.IDLE

        def start(self):
            if self.phase is Phase.IDLE:
                self.phase = Phase.BUSY

        def finish(self):
            self.phase = Phase.IDLE

try:
    import no_such_library_for_spec_tracer
except ImportError:
    class Fallback:                                 # at: under-try
        def __init__(self):
            self.phase = Phase.IDLE

        def run(self):
            self.phase = Phase.BUSY

if sys.platform == "win32":
    class Twin:
        def __init__(self):
            self.phase = Phase.IDLE

        def run(self):
            self.phase = Phase.BUSY
else:
    class Twin:
        def __init__(self):
            self.phase = Phase.BUSY

        def run(self):
            self.phase = Phase.IDLE


def typed_same(job: Job):
    job.status = Status.NEW                         # at: write-job


def typed_child(job: Special):
    job.status = Status.NEW                         # at: write-special


def typed_other(other: Other):
    other.status = 3                                # at: write-other


def untyped(thing):
    thing.status = 4                                # at: write-untyped


def on_the_class():
    Job.status = Status.DONE                        # at: write-class


def maybe(job: "Job | None", other: "Other | None"):
    if job and other:
        job.status = Status.DONE                    # at: write-optional
        other.status = 5                            # at: write-optional-other


def local_child():
    class Quiet(Job):
        def reset(self):
            self.status = Status.NEW                # at: write-local-child

    return Quiet
