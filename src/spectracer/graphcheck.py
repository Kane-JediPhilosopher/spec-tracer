"""The check, with a fact graph built for it when the setting asks for one (Run 37).

check.py takes its facts from the readers ("direct") or from a fact graph that is handed to it ("graph"); it does not
import the graph module, so that graph.py can import check.py (its cut functions get the lists for the Lean checker
from the check's own code) without a circle of imports. This module is the one place that imports both. It offers:

  check(...)      the same arguments as spectracer.check.check, the same results and the same refusals.
                  Under "direct" it is that function, called with what it was given.
                  Under "graph" with no graph handed in, it builds a graph that fits the check and calls the checker
                  with it. Under "graph" with a graph handed in, it first tests that the graph fits (GraphDoesNotFit
                  when it does not) and then calls the checker with it. The test is the checker's own (check._fits):
                  the checker makes it again for whatever graph it is handed, here or directly.
  graph_for(...)  a graph of a package built under the settings a check of one kind of diagram would run under
                  (in check.py from Run 35 to Run 37; it cannot be imported from there any more).
  main            the check command: python -m spectracer.graphcheck <diagram> <package-directory>, as
                  python -m spectracer.check, and working under both settings.

How check learns what the graph must fit: it asks the checker first with no graph. The checker goes as far as the
place where it would take the graph, having resolved every switch and refused whatever it refuses before that place (a
text that is no diagram, a bad setting, a state diagram with no subject), and stops with a GraphNotGiven that carries
what it needs: the kind of diagram, the Run 27 switch, whether mypy's class links are needed, the safety net and the
label rule. That is the place where the graph was built or tested before Run 37, so the order of refusals is what it
was. Then the graph is built or tested here, and the checker is called again with it. The diagram is read twice;
nothing of the package is read by the first call.

The graph module is imported inside the two functions that need it (to build), so that under "direct" it is never loaded.
The report command, the harness and the demo call this module's check.
"""
from __future__ import annotations

from pathlib import Path

from . import check as checker
from . import reader
from .check import GraphDoesNotFit, GraphError, GraphNotGiven, facts_mode       # noqa: F401
from .mypy_facts import MypyUnavailable


def graph_for(package_dir: str | Path, kind: str, facts: str | None = None, cross_check: bool | None = None,
              state_cannot_confirm: str | None = None, state_safety_net: str | None = None, state_types: str | None = None,
              state_label_doubt: str | None = None):
    """Run 35: a fact graph of the package, built under the settings a check of a diagram of this kind ("class",
    "module" or "state") would run under, so that check(..., graph=it) accepts it. The arguments are those of check and
    resolve as they do there. Only what such a check needs is read by mypy: class links for a class diagram whose
    source is mypy (or with the cross-check); for the other kinds the graph is built with our own reader's class links
    alone. Everything else is read whatever the kind, as graph.build does."""
    from .graph import build                # only here: under check_facts="direct" the graph module is never loaded
    if kind not in ("class", "module", "state"):
        raise ValueError(f"kind must be 'class', 'module' or 'state', not {kind!r}")
    types = reader.types_mode(state_types)
    net = label_doubt = None                # for a class or module diagram: as the environment says, as build resolves them
    sources: tuple = ("ast",)
    if kind == "class":
        _, source, cross_check, _, _, _ = checker._class_settings(None, facts, cross_check, None, None)
        if source == "mypy" or cross_check:
            sources = ("ast", "mypy")
    elif kind == "state":
        rule, net = checker._state_settings(state_cannot_confirm, state_safety_net)
        label_doubt = checker._label_setting(rule, state_label_doubt)
    return build(package_dir, types=types, safety_net=net, sources=sources, label_doubt=label_doubt)


def _fitting(graph, package_dir: str | Path, types: str, mypy: bool = False, net: str | None = None, label_doubt: str | None = None):
    """The graph a check under check_facts="graph" takes its facts from: the one handed in, after checking that it
    fits this check (check._fits, the same test the checker makes itself), or a new one. mypy: the check needs mypy's
    class links. net, label_doubt: for a state diagram."""
    if graph is None:
        from .graph import build            # only here: under check_facts="direct" the graph module is never loaded
        return build(package_dir, types=types, safety_net=net, sources=("ast", "mypy") if mypy else ("ast",), label_doubt=label_doubt)
    return checker._fits(graph, package_dir, types, mypy, net, label_doubt)       # the one writing of the test, in check.py


def check(diagram_text: str, package_dir: str | Path, uses: str | None = None,
          facts: str | None = None, cross_check: bool | None = None, record: str | None = None,
          notations: str | None = None, cannot_confirm: str | None = None,
          state_cannot_confirm: str | None = None, state_safety_net: str | None = None,
          state_types: str | None = None, state_label_doubt: str | None = None, complete: str | None = None,
          check_facts: str | None = None, graph=None) -> dict:
    """spectracer.check.check, with the graph seen to: see the module notes, and that function for every argument."""
    settings = dict(uses=uses, facts=facts, cross_check=cross_check, record=record, notations=notations, cannot_confirm=cannot_confirm,
                    state_cannot_confirm=state_cannot_confirm, state_safety_net=state_safety_net, state_types=state_types,
                    state_label_doubt=state_label_doubt, complete=complete)
    if facts_mode(check_facts, graph) == "direct":
        return checker.check(diagram_text, package_dir, check_facts=check_facts, graph=graph, **settings)
    try:                                    # asked with no graph, the checker says what the graph must fit, or refuses as it would have
        checker.check(diagram_text, package_dir, check_facts="graph", graph=None, **settings)
    except GraphNotGiven as asked:
        needs = dict(asked.needs)
    else:
        raise RuntimeError("the checker gave a result under check_facts='graph' with no graph handed in")
    class_links = needs.pop("class_links", None)
    needs.pop("kind")
    try:
        fitted = _fitting(graph, package_dir, **needs)
    except MypyUnavailable as error:        # as the checker words it when a class diagram needs mypy and mypy cannot be used
        if class_links is None:
            raise
        raise checker._mypy_needed(error, *class_links) from error
    return checker.check(diagram_text, package_dir, check_facts="graph", graph=fitted, **settings)


def main(argv: list[str] | None = None) -> int:
    return checker.main(argv, run=check, command="spectracer.graphcheck")


if __name__ == "__main__":
    raise SystemExit(main())
