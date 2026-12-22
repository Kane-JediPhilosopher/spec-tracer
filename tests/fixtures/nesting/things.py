class Base:
    def __init__(self) -> None:
        self.count = 0


class Chain(Base):
    class Node:
        def clone(self):
            return Chain.Node()

    def __init__(self) -> None:
        Base.__init__(self)
        self.head = Chain.Node()
