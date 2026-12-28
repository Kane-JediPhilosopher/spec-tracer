"""Run 22: the classes whose names the cases reuse."""


def make():
    return object()


class Wheel:
    def spin(self) -> int:
        return 1


class Engine:
    def start(self) -> int:
        return 1


class Axle:
    pass


class Gear:
    def turn(self) -> int:
        return 1


Gear = make()       # bound again after the class: from here on the name Gear is not the class
