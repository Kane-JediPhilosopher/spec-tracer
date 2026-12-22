from reexport import Engine, start


def pick():
    return Engine


Base = pick()


class Turbo(Engine):
    pass


class Garage:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def test(self) -> None:
        self.engine.run()
        start()


class Shed:
    def build(self):
        return Engine()


class Odd(Base):
    pass
