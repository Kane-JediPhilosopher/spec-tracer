"""Cases the extractor must not guess at."""
from shop import models
from shop.audit import AuditLog as Log


class Report:
    def __init__(self, log: Log, order: "models.Order", extra: Mystery) -> None:  # noqa: F821
        self.log = log
        self.items: list[models.Order] = [order]


def make_base():
    return Report


class Dynamic(make_base()):
    pass
