from enum import Enum


class Status(Enum):
    NEW = "new"
    PAID = "paid"
    SHIPPED = "shipped"
    CANCELLED = "cancelled"


class Order:
    def __init__(self, order_id: str, amount: int) -> None:
        self.order_id = order_id
        self.amount = amount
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
        if self.status is Status.SHIPPED:
            raise ValueError("a shipped order cannot be cancelled")
        self.status = Status.CANCELLED
