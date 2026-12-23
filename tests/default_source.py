"""Helpers for the tests since Run 15, when mypy became the default source of class links.

Not a test file. A test file whose class-diagram tests use the default source has one line:

    from default_source import setUpModule, tearDownModule

Without the pinned mypy, each test of that file that reaches the default source is then skipped
and says so; nothing else in the file is affected. The same tests run with the extractor
(the old default, SPECTRACER_FACTS=ast) in test_ast_source.py, with or without mypy.
"""
import os
import unittest
from unittest import mock

from spectracer.mypy_facts import INSTALL, PINNED, available

SKIP = (f"needs the pinned pure-Python mypy {PINNED}, the default source of class links (install: {INSTALL}); "
        "the same test runs with the extractor in test_ast_source.py")
_patch = None


def _skip(*args, **kwargs):
    raise unittest.SkipTest(SKIP)


def setUpModule():
    global _patch
    if not available():
        _patch = mock.patch("spectracer.check.mypy_facts", _skip)
        _patch.start()


def tearDownModule():
    global _patch
    if _patch is not None:
        _patch.stop()
        _patch = None


def under_ast(cls, module: str):
    """The same tests with SPECTRACER_FACTS=ast: the extractor, the default before Run 15."""
    def setUpClass(sub):
        patch = mock.patch.dict(os.environ, {"SPECTRACER_FACTS": "ast"})
        patch.start()
        sub.addClassCleanup(patch.stop)
        super(made, sub).setUpClass()

    made = type(cls.__name__ + "WithTheExtractor", (cls,), {"setUpClass": classmethod(setUpClass), "__module__": module,
                                                            "__doc__": f"{cls.__module__}.{cls.__name__} with SPECTRACER_FACTS=ast."})
    return made
