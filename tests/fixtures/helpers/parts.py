"""Run 23: the classes that helper functions hand out, and the helpers of "another module"."""
import typing as t


class Wheel:
    def spin(self) -> int:
        return 1


class Engine:
    pass


class Axle:
    pass


class Gear:
    pass


class Bolt:
    pass


class Garage:
    """The third class: its methods hand out other classes."""

    def wheel(self) -> Wheel:
        return Wheel()

    def anything(self):         # no annotations: mypy has no type for what it returns
        return Engine()


def make_axle() -> Axle:
    return Axle()


def make_garage() -> Garage:
    return Garage()


def find_engine() -> Engine | None:
    return None


def all_bolts() -> list[Bolt]:
    return []


def pairs() -> dict[str, tuple[Wheel, Axle]]:
    return {}


def make_untyped():             # no annotations: mypy has no type for what it returns
    return Gear()


def make_any() -> t.Any:        # says "anything": mypy has no type for what it returns
    return Gear()
