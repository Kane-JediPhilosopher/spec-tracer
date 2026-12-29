from .states import Flow


def reset(gauge, Flow=None):                        # a parameter under the Enum's name: the value written is not read
    gauge.reading = Flow.HALF
