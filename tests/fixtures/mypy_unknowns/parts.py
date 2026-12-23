"""Classes the cases link to."""


class Wheel:
    def spin(self) -> int:
        return 1


class Engine:
    def start(self) -> int:
        return 1


class Base:
    pass


def make():
    return Base
