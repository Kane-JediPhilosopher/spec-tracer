"""Run 35: the check can take its facts from the fact graph, behind a switch (check_facts, SPECTRACER_CHECK_FACTS).

Held here: the switch and its default; a result under "graph" is the result under "direct", as JSON text with the
keys in the same order, for every fixture diagram, for made-up diagrams with false and uncertain arrows, and under
the other switches of the check; what the check sends to the Lean checker under "graph" is what the graph's own cuts
give; the part of the check that takes facts reads no file of the package; a graph handed in must fit the check; the
label rule and the error classes have one home and every old name is still importable; the harness keeps one graph
for a run, builds it again when a file of the package changes, and can be told not to keep one.

The Lean checker is run in every comparison of results. To keep the time down, mypy's answer for a package is read
once for the "direct" side of the comparisons (the reader is deterministic); the "graph" side builds its graphs with
the real readers, mypy among them, once per package and kind of diagram.

Run 37: check.py no longer imports the graph module; graph_for and the test that a graph fits are in graphcheck.py,
whose check(...) takes the same arguments, builds the graph when none is handed in, and is the checker's own check
under "direct". In this file "check", "facts_mode" and "graph_for" are therefore graphcheck's (one import line
changed), so every test below holds what it held, of the check as its callers now reach it. The checker's own check
is "core_check" here; CoreAndWrapper holds what is new about the two.
"""
import ast
import contextlib
import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from spectracer import check as check_module
from spectracer import generate, graph as graph_module, graphcheck, rules
from spectracer.check import check as core_check
from spectracer.graphcheck import check, facts_mode, graph_for
from spectracer.mermaid import ModuleDiagram, StateDiagram
from spectracer.mypy_facts import available
from spectracer_harness import loop
from spectracer_harness import run
from spectracer_harness.__main__ import main as harness_main

from graph_cases import drawn_classes, drawn_modules, drawn_states, parsed

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"
SHOP = FIXTURES / "shop"
MYPY = available()
SOURCES = [{"facts": "ast"}] + ([{}] if MYPY else [])        # {}: the default source of class links, mypy
NEEDS_MYPY = unittest.skipUnless(MYPY, "needs the pinned mypy")
_MYPY_READ: dict = {}
_GRAPHS: dict = {}
_REAL_MYPY_FACTS = check_module.mypy_facts


def _mypy_once(package, *args, **kwargs):
    key = (str(Path(package).resolve()), json.dumps(args), json.dumps(kwargs, sort_keys=True))
    if key not in _MYPY_READ:
        _MYPY_READ[key] = _REAL_MYPY_FACTS(package, *args, **kwargs)
    return copy.deepcopy(_MYPY_READ[key])


def said(text: str, package, **kwargs) -> tuple:
    """What a check gives, as text: the result as JSON with its keys in the order they were written, or the error's
    class and words."""
    try:
        return ("result", json.dumps(check(text, package, **kwargs), indent=1))
    except Exception as error:      # every refusal is compared too
        return ("error", type(error).__name__, str(error))


def direct(text: str, package, **kwargs) -> tuple:
    with mock.patch.object(check_module, "mypy_facts", _mypy_once):
        return said(text, package, check_facts="direct", **kwargs)


def kind_of(text: str) -> str:
    diagram = parsed(text)
    return "module" if isinstance(diagram, ModuleDiagram) else "state" if isinstance(diagram, StateDiagram) else "class"


def kept(package, kind: str, **settings):
    """One graph per package, kind of diagram and settings, for this test process (built by graphcheck.graph_for)."""
    key = (str(package), kind, json.dumps(settings, sort_keys=True))
    if key not in _GRAPHS:
        _GRAPHS[key] = graph_for(package, kind, **settings)
    return _GRAPHS[key]


def fixture_diagrams() -> list:
    found = []
    for path in sorted(FIXTURES.rglob("*.mmd")) + sorted(FIXTURES.rglob("*.puml")):
        if path.parent.name == "real":
            continue
        package = path.parent if (path.parent / "__init__.py").exists() else FIXTURES / path.name.split(".")[0]
        found.append((path, package))
    return found


def as_text(diagram) -> str:
    """A made-up diagram object as Mermaid text the check reads."""
    if isinstance(diagram, ModuleDiagram):
        names = {n: f"m{i}" for i, n in enumerate(diagram.nodes)}
        return "flowchart LR\n" + "".join(f'    {short}["{full}"]\n' for full, short in names.items()) \
            + "".join(f"    {names[a]} --> {names[b]}\n" for a, b in diagram.imports)
    if isinstance(diagram, StateDiagram):
        return (f"---\ntitle: {diagram.subject}\n---\nstateDiagram-v2\n" + "".join(f"    {s}\n" for s in diagram.states)
                + "".join(f"    [*] --> {s}\n" for s in diagram.initial) + "".join(f"    {a} --> {b}\n" for a, b in diagram.transitions)
                + "".join(f'    {l["from"]} --> {l["to"]} : {l["label"]}\n' for l in diagram.method_labels))
    names = {n: f"c{i}" for i, n in enumerate(diagram.classes)}
    return "classDiagram\n" + "".join(f'    class {short}["{full}"]\n' for full, short in names.items()) \
        + "".join(f"    {names[b]} <|-- {names[a]}\n" for a, b in diagram.inherits) + "".join(f"    {names[a]} ..> {names[b]}\n" for a, b in diagram.uses)


class Switch(unittest.TestCase):
    TEXT = "flowchart LR\n    models\n    service --> models\n"

    def test_the_default_is_direct_and_the_environment_can_set_it(self):
        with mock.patch.dict(os.environ):
            os.environ.pop("SPECTRACER_CHECK_FACTS", None)
            self.assertEqual(facts_mode(), "direct")
            os.environ["SPECTRACER_CHECK_FACTS"] = "graph"
            self.assertEqual(facts_mode(), "graph")
            self.assertEqual(facts_mode("direct"), "direct")       # the argument comes first

    def test_a_bad_value_is_refused(self):
        with self.assertRaises(ValueError) as caught:
            check(self.TEXT, SHOP, check_facts="lines")
        self.assertIn("check_facts must be 'direct' or 'graph'", str(caught.exception))
        with mock.patch.dict(os.environ, {"SPECTRACER_CHECK_FACTS": "Graph"}), self.assertRaises(ValueError):
            check(self.TEXT, SHOP)
        with self.assertRaises(ValueError):       # refused before the diagram is read
            check("not a diagram", SHOP, check_facts="none")

    def test_under_direct_no_graph_is_built_and_under_graph_one_is(self):
        with mock.patch.object(graph_module, "build", side_effect=AssertionError("a graph was built")):
            with mock.patch.dict(os.environ):
                os.environ.pop("SPECTRACER_CHECK_FACTS", None)
                self.assertTrue(check(self.TEXT, SHOP)["conforms"])
            self.assertTrue(check(self.TEXT, SHOP, check_facts="direct")["conforms"])
            with self.assertRaises(AssertionError):
                check(self.TEXT, SHOP, check_facts="graph")
            with mock.patch.dict(os.environ, {"SPECTRACER_CHECK_FACTS": "graph"}), self.assertRaises(AssertionError):
                check(self.TEXT, SHOP)

    def test_under_graph_the_readers_of_the_check_are_not_called_by_it(self):
        stop = lambda *a, **k: (_ for _ in ()).throw(AssertionError("the check called a reader itself"))
        graph = kept(SHOP, "module")
        with contextlib.ExitStack() as stack:
            for name in ("extract", "extract_modules", "state_machines", "mypy_facts"):
                stack.enter_context(mock.patch.object(check_module, name, stop))
            stack.enter_context(mock.patch.object(check_module.hiding, "members", stop))
            stack.enter_context(mock.patch.object(check_module.reader, "skipped_files", stop))
            self.assertTrue(check(self.TEXT, SHOP, graph=graph)["conforms"])
            self.assertTrue(check("classDiagram\n    class Order\n", SHOP, facts="ast", graph=graph)["conforms"])
            self.assertTrue(check((FIXTURES / "shop.order-status.mmd").read_text(encoding="utf-8"), SHOP, graph=kept(SHOP, "state"))["conforms"])
            with self.assertRaises(AssertionError):
                check(self.TEXT, SHOP, check_facts="direct")

    def test_a_graph_given_means_graph_and_cannot_go_with_direct(self):
        graph = kept(SHOP, "module")
        with mock.patch.dict(os.environ):
            os.environ.pop("SPECTRACER_CHECK_FACTS", None)
            self.assertEqual(facts_mode(None, graph), "graph")
            with mock.patch.object(graph_module, "build", side_effect=AssertionError("a second graph was built")):
                self.assertEqual(json.dumps(check(self.TEXT, SHOP, graph=graph)), json.dumps(check(self.TEXT, SHOP)))
            with self.assertRaises(ValueError) as caught:
                check(self.TEXT, SHOP, check_facts="direct", graph=graph)
            self.assertIn("a graph was given", str(caught.exception))
            os.environ["SPECTRACER_CHECK_FACTS"] = "direct"
            with self.assertRaises(ValueError):
                check(self.TEXT, SHOP, graph=graph)

    def test_a_result_has_the_same_keys_under_both(self):
        a, b = check(self.TEXT, SHOP, check_facts="direct"), check(self.TEXT, SHOP, check_facts="graph")
        self.assertEqual(list(a), list(b))
        self.assertEqual(a["decided_by"], "lean")


class SameResults(unittest.TestCase):
    """A result under "graph" is the result under "direct": the same JSON text, keys in the same order."""

    def same(self, text: str, package, graph=None, **kwargs) -> tuple:
        want = direct(text, package, **kwargs)
        got = said(text, package, check_facts="graph", graph=graph, **kwargs) if graph is not None else said(text, package, check_facts="graph", **kwargs)
        self.assertEqual(got, want, kwargs)
        return want

    def test_every_fixture_diagram_both_sources_complete_off_and_on(self):
        found = fixture_diagrams()
        self.assertGreaterEqual(len(found), 37)
        seen = {"class": 0, "state": 0, "plantuml": 0, "refused": 0, "does not conform": 0, "cannot confirm": 0}
        for path, package in found:
            text = path.read_text(encoding="utf-8")
            kind = kind_of(text)
            for source in SOURCES:
                for complete in ("off", "on"):
                    with self.subTest(diagram=path.name, source=source or "default", complete=complete):
                        graph = kept(package, kind, **source)
                        want = self.same(text, package, graph, complete=complete, **source)
                        if want[0] == "error":
                            seen["refused"] += 1
                            continue
                        result = json.loads(want[1])
                        seen[kind] += 1
                        seen["plantuml"] += result.get("notation") == "plantuml"
                        seen["does not conform"] += not result["conforms"]
                        seen["cannot confirm"] += bool(result["outcomes"]["cannot_confirm"])
        for what, n in seen.items():
            if what != "refused":
                self.assertGreater(n, 0, what)          # every kind of case was among them

    def test_a_graph_built_for_the_one_check_gives_the_same(self):
        """No graph handed in: the check builds its own, with the real readers."""
        for name in ("shop.correct.mmd", "shop.wrong.mmd", "shop.order-status.mmd", "shop.order-status-wrong.mmd"):
            path = FIXTURES / name
            if not path.exists():
                continue
            for source in SOURCES:
                for complete in ("off", "on"):
                    with self.subTest(diagram=name, source=source or "default", complete=complete):
                        self.same(path.read_text(encoding="utf-8"), SHOP, complete=complete, **source)
        self.assertTrue((FIXTURES / "shop.correct.mmd").exists() and (FIXTURES / "shop.order-status.mmd").exists())

    def test_made_up_diagrams_with_false_and_uncertain_arrows(self):
        done = {"class": 0, "module": 0, "state": 0, "refused": 0}
        for name in ("shop", "typed", "unvouched", "typed_broken", "props"):
            package = FIXTURES / name
            if not package.is_dir():
                continue
            graph = kept(package, "class", facts="ast")
            cases = [("class", d, {"facts": "ast"}) for d in drawn_classes(graph.class_facts("ast"))]
            cases += [("module", d, {}) for d in drawn_modules(graph.module_facts())]
            cases += [("state", d, {}) for machine in kept(package, "state").machines() for d in drawn_states(machine, graph.settings["start"])
                      if all(str(s).isidentifier() for s in d.states)]
            for kind, diagram, source in cases:
                with self.subTest(package=name, kind=kind, subject=getattr(diagram, "subject", None)):
                    for complete in ("off", "on"):
                        want = self.same(as_text(diagram), package, kept(package, kind, **source), complete=complete, **source)
                        done["refused" if want[0] == "error" else kind] += 1
        self.assertGreater(done["class"], 10)
        self.assertGreater(done["module"], 8)
        self.assertGreater(done["state"], 20)

    def test_module_diagrams(self):
        for package in (SHOP, FIXTURES / "typed", FIXTURES / "typed_broken"):
            text = generate.module_diagram(package)
            for complete in ("off", "on"):
                with self.subTest(package=package.name, complete=complete):
                    want = self.same(text, package, kept(package, "module"), complete=complete)
                    self.assertEqual(want[0], "result")
        self.assertIn("skipped_files", json.loads(direct(generate.module_diagram(FIXTURES / "typed_broken"), FIXTURES / "typed_broken")[1]))

    def test_the_other_switches_of_the_check(self):
        classes = (FIXTURES / "shop.correct.mmd").read_text(encoding="utf-8")
        wrong = "classDiagram\n    class Order\n    class Report\n    class OrderService\n    Report ..> Order\n    Order ..> OrderService\n    Order <|-- Report\n"
        for text in (classes, wrong):
            for settings in ({"uses": "annotations"}, {"cannot_confirm": "coarse"}, {"record": "legacy"}, {"state_types": "off"},
                             {"uses": "annotations", "cannot_confirm": "coarse", "record": "legacy", "state_types": "off"}):
                with self.subTest(settings=settings):
                    self.same(text, SHOP, complete="on", facts="ast", **settings)
        if MYPY:
            for settings in ({"cross_check": True, "facts": "ast"}, {"cross_check": True}, {"uses": "annotations"}):
                with self.subTest(settings=settings):
                    self.same(wrong, SHOP, **settings)
        for package, subject in ((SHOP, "shop.order-status.mmd"), (FIXTURES / "unvouched", None)):
            texts = [(FIXTURES / subject).read_text(encoding="utf-8")] if subject else \
                [as_text(d) for machine in kept(package, "state").machines()[:3] for d in drawn_states(machine, "[*]")[:1]
                 if all(str(s).isidentifier() for s in d.states)]
            self.assertTrue(texts)
            for text in texts:
                for settings in ({"state_cannot_confirm": "arrows"}, {"state_safety_net": "off"}, {"state_label_doubt": "any"}, {"state_types": "off"},
                                 {"state_cannot_confirm": "arrows", "state_safety_net": "off", "state_types": "off"}):
                    with self.subTest(package=package.name, settings=settings):
                        self.same(text, package, **settings)
                        self.same(text, package, kept(package, "state", **settings), complete="on", **settings)

    def test_the_environment_switches_are_obeyed_the_same(self):
        text = (FIXTURES / "shop.order-status.mmd").read_text(encoding="utf-8")
        with mock.patch.dict(os.environ, {"SPECTRACER_STATE_SAFETY_NET": "off", "SPECTRACER_STATE_CANNOT_CONFIRM": "arrows", "SPECTRACER_COMPLETE": "on"}):
            self.same(text, SHOP)
        with mock.patch.dict(os.environ, {"SPECTRACER_FACTS": "ast", "SPECTRACER_USES": "annotations", "SPECTRACER_CANNOT_CONFIRM": "coarse"}):
            self.same((FIXTURES / "shop.correct.mmd").read_text(encoding="utf-8"), SHOP)

    def test_refusals_are_the_same_errors(self):
        twice = FIXTURES / "dupes"
        cases = [("---\ntitle: Nothing.here\n---\nstateDiagram-v2\n    A --> B\n", SHOP, {}),
                 ("stateDiagram-v2\n    A --> B\n", SHOP, {}),
                 ("@startuml\n[*] --> A\n@enduml\n", SHOP, {})]
        if twice.is_dir():
            last = [c["id"].split(".")[-1] for c in kept(twice, "class", facts="ast").class_facts("ast")["classes"]]
            cases += [(f"classDiagram\n    class {name}\n", twice, {"facts": "ast"}) for name in sorted(set(last)) if last.count(name) > 1][:1]
        names = set()
        for text, package, settings in cases:
            with self.subTest(text=text):
                want = self.same(text, package, **settings)
                self.assertEqual(want[0], "error")
                names.add(want[1])
        self.assertLessEqual({"SubjectNotFound"}, names)
        self.assertIn("AmbiguousName", names)


class ListsForLean(unittest.TestCase):
    """What the check sends to the Lean checker under "graph" is what the graph's own cuts give. Until Run 37 the cuts
    were a second writing of the encoding, held equal to the check's in test_graph.py, and here the two met inside the
    check. Since Run 37 a cut returns what the check's own code gives (check._class_lists, _module_lists, _state_lists),
    so these tests hold less than they did: that a cut and the check hand that code the same facts and settings.
    What the cuts gave from their own encoding is held in test_graph.py (SavedCuts)."""

    def sent(self, text: str, package, graph, **kwargs) -> dict:
        kept_payloads = []
        real = check_module._lean
        with mock.patch.object(check_module, "_lean", lambda payload: kept_payloads.append(copy.deepcopy(payload)) or real(payload)):
            check(text, package, graph=graph, **kwargs)
        self.assertEqual(len(kept_payloads), 1)
        return kept_payloads[0]

    def test_the_lists_are_the_cuts(self):
        compared = 0
        for path, package in fixture_diagrams():
            text = path.read_text(encoding="utf-8")
            diagram, kind = parsed(text), kind_of(text)
            notation = "plantuml" if check_module.is_plantuml(text) else "mermaid"
            for source in SOURCES if kind == "class" else [{}]:
                graph = kept(package, kind, **source)
                with self.subTest(diagram=path.name, source=source or "default"):
                    try:
                        cut = (graph.cut_state(diagram) if kind == "state"
                               else graph.cut_class(diagram, source.get("facts", "mypy"), notation=notation))
                    except rules.GraphError:
                        continue        # a diagram both refuse; SameResults holds the refusals equal
                    try:
                        payload = self.sent(text, package, graph, **source)
                    except (rules.SubjectNotFound, rules.AmbiguousName):
                        continue        # the cut finds a field behind a property under either name; the check does not (as before)
                    self.assertEqual(json.dumps(payload), json.dumps(cut))
                    compared += 1
        self.assertGreater(compared, 40 if MYPY else 25)

    def test_complete_on_adds_only_the_required_list(self):
        text = generate.module_diagram(SHOP)
        graph = kept(SHOP, "module")
        off, on = self.sent(text, SHOP, graph), self.sent(text, SHOP, graph, complete="on")
        self.assertEqual({k: v for k, v in on.items() if k != "required"}, off)
        self.assertEqual(json.dumps(off), json.dumps(graph.cut_module(parsed(text))))
        self.assertEqual(on["required"], off["code"]["classes"])


class OneWriting(unittest.TestCase):
    """Run 37: the lists for the Lean checker are written in one place, the three _lists functions of check.py; every
    check goes through them, under both settings, and so do the graph's cut functions."""

    PAIRS = {"_class_result": "_class_lists", "_module_result": "_module_lists", "_state_result": "_state_lists"}

    def test_every_check_goes_through_them_once_and_sends_lean_what_they_give(self):
        for name, text, source in (("_module_lists", generate.module_diagram(SHOP), {}),
                                   ("_class_lists", (FIXTURES / "shop.correct.mmd").read_text(encoding="utf-8"), {"facts": "ast"}),
                                   ("_state_lists", (FIXTURES / "shop.order-status.mmd").read_text(encoding="utf-8"), {})):
            for mode in ("direct", "graph"):
                for complete in ("off", "on"):
                    given, sent = [], []
                    real, real_lean = getattr(check_module, name), check_module._lean
                    keep = lambda *a, **k: given.append(real(*a, **k)) or given[-1]
                    with mock.patch.object(check_module, name, keep), \
                            mock.patch.object(check_module, "_lean", lambda payload: sent.append(payload) or real_lean(payload)):
                        check(text, SHOP, check_facts=mode, complete=complete, **source)
                    self.assertEqual((len(given), len(sent)), (1, 1), (name, mode))
                    self.assertEqual({k: v for k, v in sent[0].items() if k != "required"}, given[0][0])
                    self.assertEqual("required" in sent[0], complete == "on")

    def test_the_lists_functions_do_not_ask_lean_and_the_result_functions_build_no_lists(self):
        tree = ast.parse(Path(check_module.__file__).read_text(encoding="utf-8"))
        functions = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
        names = lambda f: {n.id for n in ast.walk(f) if isinstance(n, ast.Name)}
        texts = lambda f: {n.value for n in ast.walk(f) if isinstance(n, ast.Constant) and isinstance(n.value, str)}
        for result, lists in self.PAIRS.items():
            self.assertEqual(getattr(check_module, lists).__module__, "spectracer.check")       # written in check.py itself
            self.assertFalse(names(functions[lists]) & {"_lean", "_asked", "subprocess"}, lists)
            self.assertIn(lists, names(functions[result]), result)
            self.assertIn("_lean", names(functions[result]), result)
            self.assertIn("uncertain", texts(functions[lists]), lists)
            self.assertNotIn("uncertain", texts(functions[result]), result)     # the lists are not put together a second time
            self.assertFalse(names(functions[result]) & {"_binder", "_could_be"}, result)
        # _lean is called from the three result functions and nowhere else
        callers = {name for name, f in functions.items() if any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "_lean" for n in ast.walk(f))}
        self.assertEqual(callers, set(self.PAIRS))
        # and the words of the lists are written in no other module of the tool
        for path in (ROOT / "src" / "spectracer").glob("*.py"):
            if path.name != "check.py":
                code = ast.parse(path.read_text(encoding="utf-8"))
                self.assertFalse({n.value for n in ast.walk(code) if isinstance(n, ast.Constant) and isinstance(n.value, str)} & {"usesPairs", "uncertain"}, path.name)

    def test_the_lists_functions_name_no_reader(self):
        tree = ast.parse(Path(check_module.__file__).read_text(encoding="utf-8"))
        readers = {"extract", "extract_modules", "state_machines", "mypy_facts", "reader", "package_dir", "graph", "open", "Path"}
        found = {}
        for node in tree.body:
            if isinstance(node, ast.FunctionDef) and node.name in self.PAIRS.values():
                used = {n.id for n in ast.walk(node) if isinstance(n, ast.Name)} | {a.arg for a in ast.walk(node) if isinstance(a, ast.arg)}
                found[node.name] = used & readers
                self.assertLessEqual({n.attr for n in ast.walk(node) if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "hiding"},
                                     {"kind_of", "Split"})
        self.assertEqual(found, {"_class_lists": set(), "_module_lists": set(), "_state_lists": set()})

    def test_a_cut_is_what_the_lists_function_gives_for_the_graphs_facts(self):
        graph = kept(SHOP, "class", facts="ast")
        diagram = parsed((FIXTURES / "shop.correct.mmd").read_text(encoding="utf-8"))
        for uses, rule in (("all", "fine"), ("all", "coarse"), ("annotations", "fine"), ("annotations", "coarse")):
            lists = check_module._class_lists(diagram, graph.class_facts("ast"), graph.module_facts() if uses == "all" else None,
                                              graph.members() if rule == "fine" else None, uses, "mermaid", rule)[0]
            self.assertEqual(json.dumps(graph.cut_class(diagram, "ast", uses, rule)), json.dumps(lists))
        modules = parsed(generate.module_diagram(SHOP))
        self.assertEqual(json.dumps(graph.cut_module(modules)), json.dumps(check_module._module_lists(modules, graph.module_facts())[0]))
        states = kept(SHOP, "state")
        status = parsed((FIXTURES / "shop.order-status.mmd").read_text(encoding="utf-8"))
        for rule in ("all", "arrows"):
            lists = check_module._state_lists(status, states.machine_for(status.subject), rule, "narrow", states.settings["start"])[0]
            self.assertEqual(json.dumps(states.cut_state(status, rule)), json.dumps(lists))

    def test_the_graphs_names_for_the_checks_refusals(self):
        """A cut raises the graph's own errors, as before, with the words of the check's code."""
        graph = kept(FIXTURES / "dupes", "class", facts="ast") if (FIXTURES / "dupes" / "__init__.py").exists() else None
        if graph is not None:
            last = [c["id"].split(".")[-1] for c in graph.class_facts("ast")["classes"]]
            twice = [name for name in sorted(set(last)) if last.count(name) > 1]
            if twice:
                diagram = parsed(f"classDiagram\n    class {twice[0]}\n")
                with self.assertRaises(graph_module.AmbiguousDrawnName) as refused:
                    graph.cut_class(diagram, "ast")
                with self.assertRaises(rules.AmbiguousName) as by_check:
                    check_module._class_lists(diagram, graph.class_facts("ast"), graph.module_facts(), graph.members(), "all", "mermaid", "fine")
                self.assertNotIsInstance(by_check.exception, rules.GraphError)
                self.assertEqual(str(refused.exception), str(by_check.exception))
        states = kept(SHOP, "state")
        status = parsed((FIXTURES / "shop.order-status.mmd").read_text(encoding="utf-8"))
        broken = StateDiagram(subject=status.subject, states=list(status.states) + ["A\nB"], initial=list(status.initial), transitions=list(status.transitions))
        with self.assertRaises(rules.GraphError) as refused:
            states.cut_state(broken)
        self.assertEqual(str(refused.exception), "a state or method name in a diagram cannot hold a line break")
        with self.assertRaises(ValueError) as by_check:
            check_module._state_lists(broken, states.machine_for(status.subject))
        self.assertIs(type(by_check.exception), ValueError)
        machine = dict(states.machine_for(status.subject), unknown=[], unvouched=[{"from": "NEW", "to": "PAID", "method": "pay"}])
        with self.assertRaises(RuntimeError):
            check_module._state_lists(status, machine)
        with mock.patch.object(type(states), "machine_for", lambda self, subject: machine):
            with self.assertRaises(rules.GraphError) as refused:
                states.cut_state(status)
        self.assertIn("unvouched transitions with no unknown entry", str(refused.exception))
        # an error of another kind out of the check's code is not renamed
        with mock.patch.object(check_module, "_state_lists", side_effect=RecursionError("deep")):
            with self.assertRaises(RecursionError):
                states.cut_state(status)
        with mock.patch.object(check_module, "_state_lists", side_effect=KeyError("gone")):
            with self.assertRaises(KeyError):
                states.cut_state(status)


class CoreAndWrapper(unittest.TestCase):
    """Run 37: spectracer.check.check does not build a graph; spectracer.graphcheck.check does, and then calls it. A graph
    that is handed in must fit, through either function (the test is written once, in check.py)."""
    TEXT = "flowchart LR\n    models\n    service --> models\n"
    STATE = "---\ntitle: Order.status\n---\nstateDiagram-v2\n    NEW --> PAID\n"

    def test_the_checkers_own_check_refuses_graph_with_no_graph_and_names_the_wrapper(self):
        for text, settings in ((self.TEXT, {}), ("classDiagram\n    class Order\n", {"facts": "ast"}), (self.STATE, {})):
            with mock.patch.object(graph_module, "build", side_effect=AssertionError("a graph was built")):
                with self.assertRaises(rules.GraphNotGiven) as caught:
                    core_check(text, SHOP, check_facts="graph", **settings)
                self.assertIn("spectracer.graphcheck.check", str(caught.exception))
                self.assertIsInstance(caught.exception, rules.GraphError)
                with mock.patch.dict(os.environ, {"SPECTRACER_CHECK_FACTS": "graph"}), self.assertRaises(rules.GraphNotGiven):
                    core_check(text, SHOP, **settings)
        self.assertEqual(caught.exception.needs, {"kind": "state", "types": "on", "mypy": False, "net": "on", "label_doubt": "narrow"})
        self.assertIs(check_module.GraphNotGiven, rules.GraphNotGiven)

    def test_what_it_refused_before_it_still_refuses_first(self):
        """A text that is no diagram, a bad setting and a state diagram with no subject are refused as they were, under
        "graph" too, by the checker's own check and through the wrapper, and no graph is built for them."""
        cases = (("not a diagram", {}), (self.TEXT, {"complete": "maybe"}), ("classDiagram\n    class Order\n", {"uses": "some"}),
                 ("stateDiagram-v2\n    A --> B\n", {}), (self.STATE, {"state_safety_net": "perhaps"}))
        with mock.patch.object(graph_module, "build", side_effect=AssertionError("a graph was built")):
            for text, settings in cases:
                want = said(text, SHOP, check_facts="direct", **settings)
                self.assertEqual(want[0], "error", text)
                self.assertNotEqual(want[1], "GraphNotGiven")
                self.assertEqual(said(text, SHOP, check_facts="graph", **settings), want, text)
                try:
                    core_check(text, SHOP, check_facts="graph", **settings)
                except Exception as error:
                    self.assertEqual(("error", type(error).__name__, str(error)), want, text)

    def test_the_checkers_own_check_takes_a_graph_that_is_handed_in(self):
        for text, kind, settings in ((self.TEXT, "module", {}), ("classDiagram\n    class Order\n", "class", {"facts": "ast"}), (self.STATE, "state", {})):
            graph = kept(SHOP, kind, **settings)
            with mock.patch.object(graph_module, "build", side_effect=AssertionError("a second graph was built")):
                got = json.dumps(core_check(text, SHOP, graph=graph, **settings), indent=1)
                self.assertEqual(json.dumps(core_check(text, SHOP, check_facts="graph", graph=graph, **settings), indent=1), got)
            self.assertEqual(("result", got), direct(text, SHOP, **settings))
            self.assertEqual(("result", got), said(text, SHOP, graph=graph, **settings))
        with self.assertRaises(ValueError):
            core_check(self.TEXT, SHOP, check_facts="direct", graph=kept(SHOP, "module"))

    def test_only_the_wrapper_tests_that_a_graph_fits(self):
        """Turned round (Run 37, "way 2"; the name is kept so that the test can be found). As first written this test
        pinned that the checker's own check used a wrong graph as given and that only the wrapper refused it. The user
        decided otherwise: the checker itself refuses a graph that does not fit, exactly as the wrapper does."""
        other = kept(FIXTURES / "typed", "module")
        with self.assertRaises(rules.GraphDoesNotFit) as by_wrapper:
            check(self.TEXT, SHOP, graph=other)
        with mock.patch.object(check_module, "_lean", side_effect=AssertionError("a graph that does not fit reached the Lean checker")):
            with self.assertRaises(rules.GraphDoesNotFit) as by_core:
                core_check(self.TEXT, SHOP, graph=other)
        self.assertEqual(str(by_core.exception), str(by_wrapper.exception))
        self.assertIn("it is of the package 'typed', not 'shop'", str(by_core.exception))
        self.assertFalse([n for n in ("_fitting", "graph_for") if hasattr(check_module, n)])
        with self.assertRaises(ImportError):
            from spectracer.check import graph_for as _         # noqa: F401
        self.assertIs(graphcheck.GraphDoesNotFit, rules.GraphDoesNotFit)
        self.assertIs(graphcheck.facts_mode, check_module.facts_mode)

    def test_the_test_that_a_graph_fits_is_written_once_and_both_use_it(self):
        defined = [path.name for path in (ROOT / "src" / "spectracer").glob("*.py")
                   for n in ast.walk(ast.parse(path.read_text(encoding="utf-8"))) if isinstance(n, ast.FunctionDef) and n.name == "_fits"]
        self.assertEqual(defined, ["check.py"])
        for path in (ROOT / "src" / "spectracer").glob("*.py"):       # the words of the refusal are in no other module
            if path.name != "check.py":
                self.assertNotIn("does not fit this check", path.read_text(encoding="utf-8").split('"""', 2)[-1], path.name)
        graph, real, seen = kept(SHOP, "module"), check_module._fits, []
        with mock.patch.object(check_module, "_fits", lambda *a, **k: seen.append(a[0]) or real(*a, **k)):
            core_check(self.TEXT, SHOP, graph=graph)
            self.assertEqual(len(seen), 1)                              # the checker's own test
            check(self.TEXT, SHOP, graph=graph)
            self.assertEqual(len(seen), 3)                              # the wrapper's, then the checker's again
            check(self.TEXT, SHOP, check_facts="graph")
            self.assertEqual(len(seen), 4)                              # a graph the wrapper built is tested by the checker too
        self.assertIs(seen[0], graph)
        # the test reads the graph object and nothing of the graph module
        tree = ast.parse(Path(check_module.__file__).read_text(encoding="utf-8"))
        fits = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_fits")
        self.assertEqual({n.attr for n in ast.walk(fits) if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "graph"},
                         {"root", "settings", "environment_now"})
        self.assertFalse([n for n in ast.walk(fits) if isinstance(n, (ast.Import, ast.ImportFrom))])

    def test_the_graph_says_what_the_switches_are_now(self):
        graph = kept(SHOP, "module")
        self.assertEqual(graph.environment_now(), graph.settings["environment"])
        with mock.patch.dict(os.environ, {"SPECTRACER_STATE_ENUMS": "off", "SPECTRACER_COMPLETE": "on", "HOME_OF_SOMETHING_ELSE": "x"}):
            self.assertEqual(graph.environment_now(), {**graph.settings["environment"], "SPECTRACER_STATE_ENUMS": "off"})
        self.assertEqual(set(graph_module.build(SHOP, sources=("ast",)).settings["environment"]), set(graph.settings["environment"]))

    def test_under_direct_the_wrapper_is_the_checkers_own_check(self):
        for kwargs in ({}, {"check_facts": "direct"}, {"complete": "on", "state_types": "off"}):
            with mock.patch.dict(os.environ):
                os.environ.pop("SPECTRACER_CHECK_FACTS", None)
                with mock.patch.object(check_module, "check", return_value={"the": "result"}) as through:
                    self.assertEqual(check(self.TEXT, SHOP, **kwargs), {"the": "result"})
                self.assertEqual(through.call_count, 1)
                args, passed = through.call_args
                self.assertEqual(args, (self.TEXT, SHOP))
                self.assertEqual({k: v for k, v in passed.items() if v is not None}, kwargs)
        import inspect
        self.assertEqual(str(inspect.signature(graphcheck.check)), str(inspect.signature(check_module.check)))

    def test_under_graph_the_wrapper_builds_what_the_check_needs_and_hands_it_over(self):
        built = []
        real = graph_module.build
        with mock.patch.object(graph_module, "build", lambda *a, **k: built.append(k) or real(*a, **k)):
            got = said(self.STATE, SHOP, check_facts="graph", state_safety_net="off")
        self.assertEqual(got, direct(self.STATE, SHOP, state_safety_net="off"))
        self.assertEqual(built, [{"types": "on", "safety_net": "off", "sources": ("ast",), "label_doubt": "narrow"}])
        real_check, calls = check_module.check, []
        with mock.patch.object(check_module, "check", lambda *a, **k: calls.append(k) or real_check(*a, **k)):
            check(self.TEXT, SHOP, check_facts="graph")
        self.assertEqual([(k["check_facts"], k["graph"] is None) for k in calls], [("graph", True), ("graph", False)])

    def test_mypy_missing_is_worded_as_before_when_the_wrapper_builds(self):
        gone = check_module.MypyUnavailable("mypy cannot be used here.")
        text = "classDiagram\n    class Order\n"
        with mock.patch.object(graph_module, "build", side_effect=gone), mock.patch.dict(os.environ):
            os.environ.pop("SPECTRACER_FACTS", None)
            with self.assertRaises(check_module.MypyUnavailable) as caught:
                check(text, SHOP, check_facts="graph", facts="mypy")
            with self.assertRaises(check_module.MypyUnavailable) as by_default:
                check(text, SHOP, check_facts="graph")
        with mock.patch.object(check_module, "mypy_facts", side_effect=gone), mock.patch.dict(os.environ):
            os.environ.pop("SPECTRACER_FACTS", None)
            with self.assertRaises(check_module.MypyUnavailable) as under_direct:
                check(text, SHOP, check_facts="direct")
        self.assertEqual(str(by_default.exception), str(under_direct.exception))
        self.assertIn("mypy is the default source of class links", str(by_default.exception))
        self.assertIn("SPECTRACER_FACTS=ast", str(caught.exception))
        self.assertNotIn("mypy is the default source", str(caught.exception))       # mypy was asked for by name

    def test_the_two_commands(self):
        diagram, env = str(FIXTURES / "shop.order-status.mmd"), {k: v for k, v in os.environ.items() if k != "SPECTRACER_CHECK_FACTS"}
        env["PYTHONPATH"] = str(ROOT / "src")
        run_it = lambda name, **more: subprocess.run([sys.executable, "-m", name, diagram, str(SHOP)], capture_output=True, text=True, env={**env, **more})
        plain = run_it("spectracer.check")
        self.assertIn(plain.returncode, (0, 1), plain.stderr)
        self.assertIn('"decided_by": "lean"', plain.stdout)
        refused = run_it("spectracer.check", SPECTRACER_CHECK_FACTS="graph")
        self.assertEqual(refused.returncode, 2)
        self.assertEqual(refused.stdout, "")
        self.assertIn("spectracer: check_facts is \"graph\", and no graph was given", refused.stderr)
        self.assertIn("python -m spectracer.graphcheck", refused.stderr)
        self.assertNotIn("Traceback", refused.stderr)
        for more in ({}, {"SPECTRACER_CHECK_FACTS": "graph"}, {"SPECTRACER_CHECK_FACTS": "direct"}):
            done = run_it("spectracer.graphcheck", **more)
            self.assertEqual((done.returncode, done.stdout), (plain.returncode, plain.stdout), done.stderr)
        usage = subprocess.run([sys.executable, "-m", "spectracer.graphcheck"], capture_output=True, text=True, env=env)
        self.assertEqual(usage.returncode, 2)
        self.assertIn("usage: python -m spectracer.graphcheck", usage.stderr)
        usage = subprocess.run([sys.executable, "-m", "spectracer.check"], capture_output=True, text=True, env=env)
        self.assertIn("usage: python -m spectracer.check <diagram.mmd or diagram.puml> <package-directory>", usage.stderr)

    def test_the_report_command_works_under_both(self):
        diagram, env = str(FIXTURES / "shop.correct.mmd"), {k: v for k, v in os.environ.items() if k != "SPECTRACER_CHECK_FACTS"}
        env.update(PYTHONPATH=str(ROOT / "src"), SPECTRACER_FACTS="ast")
        out = [subprocess.run([sys.executable, "-m", "spectracer.report", diagram, str(SHOP)], capture_output=True, text=True, env={**env, **more})
               for more in ({}, {"SPECTRACER_CHECK_FACTS": "graph"})]
        self.assertEqual([o.returncode for o in out], [0, 0], out[1].stderr)
        self.assertEqual(out[0].stdout, out[1].stdout)
        self.assertIn("conforms", out[0].stdout)


class FactsIn(unittest.TestCase):
    """The part of the check that takes facts and gives the lists and the result reads no file of the package."""

    def test_a_graph_serves_after_the_package_is_gone(self):
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp) / "shop"
            shutil.copytree(SHOP, package)
            texts = [generate.module_diagram(package), (FIXTURES / "shop.correct.mmd").read_text(encoding="utf-8"),
                     (FIXTURES / "shop.order-status.mmd").read_text(encoding="utf-8")]
            settings = [{}, {"facts": "ast"}, {}]
            graphs = [graph_for(package, kind_of(t), **s) for t, s in zip(texts, settings)]
            before = [direct(t, package, complete="on", **s) for t, s in zip(texts, settings)]
            for path in package.rglob("*.py"):
                path.unlink()
            for text, source, graph, want in zip(texts, settings, graphs, before):
                self.assertEqual(want[0], "result")
                self.assertEqual(said(text, package, complete="on", graph=graph, **source), want)

    def test_the_three_functions_that_take_facts_name_no_reader(self):
        tree = ast.parse(Path(check_module.__file__).read_text(encoding="utf-8"))
        readers = {"extract", "extract_modules", "state_machines", "mypy_facts", "reader", "package_dir", "graph", "open", "Path"}
        found = {}
        for node in tree.body:
            if isinstance(node, ast.FunctionDef) and node.name in ("_class_result", "_module_result", "_state_result"):
                used = {n.id for n in ast.walk(node) if isinstance(n, ast.Name)} | {a.arg for a in ast.walk(node) if isinstance(a, ast.arg)}
                found[node.name] = used & readers
                # of the hiding module only what works on the lists it is given
                self.assertLessEqual({n.attr for n in ast.walk(node) if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "hiding"},
                                     {"kind_of", "Split"})
        self.assertEqual(found, {"_class_result": set(), "_module_result": set(), "_state_result": set()})

    def test_both_settings_go_through_them(self):
        for name, text, source in (("_module_result", generate.module_diagram(SHOP), {}),
                                   ("_class_result", (FIXTURES / "shop.correct.mmd").read_text(encoding="utf-8"), {"facts": "ast"}),
                                   ("_state_result", (FIXTURES / "shop.order-status.mmd").read_text(encoding="utf-8"), {})):
            for mode in ("direct", "graph"):
                real = getattr(check_module, name)
                with mock.patch.object(check_module, name, side_effect=real) as through:
                    check(text, SHOP, check_facts=mode, **source)
                self.assertEqual(through.call_count, 1, (name, mode))

    def test_the_facts_given_decide_the_result(self):
        """The functions can be given facts by hand: a link taken out of the facts turns a confirmed arrow into an error."""
        diagram = parsed("flowchart LR\n    models\n    service --> models\n")
        facts = kept(SHOP, "module").module_facts()
        self.assertTrue(check_module._module_result(diagram, facts)["conforms"])
        facts["imports"] = [e for e in facts["imports"] if (e["from"], e["to"]) != ("shop.service", "shop.models")]
        result = check_module._module_result(diagram, facts)
        self.assertFalse(result["conforms"])
        self.assertEqual(result["hallucinations"]["imports"], [["shop.service", "shop.models"]])


class GraphMustFit(unittest.TestCase):
    TEXT = "flowchart LR\n    models\n"
    STATE = "---\ntitle: Order.status\n---\nstateDiagram-v2\n    NEW --> PAID\n"

    def refused(self, *args, **kwargs) -> str:
        with self.assertRaises(rules.GraphDoesNotFit) as caught:
            check(*args, **kwargs)
        self.assertIsInstance(caught.exception, rules.GraphError)
        self.assertIsInstance(caught.exception, ValueError)
        return str(caught.exception)

    def test_another_package(self):
        self.assertIn("it is of the package 'typed', not 'shop'", self.refused(self.TEXT, SHOP, graph=kept(FIXTURES / "typed", "module")))

    # Run 37 ("way 2"): the checker's own check refuses a graph that does not fit, as the wrapper does: the same error,
    # the same words, before any fact is taken from the graph and before the Lean checker is asked.

    def core_refused(self, *args, **kwargs) -> str:
        want = self.refused(*args, **kwargs)                    # through the wrapper
        graph = kwargs["graph"]
        stop = AssertionError("a graph that does not fit was used")
        with mock.patch.object(check_module, "_lean", side_effect=stop), mock.patch.object(type(graph), "module_facts", side_effect=stop), \
                mock.patch.object(type(graph), "class_facts", side_effect=stop), mock.patch.object(type(graph), "machines", side_effect=stop):
            with self.assertRaises(rules.GraphDoesNotFit) as caught:
                core_check(*args, **kwargs)
            with self.assertRaises(rules.GraphDoesNotFit):
                core_check(*args, check_facts="graph", **kwargs)
        self.assertEqual(str(caught.exception), want)
        self.assertIn("Build one with spectracer.graphcheck.graph_for.", want)
        return want

    def test_the_core_refuses_a_graph_of_another_package(self):
        for text, kind, settings in ((self.TEXT, "module", {}), ("classDiagram\n    class Order\n", "class", {"facts": "ast"}), (self.STATE, "state", {})):
            self.assertIn("it is of the package 'typed', not 'shop'", self.core_refused(text, SHOP, graph=kept(FIXTURES / "typed", kind, **settings), **settings))

    def test_the_core_refuses_a_graph_built_under_other_settings(self):
        self.assertIn("types", self.core_refused(self.TEXT, SHOP, graph=kept(SHOP, "module"), state_types="off"))
        self.assertIn("types", self.core_refused("classDiagram\n    class Order\n", SHOP, facts="ast", graph=kept(SHOP, "class", facts="ast"), state_types="off"))
        self.assertIn("safety_net", self.core_refused(self.STATE, SHOP, graph=kept(SHOP, "state"), state_safety_net="off"))
        self.assertIn("label_doubt", self.core_refused(self.STATE, SHOP, graph=kept(SHOP, "state"), state_label_doubt="any"))
        self.assertIn("label_doubt", self.core_refused(self.STATE, SHOP, graph=kept(SHOP, "state"), state_cannot_confirm="arrows"))
        graph = kept(SHOP, "state")
        with mock.patch.dict(os.environ, {"SPECTRACER_STATE_ENUMS": "off"}):
            self.assertIn("environment", self.core_refused(self.STATE, SHOP, graph=graph))
            self.assertIn("environment", self.core_refused(self.TEXT, SHOP, graph=kept(SHOP, "module")))

    def test_the_core_refuses_a_graph_that_lacks_the_readers_it_needs(self):
        graph = kept(SHOP, "class", facts="ast")
        self.assertEqual(graph.settings["sources"], ["ast"])
        text = "classDiagram\n    class Order\n"
        self.assertIn("without the class links of 'mypy'", self.core_refused(text, SHOP, facts="mypy", graph=graph))
        self.assertIn("without the class links of 'mypy'", self.core_refused(text, SHOP, facts="ast", cross_check=True, graph=graph))
        with mock.patch.dict(os.environ):                       # mypy is the default source: the same graph is refused by default
            os.environ.pop("SPECTRACER_FACTS", None)
            self.assertIn("without the class links of 'mypy'", self.core_refused(text, SHOP, graph=graph))
        several = self.core_refused(text, SHOP, facts="mypy", state_types="off", graph=kept(FIXTURES / "typed", "class", facts="ast"))
        for part in ("it is of the package 'typed'", "types", "without the class links of 'mypy'"):     # everything that differs is said
            self.assertIn(part, several)

    def test_the_core_takes_a_graph_that_fits_and_gives_the_result_of_direct(self):
        cases = [(self.TEXT, "module", {}), ("classDiagram\n    class Order\n", "class", {"facts": "ast"}), (self.STATE, "state", {}),
                 (self.STATE, "state", {"state_cannot_confirm": "arrows"}), (self.STATE, "state", {"state_safety_net": "off"})]
        if MYPY:
            cases.append(((FIXTURES / "shop.correct.mmd").read_text(encoding="utf-8"), "class", {}))
        for text, kind, settings in cases:
            graph = kept(SHOP, kind, **settings)
            for complete in ("off", "on"):
                want = direct(text, SHOP, complete=complete, **settings)
                self.assertEqual(want[0], "result")
                by_core = ("result", json.dumps(core_check(text, SHOP, graph=graph, complete=complete, **settings), indent=1))
                self.assertEqual(by_core, want, (kind, settings, complete))
                self.assertEqual(said(text, SHOP, graph=graph, complete=complete, **settings), want)        # and through the wrapper

    def test_other_settings(self):
        self.assertIn("types", self.refused(self.TEXT, SHOP, graph=kept(SHOP, "module"), state_types="off"))
        self.assertIn("safety_net", self.refused(self.STATE, SHOP, graph=kept(SHOP, "state"), state_safety_net="off"))
        self.assertIn("label_doubt", self.refused(self.STATE, SHOP, graph=kept(SHOP, "state"), state_label_doubt="any"))
        self.assertIn("label_doubt", self.refused(self.STATE, SHOP, graph=kept(SHOP, "state"), state_cannot_confirm="arrows"))
        self.assertEqual(kept(SHOP, "state", state_cannot_confirm="arrows").settings["label_doubt"], "any")
        check(self.STATE, SHOP, graph=kept(SHOP, "state", state_cannot_confirm="arrows"), state_cannot_confirm="arrows")

    def test_another_environment(self):
        graph = kept(SHOP, "state")
        with mock.patch.dict(os.environ, {"SPECTRACER_STATE_ENUMS": "off"}):
            self.assertIn("environment", self.refused(self.STATE, SHOP, graph=graph))

    def test_a_graph_without_mypys_links_is_not_used_for_them(self):
        graph = kept(SHOP, "class", facts="ast")
        self.assertEqual(graph.settings["sources"], ["ast"])
        self.assertTrue(check("classDiagram\n    class Order\n", SHOP, facts="ast", graph=graph)["conforms"])
        self.assertIn("without the class links of 'mypy'", self.refused("classDiagram\n    class Order\n", SHOP, facts="mypy", graph=graph))
        self.assertIn("mypy", self.refused("classDiagram\n    class Order\n", SHOP, facts="ast", cross_check=True, graph=graph))

    def test_graph_for(self):
        with self.assertRaises(ValueError):
            graph_for(SHOP, "classes")
        self.assertEqual(kept(SHOP, "module").settings["sources"], ["ast"])
        self.assertEqual(kept(SHOP, "state").settings["sources"], ["ast"])
        if MYPY:
            self.assertEqual(kept(SHOP, "class").settings["sources"], ["ast", "mypy"])
            self.assertEqual(kept(SHOP, "class", facts="ast", cross_check=True).settings["sources"], ["ast", "mypy"])

    def test_skipped_files_come_out_of_the_graph_as_the_reader_gives_them(self):
        for package in (FIXTURES / "typed_broken", SHOP):
            self.assertEqual(kept(package, "module").skipped_files(), check_module.reader.skipped_files(package))
        self.assertEqual(len(kept(FIXTURES / "typed_broken", "module").skipped_files()), 1)


class OneHome(unittest.TestCase):
    def test_every_old_name_is_importable_and_is_the_one_object(self):
        from spectracer.check import AmbiguousName, SubjectNotFound, _could_be as from_check
        from spectracer.graph import AmbiguousDrawnName, GraphError, SubjectNotInGraph, _could_be as from_graph
        from spectracer.report import AmbiguousName as from_report
        self.assertIs(from_check, rules._could_be)
        self.assertIs(from_graph, rules._could_be)
        self.assertIs(AmbiguousName, rules.AmbiguousName)
        self.assertIs(from_report, rules.AmbiguousName)
        self.assertIs(SubjectNotFound, rules.SubjectNotFound)
        self.assertIs(GraphError, rules.GraphError)
        self.assertIs(AmbiguousDrawnName, rules.AmbiguousDrawnName)
        self.assertIs(SubjectNotInGraph, rules.SubjectNotInGraph)
        for name in ("_BY_ITS_METHOD", "_NEVER_A_METHOD", "_NARROWED", "_LABEL_DOUBT"):
            self.assertIs(getattr(check_module, name), getattr(rules, name))
            self.assertIs(getattr(graph_module, name), getattr(rules, name))

    def test_the_three_small_helpers_have_one_home_too(self):
        """Run 37: _binder, _unique and _unique_text were written in check.py and in graph.py; now once, in rules.py."""
        for name in ("_binder", "_unique", "_unique_text"):
            self.assertIs(getattr(check_module, name), getattr(rules, name))
            self.assertIs(getattr(graph_module, name), getattr(rules, name))
        for path in (ROOT / "src" / "spectracer").glob("*.py"):
            defined = [n.name for n in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
                       if isinstance(n, ast.FunctionDef) and n.name in ("_binder", "_unique", "_unique_text")]
            self.assertEqual(len(defined), 3 if path.name == "rules.py" else 0, path.name)
        bind = rules._binder("class", ["a.Order", "b.Order", "a.Item"])
        self.assertEqual((bind("Item"), bind("a.Order"), bind("Ghost")), ("a.Item", "a.Order", "Ghost"))
        with self.assertRaises(rules.AmbiguousName):
            bind("Order")
        self.assertEqual(rules._unique([("a", "b"), ["a", "b"], ("b", "a")]), [["a", "b"], ["b", "a"]])
        self.assertEqual(rules._unique_text(["b", "a", "b"]), ["b", "a"])

    def test_the_rule_is_written_once(self):
        for path in (ROOT / "src" / "spectracer").glob("*.py"):
            defined = [n.name for n in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
                       if isinstance(n, (ast.FunctionDef, ast.ClassDef))
                       and n.name in ("_could_be", "AmbiguousName", "SubjectNotFound", "GraphError", "AmbiguousDrawnName", "SubjectNotInGraph")]
            self.assertEqual(len(defined), 6 if path.name == "rules.py" else 0, path.name)

    def test_the_classes_are_what_they_were_and_the_graphs_are_also_the_checks(self):
        for error in (rules.AmbiguousName, rules.SubjectNotFound, rules.GraphError):
            self.assertTrue(issubclass(error, ValueError))
        self.assertFalse(issubclass(rules.AmbiguousName, rules.GraphError))        # the check's own are not graph errors, as before
        self.assertFalse(issubclass(rules.SubjectNotFound, rules.GraphError))
        self.assertTrue(issubclass(rules.AmbiguousDrawnName, rules.GraphError))    # as before
        self.assertTrue(issubclass(rules.SubjectNotInGraph, rules.GraphError))
        self.assertTrue(issubclass(rules.AmbiguousDrawnName, rules.AmbiguousName))  # new in Run 35
        self.assertTrue(issubclass(rules.SubjectNotInGraph, rules.SubjectNotFound))
        graph = kept(SHOP, "state")
        with self.assertRaises(check_module.SubjectNotFound):
            graph.cut_state(StateDiagram(subject="Nothing.here"))
        with self.assertRaises(graph_module.SubjectNotInGraph):
            graph.cut_state(StateDiagram(subject="Nothing.here"))

    def test_the_rule_itself(self):
        unknown = [{"kind": "write", "method": "pay"}, {"kind": "initial", "method": "__init__"}, {"kind": "outside-write", "method": None}]
        self.assertEqual(rules._could_be("pay", unknown), [unknown[0], unknown[2]])
        self.assertEqual(rules._could_be("ship", unknown), [unknown[2]])


class Imports(unittest.TestCase):
    """The counterpart of the two tests of test_graph.py (Separate) that Run 35 changed."""

    def test_the_check_imports_the_graph_only_inside_two_functions(self):
        """Adjusted in Run 37, same intent. The two functions that import the graph (graph_for, _fitting) moved, as they
        were, from check.py to graphcheck.py; they still import it inside themselves only, so that under "direct" the
        graph module is never loaded. check.py itself now imports the graph nowhere. (The test that a graph fits is
        back in check.py, as _fits, and needs no import: it asks the graph object.)"""
        for path, wanted in ((Path(check_module.__file__), set()), (Path(graphcheck.__file__), {"graph_for", "_fitting"})):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            at_top = [n for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom))]
            self.assertFalse([n for n in at_top if "graph" in ast.dump(n).lower().replace("graphdoesnotfit", "").replace("grapherror", "").replace("graphnotgiven", "")])
            everywhere = [n for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module == "graph"]
            inside = {f.name for f in tree.body if isinstance(f, ast.FunctionDef)
                      for n in ast.walk(f) if isinstance(n, ast.ImportFrom) and n.module == "graph"}
            self.assertEqual(inside, wanted, path.name)
            self.assertEqual(len(everywhere), len(wanted), path.name)      # one such line in each, to build a graph

    def test_under_the_default_the_graph_module_is_never_loaded(self):
        """Adjusted in Run 37: the check is reached through graphcheck (the report command's own route), since the
        checker's own check no longer builds a graph. Held as before: under the default nothing loads the graph module."""
        code = ("import sys, os\nfrom spectracer.graphcheck import check\nfrom spectracer import report\n"
                "r = check(open(sys.argv[1]).read(), sys.argv[2], facts='ast', **({'check_facts': sys.argv[3]} if len(sys.argv) > 3 else {}))\n"
                "print(r['conforms'], 'spectracer.graph' in sys.modules, 'spectracer.rules' in sys.modules)")
        env = {k: v for k, v in os.environ.items() if k != "SPECTRACER_CHECK_FACTS"}
        env["PYTHONPATH"] = str(ROOT / "src")
        args = [sys.executable, "-c", code, str(FIXTURES / "shop.correct.mmd"), str(SHOP)]
        done = subprocess.run(args, capture_output=True, text=True, env=env)
        self.assertEqual(done.stdout.split(), ["True", "False", "True"], done.stderr)
        done = subprocess.run(args + ["graph"], capture_output=True, text=True, env=env)
        self.assertEqual(done.stdout.split(), ["True", "True", "True"], done.stderr)
        done = subprocess.run(args, capture_output=True, text=True, env={**env, "SPECTRACER_CHECK_FACTS": "graph"})
        self.assertEqual(done.stdout.split(), ["True", "True", "True"], done.stderr)

    def test_the_graph_and_the_rules_do_not_load_the_check(self):
        done = subprocess.run([sys.executable, "-c", "import sys, spectracer.graph, spectracer.rules; "
                               "print('spectracer.check' in sys.modules)"], capture_output=True, text=True, env={"PYTHONPATH": str(ROOT / "src")})
        self.assertEqual(done.stdout.strip(), "False", done.stderr)


GOOD = generate.module_diagram(SHOP)
ONE_SHORT = GOOD.replace("    tricky --> models\n", "")          # one arrow removed
assert ONE_SHORT != GOOD


class Script:
    """A drawer that gives its replies in order (the last one again when they run out), keeps the prompts, and can do
    something to the package before a given round."""

    def __init__(self, *replies: str, before: dict | None = None):
        self.replies, self.prompts, self.before = list(replies), [], before or {}

    def __call__(self, prompt: str) -> str:
        self.prompts.append(prompt)
        if len(self.prompts) in self.before:
            self.before[len(self.prompts)]()
        return self.replies[min(len(self.prompts), len(self.replies)) - 1]


def without_facts(out: dict) -> str:
    return json.dumps({k: v for k, v in out.items() if k != "facts"}, default=str)


class HarnessReuse(unittest.TestCase):
    def test_with_direct_the_loop_is_as_it_was(self):
        """Pinned to check_facts="direct" (the loop's default until Run 36)."""
        with mock.patch.dict(os.environ):
            os.environ.pop("SPECTRACER_CHECK_FACTS", None)
            with mock.patch.object(loop, "graph_for", side_effect=AssertionError("a graph was built")), \
                    mock.patch.object(graph_module, "build", side_effect=AssertionError("a graph was built")):
                out = run(SHOP, "modules", Script(ONE_SHORT, GOOD), check_facts="direct")
        self.assertEqual((out["conforms"], out["rounds"]), (True, 2))
        self.assertNotIn("facts", out)
        self.assertEqual(list(out), ["conforms", "stopped", "rounds", "cap", "kind", "complete", "diagram", "result", "history"])

    def test_by_default_the_loop_builds_one_graph_and_reuses_it(self):
        """Run 36: the counterpart. With nothing asked for, the loop takes its facts from the graph; the environment
        variable can still ask for "direct"; the core's own default stays "direct"."""
        with mock.patch.dict(os.environ):
            os.environ.pop("SPECTRACER_CHECK_FACTS", None)
            os.environ.pop("SPECTRACER_HARNESS_REUSE", None)
            plain = run(SHOP, "modules", Script(ONE_SHORT, GOOD), check_facts="direct")
            out = run(SHOP, "modules", Script(ONE_SHORT, GOOD))
            self.assertEqual(out["facts"], {"check_facts": "graph", "reuse": "on", "graph_builds": 1, "graph_reused": 2})
            self.assertEqual(without_facts(out), without_facts(plain))
            os.environ["SPECTRACER_CHECK_FACTS"] = "direct"
            self.assertNotIn("facts", run(SHOP, "modules", Script(ONE_SHORT, GOOD)))
            os.environ.pop("SPECTRACER_CHECK_FACTS")
            with mock.patch.object(graph_module, "build", side_effect=AssertionError("a graph was built")):
                self.assertTrue(check(GOOD, SHOP)["conforms"])

    def test_one_graph_for_a_run_and_the_same_results(self):
        plain = run(SHOP, "modules", Script(ONE_SHORT, GOOD), check_facts="direct")
        real = loop.graph_for
        with mock.patch.object(loop, "graph_for", side_effect=real) as built:
            out = run(SHOP, "modules", Script(ONE_SHORT, GOOD), check_facts="graph")
        self.assertEqual(built.call_count, 1)
        self.assertEqual(out["facts"], {"check_facts": "graph", "reuse": "on", "graph_builds": 1, "graph_reused": 2})   # 3 checks: 2 rounds and the labelled text
        self.assertEqual(without_facts(out), without_facts(plain))
        self.assertEqual((out["conforms"], out["rounds"], out["history"][0]["missing"]), (True, 2, 1))

    def test_the_cap_and_a_refused_reply_under_graph(self):
        for replies in ((ONE_SHORT,), ("nothing like a diagram", GOOD), ("classDiagram\n    class Order\n", GOOD),
                        ("---\ntitle: Order.status\n---\nstateDiagram-v2\n    NEW --> PAID\n", GOOD)):
            with self.subTest(first=replies[0][:20]):
                plain = run(SHOP, "modules", Script(*replies), rounds=3, check_facts="direct") if MYPY or "classDiagram" not in replies[0] else None
                if plain is None:
                    continue
                out = run(SHOP, "modules", Script(*replies), rounds=3, check_facts="graph")
                self.assertEqual(without_facts(out), without_facts(plain))

    def test_a_changed_file_is_a_new_graph(self):
        def outcome(mode: str, reuse: str | None = None):
            with tempfile.TemporaryDirectory() as tmp:
                package = Path(tmp) / "shop"
                shutil.copytree(SHOP, package)
                change = lambda: (package / "extra.py").write_text("from . import models\n", encoding="utf-8")
                drawer = Script(ONE_SHORT, GOOD, GOOD.rstrip("\n") + "\n    extra\n    extra --> models\n", before={2: change})
                out = run(package, "modules", drawer, check_facts=mode, reuse=reuse)
            return out, drawer
        plain, _ = outcome("direct")
        out, drawer = outcome("graph")
        # round 1 before the change; round 2 after it: the full old diagram now lacks the new module; round 3 draws it
        self.assertEqual([e["outcome"] for e in out["history"]], ["does not conform", "does not conform", "conforms"])
        self.assertEqual(out["history"][1]["not_drawn"], ["shop.extra"])
        self.assertIn("shop.extra", drawer.prompts[2])
        self.assertEqual(out["facts"]["graph_builds"], 2)          # the first round, and again once the file was there
        self.assertEqual(out["facts"]["graph_reused"], 2)          # round 3 and its labelled text
        self.assertEqual(without_facts(out).replace(out["diagram"], ""), without_facts(plain).replace(plain["diagram"], ""))
        self.assertEqual(out["diagram"], plain["diagram"])
        off, _ = outcome("graph", "off")
        self.assertEqual(without_facts(off), without_facts(out))

    def test_a_changed_file_that_is_not_seen_would_be_wrong(self):
        """Why the test of the files matters: a graph kept past a change answers for the old code."""
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp) / "shop"
            shutil.copytree(SHOP, package)
            old = graph_for(package, "module")
            (package / "extra.py").write_text("from . import models\n", encoding="utf-8")
            self.assertTrue(check(GOOD, package, complete="on", graph=old)["conforms"])             # stale: the check trusts its caller
            self.assertFalse(check(GOOD, package, complete="on", check_facts="direct")["conforms"])
            facts = loop.Facts(package, "module")
            first = facts.graph()
            self.assertIs(facts.graph(), first)
            (package / "extra.py").write_text("from . import models, audit\n", encoding="utf-8")
            second = facts.graph()
            self.assertIsNot(second, first)
            self.assertEqual((facts.builds, facts.reused), (2, 1))
            self.assertFalse(check(GOOD, package, complete="on", graph=second)["conforms"])

    def test_the_fingerprint(self):
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp) / "shop"
            shutil.copytree(SHOP, package)
            start = loop.fingerprint(package)
            self.assertEqual(loop.fingerprint(package), start)
            os.utime(package / "models.py", (1, 1))                            # only the time changed: the same content
            self.assertEqual(loop.fingerprint(package), start)
            (package / "notes.txt").write_text("not code")
            self.assertEqual(loop.fingerprint(package), start)
            text = (package / "models.py").read_text(encoding="utf-8")
            stat = (package / "models.py").stat()
            (package / "models.py").write_text(text.replace("NEW", "OLD", 1) if "NEW" in text else text[::-1][:len(text)], encoding="utf-8")
            os.utime(package / "models.py", ns=(stat.st_atime_ns, stat.st_mtime_ns))    # same size, same time, other content
            changed = loop.fingerprint(package)
            self.assertNotEqual(changed, start)
            (package / "models.py").write_text(text, encoding="utf-8")
            self.assertEqual(loop.fingerprint(package), start)
            (package / "audit.py").rename(package / "audit2.py")
            self.assertNotEqual(loop.fingerprint(package), start)
            (package / "audit2.py").rename(package / "audit.py")
            (package / "new.py").write_text("")
            self.assertNotEqual(loop.fingerprint(package), start)
            (package / "new.py").unlink()
            (package / "stub.pyi").write_text("")
            self.assertNotEqual(loop.fingerprint(package), start)
            (package / "stub.pyi").unlink()
            (package / "service.py").unlink()
            self.assertNotEqual(loop.fingerprint(package), start)

    def test_a_changed_setting_is_a_new_graph(self):
        facts = loop.Facts(SHOP, "state")
        first = facts.graph()
        with mock.patch.dict(os.environ, {"SPECTRACER_STATE_SAFETY_NET": "off"}):
            second = facts.graph()
            self.assertEqual(second.settings["safety_net"], "off")
        self.assertIsNot(second, first)
        self.assertEqual(facts.builds, 2)

    def test_reuse_can_be_turned_off(self):
        with mock.patch.object(loop, "graph_for", side_effect=AssertionError("the loop kept a graph")):
            out = run(SHOP, "modules", Script(ONE_SHORT, GOOD), check_facts="graph", reuse="off")
            self.assertEqual(out["facts"], {"check_facts": "graph", "reuse": "off", "graph_builds": None, "graph_reused": None})
            self.assertTrue(out["conforms"])
            with mock.patch.dict(os.environ, {"SPECTRACER_HARNESS_REUSE": "off", "SPECTRACER_CHECK_FACTS": "graph"}):
                self.assertEqual(run(SHOP, "modules", Script(GOOD))["facts"]["reuse"], "off")
        real = graph_module.build
        with mock.patch.object(graph_module, "build", side_effect=real) as built:
            run(SHOP, "modules", Script(ONE_SHORT, GOOD), check_facts="graph", reuse="off")
        self.assertEqual(built.call_count, 3)           # one per check
        with self.assertRaises(ValueError):
            run(SHOP, "modules", Script(GOOD), check_facts="graph", reuse="sometimes")
        with self.assertRaises(ValueError):
            run(SHOP, "modules", Script(GOOD), check_facts="lines")

    def test_complete_is_passed_as_before(self):
        partial = "\n".join(line for line in GOOD.splitlines() if "tricky" not in line) + "\n"
        for complete in ("on", "off"):
            plain = run(SHOP, "modules", Script(partial), rounds=1, complete=complete, check_facts="direct")
            out = run(SHOP, "modules", Script(partial), rounds=1, complete=complete, check_facts="graph")
            self.assertEqual(without_facts(out), without_facts(plain))
            self.assertEqual(out["conforms"], complete == "off")

    def test_a_fault_of_the_graph_is_not_told_to_the_drawer(self):
        with mock.patch.object(loop, "graph_for", side_effect=rules.GraphError("the result of a reader does not come back")):
            with self.assertRaises(RuntimeError):
                run(SHOP, "modules", Script(GOOD), check_facts="graph")

    @NEEDS_MYPY
    def test_a_class_diagram_and_a_state_diagram(self):
        for kind, text in (("classes", generate.class_diagram(SHOP)), ("Order.status", (FIXTURES / "shop.order-status.mmd").read_text(encoding="utf-8"))):
            with self.subTest(kind=kind):
                with mock.patch.object(check_module, "mypy_facts", _mypy_once):
                    plain = run(SHOP, kind, Script(text), check_facts="direct")
                out = run(SHOP, kind, Script(text), check_facts="graph")
                self.assertEqual(without_facts(out), without_facts(plain))
                self.assertEqual(out["facts"]["graph_builds"], 1)
                self.assertTrue(out["conforms"], out["history"])

    def test_the_command_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            reply = Path(tmp) / "reply.mmd"
            reply.write_text(GOOD, encoding="utf-8")
            script = Path(tmp) / "drawer.py"
            script.write_text(f"import sys\nsys.stdin.read()\nsys.stdout.write(open({str(reply)!r}).read())\n", encoding="utf-8")
            drawer = f"{sys.executable} {script}"
            record = Path(tmp) / "out.json"
            with contextlib.redirect_stdout(open(os.devnull, "w")):
                self.assertEqual(harness_main([str(SHOP), "modules", "--drawer", drawer, "--check-facts", "graph", "--json", str(record)]), 0)
                self.assertEqual(json.loads(record.read_text())["facts"]["graph_builds"], 1)
                self.assertEqual(harness_main([str(SHOP), "modules", "--drawer", drawer, "--check-facts", "graph", "--no-reuse", "--json", str(record)]), 0)
                self.assertEqual(json.loads(record.read_text())["facts"]["reuse"], "off")
                with mock.patch.dict(os.environ):
                    os.environ.pop("SPECTRACER_CHECK_FACTS", None)
                    # pinned to --check-facts direct (the default until Run 36), with the new default as its counterpart
                    self.assertEqual(harness_main([str(SHOP), "modules", "--drawer", drawer, "--check-facts", "direct", "--json", str(record)]), 0)
                    self.assertNotIn("facts", json.loads(record.read_text()))
                    self.assertEqual(harness_main([str(SHOP), "modules", "--drawer", drawer, "--json", str(record)]), 0)
                    self.assertEqual(json.loads(record.read_text())["facts"]["check_facts"], "graph")


class HarnessPrompts(unittest.TestCase):
    """The counterpart of test_harness.py's "the harness takes one name from the core": the code that writes prompts
    does not touch the graph the loop may keep, and the prompts are the same text with and without it."""

    def test_the_prompts_are_the_same_text(self):
        a, b, c = Script(ONE_SHORT, "no diagram", GOOD), Script(ONE_SHORT, "no diagram", GOOD), Script(ONE_SHORT, "no diagram", GOOD)
        run(SHOP, "modules", a, check_facts="direct")
        run(SHOP, "modules", b, check_facts="graph")
        run(SHOP, "modules", c, check_facts="graph", reuse="off")
        self.assertEqual(len(a.prompts), 3)
        self.assertEqual(b.prompts, a.prompts)
        self.assertEqual(c.prompts, a.prompts)

    def test_the_code_that_writes_prompts_does_not_touch_the_graph(self):
        tree = ast.parse(Path(loop.__file__).read_text(encoding="utf-8"))
        graph_names = {"Facts", "graph_for", "kept", "fingerprint", "facts_mode", "GraphError", "GraphDoesNotFit"}
        users = {f.name for f in ast.walk(tree) if isinstance(f, ast.FunctionDef)
                 if {n.id for n in ast.walk(f) if isinstance(n, ast.Name)} & graph_names}
        self.assertEqual(users, {"graph", "mark", "run", "ask"})
        for name in ("draft_prompt", "findings", "_next_prompt", "_lines", "labelled", "extract_diagram"):
            self.assertNotIn(name, users)
        run_function = next(f for f in tree.body if isinstance(f, ast.FunctionDef) and f.name == "run")
        # in run, the kept graph is named only where it is made and inside ask, which hands it to the core's check
        outside_ask = [n for n in run_function.body if not (isinstance(n, ast.FunctionDef) and n.name == "ask")]
        named = [n.lineno for stmt in outside_ask for n in ast.walk(stmt) if isinstance(n, ast.Name) and n.id == "kept"]
        self.assertEqual(len(named), 1)


if __name__ == "__main__":
    unittest.main()
