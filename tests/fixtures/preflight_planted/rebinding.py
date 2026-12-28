"""Planted: a function that gives a new value to a name that is also a class of the package."""
from .factory import Widget


def swap():
    global Widget
    Widget = None
