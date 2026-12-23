"""Spec Tracer checked by itself: the diagrams in docs/diagrams must match src/spectracer."""
import unittest
from pathlib import Path

from spectracer.check import check
from spectracer.metrics import package_metrics

from default_source import setUpModule, tearDownModule      # without mypy: tests that need the default source are skipped

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "src" / "spectracer"
DIAGRAMS = ROOT / "docs" / "diagrams"


class SelfCheck(unittest.TestCase):
    def test_every_diagram_conforms(self):
        files = sorted(DIAGRAMS.glob("spectracer.*.mmd"))
        self.assertGreaterEqual(len(files), 2)
        for path in files:
            with self.subTest(diagram=path.name):
                result = check(path.read_text(encoding="utf-8"), PACKAGE)
                self.assertTrue(result["conforms"], result)

    def test_module_diagram_is_complete(self):
        result = check((DIAGRAMS / "spectracer.modules.mmd").read_text(encoding="utf-8"), PACKAGE)
        self.assertEqual(result["coverage"]["not_drawn"], [])

    def test_no_import_cycles(self):
        self.assertEqual(package_metrics(PACKAGE)["modules"]["cycles"], [])


if __name__ == "__main__":
    unittest.main()
