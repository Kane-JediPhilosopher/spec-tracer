"""One class per form of a state field behind a property."""
from enum import Enum


class Stage(Enum):
    NEW = 1
    ACTIVE = 2
    DONE = 3


class Vault:
    """Getter only; every write and every test uses the attribute."""

    def __init__(self):
        self._stage = Stage.NEW

    @property
    def stage(self):
        return self._stage

    def open(self):
        if self._stage is not Stage.NEW:
            raise ValueError("already opened")
        self._stage = Stage.ACTIVE

    def close(self):
        self._stage = Stage.DONE


class Ticket:
    """Getter and plain setter; every write and every test goes through the property."""

    def __init__(self):
        self.stage = Stage.NEW

    @property
    def stage(self) -> Stage:
        """Where the ticket is."""
        return self._stage

    @stage.setter
    def stage(self, value: Stage) -> None:
        self._stage = value

    def start(self):
        if self.stage is Stage.NEW:
            self.stage = Stage.ACTIVE

    def finish(self):
        if self.stage is not Stage.ACTIVE:
            return
        self.stage = Stage.DONE


class Gate:
    """Tests on the property, writes on the attribute."""

    def __init__(self):
        self._stage = Stage.NEW

    @property
    def stage(self):
        return self._stage

    def lift(self):
        if self.stage == Stage.NEW:
            self._stage = Stage.ACTIVE

    def drop(self):
        if self.stage in (Stage.NEW, Stage.DONE):
            raise RuntimeError("not lifted")
        self._stage = Stage.DONE


class Link:
    """Tests on the attribute, writes through the property (plain setter)."""

    def __init__(self):
        self.stage = Stage.NEW

    @property
    def stage(self):
        return self._stage

    @stage.setter
    def stage(self, stage):
        """Set the stage."""
        self._stage = stage

    def connect(self):
        if self._stage is not Stage.NEW:
            raise RuntimeError("not new")
        self.stage = Stage.ACTIVE

    def hang_up(self):
        if self._stage is Stage.DONE:
            return
        self.stage = Stage.DONE


class Relay:
    """State values written under both names: the attribute in __init__ and reset, the property in trip."""

    def __init__(self):
        self._stage = Stage.NEW

    @property
    def stage(self):
        return self._stage

    @stage.setter
    def stage(self, value):
        self._stage: Stage = value

    def trip(self):
        if self._stage is Stage.NEW:
            self.stage = Stage.DONE

    def reset(self):
        self._stage = Stage.NEW


class Player:
    """A field of string values behind a getter: tests on the property, writes on the attribute."""

    def __init__(self):
        self._mode = "stopped"

    @property
    def mode(self):
        return self._mode

    def play(self):
        if self.mode == "stopped":
            self._mode = "playing"

    def stop(self):
        self._mode = "stopped"
