"""Run 22: a name that reaches the module through a star import. The scope analysis sees no binding
of the name here and has no opinion; mypy's reading stands."""
from .parts import *      # noqa: F401,F403


class ThroughStar:
    def run(self):
        return Wheel()      # noqa: F405
