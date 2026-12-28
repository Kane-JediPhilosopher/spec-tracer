"""Pre-flight pass: where Spec Tracer's answers about a package will be weak or at risk.

    python -m spectracer.preflight <package-dir>

Reads every .py file of the package with the standard-library parser only (nothing is imported or
run) and prints one line per place, "file:line: [kind] message", sorted by file and line, then a
count per kind. It changes no check result; it only tells the user in advance where to look twice.

preflight(root) returns the same warnings as a list of dicts with the keys
"file", "line", "kind", "risk" and "message".

Every warning names what is at risk, in one of three phrases:
  an answer that could be wrong    the check may confirm something the code does not do;
  a fact silently missing          a class, a link or a state change is left out and nothing says so;
  more cannot-confirm answers      the tool will say "cannot confirm" (or nothing at all) more often.

Kinds (all from the habit survey of 2026-12-24):
  unreadable-file            a file this Python cannot parse; it is named and the pass carries on
  class-in-function          a class defined inside a function
  class-in-attribute-called  a class kept in an attribute and later called: self.factory = SomeClass ... self.factory()
  state-field-under-if       a class with a state-like field, or an Enum, defined under a module-level if / try
  by-name-getattr            getattr(obj, name) where the name is worked out when the code runs
  by-name-setattr            setattr(...), or a direct call of __setattr__
  by-name-globals            globals()
  by-name-dict               obj.__dict__
  setter-ignores-value       x = property(get, set) whose setter does not store what it is given
  setter-refuses             a property setter that raises, or returns early, or never stores the value
  setattr-override           a class that defines __setattr__
  global-class-rebinding     a function that declares a class name "global" and gives it a new value

File names are written as the other commands write them: relative to the folder that holds the package.
"""
from __future__ import annotations

import ast
import re
import sys
import warnings as _warnings
from pathlib import Path

WRONG = "an answer that could be wrong"
MISSING = "a fact silently missing"
UNSURE = "more cannot-confirm answers"

KINDS = ("unreadable-file", "class-in-function", "class-in-attribute-called", "state-field-under-if",
         "by-name-getattr", "by-name-setattr", "by-name-globals", "by-name-dict",
         "setter-ignores-value", "setter-refuses", "setattr-override", "global-class-rebinding")

_FUNC = (ast.FunctionDef, ast.AsyncFunctionDef)
_SCOPE = (*_FUNC, ast.Lambda, ast.ClassDef)
_ENUM_BASES = {"Enum", "IntEnum", "StrEnum", "Flag", "IntFlag"}
_STATE_NAME = re.compile(r"((^|_)(state|status|mode|phase|stage)|[a-z](State|Status|Mode|Phase|Stage))$")
_CAMEL = re.compile(r"_*[A-Z][A-Za-z0-9]*[a-z][A-Za-z0-9]*\Z")
_CAPS = re.compile(r"_*[A-Z][A-Z0-9_]*\Z")
_HOLDER_NAME = re.compile(r"(_class|_cls|_factory|_type|Class|Factory)\Z")
_TYPE_ANNOTATION = re.compile(r"\b[Tt]ype\[")


def _last(expr: ast.AST) -> str | None:
    """The last name of "a", "a.b" or "a.b.c"."""
    if isinstance(expr, ast.Name):
        return expr.id
    if isinstance(expr, ast.Attribute):
        return expr.attr
    return None


def _on_self(expr: ast.AST, names: tuple[str, ...] = ("self",)) -> str | None:
    """The attribute name of "self.name" (or "cls.name" when asked)."""
    if isinstance(expr, ast.Attribute) and isinstance(expr.value, ast.Name) and expr.value.id in names:
        return expr.attr
    return None


def _own(node: ast.AST):
    """The nodes of one function or class body, without the bodies of functions and classes inside it."""
    stack = list(ast.iter_child_nodes(node))
    while stack:
        sub = stack.pop()
        yield sub
        if not isinstance(sub, _SCOPE):
            stack.extend(ast.iter_child_nodes(sub))


def _in_methods(node: ast.ClassDef):
    """The nodes inside the methods of a class, closures included, classes inside it left out."""
    stack = [s for s in node.body if isinstance(s, _FUNC)]
    while stack:
        sub = stack.pop()
        yield sub
        stack.extend(c for c in ast.iter_child_nodes(sub) if not isinstance(c, ast.ClassDef))


def _is_enum(node: ast.ClassDef) -> bool:
    names = [_last(b) or "" for b in node.bases]
    return any(n in _ENUM_BASES or n.endswith(("Enum", "Flag")) for n in names)


def _names_a_class(value: ast.AST | None, classes: dict) -> bool:
    """A bare name or dotted name that reads as a class: a class of the package, or a CamelCase name."""
    if isinstance(value, ast.Attribute) and isinstance(value.value, ast.Name) and value.value.id in ("self", "cls"):
        return False
    name = _last(value) if value is not None else None
    return name is not None and (bool(_CAMEL.match(name)) or (isinstance(value, ast.Name) and name in classes))


def _is_type_annotation(annotation: ast.AST | None) -> bool:
    return annotation is not None and bool(_TYPE_ANNOTATION.search(ast.unparse(annotation)))


def _holders(node: ast.ClassDef, classes: dict) -> dict[str, tuple[int, str]]:
    """Attributes of a class that are given a class as their value: name -> (line, how).
    how is "named" when a class is named where the attribute is set, "outside" when the attribute is
    only declared (None, or typed as type[...]) and the class comes from somewhere else."""
    found: dict[str, tuple[int, str]] = {}

    def note(name, line, how):
        if name not in found or (how == "named" and found[name][1] != "named"):
            found[name] = (line, how)

    def look(name, value, annotation, line, typed_parameters):
        if name is None:
            return
        if _names_a_class(value, classes):
            note(name, line, "named")
        elif _is_type_annotation(annotation):
            note(name, line, "outside")
        elif isinstance(value, ast.Name) and value.id in typed_parameters:
            note(name, line, "outside")
        elif isinstance(value, ast.Constant) and value.value is None and _HOLDER_NAME.search(name):
            note(name, line, "outside")

    for stmt in node.body:
        if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 and isinstance(stmt.targets[0], ast.Name):
            look(stmt.targets[0].id, stmt.value, None, stmt.lineno, ())
        elif isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name):
            look(stmt.target.id, stmt.value, stmt.annotation, stmt.lineno, ())
        elif isinstance(stmt, _FUNC):
            every = stmt.args.posonlyargs + stmt.args.args + stmt.args.kwonlyargs
            typed = {a.arg for a in every if _is_type_annotation(a.annotation)}
            for sub in _own(stmt):
                if isinstance(sub, ast.Assign) and len(sub.targets) == 1:
                    look(_on_self(sub.targets[0]), sub.value, None, sub.lineno, typed)
                elif isinstance(sub, ast.AnnAssign):
                    look(_on_self(sub.target), sub.value, sub.annotation, sub.lineno, typed)
    return found


def _state_like_fields(node: ast.ClassDef) -> list[str]:
    """Fields of a class that look like they hold one of a named set of values: a name such as
    state / status / mode / phase / stage, a write of Enum.MEMBER, or two different text or
    upper-case constants written to the same field."""
    writes: dict[str, list[ast.AST | None]] = {}
    for stmt in node.body:
        if isinstance(stmt, ast.Assign):
            for target in stmt.targets:
                if isinstance(target, ast.Name):
                    writes.setdefault(target.id, []).append(stmt.value)
        elif isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name):
            writes.setdefault(stmt.target.id, []).append(stmt.value)
    for sub in _in_methods(node):
        if isinstance(sub, ast.Assign):
            for target in sub.targets:
                if _on_self(target):
                    writes.setdefault(_on_self(target), []).append(sub.value)
        elif isinstance(sub, ast.AnnAssign) and _on_self(sub.target):
            writes.setdefault(_on_self(sub.target), []).append(sub.value)
    fields = []
    for name, values in writes.items():
        if name.startswith("__") and name.endswith("__"):
            continue
        member = any(isinstance(v, ast.Attribute) and _CAPS.match(v.attr) and (_last(v.value) or "")[:1].isupper() for v in values)
        constants = {ast.dump(v) for v in values
                     if (isinstance(v, ast.Constant) and isinstance(v.value, str)) or (isinstance(v, ast.Name) and _CAPS.match(v.id))}
        if _STATE_NAME.search(name) or member or len(constants) >= 2:
            fields.append(name)
    return fields


def _mentions(expr: ast.AST | None, names: set[str]) -> bool:
    return expr is not None and any(isinstance(n, ast.Name) and n.id in names for n in ast.walk(expr))


def _setter_stores(func: ast.AST) -> bool | None:
    """Whether a setter keeps the value it is given: writes it (or something worked out from it) to an
    attribute or an item, or hands it to a call made as a statement. None when that cannot be told."""
    args = func.args
    plain = args.posonlyargs + args.args
    if len(plain) < 2 or args.vararg or args.kwarg:
        return None
    carried = {plain[1].arg}
    if isinstance(func, ast.Lambda):
        return any(isinstance(n, ast.Call) and any(_mentions(a, carried) for a in [*n.args, *[k.value for k in n.keywords]])
                   for n in ast.walk(func.body))
    for _ in range(3):                                   # names worked out from the value carry it too
        for sub in _own(func):
            if isinstance(sub, (ast.Assign, ast.AnnAssign, ast.AugAssign, ast.NamedExpr)) and _mentions(sub.value, carried):
                targets = sub.targets if isinstance(sub, ast.Assign) else [sub.target]
                for target in targets:
                    for leaf in ast.walk(target):
                        if isinstance(leaf, ast.Name) and isinstance(leaf.ctx, ast.Store):
                            carried.add(leaf.id)
            elif isinstance(sub, (ast.For, ast.AsyncFor)) and _mentions(sub.iter, carried):
                carried.update(leaf.id for leaf in ast.walk(sub.target) if isinstance(leaf, ast.Name))
    for sub in _own(func):
        if isinstance(sub, (ast.Assign, ast.AnnAssign, ast.AugAssign)) and _mentions(sub.value, carried):
            targets = sub.targets if isinstance(sub, ast.Assign) else [sub.target]
            if any(isinstance(leaf, (ast.Attribute, ast.Subscript)) and isinstance(leaf.ctx, ast.Store)
                   for target in targets for leaf in ast.walk(target)):
                return True
        if isinstance(sub, (ast.Expr, ast.Return)):
            call = sub.value.value if isinstance(sub.value, ast.Await) else sub.value
            if isinstance(call, ast.Call) and any(_mentions(a, carried) for a in [*call.args, *[k.value for k in call.keywords]]):
                return True
    return False


def _way_out(func: ast.AST) -> str | None:
    """"raises" or "returns early" when a setter written with def has a way out that may skip the storing."""
    if isinstance(func, ast.Lambda):
        return None
    own = list(_own(func))
    if any(isinstance(sub, ast.Raise) for sub in own):
        return "raises"
    if any(isinstance(sub, ast.Return) and sub is not func.body[-1] for sub in own):
        return "returns early"
    return None


def _parse(path: Path):
    """(tree, None), or (None, (line, reason)) for a file this Python cannot parse."""
    try:
        data = path.read_bytes()
        with _warnings.catch_warnings():
            _warnings.simplefilter("ignore")
            return ast.parse(data, filename=str(path)), None
    except SyntaxError as error:
        return None, (error.lineno or 1, error.msg or "syntax error")
    except (ValueError, RecursionError, OSError) as error:
        return None, (1, str(error) or type(error).__name__)


def _class_info(node: ast.ClassDef, classes: dict, rel: str) -> dict:
    return {"methods": {s.name for s in node.body if isinstance(s, _FUNC)}, "holders": _holders(node, classes),
            "bases": [_last(b) for b in node.bases], "rel": rel}


def _top_classes(body: list[ast.stmt]):
    """The classes at the top of a file, also those under if / try / with / loops, not those inside functions or classes."""
    for stmt in body:
        if isinstance(stmt, ast.ClassDef):
            yield stmt
        elif not isinstance(stmt, _FUNC):
            for name in ("body", "orelse", "finalbody"):
                yield from _top_classes(getattr(stmt, name, []) or [])
            for handler in getattr(stmt, "handlers", []) or []:
                yield from _top_classes(handler.body)
            for case in getattr(stmt, "cases", []) or []:
                yield from _top_classes(case.body)


def _scan(tree: ast.Module, rel: str, classes: dict, by_name: dict, warn) -> None:
    parent: dict[int, ast.AST] = {}
    for node in ast.walk(tree):
        for child in ast.iter_child_nodes(node):
            parent[id(child)] = node

    own_info: dict[int, dict] = {}

    def ancestors(node):
        node = parent.get(id(node))
        while node is not None:
            yield node
            node = parent.get(id(node))

    def holder_of(node: ast.ClassDef, attribute: str):
        """Where the class itself, or a base class found by name in the package, gives the attribute a class."""
        if id(node) not in own_info:
            own_info[id(node)] = _class_info(node, classes, rel)
        queue, seen = [(node.name, own_info[id(node)])], set()
        while queue:
            name, info = queue.pop(0)
            if attribute in info["methods"]:
                return None
            if attribute in info["holders"]:
                return name, info["rel"], *info["holders"][attribute]
            for base in info["bases"]:
                if base and base not in seen:
                    seen.add(base)
                    queue.extend((base, other) for other in by_name.get(base, []))
        return None

    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            above = list(ancestors(node))
            function = next((a for a in above if isinstance(a, (*_FUNC, ast.Lambda))), None)
            if function is not None:
                warn(node.lineno, "class-in-function", MISSING,
                     f"class {node.name} is defined inside the function {getattr(function, 'name', '<lambda>')}. "
                     "The tool does not list classes defined inside functions, so this class, what it inherits from and what it uses are left out of every answer.")
            elif any(not isinstance(a, (ast.Module, ast.ClassDef)) for a in above):
                if _is_enum(node):
                    warn(node.lineno, "state-field-under-if", MISSING,
                         f"the Enum {node.name} is defined under an if or try at the top of the file. "
                         "The tool reads state fields only from classes written at the top level, so a field that holds this Enum's values may get no state machine.")
                else:
                    fields = _state_like_fields(node)
                    if fields:
                        listed = ", ".join(fields[:3]) + (" and others" if len(fields) > 3 else "")
                        warn(node.lineno, "state-field-under-if", MISSING,
                             f"class {node.name} is defined under an if or try at the top of the file and has a field that looks like a state ({listed}). "
                             "The tool reads state fields only from classes written at the top level, so this field gets no state machine.")
            setters = {}
            for stmt in node.body:
                if isinstance(stmt, _FUNC):
                    setters[stmt.name] = stmt
            for stmt in node.body:
                if isinstance(stmt, _FUNC) and stmt.name == "__setattr__":
                    warn(stmt.lineno, "setattr-override", WRONG,
                         f"class {node.name} defines __setattr__, which can change or drop any value written to its fields. "
                         "The tool takes each write as written, so a state change it reports for this class may never happen.")
                if isinstance(stmt, _FUNC) and any(isinstance(d, ast.Attribute) and d.attr == "setter" for d in stmt.decorator_list):
                    stores, way = _setter_stores(stmt), _way_out(stmt)
                    if stores is False or way:
                        how = "never stores the value it is given" if stores is False else ("can raise instead of storing the value" if way == "raises" else "can return before storing the value")
                        warn(stmt.lineno, "setter-refuses", WRONG,
                             f"the setter of the property {node.name}.{stmt.name} {how}. "
                             "A write through this property may not take effect, so a state change the tool reports from such a write may never happen.")
                if isinstance(stmt, ast.Assign) and isinstance(stmt.value, ast.Call) and _last(stmt.value.func) == "property":
                    call = stmt.value
                    given = call.args[1] if len(call.args) >= 2 else next((k.value for k in call.keywords if k.arg == "fset"), None)
                    func = setters.get(given.id) if isinstance(given, ast.Name) else given if isinstance(given, ast.Lambda) else None
                    if func is None:
                        continue
                    name = _last(stmt.targets[0]) or "?"
                    label = f"{given.id} (line {func.lineno})" if isinstance(given, ast.Name) else "a lambda"
                    stores, way = _setter_stores(func), _way_out(func)
                    if stores is False:
                        warn(stmt.lineno, "setter-ignores-value", WRONG,
                             f"{node.name}.{name} is made with property(get, set) and its setter, {label}, does not store the value it is given. "
                             "A write to this property changes nothing, yet the tool may report it as a state change.")
                    elif way:
                        warn(func.lineno, "setter-refuses", WRONG,
                             f"the setter of the property {node.name}.{name} can {'raise instead of' if way == 'raises' else 'return before'} storing the value. "
                             "A write through this property may not take effect, so a state change the tool reports from such a write may never happen.")
            for sub in _in_methods(node):
                attribute = _on_self(sub.func, ("self", "cls")) if isinstance(sub, ast.Call) else None
                held = holder_of(node, attribute) if attribute else None
                if held:
                    owner, where, line, how = held
                    place = f"line {line}" if where == rel and owner == node.name else f"class {owner}, {where}:{line}"
                    if how == "named":
                        text = (f"{sub.func.value.id}.{attribute} holds a class (set at {place}) and is called here. "
                                "The tool knows only the class named where the attribute is set; if a subclass or a caller puts another class there, the object made here gets no link.")
                    else:
                        text = (f"{sub.func.value.id}.{attribute} is meant to hold a class that is put there from outside (declared at {place}) and is called here. "
                                "The tool cannot tell which class is made here and records no link for it.")
                    warn(sub.lineno, "class-in-attribute-called", MISSING, text)
        elif isinstance(node, ast.Call):
            callee = node.func
            if isinstance(callee, ast.Name) and callee.id == "getattr" and len(node.args) >= 2 \
                    and not (isinstance(node.args[1], ast.Constant) and isinstance(node.args[1].value, str)):
                warn(node.lineno, "by-name-getattr", UNSURE,
                     "getattr with a name worked out when the code runs. The tool cannot tell which attribute or method is fetched; "
                     "if the result is called, the links from this line are listed as unknown.")
            elif isinstance(callee, ast.Name) and callee.id == "setattr":
                on_self = bool(node.args) and isinstance(node.args[0], ast.Name) and node.args[0].id == "self"
                if on_self:
                    warn(node.lineno, "by-name-setattr", UNSURE,
                         "setattr on self. The tool cannot follow a field written by name; if a state field could be written here, its state changes are reported as cannot confirm.")
                else:
                    warn(node.lineno, "by-name-setattr", MISSING,
                         "setattr on another object. The tool cannot follow a field written by name, so a state change made here may not be seen.")
            elif isinstance(callee, ast.Attribute) and callee.attr == "__setattr__":
                warn(node.lineno, "by-name-setattr", MISSING,
                     "a direct call of __setattr__. The tool does not see a field written this way, so a state change made here is left out.")
            elif isinstance(callee, ast.Name) and callee.id == "globals" and not node.args:
                warn(node.lineno, "by-name-globals", UNSURE,
                     "globals() gives access to every name of the file by its text. The tool cannot tell which class or function is reached; "
                     "links made through it are listed as unknown at best.")
        elif isinstance(node, ast.Attribute) and node.attr == "__dict__":
            warn(node.lineno, "by-name-dict", MISSING,
                 "__dict__ gives access to an object's fields by their text. The tool does not see a field read or written this way, so a state change made through it is left out.")
        if isinstance(node, _FUNC):
            declared = {name for sub in _own(node) if isinstance(sub, ast.Global) for name in sub.names if name in classes}
            if declared:
                bound: dict[str, int] = {}
                for sub in _own(node):
                    names = []
                    if isinstance(sub, ast.Name) and isinstance(sub.ctx, (ast.Store, ast.Del)):
                        names = [sub.id]
                    elif isinstance(sub, (*_FUNC, ast.ClassDef)):
                        names = [sub.name]
                    elif isinstance(sub, (ast.Import, ast.ImportFrom)):
                        names = [(a.asname or a.name).split(".")[0] for a in sub.names]
                    for name in names:
                        if name in declared and sub.lineno < bound.get(name, sub.lineno + 1):
                            bound[name] = sub.lineno
                for name, line in bound.items():
                    where, at = classes[name]
                    warn(line, "global-class-rebinding", WRONG,
                         f"the function {node.name} declares {name} global and gives it a new value, and {name} is also a class of the package ({where}:{at}). "
                         f"After this line the name may no longer mean that class, but the tool still reads every use of {name} as the class.")


def preflight(root: str | Path) -> list[dict]:
    """The warnings for the package in the folder root, sorted by file and line."""
    root = Path(root).resolve()
    found: list[dict] = []
    seen = set()
    trees = []
    for path in sorted(root.rglob("*.py")):
        rel = path.relative_to(root.parent).as_posix()
        tree, failure = _parse(path)
        if tree is None:
            line, reason = failure
            found.append({"file": rel, "line": line, "kind": "unreadable-file", "risk": UNSURE,
                          "message": f"this file cannot be read by Python {sys.version_info[0]}.{sys.version_info[1]} ({reason}). "
                                     "Nothing in it is looked at by this pass, and the check and report commands stop on such a file and give no answer for the package. "
                                     f"At risk: {UNSURE}."})
        else:
            trees.append((rel, tree))
    classes: dict[str, tuple[str, int]] = {}             # classes at the top of a file (also under if / try): name -> where
    by_name: dict[str, list[dict]] = {}                  # every class, for looking up base classes by name
    for rel, tree in trees:
        for node in _top_classes(tree.body):
            classes.setdefault(node.name, (rel, node.lineno))
    for rel, tree in trees:
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                by_name.setdefault(node.name, []).append(_class_info(node, classes, rel))
    for rel, tree in trees:
        def warn(line, kind, risk, message, rel=rel):
            if (rel, line, kind, message) not in seen:
                seen.add((rel, line, kind, message))
                found.append({"file": rel, "line": line, "kind": kind, "risk": risk, "message": f"{message} At risk: {risk}."})
        _scan(tree, rel, classes, by_name, warn)
    found.sort(key=lambda w: (w["file"], w["line"], KINDS.index(w["kind"]), w["message"]))
    return found


def format_warnings(found: list[dict]) -> str:
    """The warnings as "file:line: [kind] message" lines, then a count per kind."""
    lines = [f"{w['file']}:{w['line']}: [{w['kind']}] {w['message']}" for w in found]
    if lines:
        lines.append("")
    lines.append(f"{len(found)} warning{'' if len(found) == 1 else 's'}" if found else "no warnings")
    for kind in KINDS:
        count = sum(1 for w in found if w["kind"] == kind)
        if count:
            lines.append(f"  {kind}: {count}")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1 or argv[0].startswith("-"):
        print("usage: python -m spectracer.preflight <package-dir>", file=sys.stderr)
        return 2
    if not Path(argv[0]).is_dir():
        print(f"not a folder: {argv[0]}", file=sys.stderr)
        return 2
    sys.stdout.write(format_warnings(preflight(argv[0])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
