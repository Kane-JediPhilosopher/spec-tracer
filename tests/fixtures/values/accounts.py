from . import names
from .names import ACTIVE, PENDING


class Account:
    """String constants defined in another module, read as NAME and as module.NAME."""

    def __init__(self) -> None:
        self.status = PENDING

    def activate(self) -> None:
        if self.status == PENDING or self.status == names.SUSPENDED:
            self.status = ACTIVE

    def suspend(self) -> None:
        if self.status is ACTIVE:
            self.status = names.SUSPENDED

    def close(self) -> None:
        if self.status == names.CLOSED:
            raise ValueError("already closed")
        self.status = names.CLOSED
