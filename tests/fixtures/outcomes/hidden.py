"""Classes with something the extractor cannot resolve, where a link could be hiding."""
from outcomes.parts import Car, Engine


class Garage:
    """A call on a parameter with no annotation: what it reaches is not known."""

    def service(self, vehicle) -> None:
        vehicle.go()


class Catalogue:
    """A name in an annotation that is defined nowhere."""

    def add(self, item: Unlisted) -> None:  # noqa: F821
        pass


def pick():
    return Car


class Kit(pick()):
    """A base class computed at run time."""


class Depot:
    """One link that is found, and one call that cannot be resolved."""

    def __init__(self, engine: Engine, crew) -> None:
        self.engine = engine
        crew.assemble()
