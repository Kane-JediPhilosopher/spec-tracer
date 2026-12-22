from dupes import a


class Item:
    pass


class Box:
    def __init__(self, first: a.Item, second: Item) -> None:
        self.first = first
        self.second = second
