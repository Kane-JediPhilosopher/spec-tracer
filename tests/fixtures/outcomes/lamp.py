from enum import Enum


class Mode(Enum):
    OFF = 0
    ON = 1
    BROKEN = 2


class Lamp:
    """Every write to mode is a plain member of Mode."""

    def __init__(self) -> None:
        self.mode = Mode.OFF

    def switch_on(self) -> None:
        if self.mode is Mode.OFF:
            self.mode = Mode.ON

    def switch_off(self) -> None:
        if self.mode is Mode.ON:
            self.mode = Mode.OFF


class Dimmer:
    """One write to level whose value is not known here."""

    def __init__(self) -> None:
        self.level = Mode.OFF

    def switch_on(self) -> None:
        if self.level is Mode.OFF:
            self.level = Mode.ON

    def restore(self, saved) -> None:
        self.level = saved
