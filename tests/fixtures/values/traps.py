"""Fields that must not be mistaken for state fields, and writes that must not be dropped."""
UP = "up"
DOWN = "down"
ERR = 2
LEVEL = "a"
LEVEL = "b"         # bound twice: not a constant whose value can be read off the code


def make_token():
    return object()


class Flag:
    """A lone boolean flag: not a state field in this run."""

    def __init__(self) -> None:
        self.active = False

    def on(self) -> None:
        self.active = True

    def off(self) -> None:
        if self.active is True:
            self.active = False


class Session:
    """Attributes switched between None and a value: not state fields in this run."""

    def __init__(self) -> None:
        self.token = None
        self.owner = None

    def login(self) -> None:
        self.token = make_token()
        self.owner = "admin"

    def logout(self) -> None:
        if self.owner == "admin":
            self.token = None
            self.owner = None


class Settings:
    """Two strings, but chosen once at construction: configuration, not state."""

    def __init__(self, fast) -> None:
        if fast:
            self.mode = "fast"
        else:
            self.mode = "safe"


class Mixed:
    """Strings and integer constants in one field: not a closed set of one kind."""

    def good(self) -> None:
        self.code = "ok"

    def bad(self) -> None:
        self.code = ERR


class Counter:
    """Bare integers are not named values."""

    def reset(self) -> None:
        self.level = 0

    def up(self) -> None:
        if self.level == 0:
            self.level = 1


class Shadow:
    """A parameter that hides a constant of the same name is not that constant."""

    def __init__(self) -> None:
        self.way = DOWN

    def set(self, UP) -> None:
        self.way = UP

    def up(self) -> None:
        if self.way == DOWN:
            self.way = UP

    def down(self) -> None:
        self.way = DOWN


class Grade:
    """LEVEL is bound twice, so writing it is a write of an unknown value."""

    def __init__(self) -> None:
        self.grade = "low"

    def raise_(self) -> None:
        if self.grade == "low":
            self.grade = "high"

    def default(self) -> None:
        self.grade = LEVEL


class Valve:
    """A string state field with every kind of write the analysis cannot read."""

    def __init__(self, start) -> None:
        if start:
            self.position = "open"

    def open(self) -> None:
        if self.position == "shut":
            self.position = "open"

    def shut(self) -> None:
        self.position = "shut"

    def restore(self, saved) -> None:
        self.position = saved

    def read(self, sensor) -> None:
        self.position = sensor.read()

    def label(self, number) -> None:
        self.position = "at " + str(number)

    def copy(self, other) -> None:
        self.position = other.position

    def force(self, name) -> None:
        setattr(self, "position", name)

    def later(self):
        def done() -> None:
            self.position = "open"
        return done

    def spin(self, turns) -> None:
        if turns:
            self.spin(turns - 1)
        self.position = "shut"


class SafeValve(Valve):
    def trip(self) -> None:
        self.position = "shut"


def jam(valve) -> None:
    valve.position = "open"


class Task:
    """String values that are not plain words keep their text as the state name."""

    def __init__(self) -> None:
        self.state = "to do"

    def begin(self) -> None:
        if self.state == "to do":
            self.state = "in-progress"

    def end(self) -> None:
        if self.state == "in-progress":
            self.state = "done"
