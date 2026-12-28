"""Which "uses" links a doubt in a class could hide (Run 17).

Unproved Python. The Lean checker decides each arrow's outcome from the lists made here and takes
them as given: the classes where a doubt could hide any link, and the single links (A, B) that a
doubt in A could hide.

Every doubt about the "uses" links of a class A is one of three kinds:
  name     something in A whose binding could not be followed: an unresolved name or annotation, an
           import that was not found, code that was not analysed at all. It could stand for any class,
           so it could hide a link from A to anything.
  object   a call of an unknown object: f() where f is a parameter or another unknown value, or a call
           of an untyped attribute such as self.factory(). The object could be any class being
           constructed, so it too could hide a link from A to anything.
  member   a call x.m() on a value x of unknown type. It could hide a link from A to B only if B, an
           ancestor of B or a descendant of B defines a member named m: a method, a class attribute
           (any name bound in the class body), or an attribute assigned on self in a method.
A drawn arrow A to B with no fact behind it is "cannot confirm" only if some doubt in A could hide a
link to B; otherwise it is "not found".

Ancestors and descendants are those inside the package, by the inheritance facts in use. Members a
class gets from a base outside the package are not known here and do not count; that is a limit of
the rule as it was set, not an oversight. A class of the facts whose body this module cannot find in
the syntax tree (mypy lists classes written under "if" at module level) is taken to define any name.
"""
from __future__ import annotations

import ast
from pathlib import Path

from . import reader
from .extract import _class_nodes, _module_name

NAME, OBJECT, MEMBER = "name", "object", "member"
_NAMES = ("unresolved name", "unresolved annotation", "unresolved import", "used before definition")
_WHY = {NAME: "a name that could not be resolved could stand for any class",
        OBJECT: "a call of an unknown object could construct any class",
        "result": "a call whose result has no type could hand back any class",       # Run 23; could hide any link, like the two above
        "unread": "code that was not analysed could name any class"}


def kind_of(unknown: dict) -> dict:
    """The kind of doubt an entry of a facts "unknown" list is. A call that mypy could not type says
    which itself (see mypy_facts); everything else could hide anything: a name whose binding was not
    followed is "name", and code that mypy did not analyse is counted with it and labelled "unread"."""
    if "hide" in unknown:
        return {"hide": unknown["hide"], **({"member": unknown["member"]} if "member" in unknown else {})}
    return {"hide": NAME} if unknown.get("why", "unresolved name") in _NAMES else {"hide": "unread"}


def _bound(targets: list[ast.expr]) -> list[ast.expr]:
    out: list[ast.expr] = []
    for target in targets:
        if isinstance(target, (ast.Tuple, ast.List)):
            out += _bound(target.elts)
        elif isinstance(target, ast.Starred):
            out += _bound([target.value])
        else:
            out.append(target)
    return out


def _targets(stmt: ast.stmt) -> list[ast.expr]:
    if isinstance(stmt, ast.Assign):
        return _bound(stmt.targets)
    if isinstance(stmt, (ast.AnnAssign, ast.AugAssign)):
        return _bound([stmt.target])
    return []


def _members(node: ast.ClassDef) -> set[str]:
    """Names the class defines: methods, names bound in its body, attributes assigned on self."""
    names: set[str] = set()
    todo: list[ast.stmt] = list(node.body)
    while todo:
        stmt = todo.pop()
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
            names.add(stmt.name)
            first = stmt.args.posonlyargs + stmt.args.args
            if first:                       # "self", whatever it is called
                for sub in ast.walk(stmt):
                    for target in _targets(sub) if isinstance(sub, ast.stmt) else []:
                        if isinstance(target, ast.Attribute) and isinstance(target.value, ast.Name) and target.value.id == first[0].arg:
                            names.add(target.attr)
        elif isinstance(stmt, ast.ClassDef):
            names.add(stmt.name)
        elif isinstance(stmt, (ast.Import, ast.ImportFrom)):
            names |= {alias.asname or alias.name.split(".")[0] for alias in stmt.names}
        elif isinstance(stmt, (ast.If, ast.Try, ast.With, ast.For, ast.While)):
            todo += stmt.body + getattr(stmt, "orelse", []) + getattr(stmt, "finalbody", [])
            todo += [s for handler in getattr(stmt, "handlers", []) for s in handler.body]
        else:
            names |= {target.id for target in _targets(stmt) if isinstance(target, ast.Name)}
    return names


def members(root: str | Path, types: str | None = None) -> dict[str, set[str]]:
    """class id -> the names it defines, for every class the syntax tree lists (the extractor's classes).
    types (Run 27, see reader.py): "on" reads through the guarded reader and also lists the classes written
    inside functions and under an if or try; a class with two definitions defines the names of both."""
    root = Path(root).resolve()
    wide = reader.types_mode(types) == "on"
    out: dict[str, set[str]] = {}
    for path, _, tree in reader.package_files(root, wide)[0]:
        for cid, node in _class_nodes(tree, _module_name(root, path), wide, wide):
            out[cid] = _members(node) | out.get(cid, set()) if wide else _members(node)
    return out


class Split:
    """The doubts of each class, split into what they could hide.

    doubts: class -> its doubts about "uses" links, each {"doubt": text, "hide": kind, "member": m for "member"}
    classes: the classes of the code; inherits: (child, parent) between them; defined: members()"""

    def __init__(self, doubts: dict[str, list[dict]], classes: list[str], inherits: list[tuple[str, str]], defined: dict[str, set[str]]) -> None:
        self.doubts, self.classes, self.defined = doubts, classes, defined
        self.parents: dict[str, list[str]] = {}
        self.children: dict[str, list[str]] = {}
        for child, parent in inherits:
            self.parents.setdefault(child, []).append(parent)
            self.children.setdefault(parent, []).append(child)
        self._families: dict[str, list[str]] = {}
        # the classes where some doubt could hide a link to anything
        self.anything = sorted(a for a, found in doubts.items() if any(d["hide"] != MEMBER for d in found))
        # for the other classes, the single links a doubt could hide
        self.pairs = [[a, b] for a in sorted(doubts) if a not in self.anything for b in classes
                      if any(self.definers(b, d["member"]) for d in doubts[a])]

    def _reach(self, start: str, step: dict[str, list[str]]) -> list[str]:
        found: list[str] = []
        todo = list(step.get(start, []))
        while todo:
            current = todo.pop(0)
            if current not in found and current != start:
                found.append(current)
                todo += step.get(current, [])
        return found

    def family(self, cid: str) -> list[str]:
        """The class, then its ancestors, then its descendants (inside the package)."""
        if cid not in self._families:
            self._families[cid] = [cid] + self._reach(cid, self.parents) + self._reach(cid, self.children)
        return self._families[cid]

    def definers(self, cid: str, member: str) -> list[str]:
        """The classes of cid's family that define the member. A class whose body is not known counts."""
        return [c for c in self.family(cid) if c not in self.defined or member in self.defined[c]]

    def reasons(self, start: str, end: str) -> list[dict]:
        """The doubts in start that could hide a link to end, each with why it could."""
        out = []
        for d in self.doubts.get(start, []):
            if d["hide"] != MEMBER:
                out.append({"doubt": d["doubt"], "could_hide": "any link", "why": _WHY[d["hide"]]})
                continue
            by = self.definers(end, d["member"])
            if by:
                known = [c for c in by if c in self.defined]
                what = (f"{known[0]} defines a member named {d['member']!r}" if known
                        else f"the body of {by[0]} could not be read, so it may define {d['member']!r}")
                more = f" (as do {len(by) - 1} more of the class, its ancestors and its descendants)" if len(by) > 1 else ""
                out.append({"doubt": d["doubt"], "could_hide": "this link", "member": d["member"], "defined_by": by,
                            "why": f"a call of {d['member']!r} on a value of unknown type, and {what}{more}"})
        return out
