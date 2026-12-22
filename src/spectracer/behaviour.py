"""Behaviour facts read from code. Deterministic and standard-library only.

effects(root)         per method: which fields of self it reads and writes
state_machines(root)  for each field that holds members of an Enum: the states, the
                      initial state, and every transition the code allows, each
                      with the method that makes it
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
  a write whose value is not a plain Enum member; a write through setattr; a
  write inside a nested function; a write to the same field name on another
  object or in a subclass; an initial state that cannot be determined.
Not seen at all: writes through aliases of self, and methods added at run time.
A private helper (name starting with "_") that the class itself calls is
analysed where it is called, not as an entry point of its own.
"""
from __future__ import annotations

import ast
from pathlib import Path

from .extract import _class_nodes, _dotted, _follow, _imports, _module_name, extract

_FUNC = (ast.FunctionDef, ast.AsyncFunctionDef)
_ENUM_BASES = {"Enum", "IntEnum", "StrEnum", "Flag", "IntFlag"}
_LOOPS = (ast.For, ast.AsyncFor, ast.While)
_UNSET = "<unset>"
START = "[*]"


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


def _writers(methods: dict[str, ast.FunctionDef], field: str) -> set[str]:
    direct = {name for name, func in methods.items() if any(_self_attr(t) == field for t, _, _ in _stores(func))}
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


def state_machines(root: str | Path) -> list[dict]:
    facts, files = _load(root)
    class_ids = {c["id"] for c in facts["classes"]}
    enum_ids = {e["from"] for e in facts["inherits"] if e["to"].split(".")[-1] in _ENUM_BASES}
    members: dict[str, list[str]] = {}
    for f, cid, node in _classes(files):
        if cid in enum_ids:
            members[cid] = [t.id for stmt in node.body if isinstance(stmt, ast.Assign) for t in stmt.targets
                            if isinstance(t, ast.Name) and not t.id.startswith("_")]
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
    machines = []
    for f, cid, node in _classes(files):
        if cid in enum_ids:
            continue

        def member_of(expr: ast.expr | None, f=f) -> tuple[str, str] | None:
            """(enum class id, member name) when expr is written as Enum.MEMBER."""
            name = _dotted(expr) if expr is not None else None
            if not name or "." not in name:
                return None
            owner, _, member = name.rpartition(".")
            head, _, rest = owner.partition(".")
            candidates = [f"{f['module']}.{owner}"]
            if head in f["imports"]:
                candidates.append(_follow(f["imports"][head] + (f".{rest}" if rest else ""), members, all_imports))
            for candidate in candidates:
                if candidate in members and member in members[candidate]:
                    return candidate, member
            return None

        methods = _methods(node)
        by_field: dict[str, set[str]] = {}
        for func in methods.values():            # this class's own methods, not those of a class defined inside it
            for target, value, _ in _stores(func):
                attr = _self_attr(target)
                hit = member_of(value)
                if attr and hit:
                    by_field.setdefault(attr, set()).add(hit[0])
        defaults = {}
        for stmt in node.body:
            target = stmt.targets[0] if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 else getattr(stmt, "target", None) if isinstance(stmt, ast.AnnAssign) else None
            hit = member_of(getattr(stmt, "value", None)) if isinstance(target, ast.Name) else None
            if hit:
                defaults[target.id] = hit
                by_field.setdefault(target.id, set()).add(hit[0])

        for field, enums in sorted(by_field.items()):
            if len(enums) != 1:
                continue            # mixed enums in one field: not treated as a state field
            enum_id = next(iter(enums))
            machine = _analyse(f, cid, node, methods, field, enum_id, members[enum_id], member_of, defaults.get(field))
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


def _analyse(f, cid, node, methods, field, enum_id, states, member_of, default) -> dict:
    ALL = frozenset(states)
    rel = f["rel"]
    transitions: dict[tuple[str, str, str], int] = {}
    unknown: list[dict] = []
    writers = _writers(methods, field)

    def note(kind: str, method: str | None, stmt: ast.AST) -> None:
        entry = {"kind": kind, "method": method, "text": ast.unparse(stmt)[:100], "file": rel, "line": stmt.lineno}
        if entry not in unknown:
            unknown.append(entry)

    def state_of(expr: ast.expr | None) -> str | None:
        hit = member_of(expr)
        return hit[1] if hit and hit[0] == enum_id else None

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

    start = frozenset({default[1]}) if default else frozenset({_UNSET})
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
