"""Classes the cases could link to. None of them is used by any case: every arrow drawn to one is false."""


class Engine:
    def start(self) -> None:
        pass


class Wheel:
    size = 1                        # a class attribute

    def spin(self) -> None:         # a method
        pass


class Gear:
    def __init__(self) -> None:
        self.teeth = 3              # an attribute assigned on self


class Base:
    def ping(self) -> None:
        pass


class Middle(Base):
    pass


class Leaf(Middle):
    def pong(self) -> None:
        pass


class Sibling(Base):
    pass


class Lonely:
    pass
