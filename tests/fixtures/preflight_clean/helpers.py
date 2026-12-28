"""Clean: functions inside functions, a class inside a class, an instance kept in an attribute."""
from .models import Job, Part


class Shelf:
    class Slot:
        def __init__(self):
            self.item = None

    def __init__(self):
        self.slots = [Shelf.Slot()]
        self.spare = Part()

    def fill(self, item):
        def first_free():
            return next(slot for slot in self.slots if slot.item is None)

        first_free().item = item
        return self.spare


def run(job: Job):
    job.size = 3
    return vars(job)
