"""Run 31: the fact graph on real packages not written for these tests: the five development projects
(itsdangerous, cachetools, tinydb, pyparsing, tenacity), and websockets for its state diagram. They are not
kept in this repository; a project that is not fetched under .external is skipped. For each: every reader's
result comes back out of the graph unchanged, and the lists for the Lean checker rebuilt from the graph equal
the lists check.py builds today, for the diagrams in tests/fixtures/real and for diagrams made up from the
facts, with both sources of class links and under every setting that changes the lists."""
import json
import tempfile
import unittest
from pathlib import Path

from spectracer.graph import Graph

from graph_cases import FIXTURES, ROOT, all_drawn, graph_of, parsed, readers_come_back, same_lists, unknown_counts

EXTERNAL = ROOT / ".external"
PROJECTS = {
    "itsdangerous": EXTERNAL / "itsdangerous" / "src" / "itsdangerous",
    "cachetools": EXTERNAL / "cachetools" / "src" / "cachetools",
    "tinydb": EXTERNAL / "tinydb" / "tinydb",
    "pyparsing": EXTERNAL / "pyparsing" / "pyparsing",
    "tenacity": EXTERNAL / "tenacity" / "tenacity",
}
WEBSOCKETS = EXTERNAL / "survey" / "projects" / "websockets" / "websockets-17.4" / "src" / "websockets"


class RealProjects(unittest.TestCase):
    def each(self):
        for name, package in PROJECTS.items():
            if not package.exists():
                continue
            with self.subTest(project=name):
                yield name, package

    def test_all_five_are_here_or_the_test_says_which_are_not(self):
        missing = [name for name, package in PROJECTS.items() if not package.exists()]
        if missing:
            self.skipTest(f"not fetched: {', '.join(missing)}")

    def test_each_readers_result_comes_back_out_unchanged(self):
        for _, package in self.each():
            readers_come_back(self, package)

    def test_the_diagrams_kept_for_them(self):
        seen = 0
        for path in sorted((FIXTURES / "real").glob("*.mmd")):
            package = PROJECTS.get(path.name.split(".")[0], WEBSOCKETS if path.name.startswith("websockets.") else None)
            self.assertIsNotNone(package, path.name)
            if not package.exists():
                continue
            with self.subTest(diagram=path.name):
                seen += same_lists(self, package, parsed(path.read_text(encoding="utf-8")))
        if not seen:
            self.skipTest("no real project is fetched")

    def test_made_up_diagrams(self):
        for name, package in self.each():
            done = all_drawn(self, package)
            self.assertGreater(done["class"], 8, name)
            self.assertGreater(done["module"], 1, name)

    def test_nothing_unknown_is_lost(self):
        for _, package in self.each():
            self.assertEqual(graph_of(package).unknown_counts(), unknown_counts(package))

    def test_save_and_load(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name, package in self.each():
                graph = graph_of(package)
                graph.save(Path(tmp) / f"{name}.json")
                loaded = Graph.load(Path(tmp) / f"{name}.json")
                self.assertEqual(loaded, graph)
                self.assertEqual(json.dumps(loaded.class_facts("ast")), json.dumps(graph.class_facts("ast")))


if __name__ == "__main__":
    unittest.main()
