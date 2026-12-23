"""Each class has exactly one doubt about its "uses" links; Plain has none."""
import typing as t


class UnresolvedName:
    """Kind 1: a name in an annotation that is defined nowhere. It could stand for any class."""

    def run(self, item: Missing) -> None:  # noqa: F821
        pass


class CallsParameter:
    """Kind 2: a call of an unknown object. It could be any class being constructed."""

    def run(self, factory):
        return factory()


class CallsAttribute:
    """Kind 2: a call of an untyped attribute."""

    def __init__(self, factory) -> None:
        self.factory = factory

    def run(self):
        return self.factory()


class CallsSpin:
    """Kind 3: a call of spin() on a value of unknown type. Wheel defines a method spin."""

    def run(self, thing) -> None:
        thing.spin()


class CallsSize:
    """Kind 3: Wheel has a class attribute size."""

    def run(self, thing):
        return thing.size()


class CallsTeeth:
    """Kind 3: Gear assigns self.teeth."""

    def run(self, thing):
        return thing.teeth()


class CallsPing:
    """Kind 3: Base defines ping; Middle, Leaf and Sibling have it as an ancestor's."""

    def run(self, thing) -> None:
        thing.ping()


class CallsPong:
    """Kind 3: Leaf defines pong; Middle and Base have it as a descendant's; Sibling does not."""

    def run(self, thing) -> None:
        thing.pong()


class CallsOnAny:
    """Kind 3, with the value typed Any outright."""

    def run(self, thing: t.Any) -> None:
        thing.spin()


class CallsThroughAttribute:
    """Kind 3: the value is an attribute of unknown type."""

    def __init__(self, thing) -> None:
        self.thing = thing

    def run(self) -> None:
        self.thing.start()


class Plain:
    """Nothing unresolved."""

    def run(self) -> int:
        return 1
