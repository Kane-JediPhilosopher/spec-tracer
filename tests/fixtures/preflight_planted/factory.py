"""Planted: classes kept in attributes and then called; a class inside a function."""


class Widget:
    pass


class Gadget(Widget):
    pass


class Workshop:
    part_class = Widget

    def __init__(self, maker: type[Widget]):
        self.maker = maker
        self.factory = Gadget

    def build(self):
        first = self.part_class()
        second = self.factory()
        third = self.maker()
        return first, second, third


class Annex(Workshop):
    def extra(self):
        return self.part_class()


def make_local():
    class Hidden(Widget):
        pass

    return Hidden
