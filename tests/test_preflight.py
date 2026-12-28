"""Run 26: the pre-flight pass (spectracer.preflight), which lists the places where the tool's answers
will be weak or at risk. Every expected line below was written by hand from reading
tests/fixtures/preflight_planted/. The pass needs only the standard-library parser."""
import ast
import contextlib
import io
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from spectracer import preflight as module
from spectracer.preflight import KINDS, MISSING, UNSURE, WRONG, format_warnings, main, preflight

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"
PLANTED = FIXTURES / "preflight_planted"
CLEAN = FIXTURES / "preflight_clean"

# file, line, kind, what is at risk: every warning the planted package must give, and no other
EXPECTED = [
    ("broken.py", 3, "unreadable-file", UNSURE),
    ("factory.py", 20, "class-in-attribute-called", MISSING),      # self.part_class(), named in the class body
    ("factory.py", 21, "class-in-attribute-called", MISSING),      # self.factory(), set in __init__
    ("factory.py", 22, "class-in-attribute-called", MISSING),      # self.maker(), a parameter typed type[Widget]
    ("factory.py", 28, "class-in-attribute-called", MISSING),      # self.part_class() in a subclass
    ("factory.py", 32, "class-in-function", MISSING),
    ("names.py", 9, "by-name-getattr", UNSURE),
    ("names.py", 12, "by-name-setattr", UNSURE),                   # setattr on self
    ("names.py", 15, "by-name-setattr", MISSING),                  # object.__setattr__(self, ...)
    ("names.py", 18, "by-name-dict", MISSING),
    ("names.py", 22, "by-name-setattr", MISSING),                  # setattr on another object
    ("names.py", 26, "by-name-globals", UNSURE),
    ("rebinding.py", 7, "global-class-rebinding", WRONG),
    ("setters.py", 17, "setter-ignores-value", WRONG),             # level = property(_get_level, _set_level)
    ("setters.py", 22, "setter-refuses", WRONG),                   # _set_step raises; used in property(get, set)
    ("setters.py", 34, "setter-refuses", WRONG),                   # @label.setter raises
    ("setters.py", 44, "setter-refuses", WRONG),                   # @limit.setter returns early
    ("setters.py", 51, "setattr-override", WRONG),
    ("setters.py", 53, "by-name-setattr", MISSING),                # super().__setattr__ inside the override
    ("versions.py", 6, "state-field-under-if", MISSING),           # an Enum under if
    ("versions.py", 10, "state-field-under-if", MISSING),          # Door.phase under if
    ("versions.py", 22, "state-field-under-if", MISSING),          # Fallback.light under try / except
]


class Planted(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.found = preflight(PLANTED)

    def test_every_planted_case_is_warned_at_its_file_and_line_and_nothing_else(self):
        got = [(w["file"], w["line"], w["kind"], w["risk"]) for w in self.found]
        self.assertEqual(got, [("preflight_planted/" + f, line, kind, risk) for f, line, kind, risk in EXPECTED])

    def test_every_kind_is_planted(self):
        self.assertEqual({w["kind"] for w in self.found}, set(KINDS))

    def test_each_warning_says_what_is_at_risk_in_one_of_three_phrases(self):
        self.assertEqual({WRONG, MISSING, UNSURE},
                         {"an answer that could be wrong", "a fact silently missing", "more cannot-confirm answers"})
        for w in self.found:
            self.assertEqual(sorted(w), ["file", "kind", "line", "message", "risk"])
            self.assertIn(w["risk"], (WRONG, MISSING, UNSURE))
            self.assertTrue(w["message"].endswith(f"At risk: {w['risk']}."), w)

    def test_the_unreadable_file_is_named_and_the_rest_is_still_read(self):
        first = self.found[0]
        self.assertEqual((first["file"], first["kind"]), ("preflight_planted/broken.py", "unreadable-file"))
        self.assertGreater(len({w["file"] for w in self.found}), 5)

    def test_messages_name_the_thing(self):
        text = {(Path(w["file"]).name, w["line"]): w["message"] for w in self.found}
        self.assertIn("class Hidden is defined inside the function make_local", text[("factory.py", 32)])
        self.assertIn("self.factory holds a class (set at line 17)", text[("factory.py", 21)])
        self.assertIn("class Workshop, preflight_planted/factory.py:13", text[("factory.py", 28)])
        self.assertIn("put there from outside (declared at line 16)", text[("factory.py", 22)])
        self.assertIn("Dial.level", text[("setters.py", 17)])
        self.assertIn("_set_level (line 14)", text[("setters.py", 17)])
        self.assertIn("Dial.limit can return before storing", text[("setters.py", 44)])
        self.assertIn("class Frozen defines __setattr__", text[("setters.py", 51)])
        self.assertIn("the function swap declares Widget global", text[("rebinding.py", 7)])
        self.assertIn("preflight_planted/factory.py:4", text[("rebinding.py", 7)])
        self.assertIn("the Enum Phase", text[("versions.py", 6)])
        self.assertIn("looks like a state (phase)", text[("versions.py", 10)])
        self.assertIn("looks like a state (light)", text[("versions.py", 22)])

    def test_printed_form(self):
        text = format_warnings(self.found)
        lines = text.splitlines()
        self.assertTrue(lines[0].startswith("preflight_planted/broken.py:3: [unreadable-file] this file cannot be read by Python"))
        self.assertTrue(lines[5].startswith("preflight_planted/factory.py:32: [class-in-function] class Hidden"))
        warned = lines[:len(EXPECTED)]
        self.assertEqual(warned, sorted(warned, key=lambda l: (l.split(":")[0], int(l.split(":")[1]))))
        self.assertEqual(lines[len(EXPECTED):], [
            "", "22 warnings", "  unreadable-file: 1", "  class-in-function: 1", "  class-in-attribute-called: 4",
            "  state-field-under-if: 3", "  by-name-getattr: 1", "  by-name-setattr: 4", "  by-name-globals: 1",
            "  by-name-dict: 1", "  setter-ignores-value: 1", "  setter-refuses: 3", "  setattr-override: 1",
            "  global-class-rebinding: 1"])


class Clean(unittest.TestCase):
    def test_no_warning(self):
        self.assertEqual(preflight(CLEAN), [])
        self.assertEqual(format_warnings([]), "no warnings\n")

    def test_the_clean_package_holds_the_near_misses(self):
        """So that "no warning" means something: the shapes next to the warned ones are really there."""
        text = "".join(p.read_text(encoding="utf-8") for p in sorted(CLEAN.glob("*.py")))
        for near in ('getattr(self, "phase")', "@size.setter", "property(_get_name, _set_name)", "global counter", "global Part",
                     "class Slot:", "def first_free():", 'if sys.platform == "win32":', "self.callback()", "self.factory()"):
            self.assertIn(near, text)


class SmallCases(unittest.TestCase):
    def run_on(self, files: dict) -> list:
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp) / "pkg"
            package.mkdir()
            for name, text in files.items():
                (package / name).write_text(text, encoding="utf-8")
            return [(w["file"], w["line"], w["kind"]) for w in preflight(package)]

    def test_newer_syntax_than_this_python_is_named_not_fatal(self):
        files = {"a.py": "def f(name):\n    return getattr(f, name)\n",
                 "b.py": "type Pair[K = int] = ((\n",
                 "c.py": "x = b'\\x00'\n\n\n\n\nclass C:\n    def __setattr__(self, n, v):\n        pass\n"}
        self.assertEqual(self.run_on(files), [("pkg/a.py", 2, "by-name-getattr"), ("pkg/b.py", 1, "unreadable-file"),
                                              ("pkg/c.py", 7, "setattr-override")])

    def test_a_file_that_is_not_text_is_named(self):
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp) / "pkg"
            package.mkdir()
            (package / "a.py").write_bytes(b"x = 1\x00\n")
            (package / "b.py").write_bytes(b"\xff\xfe\x00bad")
            self.assertEqual([(w["file"], w["kind"]) for w in preflight(package)],
                             [("pkg/a.py", "unreadable-file"), ("pkg/b.py", "unreadable-file")])

    def test_setters_that_store_are_not_warned(self):
        text = ("class A:\n"
                "    x = property(lambda self: self._x, lambda self, v: setattr(self, '_x', v))\n"
                "    y = property(lambda self: self._y, lambda self, v: None)\n"
                "    def _gz(self):\n        return self._z\n"
                "    def _sz(self, v):\n        w = int(v)\n        self._d['z'] = w\n"
                "    z = property(_gz, fset=_sz)\n"
                "    @property\n    def q(self):\n        return self._q\n"
                "    @q.setter\n    def q(self, v):\n        self._impl.q = v\n"
                "    @property\n    def r(self):\n        return self._r\n"
                "    @r.setter\n    def r(self, v):\n        self._r = True\n")
        self.assertEqual(self.run_on({"a.py": text}), [("pkg/a.py", 2, "by-name-setattr"), ("pkg/a.py", 3, "setter-ignores-value"),
                                                       ("pkg/a.py", 20, "setter-refuses")])

    def test_global_without_a_new_value_or_of_another_name_is_not_warned(self):
        text = ("class Box:\n    pass\n\n\nflag = 0\n\n\n"
                "def reads():\n    global Box\n    return Box()\n\n\n"
                "def other():\n    global flag\n    flag = 1\n\n\n"
                "def rebinds():\n    global Box\n    from elsewhere import Box\n")
        self.assertEqual(self.run_on({"a.py": text}), [("pkg/a.py", 20, "global-class-rebinding")])

    def test_a_method_with_the_same_name_is_not_a_class_kept_in_an_attribute(self):
        text = ("class Part:\n    pass\n\n\n"
                "class Base:\n    maker = Part\n\n    def go(self):\n        return self.maker()\n\n\n"
                "class Own(Base):\n    def maker(self):\n        return 1\n\n    def go(self):\n        return self.maker()\n\n\n"
                "class Slot:\n    item_class = None\n\n    @classmethod\n    def make(cls):\n        return cls.item_class()\n")
        self.assertEqual(self.run_on({"a.py": text}), [("pkg/a.py", 9, "class-in-attribute-called"), ("pkg/a.py", 25, "class-in-attribute-called")])

    def test_class_inside_a_method_and_inside_a_class_inside_a_function(self):
        text = ("class A:\n    def m(self):\n        class B:\n            class C:\n                pass\n        return B\n")
        self.assertEqual(self.run_on({"a.py": text}), [("pkg/a.py", 3, "class-in-function"), ("pkg/a.py", 4, "class-in-function")])


class Command(unittest.TestCase):
    def test_main_prints_the_warnings_and_returns_zero(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = main([str(PLANTED)])
        self.assertEqual(code, 0)
        self.assertEqual(out.getvalue(), format_warnings(preflight(PLANTED)))

    def test_usage_errors(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(main([]), 2)
            self.assertEqual(main([str(PLANTED / "nothing_here")]), 2)
        self.assertIn("usage: python -m spectracer.preflight <package-dir>", err.getvalue())

    def test_runs_as_a_module(self):
        done = subprocess.run([sys.executable, "-m", "spectracer.preflight", str(CLEAN)], capture_output=True, text=True,
                              env={"PYTHONPATH": str(ROOT / "src")})
        self.assertEqual((done.returncode, done.stdout, done.stderr), (0, "no warnings\n", ""))

    def test_the_package_is_not_changed(self):
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / "preflight_planted"
            shutil.copytree(PLANTED, copy)
            listing = lambda: sorted((str(p.relative_to(copy)), p.read_bytes() if p.is_file() else b"") for p in copy.rglob("*"))
            before = listing()
            preflight(copy)
            self.assertEqual(listing(), before)                  # nothing written, no cache folder


class Separate(unittest.TestCase):
    """The pass is an addition: no other module of the tool uses it, and it uses none of them, so no
    result of the check or report commands can depend on it."""

    def imports(self, path: Path) -> set:
        names = set()
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                names.update(a.name for a in node.names)
            elif isinstance(node, ast.ImportFrom):
                names.add("." * node.level + (node.module or ""))
                names.update(a.name for a in node.names)
        return names

    def test_no_other_module_imports_it(self):
        for path in sorted((ROOT / "src" / "spectracer").glob("*.py")):
            if path.name != "preflight.py":
                self.assertFalse([n for n in self.imports(path) if "preflight" in n], path.name)

    def test_it_imports_only_the_standard_library(self):
        self.assertEqual(self.imports(Path(module.__file__)) - {"__future__", "annotations"},
                         {"ast", "re", "sys", "warnings", "pathlib", "Path"})

    def test_it_warns_about_nothing_in_the_tool_but_what_is_there(self):
        kinds = {w["kind"] for w in preflight(ROOT / "src" / "spectracer")}
        self.assertNotIn("unreadable-file", kinds)


if __name__ == "__main__":
    unittest.main()
