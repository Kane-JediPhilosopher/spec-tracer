from enum import Enum


class Light(Enum):
    RED = "r"
    AMBER = "a"
    GREEN = "g"


RED = Light.RED
AMBER = Light.AMBER
GO = Light.GREEN        # an alias under another name: the state is still GREEN


class Signal:
    """Module-level aliases of Enum members."""

    def __init__(self) -> None:
        self.light = RED

    def advance(self) -> None:
        if self.light is RED:
            self.light = GO
        elif self.light == GO:
            self.light = AMBER
        else:
            self.light = Light.RED

    def fail(self) -> None:
        if self.light not in (RED, AMBER):
            self.light = AMBER
