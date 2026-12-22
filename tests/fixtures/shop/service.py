from shop.audit import AuditLog
from shop.gateway import PaymentGateway
from shop.models import Order


class OrderService:
    def __init__(self, gateway: PaymentGateway, audit: AuditLog) -> None:
        self.gateway = gateway
        self.audit = audit

    def checkout(self, order: Order) -> bool:
        if not self.gateway.charge(order.amount):
            self.audit.record("charge failed")
            return False
        order.pay()
        self.audit.record("paid")
        return True
