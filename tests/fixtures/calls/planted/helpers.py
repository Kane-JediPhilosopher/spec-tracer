"""Functions the cases call."""
from __future__ import annotations

import functools

from .shapes import Base, Other, Square


def helper() -> int:
    return 1


def second() -> int:
    return 2


def build() -> Other:
    return Other()


def build_untyped():
    return Other()


def build_base() -> Base:
    return Square()


def twice() -> int:
    return 1


def twice() -> int:                         # type: ignore[no-redef]
    return 2


if helper():
    def either() -> int:
        return 1
else:
    def either() -> int:
        return 2


def wrap(function):
    def wrapper(*args, **kwargs):
        return function(*args, **kwargs)
    return wrapper


@wrap
def wrapped() -> int:
    return 1


@functools.lru_cache(maxsize=None)
def cached() -> int:
    return 1


keeper = Other()
keeper = Square()                           # type: ignore[assignment]
single = Other()
