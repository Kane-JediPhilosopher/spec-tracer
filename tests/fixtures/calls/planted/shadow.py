"""A module that gives a builtin's name to a function of its own."""
from __future__ import annotations


def print(text: str) -> None:               # shadows the builtin in this module
    return None


def speak() -> None:
    print("this is planted.shadow.print")
    len("the builtin")
