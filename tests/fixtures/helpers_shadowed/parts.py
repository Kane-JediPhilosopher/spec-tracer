"""Run 23: the classes for the cases where a call's type rests on a name that is not the class."""


class Axle:
    pass


class Wheel:
    @classmethod
    def spare(cls) -> Axle:
        return Axle()
