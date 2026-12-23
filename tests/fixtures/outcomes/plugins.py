"""A module that imports by a computed name."""
import importlib


def load(name: str):
    return importlib.import_module("outcomes." + name)
