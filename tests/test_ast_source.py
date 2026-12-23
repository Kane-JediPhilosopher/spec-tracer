"""Run 15: the old default, still tested. Every test class whose class-diagram checks now use the default
source (mypy) is run here once more with SPECTRACER_FACTS=ast, the extractor. Nothing here needs mypy.

Where a value depends on the source, the test itself holds both values and picks by the result's
"facts_source" (three places: one in test_outcomes, two in test_real).
"""
import test_check
import test_nesting
import test_outcomes
import test_plantuml
import test_real
import test_report
import test_self
from default_source import under_ast

for _module, _names in ((test_check, ("CorrectDiagram", "PlantedHallucinations", "PlantedOmissions", "Unknowns")),
                        (test_nesting, ("SameShortName",)),
                        (test_outcomes, ("ClassArrows", "DecidedInLean", "ReportShowsThreeOutcomes")),
                        (test_plantuml, ("HandWrittenEquivalents", "MechanicalEquivalents", "ToMermaid", "PyparsingPublishedDiagram")),
                        (test_real, ("Itsdangerous", "Cachetools", "Tinydb")),
                        (test_report, ("Report",)),
                        (test_self, ("SelfCheck",))):
    for _name in _names:
        _made = under_ast(getattr(_module, _name), __name__)
        globals()[_made.__name__] = _made
del _module, _names, _name, _made


if __name__ == "__main__":
    import unittest
    unittest.main()
