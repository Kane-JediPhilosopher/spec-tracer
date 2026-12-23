"""A file the standard parser reads and mypy refuses: "break" outside a loop stops mypy."""
from .parts import Wheel


class Broken:
    def run(self) -> Wheel:
        return Wheel()


if Wheel:
    break
