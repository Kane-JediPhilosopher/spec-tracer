"""Fixture for the run-time recorder. Our own code: the only code the recorder is ever run on."""
from dataclasses import dataclass
from enum import Enum


class Status(Enum):
    NEW = "new"
    PAID = "paid"
    SHIPPED = "shipped"
    CANCELLED = "cancelled"
    REFUNDED = "refunded"


class Order:
    def __init__(self) -> None:
        self.status = Status.NEW

    def pay(self) -> None:
        if self.status is not Status.NEW:
            raise ValueError("only a new order can be paid")
        self.status = Status.PAID

    def ship(self) -> None:
        if self.status is not Status.PAID:
            raise ValueError("only a paid order can be shipped")
        self.status = Status.SHIPPED

    def cancel(self) -> None:
        self.status = Status.CANCELLED

    def refund(self) -> None:
        self._set(Status.REFUNDED)

    def _set(self, value: Status) -> None:
        self.status = value

    def pay_then_fail(self) -> None:
        self.status = Status.PAID
        raise RuntimeError("the payment went through and then the line dropped")

    def steps(self):
        self.status = Status.PAID
        yield 1
        self.status = Status.SHIPPED
        yield 2

    def copy_to(self, other: "Order") -> None:
        other.status = self.status


class ExpressOrder(Order):
    def rush(self) -> None:
        self.status = Status.SHIPPED


class Lamp:
    """Another class with a field of the same name: none of its writes belong to Order."""

    def __init__(self) -> None:
        self.status = Status.NEW

    def switch(self) -> None:
        self.status = Status.PAID


def force(order: Order, value: Status) -> None:
    order.status = value


def helper_inside(order: Order) -> None:
    order.status = Status.CANCELLED


class Desk:
    def __init__(self) -> None:
        self.order = Order()
        self.orders = [Order(), Order()]
        self.by_name = {"a": Order()}

    def close(self) -> None:
        self.order.status = Status.CANCELLED
        self.orders[1].status = Status.PAID
        self.orders[-1].status = Status.SHIPPED
        self.by_name["a"].status = Status.PAID

    def pick(self) -> Order:
        return self.order

    def through_a_call(self) -> None:
        self.pick().status = Status.PAID


class Stage(Enum):
    NEW = 1
    ACTIVE = 2
    DONE = 3


class Gate:
    """A state field behind a property with a plain setter."""

    def __init__(self) -> None:
        self._stage = Stage.NEW

    @property
    def stage(self) -> Stage:
        return self._stage

    @stage.setter
    def stage(self, value: Stage) -> None:
        self._stage = value

    def lift(self) -> None:
        self.stage = Stage.ACTIVE

    def drop(self) -> None:
        self.stage = Stage.DONE


class Picky:
    """A setter that keeps the old value for DONE, raises before storing for None, and stores and
    then raises for "late"."""

    def __init__(self) -> None:
        self._stage = Stage.NEW

    @property
    def stage(self):
        return self._stage

    @stage.setter
    def stage(self, value) -> None:
        if value is Stage.DONE:
            return
        if value is None:
            raise ValueError("no stage given")
        if value == "late":
            self._stage = Stage.ACTIVE
            raise ValueError("stored, then refused")
        self._stage = value

    def finish(self) -> None:
        self.stage = Stage.DONE

    def clear(self) -> None:
        self.stage = None

    def late(self) -> None:
        self.stage = "late"

    def start(self) -> None:
        self.stage = Stage.ACTIVE


class Download:
    """String states, a class-level default and slots elsewhere."""
    status = "idle"

    def start(self) -> None:
        self.status = "running"

    def done(self) -> None:
        self.status = "done"


class Slotted:
    __slots__ = ("phase",)

    def __init__(self) -> None:
        self.phase = Stage.NEW

    def go(self) -> None:
        self.phase = Stage.ACTIVE


@dataclass
class Parcel:
    status: Status = Status.NEW

    def send(self) -> None:
        self.status = Status.SHIPPED


class Blinker:
    def __init__(self) -> None:
        self.status = Status.NEW
        self.ticks = 0

    def tick(self) -> None:
        self.ticks += 1
        if self.status is Status.NEW:
            self.status = Status.PAID
        else:
            self.status = Status.NEW


class Strict:
    """A plain attribute whose store can raise: __setattr__ refuses the value "bad"."""

    def __init__(self) -> None:
        self.status = "idle"

    def __setattr__(self, name: str, value: object) -> None:
        if value == "bad":
            raise ValueError("refused")
        object.__setattr__(self, name, value)

    def feed(self, values: list) -> None:
        for value in values:
            try:
                if value is not None:
                    self.status = value
            except ValueError:
                pass

    def feed_once(self, value: object) -> None:
        self.status = value


def blink(blinker: Blinker, times: int) -> None:
    for _ in range(times):
        blinker.tick()


def scenario() -> Order:
    """NEW -> PAID -> SHIPPED on one order; NEW -> CANCELLED -> CANCELLED on another."""
    first = Order()
    first.pay()
    first.ship()
    second = Order()
    second.cancel()
    second.cancel()
    return first
