"""Run 22: a second opinion, from our own scope analysis, on every name mypy reads as a class.

The fixture package "shadowing" has one class per pattern. The tables below say what each must give.
SHADOWED, REBOUND, CONTROL_USES and CONTROL_INHERITS were written by hand before the check was run
on the fixture (and before the check existed). MYPY_ALONE was filled in afterwards: it records what
mypy gives with the check switched off, which is what the run set out to learn.
"""
import ast
import os
import unittest
from pathlib import Path
from unittest import mock

from spectracer import mypy_facts as scopes       # the scope analysis lives in mypy_facts.py
from spectracer.check import check
from spectracer.extract import _imports, _module_name, extract
from spectracer.mypy_facts import PINNED, available, mypy_facts

PACKAGE = Path(__file__).parent / "fixtures" / "shadowing"
S = "shadowing."
WHEEL, ENGINE, GEAR, AXLE = S + "parts.Wheel", S + "parts.Engine", S + "parts.Gear", S + "parts.Axle"
OFF = {"SPECTRACER_SCOPE_CHECK": "off"}

# Written before the run. The name is bound inside the function (or by an import inside it):
# class, the class whose name is shadowed. Expected: no link, and the drawn arrow is never confirmed.
SHADOWED = [
    ("cases.LocalAssignment", WHEEL),                       # a local assignment
    ("cases.Parameter", WHEEL),                             # a parameter
    ("cases.LoopVariable", WHEEL),                          # a loop variable
    ("cases.ComprehensionVariable", WHEEL),                 # a comprehension variable
    ("imports.FunctionImport", WHEEL),                      # an import inside a function under a class's name
    ("imports.FunctionImportOfAnotherClass", WHEEL),        # the same, where what is imported is another class of the package
    ("cases.DeletedInTheFunction", WHEEL),                  # "del" of the name later in the function
    ("cases.BoundLaterInTheEnclosingFunction", WHEEL),      # read in a nested function; the function around it binds the name later
]
# Written before the run. The name is bound more than once at module level:
# class, kind of arrow, the class named, the reason the check must give. Expected: no link, the arrow cannot be confirmed.
MORE_THAN_ONCE, WHERE_DEFINED = "name bound more than once", "name bound again where the class is defined"
REBOUND = [
    ("rebound.ReadsRebound", "uses", WHEEL, MORE_THAN_ONCE),             # a rebinding at module level after the class
    ("rebound.AnnotatesRebound", "uses", WHEEL, MORE_THAN_ONCE),         # the same name in an annotation
    ("rebound.InheritsRebound", "inherits", WHEEL, MORE_THAN_ONCE),      # the same name as a base
    ("cases.ReadsReboundElsewhere", "uses", GEAR, WHERE_DEFINED),        # the rebinding is in the module that defines the class
    ("cases.AnnotatesReboundElsewhere", "uses", GEAR, WHERE_DEFINED),
    ("cases.InheritsReboundElsewhere", "inherits", GEAR, WHERE_DEFINED),
    ("fallback.ReadsFallback", "uses", ENGINE, MORE_THAN_ONCE),          # two bindings on two branches (a known cost: mypy may be right)
]
# Written before the run. Every link the fixture has; nothing else may be counted.
CONTROL_USES = {
    (S + "cases.OnlyRead", WHEEL), (S + "cases.Dotted", WHEEL), (S + "cases.ThroughAlias", WHEEL),
    (S + "cases.UnderTypeChecking", AXLE), (S + "cases.ParameterAnnotation", WHEEL),
    (S + "cases.Outer", S + "cases.Outer.Inner"),
    (S + "imports.FunctionImportOfAnotherClass", ENGINE), (S + "imports.FunctionImportOfTheSameClass", WHEEL),
    (S + "imports.ReadsBeside", WHEEL), (S + "stars.ThroughStar", WHEEL),
}
CONTROL_INHERITS = {(S + "cases.InheritsPlain", ENGINE)}

# Filled in after the first run with the check switched off: the false links mypy alone gives on this fixture.
# Of the six patterns the bar names, mypy alone is right on five (the first five of SHADOWED: it gives no link)
# and wrong on the sixth (a rebinding at module level: every form of it). It is also wrong on the two patterns
# added beside them ("del" in the function; bound later in the enclosing function).
MYPY_ALONE_USES = {
    (S + "cases.DeletedInTheFunction", WHEEL), (S + "cases.BoundLaterInTheEnclosingFunction", WHEEL),
    (S + "rebound.ReadsRebound", WHEEL), (S + "rebound.AnnotatesRebound", WHEEL),
    (S + "cases.ReadsReboundElsewhere", GEAR), (S + "cases.AnnotatesReboundElsewhere", GEAR),
    (S + "fallback.ReadsFallback", ENGINE),
}
MYPY_ALONE_INHERITS = {(S + "rebound.InheritsRebound", WHEEL), (S + "cases.InheritsReboundElsewhere", GEAR)}
LOCAL_WHERE_MYPY_READ_THE_CLASS = ["cases.BoundLaterInTheEnclosingFunction", "cases.DeletedInTheFunction"]
NEEDS_MYPY = f"the pinned pure-Python mypy {PINNED} is not installed"


def links(facts: dict) -> tuple[set, set]:
    return ({(e["from"], e["to"]) for e in facts["uses"]},
            {(e["from"], e["to"]) for e in facts["inherits"] if e["internal"]})


def arrow(cls: str, kind: str, target: str) -> str:
    end = target.rpartition(".")[2]
    return f'classDiagram\n    class X["{cls}"]\n' + (f"    X ..> {end}\n" if kind == "uses" else f"    {end} <|-- X\n")


@unittest.skipUnless(available(), NEEDS_MYPY)
class NoLinkFromAShadowedName(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.facts = mypy_facts(PACKAGE, scope_check="on")
        cls.uses, cls.inherits = links(cls.facts)
        cls.said = [u for u in cls.facts["unknown"] if u["why"] in scopes.SCOPE_WHYS]

    def test_a_name_bound_in_the_function_gives_no_link(self):
        for name, target in SHADOWED:
            with self.subTest(case=name):
                self.assertNotIn((S + name, target), self.uses)

    def test_a_name_bound_more_than_once_gives_no_link(self):
        for name, kind, target, _ in REBOUND:
            with self.subTest(case=name):
                self.assertNotIn((S + name, target), self.uses if kind == "uses" else self.inherits)

    def test_exactly_the_links_of_the_controls_are_counted(self):
        self.assertEqual(self.uses, CONTROL_USES)
        self.assertEqual(self.inherits, CONTROL_INHERITS)

    def test_each_name_bound_more_than_once_is_listed_with_the_reason(self):
        for name, kind, target, why in REBOUND:
            with self.subTest(case=name):
                found = [u for u in self.said if u["from"] == S + name]
                self.assertEqual([(u["kind"], u["why"], u["text"]) for u in found], [(kind, why, target.rpartition(".")[2])])
                self.assertTrue(found[0]["file"].startswith("shadowing/") and found[0]["line"] > 0, found[0])

    def test_the_check_speaks_only_where_mypy_read_the_class(self):
        # On the first six of SHADOWED mypy itself gives no link, so there is nothing to speak against and nothing new is listed.
        self.assertEqual(sorted({u["from"] for u in self.said}),
                         sorted(S + name for name in [r[0] for r in REBOUND] + LOCAL_WHERE_MYPY_READ_THE_CLASS))
        for name in LOCAL_WHERE_MYPY_READ_THE_CLASS:
            self.assertEqual({(u["kind"], u["why"], u["text"]) for u in self.said if u["from"] == S + name},
                             {("uses", scopes.LOCAL, "Wheel")})

    def test_the_facts_say_the_check_was_made(self):
        self.assertEqual(self.facts["source"]["scope_check"], "symtable")


@unittest.skipUnless(available(), NEEDS_MYPY)
class FalseArrows(unittest.TestCase):
    """A diagram that draws the false arrow: not found or cannot confirm, never confirmed."""

    def test_arrow_to_a_name_bound_in_the_function_is_never_confirmed(self):
        for name, target in SHADOWED:
            with self.subTest(case=name):
                r = check(arrow(name, "uses", target), PACKAGE)
                self.assertEqual(r["outcomes"]["confirmed"], 0, r)
                self.assertEqual(r["outcomes"]["not_found"] + r["outcomes"]["cannot_confirm"], 1)

    def test_arrow_to_a_name_bound_more_than_once_cannot_be_confirmed(self):
        for name, kind, target, why in REBOUND:
            with self.subTest(case=name):
                r = check(arrow(name, kind, target), PACKAGE)
                self.assertEqual(r["outcomes"], {"confirmed": 0, "not_found": 0, "cannot_confirm": 1}, r)
                self.assertEqual(r["cannot_confirm"][kind], [[S + name, target]])
                reasons = [reason for found in r["cannot_confirm_because"][kind].values() for reason in found]
                self.assertTrue(any(reason.startswith(why) for reason in reasons), reasons)
                self.assertTrue(r["conforms"])          # unverified, not an error

    def test_under_the_annotations_rule_a_rebound_annotation_still_cannot_be_confirmed(self):
        r = check(arrow("cases.AnnotatesReboundElsewhere", "uses", GEAR), PACKAGE, uses="annotations")
        self.assertEqual(r["outcomes"], {"confirmed": 0, "not_found": 0, "cannot_confirm": 1})
        r = check(arrow("cases.ReadsReboundElsewhere", "uses", GEAR), PACKAGE, uses="annotations")       # a doubt in code hides no annotation
        self.assertEqual(r["outcomes"], {"confirmed": 0, "not_found": 1, "cannot_confirm": 0})

    def test_the_true_arrows_are_confirmed(self):
        text = ("classDiagram\n    OnlyRead ..> Wheel\n    Dotted ..> Wheel\n    ThroughAlias ..> Wheel\n    UnderTypeChecking ..> Axle\n"
                "    ParameterAnnotation ..> Wheel\n    Outer ..> Inner\n    FunctionImportOfAnotherClass ..> Engine\n"
                "    FunctionImportOfTheSameClass ..> Wheel\n    ReadsBeside ..> Wheel\n    ThroughStar ..> Wheel\n    Engine <|-- InheritsPlain\n")
        r = check(text, PACKAGE)
        self.assertTrue(r["conforms"], r)
        self.assertEqual(r["outcomes"], {"confirmed": 11, "not_found": 0, "cannot_confirm": 0})
        self.assertEqual(r["facts_source"]["scope_check"], "symtable")


@unittest.skipUnless(available(), NEEDS_MYPY)
class Switch(unittest.TestCase):
    """SPECTRACER_SCOPE_CHECK=off: the facts as they were before Run 22."""

    def test_off_gives_what_mypy_alone_gives(self):
        facts = mypy_facts(PACKAGE, scope_check="off")
        uses, inherits = links(facts)
        self.assertEqual(uses, CONTROL_USES | MYPY_ALONE_USES)
        self.assertEqual(inherits, CONTROL_INHERITS | MYPY_ALONE_INHERITS)
        self.assertEqual([u for u in facts["unknown"] if u["why"] in scopes.SCOPE_WHYS], [])
        self.assertNotIn("scope_check", facts["source"])

    def test_mypy_alone_gives_no_link_on_five_of_the_six_patterns_of_the_bar(self):
        uses, _ = links(mypy_facts(PACKAGE, scope_check="off"))
        for name, target in SHADOWED[:6]:
            with self.subTest(case=name):
                self.assertNotIn((S + name, target), uses)

    def test_mypy_alone_confirms_the_false_arrows_the_check_stops(self):
        with mock.patch.dict(os.environ, OFF):
            for name, kind, target in ([(n, "uses", t) for n, t in SHADOWED[6:]] + [r[:3] for r in REBOUND]):
                with self.subTest(case=name):
                    r = check(arrow(name, kind, target), PACKAGE)
                    self.assertEqual(r["outcomes"], {"confirmed": 1, "not_found": 0, "cannot_confirm": 0})
                    self.assertNotIn("scope_check", r["facts_source"])

    def test_the_environment_variable_sets_the_default(self):
        with mock.patch.dict(os.environ, OFF):
            self.assertEqual(mypy_facts(PACKAGE), mypy_facts(PACKAGE, scope_check="off"))
            self.assertEqual(mypy_facts(PACKAGE, scope_check="on")["source"]["scope_check"], "symtable")       # the argument wins
        with mock.patch.dict(os.environ, {"SPECTRACER_SCOPE_CHECK": "on"}):
            self.assertEqual(mypy_facts(PACKAGE), mypy_facts(PACKAGE, scope_check="on"))
        with mock.patch.dict(os.environ):
            os.environ.pop("SPECTRACER_SCOPE_CHECK", None)
            self.assertEqual(mypy_facts(PACKAGE), mypy_facts(PACKAGE, scope_check="on"))                       # nothing set: on

    def test_another_value_is_rejected(self):
        with self.assertRaises(ValueError):
            mypy_facts(PACKAGE, scope_check="sometimes")
        with mock.patch.dict(os.environ, {"SPECTRACER_SCOPE_CHECK": "maybe"}):
            with self.assertRaises(ValueError):
                mypy_facts(PACKAGE)

    def test_the_older_fixtures_give_the_same_facts_on_and_off(self):
        # Nothing in them is bound in a way the check speaks against; the one older guard ("used before definition") still answers first.
        fixtures = PACKAGE.parent
        for name in ("scoping", "mypy_unknowns", "reexport"):
            with self.subTest(package=name):
                on, off = mypy_facts(fixtures / name, scope_check="on"), mypy_facts(fixtures / name, scope_check="off")
                self.assertEqual(on.pop("source").pop("scope_check"), "symtable")
                on["source"] = off["source"]
                self.assertEqual(on, off)
        before = [u for u in mypy_facts(fixtures / "scoping")["unknown"] if u["from"].endswith("BoundAfterUse")]
        self.assertEqual([(u["why"], u["text"]) for u in before], [("used before definition", "Wheel")])


class ScopeOpinion(unittest.TestCase):
    """The scope analysis on its own: what the scope analysis says about a name at a place. Needs no mypy."""

    @classmethod
    def setUpClass(cls):
        cls.trees, imports = {}, {}
        cls.opinion = scopes.Opinion(imports)
        for path in sorted(PACKAGE.rglob("*.py")):
            module, text = _module_name(PACKAGE, path), path.read_text(encoding="utf-8")
            cls.trees[module] = ast.parse(text)
            imports[module] = _imports(cls.trees[module], module, path.name == "__init__.py")
            cls.opinion.read(module, text, cls.trees[module], str(path), path.name == "__init__.py")
        cls.opinion.known = {c["id"] for c in extract(PACKAGE)["classes"]}

    def says(self, module: str, cls: str, name: str, fullname, rest=(), nth: int = 0):
        """About the nth place where the name is read inside the class."""
        body = next(n for n in ast.walk(self.trees[S + module]) if isinstance(n, ast.ClassDef) and n.name == cls)
        reads = sorted((n.lineno, n.col_offset) for part in body.body for n in ast.walk(part)
                       if isinstance(n, ast.Name) and n.id == name and isinstance(n.ctx, ast.Load))
        return self.opinion.name(S + module, *reads[nth], name, list(rest), fullname)

    def test_names_of_a_function(self):
        for cls in ("LocalAssignment", "Parameter", "ComprehensionVariable", "DeletedInTheFunction", "BoundLaterInTheEnclosingFunction"):
            with self.subTest(case=cls):
                self.assertEqual(self.says("cases", cls, "Wheel", WHEEL), scopes.LOCAL)

    def test_import_inside_a_function(self):
        self.assertEqual(self.says("imports", "FunctionImportOfAnotherClass", "Wheel", WHEEL), scopes.OTHER)
        self.assertIsNone(self.says("imports", "FunctionImportOfAnotherClass", "Wheel", ENGINE))
        self.assertIsNone(self.says("imports", "FunctionImportOfTheSameClass", "Wheel", WHEEL))
        self.assertIsNone(self.says("imports", "FunctionImport", "Wheel", "fractions.Fraction"))      # leads outside: no opinion

    def test_bound_more_than_once_at_module_level(self):
        self.assertEqual(self.says("rebound", "ReadsRebound", "Wheel", WHEEL), scopes.TWICE)
        self.assertEqual(self.says("fallback", "ReadsFallback", "Engine", ENGINE), scopes.TWICE)
        self.assertEqual(self.opinion.annotation(S + "rebound", ["Wheel"], [WHEEL, ENGINE]), {WHEEL: scopes.TWICE})
        self.assertEqual(self.opinion.annotation(S + "cases", ["t.Optional", "Wheel"], [WHEEL]), {})

    def test_where_the_class_is_defined(self):
        self.assertEqual(self.opinion.definition(GEAR), scopes.REDEFINED)
        for fullname in (WHEEL, ENGINE, S + "cases.Outer.Inner", "fractions.Fraction", S + "cases.NoSuchClass"):
            self.assertIsNone(self.opinion.definition(fullname))

    def test_no_opinion_where_the_name_is_bound_once_or_not_by_name(self):
        self.assertIsNone(self.says("cases", "OnlyRead", "Wheel", WHEEL))
        self.assertIsNone(self.says("cases", "Dotted", "parts", WHEEL, ["Wheel"]))
        self.assertIsNone(self.says("cases", "ThroughAlias", "Round", None))
        self.assertIsNone(self.says("cases", "Outer", "Outer", S + "cases.Outer.Inner", ["Inner"]))
        self.assertIsNone(self.says("stars", "ThroughStar", "Wheel", WHEEL))
        self.assertIsNone(self.says("imports", "ReadsBeside", "Wheel", WHEEL))

    def test_an_import_that_our_following_takes_to_another_class(self):
        self.assertEqual(self.says("cases", "OnlyRead", "Wheel", ENGINE), scopes.OTHER)

    def test_a_position_with_no_such_name_and_a_file_that_was_not_read(self):
        self.assertEqual(self.opinion.name(S + "cases", 1, 0, "Wheel", [], WHEEL), scopes.NOT_FOUND)
        self.assertEqual(self.opinion.name(S + "no_such_module", 1, 0, "Wheel", [], WHEEL), scopes.UNREAD)

    def test_a_name_declared_global_is_left_as_run_11_reads_it(self):
        package = PACKAGE.parent / "scoping"
        path = package / "cases.py"
        text = path.read_text(encoding="utf-8")
        tree = ast.parse(text)
        opinion = scopes.Opinion({"scoping.cases": _imports(tree, "scoping.cases", False)})
        opinion.read("scoping.cases", text, tree, str(path), False)
        opinion.known = {"scoping.parts.Wheel"}
        for cls in ("DeclaredGlobal", "OnlyRead", "ComprehensionReads"):
            body = next(n for n in ast.walk(tree) if isinstance(n, ast.ClassDef) and n.name == cls)
            for n in ast.walk(body):
                if isinstance(n, ast.Name) and n.id == "Wheel" and isinstance(n.ctx, ast.Load):
                    self.assertIsNone(opinion.name("scoping.cases", n.lineno, n.col_offset, "Wheel", [], "scoping.parts.Wheel"))


if __name__ == "__main__":
    unittest.main()
