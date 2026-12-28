"""Planted: the three setter shapes."""


class Dial:
    def __init__(self):
        self._level = 0
        self._label = ""
        self._limit = 10
        self._step = 1

    def _get_level(self):
        return self._level

    def _set_level(self, value):
        self._level = 0

    level = property(_get_level, _set_level)

    def _get_step(self):
        return self._step

    def _set_step(self, value):
        if value < 1:
            raise ValueError("step must be at least 1")
        self._step = value

    step = property(_get_step, _set_step)

    @property
    def label(self):
        return self._label

    @label.setter
    def label(self, value):
        if not value:
            raise ValueError("empty label")
        self._label = value

    @property
    def limit(self):
        return self._limit

    @limit.setter
    def limit(self, value):
        if value == self._limit:
            return
        self._limit = value


class Frozen:
    def __setattr__(self, name, value):
        if name.startswith("_"):
            super().__setattr__(name, value)
