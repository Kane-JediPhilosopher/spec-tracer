"""Run 31: the fact graph (spectracer.graph), first half. One store of what the readers produce, built beside
the current code; nothing uses it yet. These tests hold the bar of the run on the fixtures: the lists for the
Lean checker rebuilt from the graph equal the lists check.py builds today; nothing a reader gives is lost; a
graph saved and loaded is the same graph; the queries answer; the standing of a fact is never raised."""
import ast
import json
import tempfile
import unittest
from pathlib import Path

from spectracer import graph as module
from spectracer.graph import Graph, GraphError, build, pid
from spectracer.mermaid import ModuleDiagram, StateDiagram

from graph_cases import FIXTURES, ROOT, SOURCES, all_drawn, graph_of, parsed, readers_come_back, same_lists, unknown_counts

PACKAGES = sorted(p for p in FIXTURES.iterdir() if (p / "__init__.py").exists())
NEEDS_MYPY = unittest.skipUnless("mypy" in SOURCES, "needs the pinned mypy")


def fixture_diagrams() -> list:
    """Every diagram file under tests/fixtures written for a fixture package, with its package. The diagrams of
    real projects (tests/fixtures/real) are compared in test_graph_real.py."""
    found = []
    for path in sorted(FIXTURES.rglob("*.mmd")) + sorted(FIXTURES.rglob("*.puml")):
        if path.parent.name == "real":
            continue
        package = path.parent if (path.parent / "__init__.py").exists() else FIXTURES / path.name.split(".")[0]
        found.append((path, package))
    return found


class Faithful(unittest.TestCase):
    """From the graph alone, the lists for the Lean checker are the lists check.py builds today."""

    def test_every_fixture_diagram(self):
        found = fixture_diagrams()
        self.assertGreaterEqual(len(found), 37)
        kinds = set()
        for path, package in found:
            with self.subTest(diagram=path.name):
                self.assertTrue(package.is_dir(), package)
                diagram = parsed(path.read_text(encoding="utf-8"))
                kinds.add(type(diagram).__name__)
                same_lists(self, package, diagram, "plantuml" if path.suffix == ".puml" else "mermaid")
        self.assertEqual(kinds, {"ClassDiagram", "StateDiagram"})       # no fixture file is a module diagram; made-up ones follow

    def test_made_up_diagrams_of_every_fixture_package(self):
        done = {"class": 0, "module": 0, "state": 0}
        for package in PACKAGES:
            with self.subTest(package=package.name):
                for kind, n in all_drawn(self, package).items():
                    done[kind] += n
        self.assertGreater(done["class"], 300)
        self.assertGreater(done["module"], 40)
        self.assertGreater(done["state"], 800)

    def test_each_readers_result_comes_back_out_unchanged(self):
        for package in PACKAGES:
            with self.subTest(package=package.name):
                readers_come_back(self, package)

    def test_a_cut_is_a_new_list_each_time_and_does_not_change_the_graph(self):
        graph = graph_of(FIXTURES / "typed")
        before = json.dumps(graph.to_dict())
        for diagram in (parsed("classDiagram\n    class Car\n    class Base\n    Car ..> Base\n"), ModuleDiagram(nodes=["typed.links"]),
                        StateDiagram(subject="Fan.speed", states=["FAST", "SLOW"], initial=["SLOW"], transitions=[("SLOW", "FAST")])):
            same_lists(self, FIXTURES / "typed", diagram)
        self.assertEqual(json.dumps(graph.to_dict()), before)

    def test_a_graph_built_without_mypy_refuses_the_mypy_cut(self):
        graph = build(FIXTURES / "shop", sources=("ast",))
        self.assertEqual(graph.settings["sources"], ["ast"])
        self.assertNotIn("mypy", [e["reader"] for e in graph.lines()])
        with self.assertRaises(GraphError):
            graph.cut_class(parsed("classDiagram\n    class Order\n"), "mypy")
        self.assertEqual(graph.cut_class(parsed("classDiagram\n    class Order\n"), "ast")["diagram"]["classes"], ["shop.models.Order"])


class NothingLost(unittest.TestCase):
    """Every unknown entry of every reader is a line of the graph, with its reason and its place."""

    def test_counts_match_per_reader_and_kind(self):
        total = 0
        for package in PACKAGES:
            with self.subTest(package=package.name):
                counts = graph_of(package).unknown_counts()
                self.assertEqual(counts, unknown_counts(package))
                total += sum(n for per in counts.values() for n in per.values())
        self.assertGreater(total, 200)

    def test_each_unknown_line_has_its_reason_and_place(self):
        for package in PACKAGES:
            for entry in graph_of(package).lines(kind="unknown"):
                with self.subTest(package=package.name, line=entry):
                    self.assertEqual((entry["standing"], entry["to"]), ("unknown", None))
                    self.assertTrue(entry["file"] and isinstance(entry["line"], int))
                    self.assertTrue(entry["data"].get("text") or entry["data"].get("reason"))
                    self.assertIn(entry["about"], ("inherits", "uses", "calls", "imports", "changes-state", "file"))

    def test_reasons_are_the_readers_own(self):
        graph = graph_of(FIXTURES / "unvouched")
        because = [e["data"]["because"] for e in graph.lines(kind="unknown", reader="state_machines") if e["data"]["kind"] == "setter-not-read"]
        self.assertTrue(because and all("may pass through a setter the tool does not read" in b for b in because))
        if "mypy" in SOURCES:
            whys = {e["data"]["why"] for e in graph_of(FIXTURES / "mypy_unknowns").lines(kind="unknown", reader="mypy")}
            self.assertLessEqual({"file not analysed by mypy", "call on unknown type", "unresolved import"}, whys)

    def test_a_file_nobody_could_read_is_an_unknown_line_of_the_package(self):
        graph = graph_of(FIXTURES / "typed_broken")
        files = graph.lines(kind="unknown", about="file")
        self.assertEqual({e["reader"] for e in files}, {"extract", "modules"})
        for entry in files:
            self.assertEqual((entry["from"], entry["file"], entry["line"], entry["data"]["reason"]),
                             ("package:typed_broken", "typed_broken/bad.py", 3, "'(' was never closed"))
        self.assertNotIn("module:typed_broken.bad", graph.points)
        said = [e["data"]["kind"] for e in graph.lines(kind="unknown", reader="state_machines")]
        self.assertEqual(said, ["unreadable-file"])


class Standing(unittest.TestCase):
    """The graph carries how far each fact can be trusted, as the reader gave it, and never raises it."""

    def test_only_the_four_standings_and_none_says_confirmed(self):
        self.assertEqual(module.STANDINGS, ("read", "unproved", "unvouched", "unknown"))
        for package in PACKAGES:
            for entry in graph_of(package).lines():
                self.assertIn(entry["standing"], module.STANDINGS)
        self.assertNotIn("confirmed", json.dumps(graph_of(FIXTURES / "shop").to_dict()))

    @NEEDS_MYPY
    def test_what_rests_on_mypy_is_unproved_even_where_our_own_reader_agrees(self):
        for package in PACKAGES:
            graph = graph_of(package)
            with self.subTest(package=package.name):
                self.assertEqual({e["standing"] for e in graph.lines(reader="mypy")} - {"unproved", "unknown"}, set())
                self.assertEqual({e["reader"] for e in graph.lines(standing="unproved")} - {"mypy"}, set())
        graph = graph_of(FIXTURES / "shop")
        both = [(e["reader"], e["standing"]) for e in graph.lines(kind="uses")
                if (e["from"], e["to"]) == ("class:shop.service.OrderService", "class:shop.models.Order")]
        self.assertEqual(sorted(both), [("extract", "read"), ("mypy", "unproved")])      # two lines; neither replaces the other

    def test_the_graph_refuses_a_line_that_would_raise_a_standing(self):
        graph = Graph("p")
        with self.assertRaises(GraphError):
            graph.add_line("uses", "class:p.A", "class:p.B", "mypy", "read")
        with self.assertRaises(GraphError):
            graph.add_line("unknown", "class:p.A", None, "extract", "read", about="uses")
        with self.assertRaises(GraphError):
            graph.add_line("uses", "class:p.A", "class:p.B", "extract", "confirmed")
        with self.assertRaises(GraphError):
            graph.add_line("uses", "class:p.A", None, "extract", "read")
        self.assertEqual(graph.lines(), [])

    def test_unvouched_transitions_are_marked_and_no_others(self):
        graph = graph_of(FIXTURES / "unvouched")
        marked = graph.lines(standing="unvouched")
        listed = [u for m in graph.machines() for u in m.get("unvouched", [])]
        self.assertGreater(len(listed), 5)
        self.assertEqual(len(marked), len(listed))
        self.assertEqual({e["kind"] for e in marked}, {"changes-state"})
        self.assertEqual({e["data"]["unvouched"] for e in marked}, {u["kind"] for u in listed})
        self.assertEqual(graph_of(FIXTURES / "unvouched", "off").lines(standing="unvouched"), [])
        self.assertEqual(graph_of(FIXTURES / "unvouched", "off").settings["safety_net"], "off")

    def test_what_was_set_aside_on_mypys_word_says_so(self):
        graph = graph_of(FIXTURES / "typed")
        field = [e for e in graph.lines(kind="contains", reader="state_machines") if e["to"] == "attribute:typed.parts.Job.status"]
        self.assertEqual(len(field), 1)
        if "mypy" in SOURCES:
            self.assertEqual({s["read_by"] for s in field[0]["data"]["set_aside"]}, {"mypy (unproved)"})


class SaveAndLoad(unittest.TestCase):
    def test_a_loaded_graph_equals_the_original(self):
        with tempfile.TemporaryDirectory() as tmp:
            for package in PACKAGES:
                with self.subTest(package=package.name):
                    graph = graph_of(package)
                    path = Path(tmp) / f"{package.name}.json"
                    graph.save(path)
                    loaded = Graph.load(path)
                    self.assertEqual(loaded, graph)
                    self.assertEqual(json.dumps(loaded.to_dict()), json.dumps(graph.to_dict()))
                    self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["schema"], module.SCHEMA)
                    self.assertEqual(json.dumps(loaded.machines()), json.dumps(graph.machines()))
                    self.assertEqual(loaded.size(), graph.size())

    def test_the_lists_for_lean_come_out_of_a_loaded_graph_too(self):
        with tempfile.TemporaryDirectory() as tmp:
            graph = graph_of(FIXTURES / "shop")
            graph.save(Path(tmp) / "g.json")
            loaded = Graph.load(Path(tmp) / "g.json")
        for name in ("shop.correct.mmd", "shop.order-status.mmd"):
            diagram = parsed((FIXTURES / name).read_text(encoding="utf-8"))
            cut = (lambda g: g.cut_state(diagram)) if isinstance(diagram, StateDiagram) else (lambda g: g.cut_class(diagram, "ast"))
            self.assertEqual(json.dumps(cut(loaded)), json.dumps(cut(graph)))

    def test_two_graphs_that_differ_are_not_equal_and_another_file_is_refused(self):
        self.assertNotEqual(graph_of(FIXTURES / "shop"), graph_of(FIXTURES / "flows"))
        self.assertNotEqual(graph_of(FIXTURES / "unvouched"), graph_of(FIXTURES / "unvouched", "off"))
        with self.assertRaises(GraphError):
            Graph.from_dict({"schema": 0})


class Queries(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.shop = graph_of(FIXTURES / "shop")

    def test_everything_attached_to_one_class(self):
        found = self.shop.attached("class:shop.models.Order")
        for point in ("class:shop.models.Order", "function:shop.models.Order.pay", "attribute:shop.models.Order.status",
                      "state:shop.models.Order.status=NEW", "state:shop.models.Order.status=[*]"):
            self.assertIn(point, found["points"])
        self.assertFalse([p for p in found["points"] if "OrderService" in p or "Status" in p.split("=")[0].split(".")[-1]])
        has = lambda **want: [e for e in found["lines"] if all(e.get(k) == v or e["data"].get(k) == v for k, v in want.items())]
        self.assertTrue(has(kind="uses", to="class:shop.models.Order", reader="extract"))             # who uses it
        self.assertTrue(has(kind="uses", to="class:shop.models.Status", reader="extract"))            # what it uses
        self.assertTrue(has(kind="calls", to="class:shop.models.Order") or has(kind="contains", to="function:shop.models.Order.ship"))
        self.assertTrue(has(kind="writes", to="attribute:shop.models.Order.status", reader="effects"))
        self.assertTrue(has(kind="reads", to="attribute:shop.models.Order.status", reader="effects"))
        made = has(kind="changes-state", method="pay")
        self.assertEqual([(e["from"], e["to"], e["data"]["by"], e["line"], e["standing"]) for e in made],
                         [("state:shop.models.Order.status=NEW", "state:shop.models.Order.status=PAID", "function:shop.models.Order.pay", 20, "read")])
        inside = set(found["points"])
        self.assertTrue(all(e["from"] in inside or e["to"] in inside for e in found["lines"]))
        self.assertEqual([e for e in self.shop.lines() if (e["from"] in inside or e["to"] in inside) and e not in found["lines"]], [])
        with self.assertRaises(GraphError):
            self.shop.attached("class:shop.models.Nothing")

    def test_unknown_entries_are_attached_to_their_class(self):
        found = self.shop.attached("class:shop.tricky.Report")
        unknown = [e for e in found["lines"] if e["kind"] == "unknown" and e["reader"] == "extract"]
        self.assertEqual([(e["about"], e["data"]["text"], e["file"]) for e in unknown], [("uses", "Mystery", "shop/tricky.py")])

    def test_the_path_between_two_points(self):
        new, shipped = "state:shop.models.Order.status=NEW", "state:shop.models.Order.status=SHIPPED"
        chain = self.shop.path(new, shipped, kinds=("changes-state",))
        self.assertEqual([(e["from"], e["to"], e["data"]["method"]) for e in chain],
                         [(new, "state:shop.models.Order.status=PAID", "pay"), ("state:shop.models.Order.status=PAID", shipped, "ship")])
        self.assertIsNone(self.shop.path(shipped, new, kinds=("changes-state",)))             # nothing leaves SHIPPED
        self.assertEqual(self.shop.path(new, new), [])
        service, status = "class:shop.service.OrderService", "class:shop.models.Status"
        chain = self.shop.path(service, status, kinds=("uses",))
        self.assertEqual([e["kind"] for e in chain], ["uses", "uses"])
        self.assertEqual((chain[0]["from"], chain[0]["to"], chain[1]["from"], chain[1]["to"]), (service, "class:shop.models.Order", "class:shop.models.Order", status))
        self.assertIsNone(self.shop.path(status, service, kinds=("uses",)))
        self.assertEqual(len(self.shop.path(status, service, kinds=("uses",), either_way=True)), 2)
        down = self.shop.path("package:shop", new)             # by what is written in what
        self.assertEqual([e["kind"] for e in down], ["contains"] * 4)
        self.assertEqual([e["to"] for e in down], ["module:shop.models", "class:shop.models.Order", "attribute:shop.models.Order.status", new])
        with self.assertRaises(GraphError):
            self.shop.path(new, "state:nothing")

    def test_all_lines_of_one_kind_or_one_standing(self):
        machine = self.shop.machine_for("Order.status")
        changes = self.shop.lines(kind="changes-state")
        self.assertEqual(len(changes), len(machine["transitions"]) + len(machine["initial"]))
        self.assertEqual(len(self.shop.lines(kind="imports", reader="modules")),
                         len(self.shop.module_facts()["imports"]) + len(self.shop.module_facts()["external_imports"]))
        self.assertEqual(len(self.shop.lines(kind="inherits", reader="extract")), len(self.shop.class_facts("ast")["inherits"]))
        by_standing = {s: len(self.shop.lines(standing=s)) for s in module.STANDINGS}
        self.assertEqual(sum(by_standing.values()), len(self.shop.lines()))
        self.assertEqual(by_standing, {**{s: 0 for s in module.STANDINGS}, **self.shop.size()["lines_by_standing"]})
        self.assertEqual(self.shop.lines(standing="unknown"), self.shop.lines(kind="unknown"))
        self.assertEqual(self.shop.size()["lines"], len(self.shop.lines()))
        self.assertEqual(sum(self.shop.size()["points_by_kind"].values()), len(self.shop.points))
        self.assertEqual(self.shop.find("Order", "class"), ["class:shop.models.Order"])

    def test_every_line_joins_points_of_the_graph_and_names_its_reader(self):
        for package in PACKAGES:
            graph = graph_of(package)
            for entry in graph.lines():
                self.assertIn(entry["from"], graph.points)
                self.assertTrue(entry["to"] is None or entry["to"] in graph.points)
                self.assertIn(entry["reader"], module.READERS)
                self.assertIn(entry["reader"], graph.points[entry["from"]]["seen_by"])
            for point_id, point in graph.points.items():
                self.assertEqual(point_id, pid(point["kind"], point["name"]))


class Sides(unittest.TestCase):
    """The link side against the state side: a class one has and the other lacks is listed."""

    def test_sides_that_agree(self):
        sides = graph_of(FIXTURES / "shop").sides()
        self.assertTrue(sides["agree"])
        self.assertEqual(sides["link_side"]["extract"]["only_link_side"], [])
        self.assertEqual(sides["link_side"]["extract"]["classes"], sides["state_side"]["classes"])

    def test_classes_the_state_side_does_not_list(self):
        graph = graph_of(FIXTURES / "typed")
        sides = graph.sides()
        self.assertFalse(sides["agree"])
        for name, side in sides["link_side"].items():
            with self.subTest(source=name):
                lacking = [c["class"] for c in side["only_link_side"]]
                self.assertIn("typed.links.build.<locals>.Inner", lacking)       # a class written inside a function
                self.assertIn("typed.states.Twin", lacking)                      # a class with two definitions
                self.assertEqual(side["only_link_side"][0]["at"].split(":")[0], "typed/links.py")
                self.assertEqual(set(lacking), set(graph.classes_listed_by(name)) - set(graph.classes_listed_by("effects")))
                self.assertEqual(side["only_state_side"], [])

    @NEEDS_MYPY
    def test_a_class_only_one_source_of_links_has(self):
        # fault 8 as it was before Run 27: a class under a module-level "if", which mypy lists and our own readers did not
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp) / "pkg"
            package.mkdir()
            (package / "__init__.py").write_text("")
            (package / "m.py").write_text("import sys\nfrom enum import Enum\n\n\nclass Mode(Enum):\n    A = 1\n    B = 2\n\n\n"
                                          "if sys.version_info >= (3, 0):\n    class Lamp:\n        def __init__(self):\n            self.mode = Mode.A\n\n"
                                          "        def go(self):\n            self.mode = Mode.B\n")
            sides = build(package, types="off").sides()
        self.assertEqual(sides["between_link_sources"], {"only_extract": [], "only_mypy": ["pkg.m.Lamp"]})
        self.assertEqual(sides["link_side"]["mypy"]["only_link_side"], [{"class": "pkg.m.Lamp", "at": "pkg/m.py:11"}])
        self.assertEqual(sides["link_side"]["extract"]["only_link_side"], [])
        self.assertFalse(sides["agree"])


class Separate(unittest.TestCase):
    """The graph is built beside the current code: no other module of the tool imports it, so no result of the
    check or report commands can depend on it. It imports the readers, and beside them only the standard library.

    Changed in Run 35, and pinned here as it was. Two of these tests held "nothing uses the graph yet" in a form that
    Run 35 had to change: the check may now take its facts from a graph, behind a switch that is off by default, and
    the label rule and the error classes moved to rules.py, which the graph imports. Each of the two keeps everything
    it held for every other module; what it now allows is written out (RUN35_*), and tests/test_check_facts.py holds
    the counterpart: check.py imports the graph only inside two functions, and under the default setting the graph
    module is never loaded."""

    RUN35_MAY_IMPORT_THE_GRAPH = {"check.py"}       # before Run 35: nobody
    RUN31_IMPORTS = {"json", "os", "sys", "time", "pathlib", "Path",
                     ".", "behaviour", "hiding", "mypy_facts", "reader", ".extract", "extract", ".modules", "extract_modules"}
    RUN35_FROM_RULES = {".rules", "AmbiguousDrawnName", "GraphError", "SubjectNotInGraph",
                        "_BY_ITS_METHOD", "_LABEL_DOUBT", "_NARROWED", "_NEVER_A_METHOD", "_could_be"}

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
        seen = 0
        for path in sorted((ROOT / "src" / "spectracer").glob("*.py")):
            if path.name != "graph.py" and path.name not in self.RUN35_MAY_IMPORT_THE_GRAPH:
                self.assertFalse([n for n in self.imports(path) if "graph" in n.lower()], path.name)
                seen += 1
        self.assertGreaterEqual(seen, 15)       # every module of Run 31 but the check is still held to it

    def test_it_imports_the_readers_and_the_standard_library_only(self):
        self.assertEqual(self.imports(Path(module.__file__)) - {"__future__", "annotations"} - self.RUN35_FROM_RULES, self.RUN31_IMPORTS)
        self.assertEqual(self.imports(Path(module.__file__)) - {"__future__", "annotations"}, self.RUN31_IMPORTS | self.RUN35_FROM_RULES)
        # what it gained in Run 35 is one module of the tool that itself imports nothing
        self.assertEqual(self.imports(ROOT / "src" / "spectracer" / "rules.py"), {"__future__", "annotations"})

    def test_it_does_not_load_the_check(self):
        import subprocess
        import sys
        done = subprocess.run([sys.executable, "-c", "import sys, spectracer.graph as g; g.build(sys.argv[1], sources=('ast',)); "
                               "print(sorted(m for m in sys.modules if m.startswith('spectracer.')))", str(FIXTURES / "shop")],
                              capture_output=True, text=True, env={"PYTHONPATH": str(ROOT / "src")})
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertNotIn("spectracer.check", done.stdout)
        self.assertNotIn("spectracer.report", done.stdout)

    def test_the_command(self):
        import contextlib
        import io
        out = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(out):
            self.assertEqual(module.main([str(FIXTURES / "flows"), "-o", str(Path(tmp) / "g.json")]), 0)
            self.assertEqual(Graph.load(Path(tmp) / "g.json"), graph_of(FIXTURES / "flows"))
        said = json.loads(out.getvalue())
        self.assertEqual(said["size"], graph_of(FIXTURES / "flows").size())
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(module.main([]), 2)


if __name__ == "__main__":
    unittest.main()
