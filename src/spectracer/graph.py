"""The fact graph: one store of what the readers of a package produce (Run 31, first half).

Nothing uses this module yet. The check, the report and every other module work as before; no module
imports this one. It is built beside them so that, later, the check, the look-ahead, the pre-flight pass
and the reports can all ask one thing, and so that the two sides of the tool (class links, state fields)
can no longer disagree unseen about which classes exist.

build(package) calls the public functions of the existing readers, once each, and puts every record they
give into one graph. Nothing is read from the package here and nothing is worked out again: a line of the
graph is one record of one reader. The readers, by the name the graph gives them:
  "extract"         spectracer.extract.extract            classes, inherits, uses, unknown (our own parser)
  "mypy"            spectracer.mypy_facts.mypy_facts      the same four lists, read by mypy
  "modules"         spectracer.modules.extract_modules    modules, imports, functions, calls, what was not resolved
  "hiding"          spectracer.hiding.members             the names each class defines
  "effects"         spectracer.behaviour.effects          per method: the fields of self it reads and writes
  "state_machines"  spectracer.behaviour.state_machines   state fields, states, transitions, unknown, unvouched

THE SCHEMA (version 1). A graph is five things: root, settings, readers, points, lines.

  root      the name of the package's folder
  settings  the switches the graph was built under: "types", "safety_net" and "label_doubt" (Run 30) as resolved, "sources" (which of
            "ast" and "mypy" were read), "start" (the start marker of state machines), and "environment" (the
            SPECTRACER_* variables that were set, since the readers obey them)
  readers   reader -> what it gave that is not a list of records (mypy's "source" and "notes", the count of
            call sites, the package name each reader reported)

  points    id -> {"kind", "name", "seen_by"}. The id is kind + ":" + name, so that a module and a class of
            one dotted name stay two points. "seen_by" lists the readers that have a line touching the point.
              package    the package itself
              module     a .py file, by dotted name
              class      by the tool's id (module.Outer.Inner, module.function.<locals>.Name)
              function   a module-level function or a method, by id
              attribute  Class.name: a field of self, a name bound in a class body, a state field
              state      Class.field=STATE; each state field also has the start marker as a state, named
                         settings["start"] (its "contains" line says data["start"]); it is not a state of the code
              outside    something outside the package: a base class, an imported top-level name
            A point holds no facts. Every fact is on a line, with the reader that gave it.

  lines     an ordered list of {"kind", "from", "to", "reader", "file", "line", "standing", "about", "data"}.
            "from" and "to" are point ids. "file" and "line" are the place, None where the reader gives none.
            "data" holds the other fields of the reader's record, unchanged. Lines keep the order the reader
            gave its records in. Two readers that say the same thing give two lines; neither is dropped.
              contains       a container to what is written in it: package to module, module (or class, or
                             function) to class, class or module to function, class to a member it defines,
                             class to state field, state field to state
              inherits       class to base (a class point, or an outside point when the base is not in the package)
              uses           class to class; data["via"] says how ("annotation", "reference", "result")
              imports        module to module, or to an outside point
              calls          function to function or class; from "effects", method to a field of self whose
                             value it calls a method of (data["member"])
              reads, writes  method to a field of self (from "effects"; the place of each read is not given)
              changes-state  state to state, data["method"] the method that makes it and data["by"] the
                             function point of that method where the modules reader lists one. A line from the
                             start marker is an initial state (data["initial"]).
              unknown        something a reader could not read, kept as a line of its own: "from" is where
                             (class, function, module, state field, or the package for a file nobody could
                             read), "to" is None because nobody knows, "about" is the kind of line that may be
                             missing there ("inherits", "uses", "calls", "imports", "changes-state", "file"),
                             and data holds the reader's reason and text.
            standing: how far the line can be trusted. It is set from the reader alone and never raised.
              "read"       our own code read it from the syntax tree
              "unproved"   it rests on mypy's reading (every line of the "mypy" reader)
              "unvouched"  a state change the state reader listed as one it cannot vouch for (Run 25);
                           data["unvouched"] is the reason kind
              "unknown"    every line of kind "unknown"
            There is no standing "confirmed": only the Lean checker confirms, and it is not asked here.
            Beside the lines, a state field's "contains" line carries in data what the reader said of the
            machine as a whole, among it "set_aside": outside writes left out because mypy typed the object
            as another class. Those rest on mypy and say so themselves ("read_by").

What can be asked of a graph (methods of Graph):
  lines(kind, standing, reader, about)   all lines of one kind, one standing, one reader
  attached(point)                        a point, everything written inside it, and every line touching those
  path(a, b)                             the shortest chain of lines from one point to another
  unknown_counts(), size(), sides()      counts; and the class lists of the link side against the state side
  save(path) / load(path)                a JSON file; a loaded graph equals the one saved

The cuts rebuild, from the graph alone, what the check uses today:
  class_facts(source), module_facts(), machines(), members(), effects()
      each reader's result as that reader gave it (build() checks this before it returns the graph)
  cut_class(diagram, ...), cut_module(diagram), cut_state(diagram, ...)
      the three lists (diagram, code, uncertain) that check.py sends to the Lean checker for a diagram.
      They repeat the encoding written in check.py as of Run 29 (commit d48d244); tests/test_graph.py holds
      the two equal. A diagram is the object the diagram parsers give; it is only read.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

SCHEMA = 1
READ, UNPROVED, UNVOUCHED, UNKNOWN = "read", "unproved", "unvouched", "unknown"
STANDINGS = (READ, UNPROVED, UNVOUCHED, UNKNOWN)
POINT_KINDS = ("package", "module", "class", "function", "attribute", "state", "outside")
LINE_KINDS = ("contains", "inherits", "uses", "imports", "calls", "reads", "writes", "changes-state", "unknown")
READERS = ("modules", "extract", "mypy", "hiding", "effects", "state_machines")
_SWITCHES = ("SPECTRACER_STATE_TYPES", "SPECTRACER_STATE_SAFETY_NET", "SPECTRACER_STATE_VALUES", "SPECTRACER_STATE_ENUMS",
             "SPECTRACER_STATE_PROPERTIES", "SPECTRACER_SCOPE_CHECK", "SPECTRACER_CALL_RESULTS",
             "SPECTRACER_STATE_LABEL_DOUBT", "SPECTRACER_SUPER_CALLS", "SPECTRACER_SCOPE_FIXES")
_ORDER = "_order"       # in a line's data: the key order of the reader's record, kept only where it is not the usual one

# The usual key order of each reader's records.
_CLASS = ("id", "name", "file", "line")
_INHERITS = ("from", "to", "internal", "file", "line")
_USES = ("from", "to", "via", "file", "line")
_LINK_UNKNOWN = ("from", "kind", "text", "file", "line")
_MODULE = ("id", "file", "lines")
_EDGE = ("from", "to", "file", "line")
_FUNCTION = ("id", "module", "class", "name", "file", "line")
_UNRESOLVED = ("from", "text", "file", "line")
_STATE_UNKNOWN = ("kind", "method", "text", "file", "line")
_SKIPPED = ("file", "line", "reason")
_MACHINE = ("class", "file", "line", "states", "initial", "transitions", "unknown", "unvouched")

# Run 21, as in check.py: how an "unknown" entry of a state machine bears on a method label, by its kind.
_BY_ITS_METHOD = ("write", "setattr", "nested-write", "recursion", "property-write",
                  "setter-not-read", "setattr-override", "argument-switched")
_NEVER_A_METHOD = ("initial", "enum-member")
_NARROWED = ("subclass-write", "outside-write")        # Run 30, as in check.py: the kinds the "narrow" rule reads the written state of
_LABEL_DOUBT = ("narrow", "any")


class GraphError(ValueError):
    """The graph cannot give what was asked: a reader's result would not come back out of it unchanged, a cut
    was asked of a graph built without the facts it needs, or a state diagram names no one state field."""


class AmbiguousDrawnName(GraphError):
    """A drawn name matches several ids of the code (as check.AmbiguousName)."""


class SubjectNotInGraph(GraphError):
    """A state diagram's subject is not one state field of the code (as check.SubjectNotFound)."""


def pid(kind: str, name: str) -> str:
    """The id of a point."""
    return f"{kind}:{name}"


def _name(point_id: str) -> str:
    return point_id.partition(":")[2]


def _plain(value):
    """A reader's result as plain JSON values (a str subclass becomes a str, a tuple a list)."""
    return json.loads(json.dumps(value))


def _data(record: dict, lifted: tuple, usual: tuple) -> dict:
    """The fields of a record that go into a line's data: all but the lifted ones. The record's key order is
    kept beside them when it is not the usual order for its kind, so that the record comes back exactly."""
    data = {k: v for k, v in record.items() if k not in lifted}
    expected = [k for k in usual if k in record] + [k for k in record if k not in usual]
    if expected != list(record) or any(k not in record for k in lifted):
        data[_ORDER] = list(record)
    return data


def _record(data: dict, usual: tuple, **lifted) -> dict:
    """A reader's record, back from a line: the lifted fields and the data, in the record's own key order."""
    order = data.get(_ORDER) or [k for k in usual if k in lifted or k in data] + [k for k in data if k not in usual]
    return {k: lifted[k] if k in lifted else data[k] for k in order}


class Graph:
    """Points and lines; see the module notes for the schema."""

    def __init__(self, root: str = "", settings: dict | None = None) -> None:
        self.root = root
        self.settings: dict = settings or {}
        self.readers: dict[str, dict] = {}
        self.points: dict[str, dict] = {}
        self.lines_list: list[dict] = []
        self.timings: dict[str, float] = {}     # seconds per reader at build; not part of the graph, not saved
        self._by: dict | None = None

    # ---- building ----

    def add_point(self, point_id: str, reader: str | None = None) -> str:
        kind, _, name = point_id.partition(":")
        if kind not in POINT_KINDS:
            raise GraphError(f"no such kind of point: {kind!r}")
        point = self.points.setdefault(point_id, {"kind": kind, "name": name, "seen_by": []})
        if reader and reader not in point["seen_by"]:
            point["seen_by"].append(reader)
        return point_id

    def add_line(self, kind: str, start: str, end: str | None, reader: str, standing: str, file: str | None = None,
                 line: int | None = None, data: dict | None = None, about: str | None = None) -> dict:
        if kind not in LINE_KINDS or standing not in STANDINGS or reader not in READERS:
            raise GraphError(f"not in the schema: {(kind, standing, reader)!r}")
        if (kind == "unknown") != (standing == UNKNOWN) or (kind == "unknown") != (end is None) or (kind == "unknown") != (about is not None):
            raise GraphError("a line of kind 'unknown' has standing 'unknown', no end and an 'about'; no other line has any of the three")
        if reader == "mypy" and standing == READ:
            raise GraphError("a line that rests on mypy cannot have the standing 'read'")
        self.add_point(start, reader)
        if end is not None:
            self.add_point(end, reader)
        entry = {"kind": kind, "from": start, "to": end, "reader": reader, "file": file, "line": line,
                 "standing": standing, "about": about, "data": data or {}}
        self.lines_list.append(entry)
        self._by = None
        return entry

    def _container(self, name: str, classes: set) -> str:
        """The point a class is written in: the nearest class, function or module its id starts with."""
        parts = name.split(".")
        for n in range(len(parts) - 1, 0, -1):
            head = ".".join(parts[:n])
            if head in classes:
                return pid("class", head)
            for kind in ("function", "module"):
                if pid(kind, head) in self.points:
                    return pid(kind, head)
        return pid("package", self.root)

    # ---- the graph as a value ----

    def to_dict(self) -> dict:
        return {"schema": SCHEMA, "root": self.root, "settings": self.settings, "readers": self.readers,
                "points": self.points, "lines": self.lines_list}

    @classmethod
    def from_dict(cls, value: dict) -> "Graph":
        if value.get("schema") != SCHEMA:
            raise GraphError(f"not a fact graph of schema {SCHEMA}")
        graph = cls(value["root"], value["settings"])
        graph.readers, graph.points, graph.lines_list = value["readers"], value["points"], value["lines"]
        return graph

    def __eq__(self, other) -> bool:
        return isinstance(other, Graph) and self.to_dict() == other.to_dict()

    __hash__ = None

    def save(self, path: str | Path) -> None:
        """Write the graph as JSON: one point and one line of the graph per line of the file."""
        d = self.to_dict()
        row = lambda value: json.dumps(value, ensure_ascii=False)
        head = ",\n".join(f" {json.dumps(k)}: {row(d[k])}" for k in ("schema", "root", "settings", "readers"))
        points = ",\n".join(f"  {json.dumps(k)}: {row(v)}" for k, v in d["points"].items())
        lines = ",\n".join("  " + row(entry) for entry in d["lines"])
        Path(path).write_text("{\n" + head + ',\n "points": {\n' + points + '\n },\n "lines": [\n' + lines + "\n ]\n}\n", encoding="utf-8")

    @classmethod
    def load(cls, path: str | Path) -> "Graph":
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))

    # ---- queries ----

    def _index(self) -> dict:
        if self._by is None:
            by: dict = {"reader": {}, "from": {}, "to": {}}
            for entry in self.lines_list:
                by["reader"].setdefault((entry["reader"], entry["kind"]), []).append(entry)
                by["from"].setdefault(entry["from"], []).append(entry)
                if entry["to"] is not None:
                    by["to"].setdefault(entry["to"], []).append(entry)
            self._by = by
        return self._by

    def _of(self, reader: str, kind: str) -> list[dict]:
        return self._index()["reader"].get((reader, kind), [])

    def lines(self, kind: str | None = None, standing: str | None = None, reader: str | None = None, about: str | None = None) -> list[dict]:
        """All lines of one kind, one standing, one reader (and, for unknown lines, about one kind of line); in order."""
        return [e for e in self.lines_list if (kind is None or e["kind"] == kind) and (standing is None or e["standing"] == standing)
                and (reader is None or e["reader"] == reader) and (about is None or e["about"] == about)]

    def points_of(self, kind: str) -> list[str]:
        return [point_id for point_id, point in self.points.items() if point["kind"] == kind]

    def find(self, name: str, kind: str | None = None) -> list[str]:
        """The points with this name, or whose dotted name ends with it."""
        return [point_id for point_id, point in self.points.items() if (kind is None or point["kind"] == kind)
                and (point["name"] == name or point["name"].endswith("." + name))]

    def inside(self, point_id: str) -> list[str]:
        """The point, then every point written inside it (by the "contains" lines), at any depth."""
        found, todo = [point_id], [point_id]
        starts = self._index()["from"]
        while todo:
            for entry in starts.get(todo.pop(0), []):
                if entry["kind"] == "contains" and entry["to"] not in found:
                    found.append(entry["to"])
                    todo.append(entry["to"])
        return found

    def attached(self, point_id: str) -> dict:
        """Everything attached to one point (a class, say): the point, the points written inside it (its
        methods, fields and states), and every line that starts or ends at one of them, unknown lines included."""
        if point_id not in self.points:
            raise GraphError(f"no such point: {point_id!r}")
        points = self.inside(point_id)
        mine = set(points)
        return {"points": points, "lines": [e for e in self.lines_list if e["from"] in mine or e["to"] in mine]}

    def path(self, start: str, end: str, kinds: tuple | None = None, either_way: bool = False) -> list[dict] | None:
        """The shortest chain of lines from one point to another, following lines the way they point (or either
        way). kinds: the kinds of line to follow, all by default. None when there is no path; [] from a point to itself.
        Unknown lines end nowhere and are never part of a path."""
        for point_id in (start, end):
            if point_id not in self.points:
                raise GraphError(f"no such point: {point_id!r}")
        index = self._index()
        came: dict[str, tuple] = {start: (None, None)}
        todo = [start]
        while todo and end not in came:
            here = todo.pop(0)
            steps = [(e, e["to"]) for e in index["from"].get(here, []) if e["to"] is not None]
            if either_way:
                steps += [(e, e["from"]) for e in index["to"].get(here, [])]
            for entry, there in steps:
                if there not in came and (kinds is None or entry["kind"] in kinds):
                    came[there] = (here, entry)
                    todo.append(there)
        if end not in came:
            return None
        chain = []
        while came[end][1] is not None:
            chain.insert(0, came[end][1])
            end = came[end][0]
        return chain

    def unknown_counts(self) -> dict[str, dict[str, int]]:
        """How many unknown lines each reader has, by what they are about."""
        out: dict[str, dict[str, int]] = {}
        for entry in self.lines(kind="unknown"):
            per = out.setdefault(entry["reader"], {})
            per[entry["about"]] = per.get(entry["about"], 0) + 1
        return out

    def size(self) -> dict:
        """Points by kind, lines by kind, lines by standing."""
        count = lambda items, key, kinds: {k: n for k in kinds for n in [sum(1 for i in items if i[key] == k)] if n}
        return {"points": len(self.points), "lines": len(self.lines_list),
                "points_by_kind": count(self.points.values(), "kind", POINT_KINDS),
                "lines_by_kind": count(self.lines_list, "kind", LINE_KINDS),
                "lines_by_standing": count(self.lines_list, "standing", STANDINGS),
                "lines_by_reader": count(self.lines_list, "reader", READERS)}

    def classes_listed_by(self, reader: str) -> list[str]:
        """The ids of the classes a reader lists, in its order (by its "contains" lines that end at a class)."""
        out: list[str] = []
        for entry in self._of(reader, "contains"):
            if entry["to"].startswith("class:") and _name(entry["to"]) not in out and not (reader == "hiding" and entry["data"]):
                out.append(_name(entry["to"]))
        return out

    def sides(self) -> dict:
        """The link side against the state side: which classes each has that the other lacks.
        The link side is the list of classes the check uses for class diagrams, one list per source ("extract" for
        facts="ast", "mypy" for the default). The state side is the list of classes the state reader loads
        (behaviour.effects lists exactly those; state_machines looks for state fields in the same list).
        Also listed: the state fields whose class, or whose Enum, a link source does not have, since a diagram of
        such a field speaks of a class the other side cannot see."""
        state = self.classes_listed_by("effects")
        where = {_name(e["to"]): f'{e["file"]}:{e["line"]}' for reader in ("mypy", "extract", "effects")
                 for e in self._of(reader, "contains") if e["to"].startswith("class:")}
        out: dict = {"state_side": {"reader": "effects", "classes": len(state)}, "link_side": {}}
        fields = [(e, _name(e["from"])) for e in self._of("state_machines", "contains") if e["to"].startswith("attribute:")]
        for reader in ("extract", "mypy"):
            if reader not in self.readers:
                continue
            link = self.classes_listed_by(reader)
            listed = lambda ids: [{"class": c, "at": where.get(c)} for c in sorted(ids)]
            out["link_side"][reader] = {
                "classes": len(link),
                "only_link_side": listed(set(link) - set(state)),
                "only_state_side": listed(set(state) - set(link)),
                "state_fields_of_classes_it_lacks": [f'{cid}.{e["data"]["field"]}' for e, cid in fields if cid not in link],
                "state_fields_whose_enum_it_lacks": [f'{cid}.{e["data"]["field"]} ({e["data"]["enum"]})' for e, cid in fields
                                                     if "." in (e["data"].get("enum") or "") and e["data"]["enum"] not in link],
            }
        if len(out["link_side"]) == 2:
            a, b = (set(self.classes_listed_by(r)) for r in ("extract", "mypy"))
            out["between_link_sources"] = {"only_extract": sorted(a - b), "only_mypy": sorted(b - a)}
        out["agree"] = all(not side[key] for side in out["link_side"].values() for key in ("only_link_side", "only_state_side"))
        return out

    # ---- each reader's result, back out of the graph ----

    def _need(self, reader: str) -> dict:
        if reader not in self.readers:
            raise GraphError(f"this graph was built without the reader {reader!r}")
        return self.readers[reader]

    def _skipped(self, reader: str) -> list[dict]:
        return [_record(e["data"], _SKIPPED, file=e["file"], line=e["line"]) for e in self._of(reader, "unknown") if e["about"] == "file"]

    def class_facts(self, source: str = "mypy") -> dict:
        """The class links of one source ("mypy" or "ast"), as mypy_facts() or extract() gave them."""
        if source not in ("ast", "mypy"):
            raise GraphError(f"source must be 'ast' or 'mypy', not {source!r}")
        reader = "extract" if source == "ast" else "mypy"
        about = self._need(reader)
        out = {
            "root": about["root"],
            "classes": [_record(e["data"], _CLASS, id=_name(e["to"]), file=e["file"], line=e["line"])
                        for e in self._of(reader, "contains") if e["to"].startswith("class:")],
            "inherits": [_record(e["data"], _INHERITS, **{"from": _name(e["from"]), "to": _name(e["to"]), "file": e["file"], "line": e["line"]})
                         for e in self._of(reader, "inherits")],
            "uses": [_record(e["data"], _USES, **{"from": _name(e["from"]), "to": _name(e["to"]), "file": e["file"], "line": e["line"]})
                     for e in self._of(reader, "uses")],
            "unknown": [_record(e["data"], _LINK_UNKNOWN, **{"from": _name(e["from"]), "kind": e["about"], "file": e["file"], "line": e["line"]})
                        for e in self._of(reader, "unknown") if e["about"] != "file"],
        }
        if reader == "mypy":
            out["source"], out["notes"] = about["source"], about["notes"]
        elif self._skipped(reader):
            out["skipped_files"] = self._skipped(reader)
        return out

    def module_facts(self) -> dict:
        """Modules, imports, functions and calls, as extract_modules() gave them."""
        about = self._need("modules")
        ends = lambda e: {"from": _name(e["from"]), "to": _name(e["to"]), "file": e["file"], "line": e["line"]}
        unknown = self._of("modules", "unknown")
        out = {
            "root": about["root"],
            "modules": [_record(e["data"], _MODULE, id=_name(e["to"]), file=e["file"]) for e in self._of("modules", "contains") if e["to"].startswith("module:")],
            "imports": [_record(e["data"], _EDGE, **ends(e)) for e in self._of("modules", "imports") if e["to"].startswith("module:")],
            "external_imports": [_record(e["data"], _EDGE, **ends(e)) for e in self._of("modules", "imports") if e["to"].startswith("outside:")],
            "functions": [_record(e["data"], _FUNCTION, id=_name(e["to"]), file=e["file"], line=e["line"])
                          for e in self._of("modules", "contains") if e["to"].startswith("function:")],
            "calls": [_record(e["data"], _EDGE, **ends(e)) for e in self._of("modules", "calls")],
            "unresolved_calls": [_record(e["data"], _UNRESOLVED, **{"from": _name(e["from"]), "file": e["file"], "line": e["line"]})
                                 for e in unknown if e["about"] == "calls"],
            "call_sites": about["call_sites"],
            "dynamic_imports": [_record(e["data"], _UNRESOLVED, **{"from": _name(e["from"]), "file": e["file"], "line": e["line"]})
                                for e in unknown if e["about"] == "imports"],
        }
        if self._skipped("modules"):
            out["skipped_files"] = self._skipped("modules")
        return out

    def members(self) -> dict[str, set[str]]:
        """class id -> the names it defines, as hiding.members() gave them."""
        self._need("hiding")
        out: dict[str, set[str]] = {}
        for e in self._of("hiding", "contains"):
            if e["data"]:
                out[_name(e["from"])].add(e["data"]["name"])
            else:
                out.setdefault(_name(e["to"]), set())
        return out

    def effects(self) -> dict:
        """Per class and method, the fields of self read and written, as behaviour.effects() gave them."""
        self._need("effects")
        out: dict[str, dict] = {}
        methods: dict[str, dict] = {}
        key = {"reads": "reads", "writes": "writes", "calls": "calls_on_fields"}
        for e in self._index()["reader"].get(("effects", "contains"), []):
            if e["to"].startswith("class:"):
                out[_name(e["to"])] = {"file": e["file"], "line": e["line"], "methods": {}}
            else:
                methods[e["to"]] = out[_name(e["from"])]["methods"][e["data"]["name"]] = {"line": e["line"], "reads": [], "writes": [], "calls_on_fields": []}
        for e in self.lines_list:
            if e["reader"] == "effects" and e["kind"] in key:
                methods[e["from"]][key[e["kind"]]].append(e["data"]["text"] if e["kind"] == "calls" else e["data"]["name"])
        return out

    def machines(self) -> list[dict]:
        """The state machines, as behaviour.state_machines() gave them."""
        self._need("state_machines")
        start_marker = self.settings["start"]
        index = self._index()
        out = []
        for field_line in self._of("state_machines", "contains"):
            if not field_line["to"].startswith("attribute:"):
                continue
            mine = [e for e in index["from"].get(field_line["to"], []) if e["reader"] == "state_machines"]
            states = {e["to"]: e["data"]["name"] for e in mine if e["kind"] == "contains"}       # the start marker among them
            changes = [e for state in states
                       for e in index["from"].get(state, []) if e["reader"] == "state_machines" and e["kind"] == "changes-state"]
            changes.sort(key=lambda e: e["data"]["n"])
            state_of = lambda point_id: states[point_id]
            data = field_line["data"]
            parts = {
                "class": _name(field_line["from"]), "file": field_line["file"], "line": field_line["line"],
                "states": [e["data"]["name"] for e in mine if e["kind"] == "contains" and not e["data"].get("start")],
                "initial": [state_of(e["to"]) for e in changes if e["data"].get("initial")],
                "transitions": [{"from": state_of(e["from"]), "to": state_of(e["to"]), "method": e["data"]["method"], "file": e["file"], "line": e["line"]}
                                for e in changes if not e["data"].get("initial")],
                "unknown": [_record(e["data"], _STATE_UNKNOWN, file=e["file"], line=e["line"]) for e in mine if e["kind"] == "unknown"],
                "unvouched": [{"from": start_marker if e["data"].get("initial") else state_of(e["from"]), "to": state_of(e["to"]),
                               "method": e["data"]["method"], "file": e["file"], "line": e["line"], "kind": e["data"]["unvouched"]}
                              for e in changes if e["standing"] == UNVOUCHED],
            }
            out.append({k: parts[k] if k in parts else data[k] for k in data["keys"]})
        return out

    # ---- the cuts: what check.py sends to the Lean checker, from the graph alone ----

    def cut_class(self, diagram, source: str = "mypy", uses: str = "all", rule: str = "fine", notation: str = "mermaid") -> dict:
        """The lists for a class diagram (check._check_classes). source: "mypy" or "ast"; uses: "all" or
        "annotations"; rule: "fine" or "coarse" (the cannot_confirm switch of the check)."""
        from . import hiding                    # kind_of and Split only work on the lists given to them; nothing is read
        if uses not in ("all", "annotations") or rule not in ("fine", "coarse"):
            raise GraphError(f"not a setting of the check: {(uses, rule)!r}")
        facts = self.class_facts(source)
        doubt: dict[str, dict[str, list[str]]] = {"inherits": {}, "uses": {}}
        hide: dict[str, list[dict]] = {}
        for u in facts["unknown"]:
            if uses == "annotations" and u.get("via") == "reference":
                continue
            said = f'{u.get("why", "unresolved name")} {u["text"]!r} ({u["file"]}:{u["line"]})'
            doubt[u["kind"]].setdefault(u["from"], []).append(said)
            if u["kind"] == "uses":
                hide.setdefault(u["from"], []).append({"doubt": said, **hiding.kind_of(u)})
        if uses == "annotations":
            facts["uses"] = [e for e in facts["uses"] if e["via"] == "annotation"]
        else:
            mods = self.module_facts()
            owner = {f["id"]: f["class"] for f in mods["functions"]}
            for call in mods["unresolved_calls"]:
                if owner.get(call["from"]):
                    said = f'unresolved call {call["text"]!r} ({call["file"]}:{call["line"]})'
                    doubt["uses"].setdefault(owner[call["from"]], []).append(said)
                    hide.setdefault(owner[call["from"]], []).append({"doubt": said, **{k: call[k] for k in ("hide", "member") if k in call}})
        bind = _binder("class", [c["id"] for c in facts["classes"]], notation)
        bound = {name: bind(diagram.full_names.get(name, name)) for name in diagram.classes}
        drawn_uses = _unique([bound[a], bound[b]] for a, b in diagram.uses)
        payload = {
            "diagram": {
                "classes": [bound[c] for c in diagram.classes],
                "inherits": _unique([bound[a], bound[b]] for a, b in diagram.inherits),
                "uses": drawn_uses,
            },
            "code": {
                "classes": [c["id"] for c in facts["classes"]],
                "inherits": [[e["from"], e["to"]] for e in facts["inherits"] if e["internal"]],
                "uses": [[e["from"], e["to"]] for e in facts["uses"]
                         if not e.get("redundant") or [e["from"], e["to"]] in drawn_uses],
            },
            "uncertain": {kind: sorted(doubt[kind]) for kind in ("inherits", "uses")},
        }
        if rule == "fine":
            split = hiding.Split(hide, payload["code"]["classes"], [tuple(e) for e in payload["code"]["inherits"]], self.members())
            payload["uncertain"]["uses"] = split.anything
            payload["uncertain"]["usesPairs"] = split.pairs
        return payload

    def cut_module(self, diagram) -> dict:
        """The lists for a module diagram (check._check_modules)."""
        facts = self.module_facts()
        ids = [m["id"] for m in facts["modules"]]
        bind = _binder("module", ids)
        bound = {n: bind(diagram.full_names.get(n, n)) for n in diagram.nodes}
        doubt = {d["from"] for d in facts["dynamic_imports"]}
        return {
            "diagram": {"classes": [bound[n] for n in diagram.nodes], "inherits": [], "uses": _unique([bound[a], bound[b]] for a, b in diagram.imports)},
            "code": {"classes": ids, "inherits": [], "uses": [[e["from"], e["to"]] for e in facts["imports"]]},
            "uncertain": {"inherits": [], "uses": sorted(doubt)},
        }

    def machine_for(self, subject: str | None) -> dict:
        """The one state machine a subject "Class.field" names. A field behind a property is found under either name."""
        if not subject or "." not in subject:
            raise SubjectNotInGraph("a state diagram must name its subject, as 'Class.field'")
        class_name, _, field = subject.rpartition(".")
        names = lambda m: [m["field"]] + [m["property"][k] for k in ("property", "attribute") if "property" in m]
        found = [m for m in self.machines() if field in names(m) and (m["class"] == class_name or m["class"].split(".")[-1] == class_name)]
        if len(found) != 1:
            raise SubjectNotInGraph(f"{len(found)} state fields in the code match {subject!r}")
        return found[0]

    def cut_state(self, diagram, rule: str = "all", label_doubt: str | None = None) -> dict:
        """The lists for a state diagram (check._check_states). rule: "all" or "arrows" (the state_cannot_confirm
        switch). The safety net is as the graph was built: settings["safety_net"].
        label_doubt: the Run 30 switch, "narrow" or "any"; by default as the graph was built (settings["label_doubt"]).
        A graph built under "any" does not hold what "narrow" needs, so asking it for "narrow" is refused."""
        if rule not in ("all", "arrows"):
            raise GraphError(f"state_cannot_confirm must be 'all' or 'arrows', not {rule!r}")
        built = self.settings.get("label_doubt", "any")
        label_doubt = label_doubt or built
        if label_doubt not in _LABEL_DOUBT:
            raise GraphError(f"label_doubt must be one of {_LABEL_DOUBT}, not {label_doubt!r}")
        if label_doubt == "narrow" and built != "narrow":
            raise GraphError('this graph was built with label_doubt "any"; build it with "narrow" to cut under that rule')
        if rule != "all":           # as check._check_states: labels are never uncertain under "arrows"
            label_doubt = "any"
        machine = self.machine_for(diagram.subject)
        start = self.settings["start"]
        states, initial, labels = list(diagram.states), list(diagram.initial), [dict(l) for l in diagram.method_labels]
        transitions = [tuple(t) for t in diagram.transitions]
        other_names = {drawn: state for drawn, state in machine.get("aliases", {}).items()
                       if drawn in states + [name for l in labels for name in (l["from"], l["to"])]}
        if other_names:
            same = lambda name: other_names.get(name, name)
            states, initial = _unique_text(same(s) for s in states), _unique_text(same(s) for s in initial)
            transitions = [tuple(t) for t in _unique([same(a), same(b)] for a, b in transitions)]
            labels = [dict(l, **{"from": same(l["from"]), "to": same(l["to"])}) for l in labels]
        arrow = lambda a, b: f"{a} --> {b}"
        drawn_start = [start] if initial else []
        doubt = [f'{u["kind"]} {u["text"]!r} ({u["file"]}:{u["line"]})' for u in machine["unknown"]]
        payload = {
            "diagram": {
                "classes": states + drawn_start,
                "uses": [list(t) for t in transitions] + [[start, s] for s in initial],
                "inherits": [[arrow(l["from"], l["to"]), l["label"]] for l in labels],
            },
            "code": {
                "classes": machine["states"] + [start],
                "uses": sorted({(t["from"], t["to"]) for t in machine["transitions"]}) + [(start, s) for s in machine["initial"]],
                "inherits": [[arrow(t["from"], t["to"]), t["method"]] for t in machine["transitions"]],
            },
            "uncertain": {"inherits": [], "uses": machine["states"] + [start] if doubt else []},
        }
        facts = machine["transitions"]
        shaky = {(u["from"], u["to"], u["method"]) for u in machine.get("unvouched", [])}
        if shaky:
            if not doubt:
                raise GraphError("the state machine lists unvouched transitions with no unknown entry to explain them")
            facts = [t for t in facts if (t["from"], t["to"], t["method"]) not in shaky]
            drawn_pairs = set(transitions) | {(start, s) for s in initial}
            sure_pairs = {(t["from"], t["to"]) for t in facts} | {(start, s) for s in machine["initial"] if (start, s, "__init__") not in shaky}
            held_back = drawn_pairs - sure_pairs
            payload["code"]["uses"] = [e for e in payload["code"]["uses"] if tuple(e) not in held_back]
            payload["code"]["inherits"] = [[arrow(t["from"], t["to"]), t["method"]] for t in facts]
        payload["code"]["uses"] = [list(e) for e in payload["code"]["uses"]]
        if rule == "all":
            drawn_names = states + [l[key] for l in labels for key in ("from", "to", "label")]
            if any("\n" in name for name in drawn_names):
                raise GraphError("a state or method name in a diagram cannot hold a line break")
            unread = [name for name in machine.get("unread_members", []) if name not in machine["states"]]
            possible = machine["states"] + [start] + unread
            state_link = lambda s: [f"state\n{json.dumps(s)}", "state\n"]
            label_link = lambda a, b, m: [f"label\n{json.dumps([a, b, m])}", f"method\n{json.dumps(m)}"]
            drawn_labels = [(label_link(l["from"], l["to"], l["label"]), l) for l in labels]
            own = machine.get("own_writes") if label_doubt == "narrow" else None      # Run 30; None: every entry is read as before
            could = [_could_be(l["label"], machine["unknown"], l["to"], own) for _, l in drawn_labels]
            payload["diagram"]["inherits"] = [link for link, _ in drawn_labels] + [state_link(s) for s in states]
            payload["code"]["inherits"] = ([label_link(t["from"], t["to"], t["method"]) for t in facts]
                                           + [state_link(s) for s in machine["states"]])
            payload["code"]["classes"] = _unique_text(
                possible + [state_link(s)[0] for s in machine["states"] + unread] + ["state\n"]
                + [link[1] for link, _ in drawn_labels]
                + [link[0] for link, l in drawn_labels if l["from"] in possible and l["to"] in possible])
            payload["uncertain"] = {
                "inherits": _unique_text([state_link(s)[0] for s in unread] + [link[0] for (link, _), why in zip(drawn_labels, could) if why]),
                "uses": possible if doubt or unread else []}
        return payload


def _binder(kind: str, ids: list[str], notation: str = "mermaid"):
    """Bind a name as written to one id in the code: the id itself, or the one id that ends with it (as check._binder)."""
    def bind(name: str) -> str:
        if name in ids:
            return name
        found = [i for i in ids if i.endswith("." + name)]
        if len(found) > 1:
            short = name.split(".")[-1]
            example = (f'class "{found[0]}" as {short}' if notation == "plantuml"
                       else f'{"class " if kind == "class" else ""}{short}["{found[0]}"]')
            raise AmbiguousDrawnName(f"diagram {kind} {name!r} matches several in the code: {', '.join(found)}. "
                                f'Name it in full, for example: {example}')
        return found[0] if found else name
    return bind


def _unique(edges) -> list[list[str]]:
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


def _could_be(label: str, unknown: list[dict], to: str | None = None, own: dict | None = None) -> list[dict]:
    """The "unknown" entries of a state machine that could be the method named by a label (as check._could_be: the rule
    of Run 21, and with own, the machine's "own_writes", the "narrow" rule of Run 30). A copy; the rule's home is check.py."""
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


def build(package_dir: str | Path, types: str | None = None, safety_net: str | None = None,
          sources: tuple | None = None, verify: bool = True, label_doubt: str | None = None) -> Graph:
    """One graph for a package, from the results of the existing readers.

    types: the Run 27 switch, handed to every reader ("on" by default, or SPECTRACER_STATE_TYPES).
    safety_net: the Run 25 switch, handed to the state reader ("on" by default, or SPECTRACER_STATE_SAFETY_NET).
    label_doubt: the Run 30 switch, handed to the state reader ("narrow" by default, or SPECTRACER_STATE_LABEL_DOUBT).
    sources: which sources of class links to read, of "ast" and "mypy". By default both where the pinned mypy can be
    used, and "ast" alone where it cannot; asking for "mypy" where it cannot be used raises MypyUnavailable.
    verify: check, before the graph is returned, that every reader's result comes back out of it unchanged, and
    raise GraphError if one does not (nothing may be lost on the way in)."""
    from . import behaviour, hiding, mypy_facts as mypy_reader, reader       # the readers; this module reads no file of the package itself
    from .extract import extract
    from .modules import extract_modules

    root = Path(package_dir).resolve()
    types = reader.types_mode(types)
    safety_net = safety_net or os.environ.get("SPECTRACER_STATE_SAFETY_NET") or "on"
    if safety_net not in ("on", "off"):
        raise GraphError(f"safety_net must be 'on' or 'off', not {safety_net!r}")
    label_doubt = label_doubt or os.environ.get("SPECTRACER_STATE_LABEL_DOUBT") or "narrow"
    if label_doubt not in _LABEL_DOUBT:
        raise GraphError(f"label_doubt must be one of {_LABEL_DOUBT}, not {label_doubt!r}")
    if sources is None:
        sources = ("ast", "mypy") if mypy_reader.available() else ("ast",)
    if not sources or any(s not in ("ast", "mypy") for s in sources):
        raise GraphError(f"sources must be of 'ast' and 'mypy', not {sources!r}")
    graph = Graph(root.name, {"types": types, "safety_net": safety_net, "label_doubt": label_doubt, "sources": [s for s in ("ast", "mypy") if s in sources],
                              "start": behaviour.START, "environment": {k: os.environ[k] for k in _SWITCHES if os.environ.get(k)}})
    package = graph.add_point(pid("package", root.name))
    given: dict[str, object] = {}

    def timed(name: str, read):
        started = time.perf_counter()
        given[name] = read()
        graph.timings[name] = round(time.perf_counter() - started, 3)
        return _plain(given[name])

    def skipped(name: str, files: list[dict]) -> None:
        for gone in files:
            graph.add_line("unknown", package, None, name, UNKNOWN, gone.get("file"), gone.get("line"),
                           _data(gone, ("file", "line"), _SKIPPED), about="file")

    # our own extractor first: the modules reader is given its result, as the check gives it
    started = time.perf_counter()
    own_raw = extract(root, types)
    own_seconds = round(time.perf_counter() - started, 3)
    mods = timed("modules", lambda: extract_modules(root, own_raw, types))
    graph.readers["modules"] = {"root": mods["root"], "call_sites": mods["call_sites"]}
    for m in mods["modules"]:
        graph.add_line("contains", package, pid("module", m["id"]), "modules", READ, m.get("file"), None, _data(m, ("id", "file"), _MODULE))
    for f in mods["functions"]:
        holder = pid("class", f["class"]) if f["class"] else pid("module", f["module"])
        graph.add_line("contains", holder, pid("function", f["id"]), "modules", READ, f.get("file"), f.get("line"), _data(f, ("id", "file", "line"), _FUNCTION))
    for e in mods["imports"]:
        graph.add_line("imports", pid("module", e["from"]), pid("module", e["to"]), "modules", READ, e.get("file"), e.get("line"),
                       _data(e, _EDGE, _EDGE))
    for e in mods["external_imports"]:
        graph.add_line("imports", pid("module", e["from"]), pid("outside", e["to"]), "modules", READ, e.get("file"), e.get("line"),
                       _data(e, _EDGE, _EDGE))
    functions = {f["id"] for f in mods["functions"]}
    for e in mods["calls"]:
        end = pid("function", e["to"]) if e["to"] in functions else pid("class", e["to"])
        graph.add_line("calls", pid("function", e["from"]), end, "modules", READ, e.get("file"), e.get("line"), _data(e, _EDGE, _EDGE))
    for u in mods["unresolved_calls"]:
        graph.add_line("unknown", pid("function", u["from"]), None, "modules", UNKNOWN, u.get("file"), u.get("line"),
                       _data(u, ("from", "file", "line"), _UNRESOLVED), about="calls")
    for u in mods["dynamic_imports"]:
        graph.add_line("unknown", pid("module", u["from"]), None, "modules", UNKNOWN, u.get("file"), u.get("line"),
                       _data(u, ("from", "file", "line"), _UNRESOLVED), about="imports")
    skipped("modules", mods.get("skipped_files", []))

    def links(name: str, facts: dict, standing: str) -> None:
        ids = {c["id"] for c in facts["classes"]}
        for c in facts["classes"]:
            graph.add_line("contains", graph._container(c["id"], ids), pid("class", c["id"]), name, standing, c.get("file"), c.get("line"),
                           _data(c, ("id", "file", "line"), _CLASS))
        for e in facts["inherits"]:
            end = pid("class", e["to"]) if e["internal"] else pid("outside", e["to"])
            graph.add_line("inherits", pid("class", e["from"]), end, name, standing, e.get("file"), e.get("line"),
                           _data(e, ("from", "to", "file", "line"), _INHERITS))
        for e in facts["uses"]:
            graph.add_line("uses", pid("class", e["from"]), pid("class", e["to"]), name, standing, e.get("file"), e.get("line"),
                           _data(e, ("from", "to", "file", "line"), _USES))
        for u in facts["unknown"]:
            graph.add_line("unknown", pid("class", u["from"]), None, name, UNKNOWN, u.get("file"), u.get("line"),
                           _data(u, ("from", "kind", "file", "line"), _LINK_UNKNOWN), about=u["kind"])

    if "ast" in sources:
        own = timed("extract", lambda: own_raw)
        graph.timings["extract"] = own_seconds
        graph.readers["extract"] = {"root": own["root"]}
        links("extract", own, READ)
        skipped("extract", own.get("skipped_files", []))
    if "mypy" in sources:
        theirs = timed("mypy", lambda: mypy_reader.mypy_facts(root, types=types))
        graph.readers["mypy"] = {"root": theirs["root"], "source": theirs["source"], "notes": theirs["notes"]}
        links("mypy", theirs, UNPROVED)        # everything mypy gives rests on mypy: unproved, whatever our own reader also saw

    defined = timed("hiding", lambda: {cid: sorted(names) for cid, names in hiding.members(root, types).items()})
    given["hiding"] = {cid: set(names) for cid, names in defined.items()}
    graph.readers["hiding"] = {}
    for cid in defined:
        graph.add_line("contains", graph._container(cid, set(defined)), pid("class", cid), "hiding", READ)
    for cid, names in defined.items():
        for name in names:
            full = f"{cid}.{name}"
            kind = "function" if full in functions else "class" if full in defined else "attribute"
            graph.add_line("contains", pid("class", cid), pid(kind, full), "hiding", READ, data={"name": name})

    touched = timed("effects", lambda: behaviour.effects(root, types))
    graph.readers["effects"] = {}
    for cid, found in touched.items():
        graph.add_line("contains", graph._container(cid, set(touched)), pid("class", cid), "effects", READ, found["file"], found["line"])
        for name, method in found["methods"].items():
            me = pid("function", f"{cid}.{name}")
            graph.add_line("contains", pid("class", cid), me, "effects", READ, found["file"], method["line"], {"name": name})
            for kind, key in (("reads", "reads"), ("writes", "writes")):
                for attr in method[key]:
                    graph.add_line(kind, me, pid("attribute", f"{cid}.{attr}"), "effects", READ, found["file"], None, {"name": attr})
            for text in method["calls_on_fields"]:
                attr, _, member = text.partition(".")
                graph.add_line("calls", me, pid("attribute", f"{cid}.{attr}"), "effects", READ, found["file"], None, {"member": member, "text": text})

    machines = timed("state_machines", lambda: behaviour.state_machines(root, safety_net=safety_net, types=types, label_doubt=label_doubt))
    graph.readers["state_machines"] = {}
    for machine in machines:
        cid, field = machine["class"], machine["field"]
        owner = pid("attribute", f"{cid}.{field}")
        graph.add_line("contains", pid("class", cid), owner, "state_machines", READ, machine.get("file"), machine.get("line"),
                       {**{k: v for k, v in machine.items() if k not in _MACHINE}, "keys": list(machine)})
        state = lambda name: pid("state", f"{cid}.{field}={name}")
        for name in machine["states"]:
            graph.add_line("contains", owner, state(name), "state_machines", READ, data={"name": name})
        graph.add_line("contains", owner, state(behaviour.START), "state_machines", READ, data={"name": behaviour.START, "start": True})
        shaky = {(u["from"], u["to"], u["method"]): u for u in machine.get("unvouched", [])}
        n = 0
        for name in machine["initial"]:
            doubt = shaky.get((behaviour.START, name, "__init__"))
            graph.add_line("changes-state", state(behaviour.START), state(name), "state_machines", UNVOUCHED if doubt else READ,
                           doubt["file"] if doubt else None, doubt["line"] if doubt else None,
                           {"initial": True, "method": "__init__", "by": None, "n": n, **({"unvouched": doubt["kind"]} if doubt else {})})
            n += 1
        for t in machine["transitions"]:
            doubt = shaky.get((t["from"], t["to"], t["method"]))
            by = pid("function", f'{cid}.{t["method"]}')
            graph.add_line("changes-state", state(t["from"]), state(t["to"]), "state_machines", UNVOUCHED if doubt else READ, t["file"], t["line"],
                           {"method": t["method"], "by": by if by in graph.points else None, "n": n, **({"unvouched": doubt["kind"]} if doubt else {})})
            n += 1
        for u in machine["unknown"]:
            graph.add_line("unknown", owner, None, "state_machines", UNKNOWN, u.get("file"), u.get("line"),
                           _data(u, ("file", "line"), _STATE_UNKNOWN), about="changes-state")
    graph.timings["total"] = round(time.perf_counter() - started, 3)

    if verify:
        back = {"modules": graph.module_facts, "hiding": graph.members, "effects": graph.effects, "state_machines": graph.machines,
                "extract": lambda: graph.class_facts("ast"), "mypy": lambda: graph.class_facts("mypy")}
        for name in graph.readers:
            want = given[name] if name == "hiding" else _plain(given[name])
            if back[name]() != want:
                raise GraphError(f"the result of the reader {name!r} does not come back out of the graph unchanged; the graph is not returned")
    return graph


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) not in (1, 3) or (len(argv) == 3 and argv[1] != "-o"):
        print("usage: python -m spectracer.graph <package-directory> [-o graph.json]", file=sys.stderr)
        return 2
    graph = build(argv[0])
    if len(argv) == 3:
        graph.save(argv[2])
    json.dump({"root": graph.root, "settings": graph.settings, "size": graph.size(), "unknown": graph.unknown_counts(),
               "sides": graph.sides(), "seconds": graph.timings}, sys.stdout, indent=2)
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
