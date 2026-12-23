"""Behaviour facts read from code. Deterministic and standard-library only.

effects(root)         per method: which fields of self it reads and writes
state_machines(root)  for each field that holds one of a named set of values: the
                      states, the initial state, and every transition the code
                      allows, each with the method that makes it
slice_field(...)      the lines of a class that can affect one field

How transitions are found. Each method is treated as a function from the state
before the call to the state after it. The analysis starts a method with "any
state", narrows that set at each test of the field (is, is not, ==, !=, in,
not in, joined by and / or / not), ends a path at raise or return, and at each
assignment "self.field = Enum.MEMBER" records a transition from every state
still possible. Conditions it does not understand narrow nothing, so the result
can include transitions that never happen, but should not miss one, provided
the field is only written in the ways listed below.

What is reported under "unknown" instead of being guessed:
  a write whose value is not a plain Enum member; a write through setattr (under
  the "enum" switch only in a method that also writes the field directly or
  calls one that does, as before Run 18); a write inside a nested function; a write to the same field name on another
  object or in a subclass; an initial state that cannot be determined.
Not seen at all: writes through aliases of self, and methods added at run time.
A private helper (name starting with "_") that the class itself calls is
analysed where it is called, not as an entry point of its own.

What counts as a value of a state field (Run 18). The switch is the "values"
argument of state_machines, or the environment variable SPECTRACER_STATE_VALUES:
  "enum"   only "Enum.MEMBER", exactly as before Run 18;
  "named"  (the default) also:
    - a module-level name bound once to an Enum member (OPEN = State.OPEN); the
      state is the Enum member, under the member's name;
    - a constant: an upper-case name bound once, at module level or in a class
      body, to a string or integer literal, written as NAME, module.NAME,
      Class.NAME or self.NAME; the state is named after the constant;
    - a string literal; the state is named by the string itself.
  A field with no Enum write becomes a state field only when the class writes at
  least two different such values to it, all strings or all integers, and at
  least one of those writes is in a method other than __init__. Its states are
  the values the class writes to it or tests it against, in source order. Two
  spellings of one run-time value (a constant and its literal, or two constants
  with the same value) are one state. True, False, None and bare integers are
  not values; a write of one of them, like any other write that is not in the
  set, is listed under "unknown" (kind "write"), never dropped.
  A string that is not a plain word ([A-Za-z_][A-Za-z0-9_]*) is kept as the
  state's name unchanged and listed in the machine's "values" entry under
  "not_plain_words"; a Mermaid diagram cannot draw such a state, so it shows up
  as not drawn. A name that would collide with another state or with the start
  marker is replaced by the constant's dotted name or the quoted string.

How Enums are read (Run 19). The switch is the "enums" argument of state_machines,
or the environment variable SPECTRACER_STATE_ENUMS:
  "plain"  exactly as in Run 18: a member is a name bound on its own line
           (A = 1), and a member is reached only as Enum.MEMBER, with the Enum
           named directly, through an import, or as Owner.Nested;
  "full"   (the default) also:
    - members bound by unpacking on one line of the Enum's body:
      A, B, C = range(3);  A, B = 1, 2;  (A, B) = ...;  [A, B] = ...;
      A, *REST = range(4)  (one starred name). The right-hand side must have a
      length that can be read off the code: a tuple or list display with no
      starred element, a string or bytes literal, or range(...) with integer
      literals (and "range" not rebound in the module or the Enum's body), and
      the length must fit the targets. Otherwise the names are not taken as
      members: every state field of that Enum gets an "unknown" entry of kind
      "enum-member" for the statement, and a write of such a name is an
      "unknown" entry of kind "write". They are never added to the states; the
      machine lists them apart, under "unread_members".
    - a member reached through the object or the class: self.Status.X,
      cls.Status.X, type(self).Status.X, self.__class__.Status.X and
      Owner.Status.X, where Status is, in the class or the nearest ancestor (in
      the package) that binds the name, an Enum class defined in the class body
      or a name bound there once to an Enum class (Status = SomeEnum). "cls" is
      accepted in a method whose first parameter is cls, or where the method
      binds it exactly once as cls = type(self) or cls = self.__class__.
      In a class body, Status.X with Status bound in that body means that
      binding, not a module-level Status.
      Not read, so the write stays "unknown": the name is bound more than once
      or in another way in the class, is assigned as an attribute anywhere in
      the package, or is bound again in the body of any subclass.
  The switch has no effect when the values switch is "enum": that setting is
  exactly the behaviour before Run 18.
"""
from __future__ import annotations

import ast
import os
import re
from pathlib import Path

from .extract import _class_nodes, _dotted, _follow, _imports, _module_name, extract

_FUNC = (ast.FunctionDef, ast.AsyncFunctionDef)
_ENUM_BASES = {"Enum", "IntEnum", "StrEnum", "Flag", "IntFlag"}
_LOOPS = (ast.For, ast.AsyncFor, ast.While)
_UNSET = "<unset>"
START = "[*]"
_VALUE_MODES = ("enum", "named")
_ENUM_MODES = ("plain", "full")
_PLAIN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\Z")


def _self_attr(node: ast.AST) -> str | None:
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "self":
        return node.attr
    return None


def _load(root: str | Path):
    root = Path(root).resolve()
    facts = extract(root)
    files = []
    for path in sorted(root.rglob("*.py")):
        module = _module_name(root, path)
        text = path.read_text(encoding="utf-8")
        tree = ast.parse(text, filename=str(path))
        files.append({"module": module, "rel": path.relative_to(root.parent).as_posix(), "tree": tree,
                      "imports": _imports(tree, module, path.name == "__init__.py"), "lines": text.splitlines()})
    return facts, files


def _classes(files):
    for f in files:
        for cid, node in _class_nodes(f["tree"], f["module"]):     # includes classes defined inside classes
            yield f, cid, node


def _methods(node: ast.ClassDef) -> dict[str, ast.FunctionDef]:
    return {sub.name: sub for sub in node.body if isinstance(sub, _FUNC)}


def _stores(node: ast.AST):
    """Every (target expression, value or None, statement) that is assigned to under node."""
    for sub in ast.walk(node):
        if isinstance(sub, ast.Assign):
            for target in sub.targets:
                for part in ast.walk(target):
                    if isinstance(part, ast.Attribute) and isinstance(part.ctx, ast.Store):
                        yield part, (sub.value if part is target else None), sub
        elif isinstance(sub, (ast.AnnAssign, ast.AugAssign)) and isinstance(sub.target, ast.Attribute):
            yield sub.target, (sub.value if isinstance(sub, ast.AnnAssign) else None), sub
        elif isinstance(sub, ast.Delete):
            for target in sub.targets:
                if isinstance(target, ast.Attribute):
                    yield target, None, sub


def effects(root: str | Path) -> dict:
    _, files = _load(root)
    out: dict[str, dict] = {}
    for f, cid, node in _classes(files):
        methods = _methods(node)
        per_method = {}
        for name, func in methods.items():
            called = {id(c.func) for c in ast.walk(func) if isinstance(c, ast.Call)}
            reads, writes, touches = set(), set(), set()
            for sub in ast.walk(func):
                attr = _self_attr(sub)
                if attr is None:
                    continue
                if isinstance(sub.ctx, (ast.Store, ast.Del)):
                    writes.add(attr)
                elif id(sub) in called:
                    continue                      # self.method(...): a call, not a field read
                else:
                    reads.add(attr)
            for sub in ast.walk(func):
                if isinstance(sub, ast.AugAssign) and _self_attr(sub.target):
                    reads.add(sub.target.attr)
                if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Attribute) and _self_attr(sub.func.value):
                    touches.add(f"{sub.func.value.attr}.{sub.func.attr}")   # self.items.append(...): may change the field's contents
            per_method[name] = {"line": func.lineno, "reads": sorted(reads), "writes": sorted(writes), "calls_on_fields": sorted(touches)}
        out[cid] = {"file": f["rel"], "line": node.lineno, "methods": per_method}
    return out


def _setattr_on_self(call: ast.AST, field: str) -> bool:
    """setattr(self, "field", ...), or setattr(self, <a name that cannot be read>, ...)."""
    if not (isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id == "setattr" and call.args
            and isinstance(call.args[0], ast.Name) and call.args[0].id == "self"):
        return False
    named = call.args[1].value if len(call.args) > 1 and isinstance(call.args[1], ast.Constant) else None
    return named is None or named == field


def _writers(methods: dict[str, ast.FunctionDef], field: str, setattr_too: bool = False) -> set[str]:
    """setattr_too (Run 18, off under the "enum" switch): a method whose only write is a setattr on
    self also counts, so that this write is listed under "unknown" and not passed over."""
    direct = {name for name, func in methods.items() if any(_self_attr(t) == field for t, _, _ in _stores(func))}
    if setattr_too:
        direct |= {name for name, func in methods.items() if any(_setattr_on_self(c, field) for c in ast.walk(func))}
    calls = {name: {c.func.attr for c in ast.walk(func) if isinstance(c, ast.Call) and _self_attr(c.func) in methods}
             for name, func in methods.items()}
    writers = set(direct)
    changed = True
    while changed:
        changed = False
        for name, callees in calls.items():
            if name not in writers and callees & writers:
                writers.add(name)
                changed = True
    return writers


def _value_mode(values: str | None) -> str:
    chosen = values if values is not None else (os.environ.get("SPECTRACER_STATE_VALUES") or "named")
    if chosen not in _VALUE_MODES:
        raise ValueError(f"state values must be one of {_VALUE_MODES}, not {chosen!r}")
    return chosen


def _enum_mode(enums: str | None) -> str:
    chosen = enums if enums is not None else (os.environ.get("SPECTRACER_STATE_ENUMS") or "full")
    if chosen not in _ENUM_MODES:
        raise ValueError(f"state enums must be one of {_ENUM_MODES}, not {chosen!r}")
    return chosen


def _literal(expr: ast.expr | None) -> tuple[str, object] | None:
    """("str", text) or ("int", number) for a string or integer literal. True and False are not integers here."""
    if isinstance(expr, ast.UnaryOp) and isinstance(expr.op, ast.USub) and isinstance(expr.operand, ast.Constant) \
            and type(expr.operand.value) is int:
        return "int", -expr.operand.value
    if isinstance(expr, ast.Constant) and type(expr.value) in (str, int):
        return ("str" if type(expr.value) is str else "int"), expr.value
    return None


def _static_length(value: ast.expr, range_ok: bool) -> int | None:
    """How many items unpacking this expression gives, when that can be read off the code."""
    if isinstance(value, (ast.Tuple, ast.List)):
        return None if any(isinstance(e, ast.Starred) for e in value.elts) else len(value.elts)
    if isinstance(value, ast.Constant) and type(value.value) in (str, bytes):
        return len(value.value)
    if range_ok and isinstance(value, ast.Call) and isinstance(value.func, ast.Name) and value.func.id == "range" \
            and not value.keywords and 1 <= len(value.args) <= 3:
        args = [_literal(a) for a in value.args]
        if all(a and a[0] == "int" for a in args) and (len(args) < 3 or args[2][1] != 0):
            return len(range(*[a[1] for a in args]))
    return None


def _unpacked(target: ast.Tuple | ast.List, value: ast.expr, range_ok: bool) -> tuple[list[str], bool]:
    """The names bound by "A, B, *C = value" in source order, and whether the statement can be read:
    plain names only, at most one of them starred, and a value whose length is known and fits."""
    flat = [e.value if isinstance(e, ast.Starred) else e for e in target.elts]
    stars = sum(isinstance(e, ast.Starred) for e in target.elts)
    if not all(isinstance(e, ast.Name) for e in flat):
        stored = [n for n in ast.walk(target) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)]
        return [n.id for n in sorted(stored, key=lambda n: (n.lineno, n.col_offset))], False
    length = _static_length(value, range_ok)
    fits = length is not None and (length == len(flat) if not stars else stars == 1 and length >= len(flat) - 1)
    return [e.id for e in flat], fits


def _cls_names(func: ast.AST) -> set[int]:
    """ids of the Name nodes "cls" in a method that stand for the class of self: the method's first
    parameter is cls, or it binds cls exactly once, as cls = type(self) or cls = self.__class__."""
    args = func.args.posonlyargs + func.args.args
    first = args[0].arg if args else None
    bound = _scope_bindings(func.body).get("cls", 0)
    others = {a.arg for a in args[1:] + func.args.kwonlyargs} | {a.arg for a in (func.args.vararg, func.args.kwarg) if a}
    ok = first == "cls" and bound == 0
    if first == "self" and bound == 1 and "cls" not in others:
        for sub in ast.walk(func):
            if isinstance(sub, ast.Assign) and len(sub.targets) == 1 and isinstance(sub.targets[0], ast.Name) \
                    and sub.targets[0].id == "cls" and _is_type_of_self(sub.value):
                ok = True
    if not ok:
        return set()
    out: set[int] = set()
    todo: list[ast.AST] = list(func.body)
    while todo:                                           # not into nested functions and classes: cls may mean something else there
        sub = todo.pop()
        if isinstance(sub, (*_FUNC, ast.Lambda, ast.ClassDef)):
            continue
        if isinstance(sub, ast.Name) and sub.id == "cls":
            out.add(id(sub))
        todo += list(ast.iter_child_nodes(sub))
    return out


def _is_type_of_self(expr: ast.AST) -> bool:
    """type(self) or self.__class__"""
    if isinstance(expr, ast.Attribute):
        return expr.attr == "__class__" and isinstance(expr.value, ast.Name) and expr.value.id == "self"
    return isinstance(expr, ast.Call) and isinstance(expr.func, ast.Name) and expr.func.id == "type" and not expr.keywords \
        and len(expr.args) == 1 and isinstance(expr.args[0], ast.Name) and expr.args[0].id == "self"


def _scope_bindings(body: list[ast.stmt]) -> dict[str, int]:
    """How many times each name is bound in one scope (a module, class body or function body),
    not counting what happens inside the functions and classes defined there."""
    counts: dict[str, int] = {}

    def add(name: str) -> None:
        counts[name] = counts.get(name, 0) + 1

    todo: list[ast.AST] = list(body)
    while todo:
        node = todo.pop()
        if isinstance(node, (*_FUNC, ast.ClassDef)):
            add(node.name)
            continue
        if isinstance(node, ast.Lambda):
            continue
        if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
            add(node.id)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in node.names:
                add(alias.asname or alias.name.split(".")[0])
        elif isinstance(node, ast.ExceptHandler) and node.name:
            add(node.name)
        elif isinstance(node, (ast.MatchAs, ast.MatchStar)) and node.name:
            add(node.name)
        elif isinstance(node, ast.MatchMapping) and node.rest:
            add(node.rest)
        todo += list(ast.iter_child_nodes(node))
    return counts


def _name_bindings(body: list[ast.stmt]):
    """(name, value) for each direct statement "NAME = value", "NAME: T = value" or "A, B = x, y"."""
    for stmt in body:
        if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1:
            target, value = stmt.targets[0], stmt.value
            if isinstance(target, ast.Name):
                yield target.id, value
            elif isinstance(target, ast.Tuple) and isinstance(value, ast.Tuple) and len(target.elts) == len(value.elts) \
                    and all(isinstance(t, ast.Name) for t in target.elts):
                for t, v in zip(target.elts, value.elts):
                    yield t.id, v
        elif isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name) and stmt.value is not None:
            yield stmt.target.id, stmt.value


def _shadowed(node: ast.AST) -> set[int]:
    """ids of the Name nodes under node that refer to a local of a function, not to a module-level name."""
    out: set[int] = set()
    for func in ast.walk(node):
        if not isinstance(func, (*_FUNC, ast.Lambda)):
            continue
        args = func.args
        local = {a.arg for a in args.posonlyargs + args.args + args.kwonlyargs} | {a.arg for a in (args.vararg, args.kwarg) if a}
        if not isinstance(func, ast.Lambda):
            local |= set(_scope_bindings(func.body))
        for sub in ast.walk(func):
            if isinstance(sub, ast.Name) and sub.id in local:
                out.add(id(sub))
    return out


def _head_name(expr: ast.expr) -> ast.expr:
    while isinstance(expr, ast.Attribute):
        expr = expr.value
    return expr


def state_machines(root: str | Path, values: str | None = None, enums: str | None = None) -> list[dict]:
    """values: "enum" for Enum members only (the behaviour before Run 18), "named" to accept
    constants, string literals and aliases of Enum members as well. None: read
    SPECTRACER_STATE_VALUES, and use "named" when it is not set.
    enums: "plain" to read Enums as in Run 18, "full" to read members bound by one-line unpacking
    and members reached through the object or class (self.Status.X) as well. None: read
    SPECTRACER_STATE_ENUMS, and use "full" when it is not set. Ignored when values is "enum"."""
    wide = _value_mode(values) == "named"
    full_enums = _enum_mode(enums) == "full" and wide
    facts, files = _load(root)
    class_ids = {c["id"] for c in facts["classes"]}
    enum_ids = {e["from"] for e in facts["inherits"] if e["to"].split(".")[-1] in _ENUM_BASES}
    members: dict[str, list[str]] = {}
    doubtful: dict[str, list[str]] = {}          # enum id -> names bound in its body by a statement that cannot be read ("full" only)
    doubt_at: dict[str, list[dict]] = {}         # enum id -> the "unknown" entry for each such statement
    for f, cid, node in _classes(files):
        if cid in enum_ids and not full_enums:
            members[cid] = [t.id for stmt in node.body if isinstance(stmt, ast.Assign) for t in stmt.targets
                            if isinstance(t, ast.Name) and not t.id.startswith("_")]
        elif cid in enum_ids:
            range_ok = "range" not in _scope_bindings(f["tree"].body) and "range" not in _scope_bindings(node.body)
            members[cid] = []
            for stmt in node.body:
                for t in stmt.targets if isinstance(stmt, ast.Assign) else []:
                    if isinstance(t, ast.Name):
                        if not t.id.startswith("_"):
                            members[cid].append(t.id)
                    elif isinstance(t, (ast.Tuple, ast.List)):
                        names, readable = _unpacked(t, stmt.value, range_ok)
                        names = [n for n in names if not n.startswith("_")]
                        if readable:
                            members[cid] += names
                        elif names:
                            doubtful.setdefault(cid, []).extend(names)
                            doubt_at.setdefault(cid, []).append({"kind": "enum-member", "method": None, "text": ast.unparse(stmt)[:100],
                                                                 "file": f["rel"], "line": stmt.lineno})
    parents: dict[str, list[str]] = {}
    for e in facts["inherits"]:
        if e["internal"]:
            parents.setdefault(e["from"], []).append(e["to"])

    def descends(cid: str, ancestor: str) -> bool:
        todo, seen = list(parents.get(cid, [])), set()
        while todo:
            current = todo.pop()
            if current == ancestor:
                return True
            if current not in seen:
                seen.add(current)
                todo += parents.get(current, [])
        return False

    all_imports = {g["module"]: g["imports"] for g in files}

    def enum_member(expr: ast.expr | None, f, table: dict[str, list[str]] | None = None) -> tuple[str, str] | None:
        """(enum class id, member name) when expr is written as Enum.MEMBER. table: where the member
        names are looked up (the members, unless asked for the names that could not be read)."""
        table = members if table is None else table
        name = _dotted(expr) if expr is not None else None
        if not name or "." not in name:
            return None
        owner, _, member = name.rpartition(".")
        head, _, rest = owner.partition(".")
        candidates = [f"{f['module']}.{owner}"]
        if head in f["imports"]:
            candidates.append(_follow(f["imports"][head] + (f".{rest}" if rest else ""), members, all_imports))
        for candidate in candidates:
            if candidate in members and member in table.get(candidate, ()):
                return candidate, member
        return None

    def ancestors(cid: str) -> list[str]:
        out, todo = [], list(parents.get(cid, []))
        while todo:
            current = todo.pop(0)
            if current not in out:
                out.append(current)
                todo += parents.get(current, [])
        return out

    # Named values other than "Enum.MEMBER". All three tables stay empty when the switch says "enum".
    consts: dict[str, tuple] = {}                         # "pkg.mod.NAME" -> ("val", (kind, value)) or ("enum", enum id, member)
    class_consts: dict[str, dict[str, tuple]] = {}        # class id -> NAME -> (kind, value)
    class_bound: dict[str, dict[str, int]] = {}           # class id -> names bound in the class body
    class_enums: dict[str, dict[str, str]] = {}           # class id -> name bound in the class body -> enum id ("full" only)

    def class_enum(owner_id: str, name: str, own_only: bool = False) -> str | None:
        """The Enum that owner.name is: from the class itself, else the nearest ancestor that binds the name."""
        for candidate in [owner_id] + ([] if own_only else ancestors(owner_id)):
            if name in class_enums.get(candidate, {}):
                return class_enums[candidate][name]
            if name in class_bound.get(candidate, {}):
                return None                               # bound there in a way that cannot be read
        return None

    def reached_member(expr: ast.expr | None, f, cid: str | None, in_class_body: bool, shadowed, cls_ok,
                       table: dict[str, list[str]]) -> tuple[str, str] | None:
        """(enum class id, member name) when expr is self.Status.X, cls.Status.X, type(self).Status.X,
        Owner.Status.X or, in a class body, Status.X with Status bound in that body."""
        if not isinstance(expr, ast.Attribute):
            return None
        owner, enum_id = expr.value, None
        if isinstance(owner, ast.Name):
            if in_class_body and cid and owner.id in class_bound.get(cid, {}):
                enum_id = class_enum(cid, owner.id, True)
        elif isinstance(owner, ast.Attribute):
            base = owner.value
            if (isinstance(base, ast.Name) and (base.id == "self" or id(base) in cls_ok)) or _is_type_of_self(base):
                enum_id = class_enum(cid, owner.attr) if cid and not in_class_body else None
            else:
                dotted = _dotted(base)
                head = dotted.partition(".")[0] if dotted else None
                if dotted and id(_head_name(base)) not in shadowed and not (in_class_body and cid and head in class_bound.get(cid, {})):
                    fulls = [f"{f['module']}.{dotted}"]
                    if head in f["imports"]:
                        fulls.append(f["imports"][head] + dotted[len(head):])
                    for full_name in fulls:
                        owner_id = _follow(full_name, class_ids, all_imports)
                        if owner_id in class_ids:
                            enum_id = class_enum(owner_id, owner.attr) if owner_id not in enum_ids else None
                            break
        return (enum_id, expr.attr) if enum_id and expr.attr in table.get(enum_id, ()) else None

    def find_member(expr: ast.expr | None, f, cid: str | None = None, in_class_body: bool = False, shadowed=frozenset(),
                    cls_ok=frozenset(), table: dict[str, list[str]] | None = None) -> tuple[str, str] | None:
        """enum_member, and under "full" the members reached through the object or the class as well."""
        if not full_enums:
            return enum_member(expr, f)
        table = members if table is None else table
        if in_class_body and cid and isinstance(expr, ast.Attribute) and isinstance(expr.value, ast.Name) \
                and expr.value.id in class_bound.get(cid, {}):
            return reached_member(expr, f, cid, True, shadowed, cls_ok, table)      # a class body sees its own names first
        return enum_member(expr, f, table) or reached_member(expr, f, cid, in_class_body, shadowed, cls_ok, table)

    if wide:
        stored_attrs = {sub.attr for g in files for sub in ast.walk(g["tree"])
                        if isinstance(sub, ast.Attribute) and isinstance(sub.ctx, (ast.Store, ast.Del))}
        for g in files:
            for sub in ast.walk(g["tree"]):               # setattr(x, "NAME", ...) rebinds NAME as well
                if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Name) and sub.func.id in ("setattr", "delattr") \
                        and len(sub.args) > 1 and isinstance(sub.args[1], ast.Constant) and isinstance(sub.args[1].value, str):
                    stored_attrs.add(sub.args[1].value)
        if full_enums:
            for g, cid, node in _classes(files):
                class_bound[cid] = _scope_bindings(node.body)
            for g, cid, node in _classes(files):
                own = class_enums.setdefault(cid, {})
                for stmt in node.body:                    # an Enum class defined in the class body
                    if isinstance(stmt, ast.ClassDef) and f"{cid}.{stmt.name}" in members \
                            and class_bound[cid].get(stmt.name) == 1 and stmt.name not in stored_attrs:
                        own[stmt.name] = f"{cid}.{stmt.name}"
                for name, value in _name_bindings(node.body):         # Status = SomeEnum
                    dotted = _dotted(value)
                    if not dotted or class_bound[cid].get(name) != 1 or name in stored_attrs:
                        continue
                    head, _, rest = dotted.partition(".")
                    if head in class_bound[cid] and head != name:
                        if not rest and head in own:      # a second name for an Enum of this class body
                            own[name] = own[head]
                        continue
                    candidates = [f"{g['module']}.{dotted}"]
                    if head in g["imports"]:
                        candidates.append(_follow(g["imports"][head] + (f".{rest}" if rest else ""), members, all_imports))
                    for candidate in candidates:
                        if candidate in members:
                            own[name] = candidate
                            break
            for cid, bound in class_bound.items():        # a subclass that rebinds Status makes self.Status unreadable
                for ancestor in ancestors(cid):
                    for name in bound:
                        class_enums.get(ancestor, {}).pop(name, None)
        for g in files:
            counts = _scope_bindings(g["tree"].body)
            rebound = {n for sub in ast.walk(g["tree"]) if isinstance(sub, ast.Global) for n in sub.names}
            for name, value in _name_bindings(g["tree"].body):
                if counts.get(name) != 1 or name in rebound or name in stored_attrs:
                    continue                              # not bound exactly once: its value cannot be read off the code
                literal, alias = _literal(value), find_member(value, g)
                if literal and name.isupper():
                    consts[f"{g['module']}.{name}"] = ("val", literal)
                elif alias:
                    consts[f"{g['module']}.{name}"] = ("enum", *alias)
        for g, cid, node in _classes(files):
            class_bound[cid] = _scope_bindings(node.body)
            if cid in enum_ids:
                continue
            for name, value in _name_bindings(node.body):
                literal = _literal(value)
                if literal and name.isupper() and class_bound[cid].get(name) == 1 and name not in stored_attrs:
                    class_consts.setdefault(cid, {})[name] = literal
        for cid, bound in class_bound.items():            # a subclass that rebinds NAME makes self.NAME unreadable
            for ancestor in ancestors(cid):
                for name in bound:
                    class_consts.get(ancestor, {}).pop(name, None)

    machines = []
    for f, cid, node in _classes(files):
        if cid in enum_ids:
            continue

        def member_of(expr: ast.expr | None, f=f) -> tuple[str, str] | None:
            return enum_member(expr, f)

        shadowed = _shadowed(node) if wide else set()
        cls_ok = {i for func in _methods(node).values() for i in _cls_names(func)} if full_enums else set()

        def class_const(owner_id: str, name: str) -> tuple | None:
            for candidate in [owner_id] + ancestors(owner_id):
                if name in class_consts.get(candidate, {}):
                    return "val", class_consts[candidate][name], f"{candidate}.{name}"
            return None

        def named_value(expr: ast.expr | None, in_class_body: bool = False, f=f, cid=cid, shadowed=shadowed, cls_ok=cls_ok) -> tuple | None:
            """("enum", enum id, member) or ("val", (kind, value), constant id or None) for a value the
            switch lets through; None for anything else. With the switch at "enum" this is member_of."""
            hit = find_member(expr, f, cid, in_class_body, shadowed, cls_ok) if full_enums else member_of(expr)
            if hit:
                return ("enum", *hit)
            if not wide or expr is None:
                return None
            literal = _literal(expr)
            if literal:
                return ("val", literal, None) if literal[0] == "str" else None     # a bare integer is not a named value
            name = _dotted(expr)
            if not name:
                return None
            owner, _, last = name.rpartition(".")
            if owner == "self":
                return class_const(cid, last)
            if id(_head_name(expr)) in shadowed:          # a parameter or local variable of the same name
                return None
            if not owner and in_class_body:               # a class body sees its own names before the module's
                if last in class_consts.get(cid, {}):
                    return "val", class_consts[cid][last], f"{cid}.{last}"
                if last in class_bound.get(cid, {}):
                    return None
            head = name.partition(".")[0]
            fulls = [f"{f['module']}.{name}"]
            if head in f["imports"]:
                fulls.append(f["imports"][head] + name[len(head):])
            for full in fulls:
                found = _follow(full, consts, all_imports)
                if found in consts:
                    return (*consts[found], found) if consts[found][0] == "val" else consts[found]
                if "." in full:
                    owner_id = _follow(full.rpartition(".")[0], class_ids, all_imports)
                    hit = class_const(owner_id, last) if owner_id in class_ids else None
                    if hit:
                        return hit
            return None

        methods = _methods(node)
        by_field: dict[str, set[str]] = {}
        by_value: dict[str, list[tuple]] = {}    # field -> (kind, value, method or None) for each write of a named value that is not an Enum member
        for name, func in methods.items():       # this class's own methods, not those of a class defined inside it
            for target, value, _ in _stores(func):
                attr = _self_attr(target)
                hit = named_value(value)
                if attr and hit and hit[0] == "enum":
                    by_field.setdefault(attr, set()).add(hit[1])
                elif attr and hit:
                    by_value.setdefault(attr, []).append((*hit[1], name))
                elif attr and doubtful:                   # a member whose definition could not be read: the field is still that Enum's
                    doubt = find_member(value, f, cid, False, shadowed, cls_ok, doubtful)
                    if doubt:
                        by_field.setdefault(attr, set()).add(doubt[0])
        defaults = {}
        for stmt in node.body:
            target = stmt.targets[0] if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 else getattr(stmt, "target", None) if isinstance(stmt, ast.AnnAssign) else None
            hit = named_value(getattr(stmt, "value", None), True) if isinstance(target, ast.Name) else None
            if hit and hit[0] == "enum":
                defaults[target.id] = hit[1:]
                by_field.setdefault(target.id, set()).add(hit[1])
            elif hit:
                defaults[target.id] = hit
                by_value.setdefault(target.id, []).append((*hit[1], None))

        found: list[tuple[str, dict]] = []
        for field, enums in by_field.items():
            if len(enums) != 1:
                continue            # mixed enums in one field: not treated as a state field
            enum_id = next(iter(enums))

            def state_of(expr: ast.expr | None, enum_id=enum_id) -> str | None:
                hit = named_value(expr)
                return hit[2] if hit and hit[0] == "enum" and hit[1] == enum_id else None

            default = defaults.get(field)        # a default that is not a member of this Enum counts as no default
            found.append((field, _analyse(f, cid, node, methods, field, enum_id, members[enum_id], state_of,
                                          default[1] if default and default[0] == enum_id else None, wide)))
            if enum_id in doubt_at:              # members that could not be read: said, not guessed
                listed = found[-1][1]["unknown"]
                listed += [dict(entry) for entry in doubt_at[enum_id]]
                found[-1][1]["unread_members"] = list(doubtful[enum_id])
                if not members[enum_id]:         # with no state at all the analysis has nothing to walk: list the writes here
                    for name, func in methods.items():
                        for target, _, stmt in _stores(func):
                            entry = {"kind": "write", "method": name, "text": ast.unparse(stmt)[:100], "file": f["rel"], "line": stmt.lineno}
                            if _self_attr(target) == field and entry not in listed:
                                listed.append(entry)
        for field, writes in by_value.items():
            if field in by_field:
                continue            # an Enum field: any other value written to it is listed there under "unknown"
            if len({w[0] for w in writes}) != 1 or len({w[:2] for w in writes}) < 2 or all(w[2] in (None, "__init__") for w in writes):
                continue            # strings mixed with integers, a single value, or nothing written after construction
            found.append((field, _value_machine(f, cid, node, methods, field, writes[0][0], named_value, defaults.get(field))))

        for field, machine in sorted(found, key=lambda pair: pair[0]):
            # writes to this field name from outside the class, or from a subclass
            for g, other_id, other in _classes(files):
                if other_id != cid and not descends(other_id, cid):
                    continue
                if other_id == cid:
                    continue
                for target, _, stmt in _stores(other):
                    if _self_attr(target) == field:
                        machine["unknown"].append({"kind": "subclass-write", "method": None, "text": ast.unparse(stmt), "file": g["rel"], "line": stmt.lineno})
            for g in files:
                for target, _, stmt in _stores(g["tree"]):
                    if target.attr == field and _self_attr(target) is None:
                        machine["unknown"].append({"kind": "outside-write", "method": None, "text": ast.unparse(stmt), "file": g["rel"], "line": stmt.lineno})
            machine["unknown"].sort(key=lambda u: (u["file"], u["line"], u["kind"]))
            machines.append(machine)
    return machines


class _Ctx:
    def __init__(self, method: str, record: bool, stack: tuple[str, ...] = ()) -> None:
        self.method, self.record, self.stack = method, record, stack
        self.returns: set[str] = set()
        self.raised: set[str] = set()
        self.loop: set[str] = set()


def _exits(stmts: list[ast.stmt]) -> bool:
    return bool(stmts) and isinstance(stmts[-1], (ast.Raise, ast.Return, ast.Continue, ast.Break))


def _value_machine(f, cid, node, methods, field, kind, named_value, default) -> dict:
    """The state machine of a field that holds strings or integer constants, not Enum members.
    Its states: every such value the class writes to the field or tests it against, in source order."""
    seen: dict[tuple, dict] = {}                 # (kind, value) -> how the code spells it
    tested = False

    def add(expr: ast.expr | None, hit: tuple | None = None) -> bool:
        hit = hit or named_value(expr)
        if not hit or hit[0] != "val" or hit[1][0] != kind:
            return False
        entry = seen.setdefault(hit[1], {"value": hit[1][1], "constants": [], "literal": False})
        if hit[2] is None:
            entry["literal"] = True
        elif hit[2] not in entry["constants"]:
            entry["constants"].append(hit[2])
        return True

    if default:
        add(None, default)
    for func in methods.values():
        places = []
        for target, value, stmt in _stores(func):
            if _self_attr(target) == field and value is not None:
                places.append((stmt.lineno, stmt.col_offset, [value], False))
        for sub in ast.walk(func):
            if isinstance(sub, ast.Compare) and len(sub.ops) == 1:
                left, op, right = sub.left, sub.ops[0], sub.comparators[0]
                if _self_attr(right) == field and isinstance(op, (ast.Is, ast.IsNot, ast.Eq, ast.NotEq)):
                    left, right = right, left
                if _self_attr(left) == field:
                    if isinstance(op, (ast.Is, ast.IsNot, ast.Eq, ast.NotEq)):
                        places.append((sub.lineno, sub.col_offset, [right], True))
                    elif isinstance(op, (ast.In, ast.NotIn)) and isinstance(right, (ast.Tuple, ast.List, ast.Set)):
                        places.append((sub.lineno, sub.col_offset, list(right.elts), True))
        for _, _, exprs, is_test in sorted(places, key=lambda p: p[:2]):
            for expr in exprs:
                if add(expr) and is_test:
                    tested = True

    names: dict[tuple, str] = {}
    taken = {START, _UNSET, ""}
    for key, entry in seen.items():
        tries = [entry["constants"][0].rpartition(".")[2], entry["constants"][0]] if entry["constants"] else [key[1], repr(key[1])]
        name = next((t for t in tries if t not in taken), None)
        count = 1
        while name is None:
            count += 1
            name = f"{tries[-1]}#{count}" if f"{tries[-1]}#{count}" not in taken else None
        taken.add(name)
        names[key] = name

    def state_of(expr: ast.expr | None) -> str | None:
        hit = named_value(expr)
        return names.get(hit[1]) if hit and hit[0] == "val" else None

    label = "string values" if kind == "str" else "integer constants"
    machine = _analyse(f, cid, node, methods, field, label, list(names.values()), state_of,
                       names[default[1]] if default else None, True)
    machine["values"] = {"kind": kind, "tested_in_class": tested,
                         "names": {names[key]: entry for key, entry in seen.items()},
                         "not_plain_words": [n for n in names.values() if not _PLAIN.match(n)]}
    return machine


def _analyse(f, cid, node, methods, field, enum_id, states, state_of, default, wide=False) -> dict:
    ALL = frozenset(states)
    rel = f["rel"]
    transitions: dict[tuple[str, str, str], int] = {}
    unknown: list[dict] = []
    writers = _writers(methods, field, wide)

    def note(kind: str, method: str | None, stmt: ast.AST) -> None:
        entry = {"kind": kind, "method": method, "text": ast.unparse(stmt)[:100], "file": rel, "line": stmt.lineno}
        if entry not in unknown:
            unknown.append(entry)

    def cond(test: ast.expr, cur: frozenset) -> tuple[frozenset, frozenset]:
        if isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not):
            t, fl = cond(test.operand, cur)
            return fl, t
        if isinstance(test, ast.BoolOp):
            if isinstance(test.op, ast.And):
                true, false = cur, frozenset()
                for value in test.values:
                    t, fl = cond(value, true)
                    true, false = t, false | fl
                return true, false
            true, false = frozenset(), cur
            for value in test.values:
                t, fl = cond(value, false)
                true, false = true | t, fl
            return true, false
        if isinstance(test, ast.Compare) and len(test.ops) == 1:
            left, op, right = test.left, test.ops[0], test.comparators[0]
            if _self_attr(right) == field and isinstance(op, (ast.Is, ast.IsNot, ast.Eq, ast.NotEq)):
                left, right = right, left
            if _self_attr(left) == field:
                chosen = None
                if isinstance(op, (ast.Is, ast.IsNot, ast.Eq, ast.NotEq)) and state_of(right):
                    chosen = {state_of(right)}
                elif isinstance(op, (ast.In, ast.NotIn)) and isinstance(right, (ast.Tuple, ast.List, ast.Set)):
                    named = [state_of(e) for e in right.elts]
                    chosen = set(named) if all(named) else None
                if chosen is not None:
                    inside, outside = cur & chosen, cur - chosen
                    return (outside, inside) if isinstance(op, (ast.IsNot, ast.NotEq, ast.NotIn)) else (inside, outside)
        return cur, cur

    def join(*outs: frozenset | None) -> frozenset | None:
        kept = [o for o in outs if o is not None]
        return frozenset().union(*kept) if kept else None

    def inline(name: str, cur: frozenset, ctx: _Ctx, at: ast.AST) -> frozenset | None:
        if name in ctx.stack or len(ctx.stack) > 8:
            note("recursion", ctx.method, at)
            return ALL
        sub = _Ctx(ctx.method, ctx.record, ctx.stack + (name,))
        out = run(methods[name].body, cur, sub)
        ctx.raised |= sub.raised
        result = (out or frozenset()) | sub.returns
        return frozenset(result) if result else None

    def after_calls(node: ast.AST | None, cur: frozenset, ctx: _Ctx) -> frozenset | None:
        if node is None:
            return cur
        for sub in ast.walk(node):
            if isinstance(sub, ast.Call) and _self_attr(sub.func) in writers:
                cur = inline(sub.func.attr, cur, ctx, sub)
                if cur is None:
                    return None
        return cur

    def targets_in(stmts: list[ast.stmt]) -> frozenset:
        found = set()
        for stmt in stmts:
            for target, value, _ in _stores(stmt):
                if _self_attr(target) == field:
                    if state_of(value) is None:
                        return ALL
                    found.add(state_of(value))
            for sub in ast.walk(stmt):
                if isinstance(sub, ast.Call) and _self_attr(sub.func) in writers:
                    return ALL
        return frozenset(found)

    def simple(stmt: ast.stmt, cur: frozenset, ctx: _Ctx) -> frozenset | None:
        cur = after_calls(stmt, cur, ctx)
        if cur is None:
            return None
        for sub in ast.walk(stmt):
            if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Name) and sub.func.id == "setattr" and sub.args \
                    and isinstance(sub.args[0], ast.Name) and sub.args[0].id == "self":
                named = sub.args[1].value if len(sub.args) > 1 and isinstance(sub.args[1], ast.Constant) else None
                if named is None or named == field:
                    note("setattr", ctx.method, stmt)
                    cur = ALL
        for target, value, _ in _stores(stmt):
            if _self_attr(target) != field:
                continue
            new = state_of(value)
            if new is None:
                note("write", ctx.method, stmt)
                cur = ALL
            else:
                if ctx.record:
                    for old in sorted(cur):
                        transitions.setdefault((old, new, ctx.method), stmt.lineno)
                cur = frozenset({new})
        return cur

    def run(stmts: list[ast.stmt], cur: frozenset | None, ctx: _Ctx) -> frozenset | None:
        for stmt in stmts:
            if not cur:
                return None
            if isinstance(stmt, (*_FUNC, ast.ClassDef)):
                if any(_self_attr(t) == field for t, _, _ in _stores(stmt)):
                    note("nested-write", ctx.method, stmt)
                    cur = ALL
            elif isinstance(stmt, ast.If):
                cur = after_calls(stmt.test, cur, ctx)
                if cur is None:
                    return None
                true, false = cond(stmt.test, cur)
                cur = join(run(stmt.body, true, ctx), run(stmt.orelse, false, ctx) if stmt.orelse else (false or None))
            elif isinstance(stmt, _LOOPS):
                entry = after_calls(getattr(stmt, "test", None) or getattr(stmt, "iter", None), cur, ctx)
                if entry is None:
                    return None
                saved, ctx.loop = ctx.loop, set()
                while True:
                    out = run(stmt.body, entry, ctx)
                    grown = entry | (out or frozenset()) | ctx.loop
                    if grown == entry:
                        break
                    entry = frozenset(grown)
                ctx.loop = saved
                cur = join(entry, run(stmt.orelse, entry, ctx) if stmt.orelse else None)
            elif isinstance(stmt, (ast.Try, getattr(ast, "TryStar", ast.Try))):
                saved, ctx.raised = ctx.raised, set()
                body_out = run(stmt.body, cur, ctx)
                middle = frozenset(cur | targets_in(stmt.body) | ctx.raised)
                outs = [run(stmt.orelse, body_out, ctx) if stmt.orelse else body_out]
                outs += [run(handler.body, middle, ctx) for handler in stmt.handlers]
                ctx.raised |= saved
                cur = join(*outs)
                if stmt.finalbody:
                    done = run(stmt.finalbody, cur if cur else middle, ctx)
                    cur = done if cur else None
            elif isinstance(stmt, (ast.With, ast.AsyncWith)):
                cur = run(stmt.body, cur, ctx)
            elif isinstance(stmt, ast.Match):
                cur = join(cur, *[run(case.body, cur, ctx) for case in stmt.cases])
            elif isinstance(stmt, ast.Return):
                cur = after_calls(stmt.value, cur, ctx)
                ctx.returns |= cur or set()
                return None
            elif isinstance(stmt, ast.Raise):
                ctx.raised |= cur
                return None
            elif isinstance(stmt, (ast.Break, ast.Continue)):
                ctx.loop |= cur
                return None
            else:
                cur = simple(stmt, cur, ctx)
        return cur or None

    called_inside = {c.func.attr for func in methods.values() for c in ast.walk(func) if isinstance(c, ast.Call) and _self_attr(c.func)}
    for name, func in methods.items():
        helper = name.startswith("_") and not name.startswith("__") and name in called_inside
        if name == "__init__" or helper or name not in writers:
            continue
        run(func.body, ALL, _Ctx(name, True))

    start = frozenset({default}) if default else frozenset({_UNSET})
    if "__init__" in methods:
        ctx = _Ctx("__init__", False)
        out = run(methods["__init__"].body, start, ctx)
        start = frozenset((out or frozenset()) | ctx.returns)
    initial = sorted(start - {_UNSET}, key=states.index)
    if _UNSET in start or not start:
        unknown.append({"kind": "initial", "method": "__init__" if "__init__" in methods else None,
                        "text": f"{field} may not be set when the object is created", "file": rel, "line": node.lineno})

    return {
        "class": cid, "field": field, "enum": enum_id, "file": rel, "line": node.lineno,
        "states": list(states), "initial": initial,
        "transitions": [{"from": a, "to": b, "method": m, "file": rel, "line": line}
                        for (a, b, m), line in sorted(transitions.items(), key=lambda kv: (states.index(kv[0][0]), states.index(kv[0][1]), kv[0][2]))],
        "unknown": unknown,
    }


def slice_field(root: str | Path, class_name: str, field: str) -> dict:
    """The lines of a class that can affect one field: each write, the tests that
    decide whether it is reached, and the local assignments those depend on."""
    _, files = _load(root)
    matches = [(f, cid, node) for f, cid, node in _classes(files) if cid == class_name or cid.split(".")[-1] == class_name]
    if len(matches) != 1:
        raise LookupError(f"{len(matches)} classes match {class_name!r}")
    f, cid, node = matches[0]
    methods = _methods(node)
    writers = _writers(methods, field)
    keep: set[int] = {node.lineno}
    other_fields: set[str] = set()
    used: list[str] = []

    def header(stmt: ast.stmt) -> range:
        first = stmt.body[0].lineno if getattr(stmt, "body", None) else stmt.end_lineno + 1
        return range(stmt.lineno, max(stmt.lineno + 1, first))

    def is_seed(stmt: ast.stmt) -> bool:
        if any(_self_attr(t) == field for t, _, _ in _stores(stmt)):
            return True
        return any(isinstance(c, ast.Call) and _self_attr(c.func) in writers for c in ast.walk(stmt))

    def names_in(expr: ast.AST | None) -> set[str]:
        if expr is None:
            return set()
        for sub in ast.walk(expr):
            attr = _self_attr(sub)
            if attr and attr != field and isinstance(sub.ctx, ast.Load) and attr not in methods:
                other_fields.add(attr)
        return {n.id for n in ast.walk(expr) if isinstance(n, ast.Name) and n.id != "self"}

    def visit(stmts: list[ast.stmt], wanted: set[str]) -> bool:
        """Mark the lines of this block that matter; True if the block holds a write."""
        found = False
        for index, stmt in enumerate(stmts):
            compound = hasattr(stmt, "body") and not isinstance(stmt, (*_FUNC, ast.ClassDef))
            if compound:
                inner = visit(stmt.body, wanted)
                for part in ("orelse", "finalbody"):
                    block = getattr(stmt, part, [])
                    if block and visit(block, wanted):
                        inner = True
                        if not (len(block) == 1 and isinstance(block[0], ast.If) and part == "orelse"):
                            keep.add(block[0].lineno - 1)          # the "else:" or "finally:" line
                for handler in getattr(stmt, "handlers", []):
                    if visit(handler.body, wanted):
                        inner = True
                        keep.update(range(handler.lineno, handler.body[0].lineno))
                hit = inner
            else:
                hit = is_seed(stmt)
                if hit:
                    keep.update(range(stmt.lineno, stmt.end_lineno + 1))
                    wanted |= names_in(stmt)
            if not hit:
                continue
            found = True
            if compound:
                keep.update(header(stmt))
                wanted |= names_in(getattr(stmt, "test", None)) | names_in(getattr(stmt, "iter", None))
            for earlier in stmts[:index]:          # guards: an earlier test that can leave the method
                if isinstance(earlier, ast.If) and (_exits(earlier.body) or _exits(earlier.orelse)):
                    keep.update(header(earlier))
                    wanted |= names_in(earlier.test)
                    for block in (earlier.body, earlier.orelse):
                        if _exits(block):
                            keep.update(range(block[-1].lineno, block[-1].end_lineno + 1))
        return found

    included = []
    for name, func in methods.items():
        if name not in writers:
            continue
        wanted: set[str] = set()
        if not visit(func.body, wanted):
            continue
        included.append(name)
        keep.update(range(func.lineno, func.body[0].lineno))
        changed = True
        while changed:                               # local assignments the kept tests and values depend on
            changed = False
            for stmt in ast.walk(func):
                if isinstance(stmt, (ast.Assign, ast.AnnAssign, ast.AugAssign)) and stmt.lineno not in keep:
                    targets = stmt.targets if isinstance(stmt, ast.Assign) else [stmt.target]
                    if any(isinstance(t, ast.Name) and t.id in wanted for t in targets):
                        keep.update(range(stmt.lineno, stmt.end_lineno + 1))
                        wanted |= names_in(stmt)
                        changed = True
        used.append(name)

    lines = sorted(n for n in keep if node.lineno <= n <= node.end_lineno and f["lines"][n - 1].strip()
                   and not f["lines"][n - 1].strip().startswith(('"""', "'''")))
    text, previous = [], None
    for n in lines:
        if previous is not None and n != previous + 1:
            text.append("      ...")
        text.append(f"{n:>4}  {f['lines'][n - 1]}")
        previous = n
    return {"class": cid, "field": field, "file": f["rel"], "lines": lines, "methods": included,
            "also_depends_on_fields": sorted(other_fields), "text": "\n".join(text)}
