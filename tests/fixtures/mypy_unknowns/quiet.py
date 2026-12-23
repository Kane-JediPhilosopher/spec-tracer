"""A file that switches mypy's errors off for itself."""
# mypy: ignore-errors
from .parts import Wheel


class Quiet:
    def run(self) -> Wheel:
        return Wheel()
