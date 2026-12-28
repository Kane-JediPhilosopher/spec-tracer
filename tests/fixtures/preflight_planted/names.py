"""Planted: lookups by name."""


class Record:
    def __init__(self):
        self.size = 0

    def fetch(self, name):
        return getattr(self, name)

    def store(self, name, value):
        setattr(self, name, value)

    def force(self, value):
        object.__setattr__(self, "size", value)

    def poke(self, key, value):
        self.__dict__[key] = value


def stamp(other, value):
    setattr(other, "size", value)


def find(name):
    return globals()[name]
