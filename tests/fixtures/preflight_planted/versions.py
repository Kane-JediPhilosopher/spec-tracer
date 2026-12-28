"""Planted: classes with a state-like field, and an Enum, under an if or try at the top of the file."""
import enum
import sys

if sys.version_info >= (3, 11):
    class Phase(enum.Enum):
        OPEN = 1
        SHUT = 2

    class Door:
        def __init__(self):
            self.phase = Phase.SHUT

        def open(self):
            self.phase = Phase.OPEN
else:
    Phase = None

try:
    import fastlib
except ImportError:
    class Fallback:
        def __init__(self):
            self.light = "red"

        def go(self):
            self.light = "green"
