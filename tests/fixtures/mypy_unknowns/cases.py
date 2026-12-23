"""Each class has one thing mypy does not resolve, except the last three."""
import sys
import typing as t

from .nowhere import Ghost      # there is no such module
from .parts import Base, Engine, Wheel, make

Flexible: t.Any = make()
WheelOrNone = t.Optional[Wheel]


class SkippedBlock:
    """mypy skips a block it considers unreachable for the Python version it analyses for."""

    def run(self):
        if sys.version_info < (3, 0):
            return Wheel()
        return None


class AnyBase(Flexible):
    """A base that mypy types as Any."""


class ComputedBase(make()):
    """A base computed at run time."""


class AnyName:
    """A call on a name typed as Any."""

    def run(self, thing: t.Any):
        return thing.build()


class UndefinedAnnotation:
    def run(self, item: Missing) -> None:  # noqa: F821
        pass


class UndefinedName:
    def run(self):
        return Nowhere()  # noqa: F821


class LostImport:
    """A name imported from a module of the package that does not exist."""

    def run(self):
        return Ghost()


class UsedBeforeDefinition:
    def run(self):
        first = Wheel       # UnboundLocalError when run; mypy alone takes this for the class
        Wheel = first
        return Wheel


class ThroughAlias:
    """Fully read: the alias stands for Wheel."""

    def run(self, wheel: WheelOrNone) -> None:
        pass


class Plain:
    """Fully read: nothing unknown here."""

    def run(self) -> Engine:
        return Engine()


if sys.platform == "no-such-platform":
    class OtherPlatform(Base):
        """A class in a block mypy skips."""
