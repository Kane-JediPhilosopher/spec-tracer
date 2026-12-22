from enum import Enum


class Mode(Enum):
    IDLE = 0
    BUSY = 1


class Machine:
    class Job:
        def __init__(self) -> None:
            self.mode = Mode.IDLE

        def run(self) -> None:
            if self.mode is Mode.IDLE:
                self.mode = Mode.BUSY

    def __init__(self) -> None:
        self.job = Machine.Job()

    def go(self) -> None:
        self.job.run()
