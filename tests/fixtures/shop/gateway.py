from abc import ABC, abstractmethod


class PaymentGateway(ABC):
    @abstractmethod
    def charge(self, amount: int) -> bool:
        ...


class CardGateway(PaymentGateway):
    def charge(self, amount: int) -> bool:
        return amount > 0
