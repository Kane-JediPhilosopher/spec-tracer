"""Run 11: a name bound locally in a function is not mistaken for a class of the same name.

The fixture package "scoping" has one class per way of binding a name; see cases.py.
"""
import unittest
from pathlib import Path

from spectracer.check import check
from spectracer.extract import extract
from spectracer.modules import extract_modules

PACKAGE = Path(__file__).parent / "fixtures" / "scoping"
C, I, WHEEL, ENGINE = "scoping.cases.", "scoping.imports.", "scoping.parts.Wheel", "scoping.parts.Engine"


class LocalNames(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.facts = extract(PACKAGE)
        cls.uses = {(e["from"], e["to"]) for e in cls.facts["uses"]}

    def no_link(self, name, module=C):
        self.assertNotIn((module + name, WHEEL), self.uses)
        self.assertEqual([e for e in self.facts["uses"] if e["from"] == module + name], [])

    def test_local_assignment(self):
        self.no_link("LocalAssignment")

    def test_parameter(self):
        self.no_link("Parameter")

    def test_loop_variable(self):
        self.no_link("LoopVariable")

    def test_with_as_name(self):
        self.no_link("WithName")

    def test_except_as_name(self):
        self.no_link("ExceptName")

    def test_comprehension_variable(self):
        self.no_link("ComprehensionVariable")

    def test_name_bound_in_a_nested_function(self):
        self.no_link("NestedFunctionBinds")

    def test_nested_function_with_the_class_name(self):
        self.no_link("NestedFunctionName")

    def test_name_bound_in_the_enclosing_function(self):
        self.no_link("EnclosingFunctionBinds")

    def test_import_inside_a_function(self):
        self.no_link("FunctionImport", I)

    def test_import_inside_a_function_does_not_reach_other_functions(self):
        self.assertIn((I + "ReadsBeside", WHEEL), self.uses)

    def test_bound_after_use_is_still_local(self):
        self.no_link("BoundAfterUse")

    def test_local_name_in_an_annotation_is_no_link_and_is_reported_unknown(self):
        self.no_link("LocalInAnnotation")
        unknown = {(u["from"], u["kind"], u["text"]) for u in self.facts["unknown"]}
        self.assertEqual(unknown, {(C + "LocalInAnnotation", "uses", "Wheel")})

    def test_declared_global_is_the_class(self):
        self.assertIn((C + "DeclaredGlobal", WHEEL), self.uses)

    def test_only_read_is_the_class(self):
        self.assertIn((C + "OnlyRead", WHEEL), self.uses)

    def test_read_inside_a_comprehension_is_the_class(self):
        self.assertIn((C + "ComprehensionReads", WHEEL), self.uses)

    def test_annotation_of_a_parameter_with_the_class_name_is_the_class(self):
        links = [e for e in self.facts["uses"] if e["from"] == C + "ParameterAnnotation"]
        self.assertEqual([(e["to"], e["via"]) for e in links], [(WHEEL, "annotation")])

    def test_import_of_a_class_inside_a_function_is_still_a_link(self):
        self.assertIn((I + "LazyImport", ENGINE), self.uses)

    def test_exactly_the_six_true_links(self):
        self.assertEqual(self.uses, {(C + n, WHEEL) for n in ("DeclaredGlobal", "OnlyRead", "ComprehensionReads", "ParameterAnnotation")}
                         | {(I + "ReadsBeside", WHEEL), (I + "LazyImport", ENGINE)})


class LocalCalls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.facts = extract_modules(PACKAGE)
        cls.calls = {(e["from"], e["to"]) for e in cls.facts["calls"]}

    def test_calls_on_local_names_reach_no_class_function_or_module(self):
        run = C + "LocalCall.run"
        self.assertEqual({to for start, to in self.calls if start == run}, {C + "make"})
        unresolved = {u["text"] for u in self.facts["unresolved_calls"] if u["from"] == run}
        self.assertEqual(unresolved, {"Wheel", "tool", "time.sleep", "self.part.spin"})

    def test_calls_on_the_class_itself_are_still_resolved(self):
        self.assertIn((C + "OnlyRead.run", WHEEL), self.calls)
        self.assertIn((C + "DeclaredGlobal.run", WHEEL), self.calls)
        self.assertIn((C + "ComprehensionReads.run", WHEEL), self.calls)
        self.assertIn((I + "LazyImport.run", ENGINE), self.calls)
        self.assertIn((I + "ReadsBeside.run", WHEEL), self.calls)

    def test_call_on_a_local_name_is_not_resolved_to_the_class(self):
        for name in (C + "LocalAssignment", C + "NestedFunctionName", I + "FunctionImport", C + "ComprehensionVariable", C + "Parameter"):
            with self.subTest(case=name):
                self.assertEqual({to for start, to in self.calls if start.startswith(name + ".") and to.startswith(WHEEL)}, set())


class Verdicts(unittest.TestCase):
    """Pinned to the extractor with facts="ast" (Run 15): these verdicts test the extractor's own scope analysis.
    What the default source (mypy) gives on the same fixture is in test_mypy_facts.py and test_default_source.py."""

    def test_true_links_are_confirmed(self):
        r = check("classDiagram\n    OnlyRead ..> Wheel\n    DeclaredGlobal ..> Wheel\n    LazyImport ..> Engine\n", PACKAGE, facts="ast")
        self.assertTrue(r["conforms"], r)
        self.assertEqual(r["outcomes"], {"confirmed": 3, "not_found": 0, "cannot_confirm": 0})

    def test_arrow_to_a_shadowed_name_is_never_confirmed(self):
        for name in ("LocalAssignment", "Parameter", "LoopVariable", "WithName", "ExceptName", "ComprehensionVariable",
                     "NestedFunctionBinds", "NestedFunctionName", "EnclosingFunctionBinds", "imports.FunctionImport", "BoundAfterUse",
                     "LocalInAnnotation"):
            with self.subTest(case=name):
                r = check(f'classDiagram\n    class X["{name}"]\n    X ..> Wheel\n', PACKAGE, facts="ast")
                self.assertEqual(r["outcomes"]["confirmed"], 0)
                self.assertEqual(r["outcomes"]["not_found"] + r["outcomes"]["cannot_confirm"], 1)

    def test_fully_read_class_with_a_shadowed_name_gives_not_found(self):
        r = check("classDiagram\n    BoundAfterUse ..> Wheel\n", PACKAGE, facts="ast")      # no call in it, so nothing is unresolved
        self.assertFalse(r["conforms"])
        self.assertEqual(r["hallucinations"]["uses"], [[C + "BoundAfterUse", WHEEL]])

    def test_drawing_the_classes_without_the_false_links_conforms(self):
        r = check("classDiagram\n    class LocalAssignment\n    class Parameter\n    class Wheel\n", PACKAGE, facts="ast")
        self.assertTrue(r["conforms"], r)
        self.assertEqual(r["omissions"], {"inherits": [], "uses": []})


if __name__ == "__main__":
    unittest.main()
