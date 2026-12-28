import enum


class Light(enum.Enum):
    RED = 1
    GREEN = 2


class Signal:
    def __init__(self):
        self.light = Light.RED

    def go(self):
        if self.light is Light.RED:
            self.light = Light.GREEN


class Lamp:
    def other(self, signal: Signal):
        return signal
