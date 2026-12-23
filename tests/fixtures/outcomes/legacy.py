"""The same, through the built-in and through another name for import_module."""
from importlib import import_module as fetch


def old(name: str):
    return __import__(name)


def new(name: str):
    return fetch(name)
