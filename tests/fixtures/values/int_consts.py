OFF, LOW, HIGH = 0, 1, 2


class Motor:
    """Integer constants in the class body, read as self.NAME and Motor.NAME."""

    STOPPED = 0
    STARTING = 1
    RUNNING = 2
    FAULT = -1

    def __init__(self) -> None:
        self.state = self.STOPPED

    def start(self) -> None:
        if self.state == self.STOPPED:
            self.state = Motor.STARTING

    def ready(self) -> None:
        if self.state is not self.STARTING:
            return
        self.state = self.RUNNING

    def stop(self) -> None:
        if self.state in (self.STARTING, Motor.RUNNING):
            self.state = self.STOPPED

    def trip(self) -> None:
        self.state = self.FAULT

    def reset(self) -> None:
        if self.state == Motor.FAULT:
            self.state = self.STOPPED


class Fan:
    """Integer constants at module level; the first state is a class-level default."""

    speed = OFF

    def up(self) -> None:
        if self.speed == OFF:
            self.speed = LOW
        elif self.speed == LOW:
            self.speed = HIGH

    def off(self) -> None:
        self.speed = OFF
