import enum


class Engine:
    def run(self):
        return 1


class Wheel:
    class Rim:
        pass


class Status(enum.Enum):
    NEW = 1
    DONE = 2


class Job:
    status = Status.NEW

    def finish(self):
        self.status = Status.DONE


class Special(Job):
    pass


class Other:
    """Has a field of the same name as Job's state field, and is no relative of Job."""
    status = 0
