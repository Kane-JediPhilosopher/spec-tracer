"""Classes that are read completely: every name and every call resolves."""


class Engine:
    def start(self) -> None:
        pass


class Wheel:
    pass


class Car:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def go(self) -> None:
        self.engine.start()


class Trailer:
    pass
