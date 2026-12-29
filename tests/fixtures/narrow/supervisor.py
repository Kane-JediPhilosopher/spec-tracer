from .states import Flow, Phase


def pick():
    return Flow.HALF


def abort(job):
    job.phase = Phase.FAILED                        # an outside write of a state that can be read


def adjust(valve):
    valve.flow = pick()                             # an outside write of a value that cannot be read


def turn(dial):
    dial.level = Flow.HALF                          # through a property: the setter stores FULL, not HALF
