"""Run 38, part A: call facts (spectracer.callfacts), and their place in the fact graph behind SPECTRACER_CALL_FACTS.

The bar held here, on the fixture package tests/fixtures/calls/planted: every call site of every function and
method is listed, in source order, tied to the right target or listed as not tied with its reason; no planted hard
case is tied to a wrong target; each site says whether it sits in straight-line code and whether it is inside a
nested function, a lambda or a comprehension; the facts are in the fact graph only when asked for, and a graph built
without them is what it was. The measurements on the five development projects are not tests (see the Run Log)."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from spectracer import mypy_facts
from spectracer.graph import READ, UNKNOWN, UNPROVED, Graph, GraphError, build

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"
PLANTED = FIXTURES / "calls" / "planted"
PACKAGES = sorted(p for p in FIXTURES.iterdir() if (p / "__init__.py").exists())
NEEDS_MYPY = unittest.skipUnless(mypy_facts.available(), f"needs the pinned pure-Python mypy {mypy_facts.PINNED}")


def T(to: str, by: str, on: str | None = None, via: str | None = None, makes: str | None = None) -> tuple:
    """Tied to a function or method of the fixture (written without the leading "planted."). on: the class of the
    object the method is called on. makes: the call is a call of this class (an object is made), and "to" is the
    __init__ that runs."""
    return ("tied", "planted." + to, by, "planted." + (on or makes) if on or makes else None, via, "planted." + makes if makes else None)


def NO(reason: str, makes: str | None = None) -> tuple:
    return ("not tied", reason, "planted." + makes if makes else None)


def OUT(name: str, makes: str | None = None) -> tuple:
    return ("outside", name, "planted." + makes if makes else None)


# Every call site of the fixture, per function or method, in source order: the called expression as written, and
# what must be said of it. A function with no call is not listed here. The comment beside each call in the fixture
# says the same in words. The hard cases of the bar, by function:
#   the object rebound before the call   cases.rebound, cases.rebound_parameter (and cases.bound_once, which is tied)
#   inherited method                     cases.inherited, cases.overridden_below, cases.diamond, cases.both
#   super()                              shapes.Square.describe (tied), shapes.Left.describe (not: a Both goes to Right)
#   class method, static method          cases.class_method, cases.class_method_below, cases.static_method, cases.static_on_object
#   a call on a returned object          cases.on_returned, cases.on_returned_untyped, cases.on_returned_base, cases.chained
#   an attribute holding a function      cases.Holder.run, cases.variable_holding, cases.parameter_holding, cases.local_holding
#   a name defined twice                 cases.defined_twice, cases.defined_in_two_branches, cases.imported_twice,
#                                        cases.method_defined_twice, cases.through_module, cases.module_variable
#   getattr                              cases.by_getattr
#   nested functions                     cases.nested_never_called, cases.nested_called, cases.nested_returned (and
#                                        cases.in_lambda, cases.in_comprehension)
#   a method of a class in a function    cases.class_inside, cases.class_inside.<locals>.Local.method
EXPECTED = {
    "cases.rebound": [("Square", OUT("builtins.object.__init__", makes="shapes.Square")),
        ("Other", OUT("builtins.object.__init__", makes="shapes.Other")), ("shape.area", NO("rebound"))],
    "cases.rebound_parameter": [("Other", OUT("builtins.object.__init__", makes="shapes.Other")), ("shape.area", NO("rebound"))],
    "cases.bound_once": [("Square", OUT("builtins.object.__init__", makes="shapes.Square")),
        ("shape.area", T("shapes.Square.area", "type", on="shapes.Square"))],
    "cases.inherited": [("circle.describe", T("shapes.Base.describe", "type", on="shapes.Circle"))],
    "cases.overridden_below": [("base.area", NO("overridden"))],
    "cases.diamond": [("left.describe", T("shapes.Left.describe", "type", on="shapes.Left"))],
    "cases.square_super": [("Square", OUT("builtins.object.__init__", makes="shapes.Square")),
        ("Square().describe", T("shapes.Square.describe", "type", on="shapes.Square"))],
    "cases.constructors": [("Sized", T("shapes.Sized.__init__", "name", makes="shapes.Sized")),
        ("Small", T("shapes.Sized.__init__", "name", makes="shapes.Small")), ("Circle", OUT("builtins.object.__init__", makes="shapes.Circle")),
        ("Made", NO("constructor", makes="shapes.Made"))],
    "cases.class_method": [("Base.make", T("shapes.Base.make", "name", on="shapes.Base"))],
    "cases.class_method_below": [("Square.make", T("shapes.Base.make", "name", on="shapes.Square"))],
    "cases.static_method": [("Base.unit", T("shapes.Base.unit", "name", on="shapes.Base"))],
    "cases.static_on_object": [("base.unit", T("shapes.Base.unit", "type", on="shapes.Base"))],
    "cases.on_returned": [("build", T("helpers.build", "name")), ("build().area", T("shapes.Other.area", "type", on="shapes.Other"))],
    "cases.on_returned_untyped": [("build_untyped", T("helpers.build_untyped", "name")), ("build_untyped().area", NO("untyped"))],
    "cases.on_returned_base": [("build_base", T("helpers.build_base", "name")), ("build_base().area", NO("overridden"))],
    "cases.chained": [("other.chain", T("shapes.Other.chain", "type", on="shapes.Other")),
        ("other.chain().chain", T("shapes.Other.chain", "type", on="shapes.Other")),
        ("other.chain().chain().area", T("shapes.Other.area", "type", on="shapes.Other"))],
    "cases.module_variable": [("helpers.keeper.area", NO("rebound")), ("helpers.single.area", T("shapes.Other.area", "type", on="shapes.Other"))],
    "cases.Holder.__init__": [("Other", OUT("builtins.object.__init__", makes="shapes.Other"))],
    "cases.Holder.run": [("self.handler", NO("attribute")), ("self.action", NO("attribute")),
        ("self.shape.area", T("shapes.Other.area", "type", on="shapes.Other"))],
    "cases.Holder.through_property": [("self.shape.maker", NO("property"))],
    "cases.variable_holding": [("alias", NO("variable"))],
    "cases.parameter_holding": [("helper", NO("variable"))],
    "cases.local_holding": [("second", NO("variable"))],
    "cases.defined_twice": [("twice", NO("defined-twice"))],
    "cases.defined_in_two_branches": [("either", NO("defined-twice"))],
    "cases.imported_twice": [("fallback", NO("rebound"))],
    "cases.method_defined_twice": [("t.turn", NO("defined-twice"))],
    "cases.through_module": [("helpers.helper", T("helpers.helper", "name")), ("helpers.twice", NO("defined-twice"))],
    "cases.by_getattr": [("getattr", OUT("builtins.getattr")), ("getattr(other, 'area')", NO("getattr")), ("getattr", OUT("builtins.getattr")),
        ("getattr(other, name)", NO("getattr"))],
    "cases.nested_never_called": [("helper", T("helpers.helper", "name"))],
    "cases.nested_called": [("helper", T("helpers.helper", "name")), ("inner", NO("nested-function")), ("second", T("helpers.second", "name"))],
    "cases.nested_returned": [("helper", T("helpers.helper", "name"))],
    "cases.in_lambda": [("helper", T("helpers.helper", "name"))],
    "cases.in_comprehension": [("helper", T("helpers.helper", "name")), ("sorted", OUT("builtins.sorted"))],
    "cases.class_inside": [("Local", OUT("builtins.object.__init__", makes="cases.class_inside.<locals>.Local"))],
    "cases.class_inside.<locals>.Local.method": [("helper", T("helpers.helper", "name"))],
    "cases.class_inside.<locals>.Local.again": [
        ("self.method", T("cases.class_inside.<locals>.Local.method", "type", on="cases.class_inside.<locals>.Local"))],
    "cases.placed": [("helper", T("helpers.helper", "name")), ("second", T("helpers.second", "name")), ("build", T("helpers.build", "name")),
        ("cached", T("helpers.cached", "name")), ("open", OUT("builtins.open")), ("handle.read", OUT("_io._TextIOBase.read")),
        ("helper", T("helpers.helper", "name")), ("second", T("helpers.second", "name")), ("build", T("helpers.build", "name")),
        ("helper", T("helpers.helper", "name"))],
    "cases.order": [("second", T("helpers.second", "name")), ("print", OUT("builtins.print")), ("helper", T("helpers.helper", "name")),
        ("build", T("helpers.build", "name")), ("build().area", T("shapes.Other.area", "type", on="shapes.Other"))],
    "cases.outside": [("len", OUT("builtins.len")), ("os.getcwd", OUT("os.getcwd")), ("items.append", OUT("builtins.list.append")),
        ("requests.get", OUT("requests.get"))],
    "cases.decorated": [("wrapped", NO("decorated")), ("cached", T("helpers.cached", "name"))],
    "cases.patched": [("p.spin", NO("assigned"))],
    "cases.optional": [("other.area", T("shapes.Other.area", "type", on="shapes.Other"))],
    "cases.several": [("thing.area", NO("overridden"))],
    "cases.both": [("b.describe", T("shapes.Left.describe", "type", on="shapes.Both"))],
    "helpers.build": [("Other", OUT("builtins.object.__init__", makes="shapes.Other"))],
    "helpers.build_untyped": [("Other", OUT("builtins.object.__init__", makes="shapes.Other"))],
    "helpers.build_base": [("Square", OUT("builtins.object.__init__", makes="shapes.Square"))],
    "helpers.wrap": [("function", NO("variable"))],
    "shadow.speak": [("print", T("shadow.print", "name")), ("len", OUT("builtins.len"))],
    "shapes.Base.make": [("cls", NO("variable"))],
    "shapes.Square.describe": [("super", OUT("builtins.super")), ("super().describe", T("shapes.Base.describe", "type", via="super"))],
    "shapes.Left.describe": [("super", OUT("builtins.super")), ("super().describe", NO("overridden"))],
    "shapes.Made.__new__": [("super", OUT("builtins.super")), ("super().__new__", OUT("builtins.object.__new__"))],
    "star.through_star": [("helper", T("helpers.helper", "name")), ("second", NO("star-import")), ("print", T("shadow.print", "name")),
        ("len", OUT("builtins.len"))],
}

# The wrong ties the planted cases invite: (function, called expression) -> the target a careless reading gives.
WRONG = {
    ("cases.rebound", "shape.area"): "shapes.Square.area",                      # mypy's own answer
    ("cases.rebound_parameter", "shape.area"): "shapes.Square.area",
    ("cases.overridden_below", "base.area"): "shapes.Base.area",                # a Square has its own
    ("cases.on_returned_base", "build_base().area"): "shapes.Base.area",
    ("shapes.Left.describe", "super().describe"): "shapes.Base.describe",       # in a Both it is Right.describe
    ("cases.module_variable", "helpers.keeper.area"): "shapes.Other.area",
    ("cases.constructors", "Made"): "shapes.Made.__init__",
    ("cases.Holder.run", "self.handler"): "cases.Holder.handler",
    ("cases.Holder.run", "self.action"): "helpers.helper",
    ("cases.variable_holding", "alias"): "helpers.helper",
    ("cases.parameter_holding", "helper"): "helpers.helper",                    # the parameter hides the function
    ("cases.local_holding", "second"): "helpers.second",
    ("cases.defined_twice", "twice"): "helpers.twice",
    ("cases.defined_in_two_branches", "either"): "helpers.either",
    ("cases.imported_twice", "fallback"): "helpers.helper",
    ("cases.method_defined_twice", "t.turn"): "shapes.Twice.turn",
    ("cases.through_module", "helpers.twice"): "helpers.twice",
    ("cases.by_getattr", "getattr(other, 'area')"): "shapes.Other.area",
    ("cases.nested_called", "inner"): "cases.nested_called",
    ("cases.decorated", "wrapped"): "helpers.wrapped",
    ("cases.patched", "p.spin"): "shapes.Patched.spin",
    ("cases.Holder.through_property", "self.shape.maker"): "shapes.Other.maker",
    ("cases.several", "thing.area"): "shapes.Other.area",
    ("star.through_star", "second"): "star.second",
    ("shadow.speak", "print"): "builtins.print",
    ("star.through_star", "print"): "builtins.print",
}


def said(site: dict) -> tuple:
    if site["tied"]:
        return ("tied", site["to"], site["by"], site["receiver"], site["via"], site["constructs"])
    if site["reason"] == "outside":
        return ("outside", site["to"], site["constructs"])
    return ("not tied", site["reason"], site["constructs"])


@NEEDS_MYPY
class Planted(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from spectracer.callfacts import call_facts
        cls.facts = call_facts(PLANTED)
        cls.by_id: dict[str, list[dict]] = {}
        for function in cls.facts["functions"]:
            cls.by_id.setdefault(function["id"], []).append(function)

    def sites(self, name: str) -> list[dict]:
        (function,) = self.by_id["planted." + name]
        return function["sites"]

    def site(self, name: str, text: str, nth: int = 0) -> dict:
        return [s for s in self.sites(name) if s["text"] == text][nth]

    def test_every_site_is_what_was_planted(self):
        got = {f["id"].removeprefix("planted."): [(s["text"], said(s)) for s in f["sites"]] for f in self.facts["functions"] if f["sites"]}
        self.assertEqual(sorted(got), sorted(EXPECTED))             # no function with calls is left out of the table, none is missing
        for name, sites in EXPECTED.items():
            with self.subTest(function=name):
                self.assertEqual(got[name], sites)

    def test_no_planted_case_is_tied_wrongly(self):
        for (name, text), wrong in WRONG.items():
            with self.subTest(function=name, call=text):
                found = [s for s in self.sites(name) if s["text"] == text]
                self.assertTrue(found)
                for site in found:
                    self.assertNotEqual(site["to"], "planted." + wrong if not wrong.startswith("builtins.") else wrong)

    def test_the_hard_cases_named_in_the_bar_are_all_there(self):
        for name in ("cases.rebound", "cases.inherited", "shapes.Square.describe", "cases.class_method", "cases.static_method",
                     "cases.on_returned", "cases.Holder.run", "cases.defined_twice", "cases.by_getattr", "cases.nested_never_called",
                     "cases.nested_called", "cases.nested_returned", "cases.class_inside.<locals>.Local.method"):
            self.assertIn("planted." + name, self.by_id)

    def test_every_function_and_method_has_a_record(self):
        import ast
        wanted = []
        for path in sorted(PLANTED.glob("*.py")):
            if path.name == "boom.py":
                continue
            module = "planted" if path.name == "__init__.py" else f"planted.{path.stem}"

            def defs(body, prefix, in_function):
                for node in body:
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        if not in_function:
                            wanted.append((f"{prefix}.{node.name}", node.lineno))
                        defs(node.body, f"{prefix}.{node.name}.<locals>", True)
                    elif isinstance(node, ast.ClassDef):
                        defs(node.body, f"{prefix}.{node.name}", False)
                    else:
                        for part in ("body", "orelse", "finalbody"):
                            defs(getattr(node, part, []) or [], prefix, in_function)
            defs(ast.parse(path.read_text(encoding="utf-8")).body, module, False)
        self.assertEqual(sorted((f["id"], f["line"]) for f in self.facts["functions"]), sorted(wanted))
        self.assertEqual({f["id"]: f["defined"] for f in self.facts["functions"] if f["defined"] != 1},
                         {"planted.helpers.twice": 2, "planted.helpers.either": 2, "planted.shapes.Twice.turn": 2})
        for function in self.facts["functions"]:
            self.assertEqual((function["id"].startswith(function["module"] + "."), function["file"].startswith("planted/")), (True, True))
            self.assertEqual(function["class"] is None, function["id"] == f'{function["module"]}.{function["name"]}')

    def test_sites_are_in_source_order_and_complete(self):
        from spectracer import callfacts
        for function in self.facts["functions"]:
            sites = function["sites"]
            self.assertEqual([s["order"] for s in sites], list(range(len(sites))))
            self.assertEqual(sorted(s["runs"] for s in sites), list(range(len(sites))))
            self.assertEqual([(s["line"], s["column"]) for s in sites], sorted((s["line"], s["column"]) for s in sites))
            for s in sites:
                self.assertEqual(s["tied"], s["reason"] is None)
                self.assertEqual(s["tied"], s["kind"] is not None)
                self.assertEqual(s["straight"], s["inside"] == [])
                if s["tied"]:
                    self.assertIn(s["kind"], ("function", "method"))
                    self.assertIn(s["by"], ("name", "type"))
                    self.assertEqual(s["to"].endswith(".__init__"), s["constructs"] is not None)
                else:
                    self.assertIn(s["reason"], callfacts.REASONS)
                    self.assertTrue(s["why"])
                    self.assertEqual(s["to"] is not None, s["reason"] == "outside")

    def test_every_tie_names_something_that_is_there(self):
        for function in self.facts["functions"]:
            for s in function["sites"]:
                if s["tied"]:
                    self.assertIn(s["to"], self.by_id, s)
                    self.assertEqual(len(self.by_id[s["to"]]), 1)       # never a function that is defined twice

    def test_straight_line_code(self):
        placed = [(s["text"], s["straight"], s["inside"]) for s in self.sites("cases.placed")]
        self.assertEqual(placed, [
            ("helper", True, []), ("second", False, ["branch"]), ("build", False, ["loop"]), ("cached", False, ["try"]),
            ("open", True, []),                         # the expression of the with line runs where it is written
            ("handle.read", False, ["with"]),
            ("helper", False, ["branch"]),              # the right side of "and"
            ("second", False, ["branch"]), ("build", False, ["branch"]),        # the two arms of a conditional expression
            ("helper", True, [])])
        self.assertEqual(self.site("cases.optional", "other.area")["inside"], ["branch"])

    def test_calls_inside_inner_code_say_so(self):
        for name, inner in (("cases.nested_never_called", "nested function"), ("cases.nested_called", "nested function"),
                            ("cases.nested_returned", "nested function"), ("cases.in_lambda", "lambda"), ("cases.in_comprehension", "comprehension")):
            with self.subTest(function=name):
                site = self.site(name, "helper")
                self.assertEqual((site["inner"], site["straight"], site["inside"]), (inner, False, [inner]))
                self.assertEqual(site["to"], "planted.helpers.helper")       # tied, and marked: part B must not take it for a call the function makes
        called = self.sites("cases.nested_called")
        self.assertEqual([(s["text"], s["inner"], s["straight"]) for s in called],
                         [("helper", "nested function", False), ("inner", None, True), ("second", None, True)])
        self.assertEqual(self.site("cases.in_comprehension", "sorted")["straight"], True)      # the first iterable runs straight away
        self.assertEqual(self.site("helpers.wrap", "function")["inner"], "nested function")

    def test_a_method_of_a_class_inside_a_function_is_its_own(self):
        outer = self.sites("cases.class_inside")
        self.assertEqual([s["text"] for s in outer], ["Local"])                 # the calls in Local's methods are not class_inside's
        self.assertEqual(outer[0]["constructs"], "planted.cases.class_inside.<locals>.Local")
        method = self.site("cases.class_inside.<locals>.Local.method", "helper")
        self.assertEqual((method["straight"], method["inner"]), (True, None))
        (record,) = self.by_id["planted.cases.class_inside.<locals>.Local.method"]
        self.assertEqual(record["class"], "planted.cases.class_inside.<locals>.Local")

    def test_the_order_calls_run_in(self):
        order = self.sites("cases.order")
        self.assertEqual([s["text"] for s in order], ["second", "print", "helper", "build", "build().area"])        # as written
        self.assertEqual([s["text"] for s in sorted(order, key=lambda s: s["runs"])], ["second", "helper", "build", "build().area", "print"])
        comprehension = self.sites("cases.in_comprehension")
        self.assertEqual([s["text"] for s in sorted(comprehension, key=lambda s: s["runs"])], ["sorted", "helper"])

    def test_candidates_are_listed_where_a_subclass_decides(self):
        self.assertEqual(self.site("cases.overridden_below", "base.area")["candidates"], ["planted.shapes.Base.area", "planted.shapes.Square.area"])
        self.assertEqual(self.site("shapes.Left.describe", "super().describe")["candidates"],
                         ["planted.shapes.Base.describe", "planted.shapes.Right.describe"])

    def test_counts_and_share(self):
        from spectracer.callfacts import tied_share
        counts = self.facts["counts"]
        sites = [s for f in self.facts["functions"] for s in f["sites"]]
        self.assertEqual(counts["sites"], len(sites))
        self.assertEqual(counts["tied"], sum(s["tied"] for s in sites))
        self.assertEqual(counts["outside"], sum(s["reason"] == "outside" for s in sites))
        self.assertEqual(counts["tied"] + counts["outside"] + counts["not_tied"], counts["sites"])
        self.assertEqual(sum(counts["reasons"].values()), counts["sites"] - counts["tied"])
        share = tied_share(self.facts)
        self.assertEqual(share["share"], round(counts["tied"] / (counts["tied"] + counts["not_tied"]), 3))

    def test_the_analysed_code_is_never_imported(self):
        self.assertTrue((PLANTED / "boom.py").exists())             # importing the package's modules one by one would raise
        self.assertFalse([name for name in sys.modules if name == "planted" or name.startswith("planted.")])
        self.assertFalse(list(PLANTED.rglob(".mypy_cache")))
        self.assertNotIn("requests", sys.modules)                   # the module the fixture imports is not installed and not looked for
        self.assertTrue(any(f["id"] == "planted.cases.outside" for f in self.facts["functions"]))

    def test_the_same_files_give_the_same_facts(self):
        from spectracer.callfacts import call_facts
        self.assertEqual(json.dumps(call_facts(PLANTED)), json.dumps(self.facts))


@NEEDS_MYPY
class OtherPackages(unittest.TestCase):
    """The reader on the fixture packages written for other runs: it reads each, and no tie names something that
    is not in the package."""

    def test_every_fixture_package_is_read_and_ties_only_what_exists(self):
        from spectracer.callfacts import call_facts
        from spectracer.extract import extract
        from spectracer.reader import class_nodes, package_files
        tied = 0
        for package in PACKAGES:
            with self.subTest(package=package.name):
                facts = call_facts(package)
                functions = {f["id"] for f in facts["functions"]}
                classes = {c["id"] for c in extract(package)["classes"]}
                for path, _, tree in package_files(package.resolve(), True)[0]:
                    module = ".".join(path.relative_to(package.resolve().parent).with_suffix("").parts).removesuffix(".__init__")
                    classes |= {cid for cid, _ in class_nodes(tree, module, True, True)}
                for function in facts["functions"]:
                    for s in function["sites"]:
                        if s["tied"]:
                            tied += 1
                            self.assertIn(s["to"], functions, (function["id"], s))
                        if s["constructs"] is not None:
                            self.assertIn(s["constructs"], classes, (function["id"], s))
        self.assertGreater(tied, 50)

    def test_an_import_inside_a_function_hides_the_modules_own(self):
        """The fixture of Run 22: one name imported at the top of the module and again, for something else, inside a
        function. Today's call reader (modules.py) ties both calls to shadowing.parts.Wheel."""
        from spectracer.callfacts import call_facts
        sites = {f["id"]: f["sites"] for f in call_facts(FIXTURES / "shadowing")["functions"]}
        (other,) = sites["shadowing.imports.FunctionImportOfAnotherClass.run"]
        self.assertEqual(other["constructs"], "shadowing.parts.Engine")
        (outside,) = sites["shadowing.imports.FunctionImport.run"]
        self.assertEqual((outside["tied"], outside["reason"], outside["to"]), (False, "outside", "fractions.Fraction"))
        (same,) = sites["shadowing.imports.FunctionImportOfTheSameClass.run"]
        self.assertEqual(same["constructs"], "shadowing.parts.Wheel")


class Switch(unittest.TestCase):
    def test_off_is_the_default(self):
        from spectracer import callfacts
        with mock.patch.dict(os.environ):
            os.environ.pop("SPECTRACER_CALL_FACTS", None)
            self.assertEqual(callfacts.mode(), "off")
            os.environ["SPECTRACER_CALL_FACTS"] = "on"
            self.assertEqual(callfacts.mode(), "on")
            self.assertEqual(callfacts.mode("off"), "off")
            os.environ["SPECTRACER_CALL_FACTS"] = "yes"
            with self.assertRaises(ValueError):
                callfacts.mode()

    def test_a_bad_setting_is_refused_by_the_graph(self):
        with self.assertRaises(GraphError):
            build(PLANTED, sources=("ast",), call_facts="yes")

    def test_with_the_switch_off_the_module_is_not_loaded(self):
        code = ("import sys; from spectracer.graph import build; g = build(sys.argv[1], sources=('ast',)); "
                "print('spectracer.callfacts' in sys.modules, 'call_facts' in g.readers, 'call_facts' in g.settings)")
        env = {k: v for k, v in os.environ.items() if k != "SPECTRACER_CALL_FACTS"}
        env["PYTHONPATH"] = str(ROOT / "src")
        done = subprocess.run([sys.executable, "-c", code, str(FIXTURES / "shop")], capture_output=True, text=True, env=env)
        self.assertEqual(done.stdout.split(), ["False", "False", "False"], done.stderr)

    def test_the_switch_is_in_the_readme(self):
        self.assertIn("| `SPECTRACER_CALL_FACTS` | `off` | `on` |", (ROOT / "README.md").read_text(encoding="utf-8"))

    def test_the_switch_is_not_one_a_check_must_agree_on(self):
        from spectracer import graph
        self.assertNotIn("SPECTRACER_CALL_FACTS", graph._SWITCHES)


@NEEDS_MYPY
class InTheGraph(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with mock.patch.dict(os.environ):
            os.environ.pop("SPECTRACER_CALL_FACTS", None)
            cls.off = build(PLANTED)
        cls.on = build(PLANTED, call_facts="on")

    def test_a_graph_built_without_them_is_what_it_was(self):
        self.assertNotIn("call_facts", self.off.readers)
        self.assertNotIn("call_facts", self.off.settings)
        self.assertFalse(self.off.lines(reader="call_facts"))
        self.assertFalse([p for p in self.off.points.values() if "call_facts" in p["seen_by"]])
        with self.assertRaises(GraphError):
            self.off.call_facts()

    def test_the_other_readers_lines_are_untouched(self):
        mine = [e for e in self.on.lines_list if e["reader"] != "call_facts"]
        self.assertEqual(mine, self.off.lines_list)
        self.assertEqual({k: v for k, v in self.on.readers.items() if k != "call_facts"}, self.off.readers)
        self.assertEqual({k: v for k, v in self.on.settings.items() if k != "call_facts"}, self.off.settings)
        self.assertEqual(self.on.settings["call_facts"], "on")
        for ask in ("module_facts", "members", "effects", "machines"):
            self.assertEqual(getattr(self.on, ask)(), getattr(self.off, ask)(), ask)
        for source in ("ast", "mypy"):
            self.assertEqual(self.on.class_facts(source), self.off.class_facts(source))
        without = lambda points: {k: {**p, "seen_by": [r for r in p["seen_by"] if r != "call_facts"]} for k, p in points.items()}
        self.assertEqual({k: p for k, p in without(self.on.points).items() if k in self.off.points}, self.off.points)

    def test_the_readers_result_comes_back_out(self):
        from spectracer.callfacts import call_facts
        self.assertEqual(self.on.call_facts(), call_facts(PLANTED))
        self.assertEqual([s["text"] for s in self.on.call_sites("planted.cases.order")], ["second", "print", "helper", "build", "build().area"])
        self.assertEqual(self.on.call_sites("planted.no.such"), [])

    def test_lines_and_standing(self):
        lines = self.on.lines(reader="call_facts")
        sites = [e for e in lines if e["kind"] != "contains"]
        self.assertEqual(len(sites), self.on.readers["call_facts"]["counts"]["sites"])
        self.assertEqual(len([e for e in lines if e["kind"] == "contains"]), self.on.readers["call_facts"]["counts"]["functions"])
        for e in sites:
            data = e["data"]
            self.assertTrue(e["from"].startswith("function:") and e["file"] and e["line"])
            if data["tied"]:
                self.assertEqual((e["kind"], e["standing"]), ("calls", READ if data["by"] == "name" else UNPROVED))
                self.assertTrue(e["to"].startswith("function:"))
            elif data["reason"] == "outside":
                self.assertEqual(e["kind"], "calls")
                self.assertTrue(e["to"].startswith("outside:"))
            else:
                self.assertEqual((e["kind"], e["standing"], e["to"], e["about"]), ("unknown", UNKNOWN, None, "calls"))
        rebound = [e for e in sites if e["from"] == "function:planted.cases.rebound" and e["data"]["text"] == "shape.area"]
        self.assertEqual([(e["kind"], e["data"]["reason"]) for e in rebound], [("unknown", "rebound")])
        tied = [e for e in sites if e["from"] == "function:planted.cases.inherited"]
        self.assertEqual([(e["to"], e["standing"], e["data"]["receiver"]) for e in tied],
                         [("function:planted.shapes.Base.describe", UNPROVED, "planted.shapes.Circle")])
        self.assertEqual(self.on.unknown_counts()["call_facts"], {"calls": self.on.readers["call_facts"]["counts"]["not_tied"]})

    def test_saved_and_loaded(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "graph.json"
            self.on.save(path)
            back = Graph.load(path)
        self.assertEqual(back, self.on)
        self.assertEqual(back.call_facts(), self.on.call_facts())

    def test_the_environment_turns_them_on(self):
        with mock.patch.dict(os.environ, {"SPECTRACER_CALL_FACTS": "on"}):
            graph = build(PLANTED)
            self.assertEqual(graph, self.on)
            self.assertEqual(graph.settings["environment"], self.off.settings["environment"])      # not a variable a check must agree on
            self.assertEqual(build(PLANTED, call_facts="off"), self.off)

    def test_a_check_reads_the_same_with_them_in_the_graph(self):
        from spectracer import graphcheck
        shop = FIXTURES / "shop"
        for name in ("shop.correct.mmd", "shop.order-status.mmd"):
            text = (FIXTURES / name).read_text(encoding="utf-8")
            with mock.patch.dict(os.environ):
                os.environ.pop("SPECTRACER_CALL_FACTS", None)
                plain = graphcheck.check(text, shop, check_facts="graph")
                direct = graphcheck.check(text, shop, check_facts="direct")
                os.environ["SPECTRACER_CALL_FACTS"] = "on"
                with_them = graphcheck.check(text, shop, check_facts="graph")
                direct_on = graphcheck.check(text, shop, check_facts="direct")
                kind = "state" if "order-status" in name else "class"
                handed = graphcheck.check(text, shop, check_facts="graph", graph=graphcheck.graph_for(shop, kind))
            self.assertEqual(json.dumps(with_them, sort_keys=True), json.dumps(plain, sort_keys=True))
            self.assertEqual(json.dumps(handed, sort_keys=True), json.dumps(plain, sort_keys=True))
            self.assertEqual(json.dumps(direct_on, sort_keys=True), json.dumps(direct, sort_keys=True))


if __name__ == "__main__":
    unittest.main()
