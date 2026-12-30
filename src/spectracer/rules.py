"""What the check (check.py) and the fact graph (graph.py) both need, kept in one place (Run 35).

Before Run 35 the label rule below was written twice, once in each module, and each module had its own error
classes for the same two refusals. This module is their one home. It imports nothing of the tool, so both
modules can import it and neither has to import the other. Every old name can still be imported from where it
was: check.AmbiguousName, check.SubjectNotFound, check._could_be, graph.GraphError, graph.AmbiguousDrawnName,
graph.SubjectNotInGraph, graph._could_be are these very objects.

The error classes. The check's two are as they were. The graph's two are now also the check's: a drawn name
that matches several ids is an AmbiguousName whoever finds it, and a state diagram whose subject is not one
state field is a SubjectNotFound. Each graph class is still a GraphError, as before, so nothing that caught one
by its old name stops catching it.

    ValueError
      AmbiguousName                     a drawn name matches several ids of the code
      SubjectNotFound                   a state diagram's subject is not one state field of the code
      GraphError                        the graph cannot give what was asked
        AmbiguousDrawnName              (GraphError, AmbiguousName)
        SubjectNotInGraph               (GraphError, SubjectNotFound)
        GraphDoesNotFit                 a graph handed to the check was built under other settings (new in Run 35)
        GraphNotGiven                   check.py was asked to take its facts from a graph and none was handed in (Run 37)

Run 37: three small helpers that were written in both modules are here too: _binder (a drawn name to one id of the
code), _unique and _unique_text (each item once, in order). check._binder, graph._binder and the other four old names
are these very functions. _binder raises AmbiguousName, as the check's always did; the graph's cut functions, which
now go through the check's code, give that error their own name for it (AmbiguousDrawnName), as before.
"""
from __future__ import annotations

# Run 21: how an "unknown" entry of a state machine bears on a method label, by its kind (see the notes of check.py).
_BY_ITS_METHOD = ("write", "setattr", "nested-write", "recursion", "property-write",
                  "setter-not-read", "setattr-override", "argument-switched")      # the last three: Run 25
_NEVER_A_METHOD = ("initial", "enum-member")
_NARROWED = ("subclass-write", "outside-write")        # Run 30: the kinds the "narrow" rule reads the written state of
_LABEL_DOUBT = ("narrow", "any")


class AmbiguousName(ValueError):
    pass


class SubjectNotFound(ValueError):
    pass


class GraphError(ValueError):
    """The graph cannot give what was asked: a reader's result would not come back out of it unchanged, a cut
    was asked of a graph built without the facts it needs, or a state diagram names no one state field."""


class AmbiguousDrawnName(GraphError, AmbiguousName):
    """A drawn name matches several ids of the code (as check.AmbiguousName, which it also is since Run 35)."""


class SubjectNotInGraph(GraphError, SubjectNotFound):
    """A state diagram's subject is not one state field of the code (as check.SubjectNotFound, which it also is
    since Run 35)."""


class GraphDoesNotFit(GraphError):
    """A graph handed to the check was built under other settings than the check runs under, or for another package."""


class GraphNotGiven(GraphError):
    """Run 37: spectracer.check.check was asked for check_facts="graph" with no graph handed in. check.py does not import
    the graph module and cannot build one; spectracer.graphcheck.check does. needs: what a fitting graph must be built
    under, as the check resolved it (see check._given)."""

    def __init__(self, message: str, needs: dict | None = None) -> None:
        super().__init__(message)
        self.needs = dict(needs or {})


def _could_be(label: str, unknown: list[dict], to: str | None = None, own: dict | None = None) -> list[dict]:
    """The "unknown" entries of a state machine that could be the method named by a label making a
    transition (Run 21). An entry met while following one method counts only for that method; an entry
    for a write the analysis did not follow counts for any; "initial" and "enum-member" never count.
    own (Run 30, the "narrow" rule; None for the rule as it was): the machine's "own_writes". A subclass write or
    an outside write known to leave the field in state X then counts for a label on a transition to the state
    "to" only if X is that state, or the code of the method (of every method, when the label names none that was
    read) may write that state or something that is not read. See the notes of check.py."""
    out = []
    for u in unknown:
        if u["kind"] in _NEVER_A_METHOD or (u["kind"] in _BY_ITS_METHOD and u["method"] != label):
            continue
        if own is not None and u["kind"] in _NARROWED and "writes" in u and u["writes"] != to:
            reach = [own[label]] if label in own else list(own.values())
            if not any(code["any"] or to in code["states"] for code in reach):
                continue
        out.append(u)
    return out


def _binder(kind: str, ids: list[str], notation: str = "mermaid"):
    """Bind a name as written to one id in the code: the id itself, or the one id that ends with it."""
    def bind(name: str) -> str:
        if name in ids:
            return name
        found = [i for i in ids if i.endswith("." + name)]
        if len(found) > 1:
            short = name.split(".")[-1]
            example = (f'class "{found[0]}" as {short}' if notation == "plantuml"
                       else f'{"class " if kind == "class" else ""}{short}["{found[0]}"]')
            raise AmbiguousName(f"diagram {kind} {name!r} matches several in the code: {', '.join(found)}. "
                                f'Name it in full, for example: {example}')
        return found[0] if found else name   # an unbound name is left as written and will be reported
    return bind


def _unique(edges) -> list[list[str]]:
    """Each link once, in the order drawn (two drawn names can stand for one element)."""
    out: list[list[str]] = []
    for edge in edges:
        if list(edge) not in out:
            out.append(list(edge))
    return out


def _unique_text(items) -> list[str]:
    out: list[str] = []
    for item in items:
        if item not in out:
            out.append(item)
    return out
