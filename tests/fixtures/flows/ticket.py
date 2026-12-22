from enum import Enum


class Phase(Enum):
    OPEN = 1
    ACTIVE = 2
    BLOCKED = 3
    DONE = 4
    ARCHIVED = 5


class Ticket:
    def __init__(self, urgent: bool) -> None:
        self.urgent = urgent
        self.phase = Phase.OPEN

    def start(self) -> None:
        if self.phase is Phase.OPEN or self.phase is Phase.BLOCKED:
            self.phase = Phase.ACTIVE

    def block(self) -> None:
        if self.phase == Phase.ACTIVE and not self.urgent:
            self.phase = Phase.BLOCKED

    def finish(self) -> None:
        if self.phase not in (Phase.ACTIVE, Phase.BLOCKED):
            return
        self.phase = Phase.DONE

    def archive(self) -> None:
        if self.phase is Phase.DONE:
            self.phase = Phase.ARCHIVED
        elif self.phase is Phase.OPEN:
            self.phase = Phase.DONE
        else:
            raise ValueError("cannot archive")

    def reopen(self) -> None:
        if not (self.phase is Phase.DONE or self.phase is Phase.ARCHIVED):
            raise ValueError("only a finished ticket can be reopened")
        self._reset()

    def _reset(self) -> None:
        self.phase = Phase.OPEN
