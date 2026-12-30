"""The classes the cases call."""
from __future__ import annotations


class Base:
    def describe(self) -> str:
        return "base"

    def area(self) -> float:
        return 0.0

    @classmethod
    def make(cls) -> "Base":
        return cls()

    @staticmethod
    def unit() -> int:
        return 1


class Square(Base):
    def area(self) -> float:                # overrides Base.area
        return 1.0

    def describe(self) -> str:
        return super().describe()           # Base.describe, in every class below Square (there is none)


class Circle(Base):                         # overrides nothing
    pass


class Left(Base):
    def describe(self) -> str:
        return super().describe()           # Base.describe in a Left, Right.describe in a Both: not tied


class Right(Base):
    def describe(self) -> str:
        return "right"


class Both(Left, Right):
    pass


class Other:                                # no relation to Base
    def area(self) -> float:
        return 2.0

    @property
    def maker(self):
        return Other

    def chain(self) -> "Other":
        return self


class Patched:
    def spin(self) -> int:
        return 1


class Twice:
    def turn(self) -> int:
        return 1

    def turn(self) -> int:                  # type: ignore[no-redef]
        return 2


class Sized(Base):
    def __init__(self, side: float) -> None:
        self.side = side


class Small(Sized):                         # the __init__ of Sized
    pass


class Made:
    def __new__(cls) -> "Made":             # calling Made runs this first; what is called is not one method
        return super().__new__(cls)
