"""Run 17: the old rule, still tested. The class-diagram test classes that state outcomes are run here once
more with SPECTRACER_CANNOT_CONFIRM=coarse (any doubt in a class makes every false "uses" arrow from it
"cannot confirm"), with the default source of class links and with the extractor.

The four older tests whose values hold under the coarse rule only are pinned to it where they stand
(two in test_outcomes.ClassArrows, one in test_outcomes.DecidedInLean, one in test_mypy_facts.Unknowns).
"""
import test_check
import test_mypy_facts
import test_outcomes
import test_real
from default_source import setUpModule, tearDownModule, under_coarse      # without mypy: tests that need the default source are skipped

for _module, _names in ((test_check, ("PlantedHallucinations", "Unknowns")),
                        (test_outcomes, ("ClassArrows", "DecidedInLean", "ReportShowsThreeOutcomes")),
                        (test_real, ("Itsdangerous", "Cachetools", "Tinydb"))):
    for _name in _names:
        for _extractor in (False, True):
            _made = under_coarse(getattr(_module, _name), __name__, _extractor)
            globals()[_made.__name__] = _made
_made = under_coarse(test_mypy_facts.Unknowns, __name__)        # these ask for mypy themselves
globals()[_made.__name__] = _made
del _module, _names, _name, _extractor, _made


if __name__ == "__main__":
    import unittest
    unittest.main()
