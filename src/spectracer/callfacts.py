"""Call facts (Run 38, part A): for every method and function of a package, its direct call sites.

Nothing uses these facts yet. They are for the check of sequence diagrams (part B), and they go into the fact
graph only when asked for: SPECTRACER_CALL_FACTS=on, or graph.build(..., call_facts="on"). The switch is "off" by
default, and with it off this module is not loaded and every output of the tool is what it was.

    call_facts(package_dir) -> {"root", "functions", "counts", "source", "notes"}

"functions": one record per method and per function written at the top of a module (also under an if or try
there), in the order of the files and of the lines. A method is a def written in a class body, wherever the class
is written: a method of a class written inside a function is a record of its own, under the id the rest of the
tool gives it (module.function.<locals>.Class.method), and its calls are its own, not the outer function's.
    {"id", "module", "class", "name", "file", "line", "defined", "sites"}
"defined" is how many defs in the package give this id (2 for a function defined twice; each has its record).

"sites": the calls written in the body of that def, in source order (by line and column; of two calls that start
at one place, "f()" comes before "f()()"). A call written in a nested def, a lambda or a comprehension inside the
body is listed here too, and says so ("inner"); it belongs to that inner piece of code, which may run later,
elsewhere or never. Calls in the def's own decorators and default values are not its calls and are not listed;
calls at module level and directly in a class body at module level are not collected (as in modules.py).
    order      0, 1, 2 ... in source order
    runs       0, 1, 2 ... in the order Python evaluates the calls when every one of them runs once: the object
               and the arguments of a call come before the call itself, so in "f(g())" g runs first
    line, column, text     where; text is the called expression as written, cut at 80 characters
    straight   True when the call sits in straight-line code of the body: not inside an if (or a conditional
               expression, the right side of and / or, a later part of a chained comparison, the message of an
               assert, a match case), a loop, a try (any of its parts), the body of a with, a class body, a
               comprehension, a lambda or a nested function. The test of an if, the iterable of a for, the
               expressions of a with line and the first iterable of a comprehension run where they are written
               and do not count as inside. It is a fact about where the call is written, nothing more: code after
               an early return is still "straight".
    inside     the constructs the call is inside, outermost first: "branch", "loop", "try", "with", "class body",
               "comprehension", "lambda", "nested function", "annotation"
    inner      "nested function", "lambda" or "comprehension" when the call is inside one (the outermost), else None
    tied       True when the call is tied to exactly one function or method of the package
    to         the id it is tied to; for a call known to go outside the package, the outside name; else None
    kind       "function" (module.function) or "method" (Class.method, the class that defines it); None when not tied
    constructs for a call of a class of the package (an object is made): the class, whatever was tied. Such a call
               is tied to the __init__ it runs (Class.__init__, of the class or of the class above that defines
               it), when that is certain. When no class of the package gives the class an __init__, the call runs
               one from outside (builtins.object.__init__) and is listed as going outside. It is not tied when the
               __new__ the class gets is not a builtin's (the class, or a class above it, defines __new__), when
               its metaclass is not the plain one (type, or abc.ABCMeta), or when the __init__ is made by a
               decorator and has no def ("constructor", "no-def").
    by         "name": our own reading of the names and mypy's agree on what the name is;
               "type": the target rests on mypy's type for the object the call is made on (unproved)
    receiver   for a method tied by the object's class: that class (the method may be defined above it); for a
               call of a class, the class
    via        "super" for a call through super(), else None
    reason     when not tied, why (one of REASONS); "why" says it in words; "candidates" lists the targets it
               could be, where known
A call that goes outside the package (a builtin, the standard library, a module that is not in the package) is
"not tied" with the reason "outside" and the outside name under "to". That is a finding as strong as a tie (it
says the call is no method of the package), so it is made under the same rules.

THE RULE: a call is tied only when the target is certain; in doubt it is not tied and says why. What "certain"
means here, and what is done about each way of being wrong that is known:
  - The analysed code is never imported or run. mypy (the pinned build, as in mypy_facts.py: no cache, no
    configuration file, no installed packages) binds the names and types the objects; our own reading of the
    syntax tree counts bindings and reads the names again.
  - A name bound more than once in its scope is never trusted (a function or class defined twice, in two
    branches, imported twice, a variable assigned twice, a parameter assigned again): mypy reads the first
    binding and Python runs the last. The same for a name declared global or nonlocal. A name that the file does
    not bind itself is looked for in its star imports: when exactly one of them, from a module of the package, has
    the name, the name is read on there; when none can have it, it is a builtin; in any other case (a star import
    from outside the package, two that have the name, the file binding it as well) it is not trusted.
  - A function, class or Class.method called by name ("by": "name") is tied only when our own following of the
    imports ends at the same def or class statement as mypy's.
  - A method called on an object ("by": "type") is tied only when every class the object could be, by mypy's
    type, and every class of the package below those, finds the method in one and the same class. A method that a
    subclass overrides is therefore not tied when called on the base type ("overridden"; the candidates are
    listed). The type of an attribute (self.x.m()) is the declared one, not one mypy narrowed. A class with a base
    mypy cannot see is trusted only for the methods it defines itself. An object reached through a variable of a
    module of the package (mod.registry.add()) is trusted only when that module binds the variable once.
  - "Outside" is said when mypy binds the called name to a function, class or other name of a module that is not in
    the package (and the name's one binding in the file is not in doubt), when the method is found in a class
    defined outside the package (under the rule for methods above: no class of the package below the object's
    class may have the method), or, where mypy knows nothing of a module (it is not installed), when the call is
    written as a name imported from it or one attribute of such a name (requests.get(...)).
  - A method is not tied when its name is assigned as an attribute anywhere it could matter (x.name = ..., del,
    setattr with a constant name), when its class defines the name twice (defs marked @overload before the one
    def that is run do not count), when it is a property, when its def or
    its class has a decorator not known to leave the name alone (ALLOWED_DECORATORS), or when its class has two
    class statements.
  - super().m() is tied only when, in the class and in every class of the package below it, the next class in
    line that has m is the same one. super(Class, self) and super() inside inner code are not tied.
  - getattr(x, name)(), a call of what another call returned, of a subscript, of a variable or attribute that
    holds a function, of a nested function: not tied, each with its reason.
  - A call on a line on which mypy reports an error about names or types (also one silenced by "type: ignore")
    is not tied by mypy's type for the object; nor is a call through an attribute that is assigned on such a line.
What stays assumed, and is not checked: mypy's types are right where mypy reports no error (an annotation can be
wrong; a value of type Any can flow into a typed place); no class outside the package overrides a method of the
package; nothing is replaced while the program runs by means this module cannot see (setattr with a computed
name, a module's dictionary, a metaclass, __getattr__, __class__ assignment); a decorator on the list returns
something that calls the function it was given.
"""
from __future__ import annotations

import ast
import hashlib
import json
import os
import sys
from pathlib import Path

from . import mypy_facts, reader
from .extract import _module_name

SWITCH = "SPECTRACER_CALL_FACTS"
_FUNC = (ast.FunctionDef, ast.AsyncFunctionDef)
_COMP = (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)
_INNER = ("nested function", "lambda", "comprehension")
REASONS = ("outside", "rebound", "global", "star-import", "overridden", "untyped", "variable", "attribute", "property",
           "decorated", "defined-twice", "no-def", "constructor", "assigned", "getattr", "call-result", "subscript", "expression", "nested-function",
           "super", "outside-base", "no-member", "protocol", "alias", "disagree", "mypy-error", "not-read")
ALLOWED_DECORATORS = frozenset({
    "builtins.staticmethod", "builtins.classmethod", "abc.abstractmethod", "abc.abstractclassmethod", "abc.abstractstaticmethod",
    "typing.final", "typing_extensions.final", "typing.override", "typing_extensions.override",
    "functools.lru_cache", "functools.cache", "contextlib.contextmanager", "contextlib.asynccontextmanager",
    # on a class: the class statement still binds the class itself
    "dataclasses.dataclass", "functools.total_ordering", "typing.runtime_checkable", "typing_extensions.runtime_checkable", "enum.unique"})
_ERROR_CODES = mypy_facts._CODES + ("union-attr", "has-type", "assignment", "no-redef", "used-before-def")
_SEEN: dict[tuple, str] = {}        # results already read in this process, by the exact content of the files


def mode(value: str | None = None) -> str:
    """The setting of the switch: the argument, else SPECTRACER_CALL_FACTS, else "off"."""
    chosen = value if value is not None else (os.environ.get(SWITCH) or "off")
    if chosen not in ("on", "off"):
        raise ValueError(f"call_facts must be 'on' or 'off', not {chosen!r}")
    return chosen


# ---- our own reading of the syntax tree: scopes, bindings, where each call sits ----

class _Scope:
    """One scope of a file and the names bound in it: name -> one entry per binding, (kind, what).
    kind: "def", "class", "import" (what: the dotted name imported), "param", "store"."""

    def __init__(self, kind: str, prefix: str, node: ast.AST | None = None) -> None:
        self.kind, self.prefix, self.node = kind, prefix, node
        self.names: dict[str, list[tuple]] = {}
        self.globals: set[str] = set()
        self.nonlocals: set[str] = set()
        self.stars: list[str] = []          # the modules of "from module import *", as dotted names

    def add(self, name: str, kind: str, what=None) -> None:
        self.names.setdefault(name, []).append((kind, what))


def _bind(scope: _Scope, nodes: list, module: str, is_package: bool) -> None:
    """Fill a scope with the bindings made by the given nodes, not going into the scopes written inside."""
    todo = list(nodes)
    while todo:
        node = todo.pop()
        if isinstance(node, _FUNC):
            scope.add(node.name, "def", node)
            todo += node.decorator_list + node.args.defaults + [d for d in node.args.kw_defaults if d is not None]
            continue
        if isinstance(node, ast.ClassDef):
            scope.add(node.name, "class", node)
            todo += node.decorator_list + node.bases + [k.value for k in node.keywords]
            continue
        if isinstance(node, ast.Lambda):
            todo += node.args.defaults + [d for d in node.args.kw_defaults if d is not None]
            continue
        if isinstance(node, _COMP):
            todo.append(node.generators[0].iter)
            for sub in ast.walk(node):          # a := inside a comprehension binds in the scope around it
                if isinstance(sub, ast.NamedExpr) and isinstance(sub.target, ast.Name):
                    scope.add(sub.target.id, "store")
            continue
        if isinstance(node, ast.Name):
            if isinstance(node.ctx, (ast.Store, ast.Del)):
                scope.add(node.id, "store")
        elif isinstance(node, ast.Import):
            for alias in node.names:
                scope.add(alias.asname or alias.name.split(".")[0], "import", alias.name if alias.asname else alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                parts = module.split(".")
                keep = len(parts) - node.level + (1 if is_package else 0)
                base = ".".join(parts[:keep] + ([base] if base else []))
            for alias in node.names:
                if alias.name == "*":
                    scope.stars.append(base)
                else:
                    scope.add(alias.asname or alias.name, "import", f"{base}.{alias.name}" if base else alias.name)
        elif isinstance(node, ast.ExceptHandler) and node.name:
            scope.add(node.name, "store")
        elif isinstance(node, (ast.MatchAs, ast.MatchStar)) and node.name:
            scope.add(node.name, "store")
        elif isinstance(node, ast.MatchMapping) and node.rest:
            scope.add(node.rest, "store")
        elif isinstance(node, ast.Global):
            scope.globals.update(node.names)
        elif isinstance(node, ast.Nonlocal):
            scope.nonlocals.update(node.names)
        todo += list(ast.iter_child_nodes(node))


def _parameters(args: ast.arguments) -> list[str]:
    return [a.arg for a in args.posonlyargs + args.args + args.kwonlyargs + ([args.vararg] if args.vararg else []) + ([args.kwarg] if args.kwarg else [])]


class _File:
    """One file of the package as our own reading has it: its functions and methods with their call sites (each
    still holding its syntax node and its scopes), and the scopes of the module and of every class."""

    def __init__(self, module: str, rel: str, tree: ast.Module, is_package: bool) -> None:
        self.module, self.rel, self.tree, self.is_package = module, rel, tree, is_package
        self.owners: list[dict] = []
        self.classes: dict[str, list[_Scope]] = {}             # class id -> the scope of each class statement that gives it
        self.class_at: dict[tuple, str] = {}                   # (line, name) of a class statement -> class id
        self.stores: list[tuple] = []                          # attribute writes: (name, key of the attribute node, line)
        self.set_by_name: set[str] = set()                     # setattr(x, "name", ...) and delattr(x, "name")
        self.declared_global = {name for node in ast.walk(tree) if isinstance(node, ast.Global) for name in node.names}
        self.top = _Scope("module", module, tree)
        _bind(self.top, tree.body, module, is_package)
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute) and isinstance(node.ctx, (ast.Store, ast.Del)):
                self.stores.append((node.attr, _key(node), node.lineno))
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ("setattr", "delattr") \
                    and len(node.args) >= 2 and isinstance(node.args[1], ast.Constant) and isinstance(node.args[1].value, str):
                self.set_by_name.add(node.args[1].value)
        self._outside(tree.body, [self.top], None)

    # -- finding the functions and methods --

    def _class(self, node: ast.ClassDef, scopes: list[_Scope]) -> _Scope:
        cid = f"{scopes[-1].prefix}.{node.name}"
        scope = _Scope("class", cid, node)
        _bind(scope, node.body, self.module, self.is_package)
        self.classes.setdefault(cid, []).append(scope)
        self.class_at[(node.lineno, node.name)] = cid
        return scope

    def _function(self, node, scopes: list[_Scope], cid: str | None) -> None:
        """A def at the top of the module or in a class body: a record of its own."""
        fid = f"{scopes[-1].prefix}.{node.name}"
        scope = _Scope("function", f"{fid}.<locals>", node)
        for name in _parameters(node.args):
            scope.add(name, "param")
        _bind(scope, node.body, self.module, self.is_package)
        owner = {"id": fid, "module": self.module, "class": cid, "name": node.name, "file": self.rel, "line": node.lineno,
                 "defined": 1, "sites": [], "_node": node}
        self.owners.append(owner)
        walk = _Sites(self, owner)
        walk.block(node.body, (), scopes + [scope])
        owner["sites"].sort(key=lambda s: s["_key"])
        for n, site in enumerate(owner["sites"]):
            site["order"] = n

    def _outside(self, body: list, scopes: list[_Scope], cid: str | None) -> None:
        """Statements that are in no function: of the module, or of a class body at module level (cid)."""
        for stmt in body:
            if isinstance(stmt, _FUNC):
                self._function(stmt, scopes, cid)
            elif isinstance(stmt, ast.ClassDef):
                scope = self._class(stmt, scopes)
                self._outside(stmt.body, scopes + [scope], scope.prefix)
            else:
                inner = reader._blocks(stmt)
                if inner:
                    self._outside(inner, scopes, cid)


def _key(node: ast.AST) -> tuple:
    return (node.lineno, node.col_offset, node.end_lineno, node.end_col_offset)


class _Sites:
    """Walks the body of one function or method and lists its calls, each with what it is inside."""

    def __init__(self, file: _File, owner: dict) -> None:
        self.file, self.owner, self.ran = file, owner, 0

    def block(self, body: list, ctx: tuple, scopes: list[_Scope]) -> None:
        for stmt in body:
            self.visit(stmt, ctx, scopes)

    def each(self, nodes, ctx: tuple, scopes: list[_Scope]) -> None:
        for node in nodes:
            if node is not None:
                self.visit(node, ctx, scopes)

    def visit(self, node: ast.AST, ctx: tuple, scopes: list[_Scope]) -> None:
        f, m = self.file, self.file.module
        if isinstance(node, ast.Call):
            self.each([node.func] + node.args + [k.value for k in node.keywords], ctx, scopes)
            inner = next((c for c in ctx if c in _INNER), None)
            self.owner["sites"].append({
                "order": 0, "runs": self.ran, "line": node.lineno, "column": node.col_offset, "text": ast.unparse(node.func)[:80],
                "straight": not ctx, "inside": list(ctx), "inner": inner,
                "_key": _key(node), "_node": node, "_scopes": scopes})
            self.ran += 1
        elif isinstance(node, _FUNC):
            if scopes[-1].kind == "class":          # a method of a class written inside this function: a record of its own
                f._function(node, scopes, scopes[-1].prefix)
                return
            self.each(node.decorator_list + node.args.defaults + node.args.kw_defaults, ctx, scopes)
            scope = _Scope("function", f"{scopes[-1].prefix}.{node.name}.<locals>", node)
            for name in _parameters(node.args):
                scope.add(name, "param")
            _bind(scope, node.body, m, f.is_package)
            notes = [a.annotation for a in node.args.posonlyargs + node.args.args + node.args.kwonlyargs] + [node.returns]
            notes += [a.annotation for a in (node.args.vararg, node.args.kwarg) if a is not None]
            self.each(notes, ctx + ("annotation",), scopes)
            self.block(node.body, ctx + ("nested function",), scopes + [scope])
        elif isinstance(node, ast.Lambda):
            self.each(node.args.defaults + node.args.kw_defaults, ctx, scopes)
            scope = _Scope("lambda", scopes[-1].prefix, node)
            for name in _parameters(node.args):
                scope.add(name, "param")
            self.visit(node.body, ctx + ("lambda",), scopes + [scope])
        elif isinstance(node, ast.ClassDef):
            self.each(node.decorator_list + node.bases + [k.value for k in node.keywords], ctx, scopes)
            scope = f._class(node, scopes)
            self.block(node.body, ctx + ("class body",), scopes + [scope])
        elif isinstance(node, _COMP):
            scope = _Scope("comprehension", scopes[-1].prefix, node)
            for generator in node.generators:
                _bind(scope, [generator.target], m, f.is_package)
            self.visit(node.generators[0].iter, ctx, scopes)
            inside, within = ctx + ("comprehension",), scopes + [scope]
            for n, generator in enumerate(node.generators):
                self.each(([generator.iter] if n else []) + generator.ifs, inside, within)
            self.each([node.key, node.value] if isinstance(node, ast.DictComp) else [node.elt], inside, within)
        elif isinstance(node, ast.If):
            self.visit(node.test, ctx, scopes)
            self.block(node.body + node.orelse, ctx + ("branch",), scopes)
        elif isinstance(node, (ast.For, ast.AsyncFor)):
            self.each([node.iter, node.target], ctx, scopes)
            self.block(node.body + node.orelse, ctx + ("loop",), scopes)
        elif isinstance(node, ast.While):
            self.visit(node.test, ctx + ("loop",), scopes)
            self.block(node.body + node.orelse, ctx + ("loop",), scopes)
        elif isinstance(node, (ast.Try, getattr(ast, "TryStar", ast.Try))):
            inside = ctx + ("try",)
            self.block(node.body, inside, scopes)
            for handler in node.handlers:
                self.each([handler.type], inside, scopes)
                self.block(handler.body, inside, scopes)
            self.block(node.orelse + node.finalbody, inside, scopes)
        elif isinstance(node, (ast.With, ast.AsyncWith)):
            for item in node.items:
                self.each([item.context_expr, item.optional_vars], ctx, scopes)
            self.block(node.body, ctx + ("with",), scopes)
        elif isinstance(node, ast.Match):
            self.visit(node.subject, ctx, scopes)
            for case in node.cases:
                self.each([case.pattern, case.guard], ctx + ("branch",), scopes)
                self.block(case.body, ctx + ("branch",), scopes)
        elif isinstance(node, ast.IfExp):
            self.visit(node.test, ctx, scopes)
            self.each([node.body, node.orelse], ctx + ("branch",), scopes)
        elif isinstance(node, ast.BoolOp):
            self.visit(node.values[0], ctx, scopes)
            self.each(node.values[1:], ctx + ("branch",), scopes)
        elif isinstance(node, ast.Compare) and len(node.comparators) > 1:
            self.each([node.left, node.comparators[0]], ctx, scopes)
            self.each(node.comparators[1:], ctx + ("branch",), scopes)
        elif isinstance(node, ast.Assert):
            self.visit(node.test, ctx, scopes)
            self.each([node.msg], ctx + ("branch",), scopes)
        else:
            self.each(ast.iter_child_nodes(node), ctx, scopes)


def _look(scopes: list[_Scope], name: str):
    """Where Python finds a name written in the innermost of the scopes: (scope, bindings), ("nonlocal", None), or
    None when no scope of the file binds it (a builtin, or a name from a star import)."""
    for n in range(len(scopes) - 1, -1, -1):
        scope = scopes[n]
        if scope.kind == "class" and n != len(scopes) - 1:
            continue                                # names of a class body are not seen from the functions inside it
        if name in scope.globals:
            return scopes[0], scopes[0].names.get(name, [])
        if name in scope.nonlocals:
            return "nonlocal", None
        if name in scope.names:
            return scope, scope.names[name]
    return None


def _root(node: ast.expr) -> ast.expr:
    """The expression a chain starts from: self in self.a.b(), f in f().m, table in table[k].m."""
    while True:
        if isinstance(node, ast.Attribute):
            node = node.value
        elif isinstance(node, ast.Call):
            node = node.func
        elif isinstance(node, ast.Subscript):
            node = node.value
        else:
            return node


def _dotted(node: ast.expr) -> list[str] | None:
    parts: list[str] = []
    while isinstance(node, ast.Attribute):
        parts.insert(0, node.attr)
        node = node.value
    return [node.id] + parts if isinstance(node, ast.Name) else None


def _no(reason: str, why: str, **more) -> dict:
    return {"tied": False, "reason": reason, "why": why, **more}


# ---- the reading as a whole ----

class _Reading:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.files: dict[str, _File] = {}
        self.skipped: list[dict] = []
        self.m = mypy_facts._Mypy()
        read, self.skipped = reader.package_files(root, True)
        sources: dict[str, Path] = {}
        for path, _, tree in read:
            module = _module_name(root, path)
            sources[module] = path
            self.files[module] = _File(module, path.relative_to(root.parent).as_posix(), tree, path.name == "__init__.py")
        self.sources = sources
        self.result, self.failed, self.options = mypy_facts._build(self.m, sources)
        self.types = self.result.types

        # mypy's errors by file and line, those silenced by a "type: ignore" comment among them
        by_path = {str(path): module for module, path in sources.items()}
        self.errors: dict[str, dict[int, set[str]]] = {module: {} for module in sources}
        for line in self.result.errors:
            found = mypy_facts._ERROR_LINE.match(line)
            if found and found.group(1) in by_path:
                self.errors[by_path[found.group(1)]].setdefault(int(found.group(2)), set()).add(found.group(4) or "error")
        for file, lines in self.result.manager.errors.used_ignored_lines.items():
            if os.path.abspath(file) in by_path:
                for number, codes in lines.items():
                    self.errors[by_path[os.path.abspath(file)]].setdefault(number, set()).update(codes or ["error"])

        # mypy's trees: every call and every attribute by its place, every class statement
        n = self.m.nodes
        self.calls: dict[str, dict[tuple, object]] = {}
        self.members: dict[str, dict[tuple, object]] = {}
        self.cid: dict[str, str] = {}               # mypy's full name of a class of the package -> the tool's id
        self.info: dict[str, object] = {}           # the tool's id -> mypy's class
        infos: list = []
        reading = self

        class Collect(self.m.traverser.TraverserVisitor):
            def __init__(self, module: str) -> None:
                super().__init__()
                self.module = module
                self.calls: dict[tuple, object] = {}
                self.members: dict[tuple, object] = {}

            def visit_call_expr(self, o) -> None:
                key = (o.line, o.column, o.end_line, o.end_column)
                self.calls[key] = o if self.calls.get(key, o) is o else None        # two calls at one place: neither is used
                super().visit_call_expr(o)

            def visit_member_expr(self, o) -> None:
                key = (o.line, o.column, o.end_line, o.end_column)
                self.members[key] = o if self.members.get(key, o) is o else None
                super().visit_member_expr(o)

            def visit_class_def(self, o) -> None:
                mine = reading.files[self.module].class_at.get((o.line, o.name))
                if mine is not None and o.info is not None and not isinstance(o.info, n.FakeInfo):
                    reading.cid[o.info.fullname] = mine
                    reading.info.setdefault(mine, o.info)
                    infos.append(o.info)
                super().visit_class_def(o)

        for module in sorted(sources):
            tree = self.result.files.get(module) if module not in self.failed else None
            if tree is None:
                self.failed.setdefault(module, "mypy gave no tree for this file")
                continue
            collect = Collect(module)
            try:
                tree.accept(collect)
            except RecursionError:
                self.failed[module] = "expression nested too deeply to walk"
                continue
            self.calls[module], self.members[module] = collect.calls, collect.members

        # every class of the package below each class (by mypy's line of ancestors), the class itself included
        self.below: dict[str, list] = {}
        for info in infos:
            for base in info.mro:
                self.below.setdefault(base.fullname, []).append(info)

        # attribute writes: the name, and the classes of the object written to where mypy gives them
        self.assigned: dict[str, list] = {}         # name -> one entry per write: None (object unknown) or the classes' ancestors
        self.assigned_badly: set[str] = set()       # names of attributes written on a line mypy has an error on
        for module, file in self.files.items():
            for name in file.set_by_name:
                self.assigned.setdefault(name, []).append(None)
            for name, key, line in file.stores:
                if self.errors[module].get(line):
                    self.assigned_badly.add(name)
                member = self.members.get(module, {}).get(key)
                found = self.classes_of(self.types.get(member.expr)) if member is not None else None
                self.assigned.setdefault(name, []).append(None if not found or isinstance(found, dict)
                                                          else {base.fullname for info in found for base in info.mro})

    # -- mypy's types --

    def classes_of(self, typ, depth: int = 0):
        """The classes a value of this type can be an object of (or, for a class object, be), as mypy's classes,
        None apart; or a refusal (a dict) when the type does not say."""
        t = self.m.types
        if typ is None or depth > 6:
            return _no("untyped", "mypy gives no type for the object")
        typ = t.get_proper_type(typ)
        if isinstance(typ, t.Instance):
            return [typ.type]
        if isinstance(typ, t.UnionType):
            found: list = []
            for item in typ.items:
                item = t.get_proper_type(item)
                if isinstance(item, t.NoneType):
                    continue
                more = self.classes_of(item, depth + 1)
                if isinstance(more, dict):
                    return more
                found += [info for info in more if info not in found]
            return found or _no("untyped", "the object is None by mypy's type")
        if isinstance(typ, t.TypeType):
            return self.classes_of(typ.item, depth + 1)
        if isinstance(typ, t.TypeVarType):
            if typ.values:
                return self.classes_of(t.UnionType(list(typ.values)), depth + 1)
            return self.classes_of(typ.upper_bound, depth + 1)
        if isinstance(typ, (t.CallableType, t.Overloaded)):
            if typ.is_type_obj():
                return [typ.type_object()]
            return self.classes_of(typ.fallback, depth + 1)
        if isinstance(typ, t.TupleType):
            return self.classes_of(typ.partial_fallback, depth + 1)
        if isinstance(typ, (t.LiteralType, t.TypedDictType)):
            return self.classes_of(typ.fallback, depth + 1)
        if isinstance(typ, t.AnyType):
            return _no("untyped", "mypy has no type for the object (Any)")
        return _no("untyped", f"mypy's type for the object names no class ({type(typ).__name__})")

    def receiver_type(self, expr):
        """mypy's type for the object a method is called on. For an attribute (a.b) the declared type of b, where mypy
        has one: a type narrowed by a test may no longer hold once other code has run."""
        n, t = self.m.nodes, self.m.types
        typ = self.types.get(expr)
        if isinstance(expr, n.MemberExpr):
            owners = self.classes_of(self.types.get(expr.expr))
            if isinstance(owners, list) and len(owners) == 1:
                symbol = owners[0].get(expr.name)
                node = symbol.node if symbol is not None else None
                if isinstance(node, n.Var) and node.type is not None:
                    return node.type
                if isinstance(node, n.Decorator) and node.func.is_property:
                    declared = t.get_proper_type(node.func.type) if node.func.type is not None else None
                    if isinstance(declared, t.CallableType):
                        return declared.ret_type
        return typ

    def name_of(self, info) -> str:
        return self.cid.get(info.fullname, info.fullname)

    def decorators_ok(self, decorators: list) -> str | None:
        """None when every decorator is known to leave the name standing for the def or class; else the first that is not."""
        n = self.m.nodes
        for d in decorators:
            ref = d.callee if isinstance(d, n.CallExpr) else d
            if not (isinstance(ref, n.RefExpr) and ref.fullname in ALLOWED_DECORATORS):
                return mypy_facts._text(self.m, d)
        return None

    def one_def(self, node, entries: list):
        """The one def a name stands for in its scope, as mypy's node, or None when the name is bound in any other
        way: one def and nothing else; or defs marked @overload followed by the one def that is run (the marked
        ones only say the types, and the last def replaces them)."""
        n = self.m.nodes
        if any(kind != "def" for kind, _ in entries):
            return None
        if isinstance(node, n.OverloadedFuncDef):
            marked = all(isinstance(item, n.Decorator) and any(isinstance(d, n.RefExpr) and d.fullname in ("typing.overload", "typing_extensions.overload")
                                                               for d in item.original_decorators) for item in node.items)
            return node.impl if node.impl is not None and marked and len(entries) == len(node.items) + 1 else None
        return node if len(entries) == 1 else None

    # -- our own following of names (the second reading of a name) --

    def follow(self, dotted: list[str], depth: int = 0):
        """What a dotted name written from the top of the package stands for, by the files alone:
        ("function", id), ("class", id), ("module", id), ("outside", dotted name), or None when it cannot be said."""
        if depth > 20:
            return None
        cut = next((n for n in range(len(dotted), 0, -1) if ".".join(dotted[:n]) in self.files), 0)
        if not cut:
            if self.root.name in dotted:
                return None                 # the package's own folder inside a longer path: it may be this package
            return ("outside", ".".join(dotted))
        module, rest = ".".join(dotted[:cut]), dotted[cut:]
        if not rest:
            return ("module", module)
        file = self.files[module]
        entries = file.top.names.get(rest[0])
        brought = self.brought(file, rest[0], depth + 1)
        if not entries and isinstance(brought, str):        # the name comes from one star import: read on there
            return self.follow(brought.split(".") + rest, depth + 1)
        if not entries or len(entries) != 1 or rest[0] in file.declared_global or brought is not None:
            return None
        kind, what = entries[0]
        if kind == "import":
            return self.follow(what.split(".") + rest[1:], depth + 1)
        if kind == "def":
            return ("function", f"{module}.{rest[0]}") if len(rest) == 1 else None
        if kind == "class":
            return self.down(f"{module}.{rest[0]}", rest[1:])
        return None

    def down(self, cid: str, rest: list[str]):
        """A class and the names after it: the class itself, or a class written in its body."""
        for name in rest:
            scopes = self.files_class(cid)
            entries = scopes[0].names.get(name) if scopes and len(scopes) == 1 else None
            if not entries or len(entries) != 1 or entries[0][0] != "class":
                return None
            cid = f"{cid}.{name}"
        return ("class", cid)

    def files_class(self, cid: str) -> list[_Scope] | None:
        for file in self.files.values():
            if cid in file.classes:
                return file.classes[cid]
        return None

    def by_syntax(self, parts: list[str], scope: _Scope, entry: tuple):
        """What a dotted name written at a call site stands for, by our own reading, given the one binding of its
        first part."""
        kind, what = entry
        if kind == "import":
            return self.follow(what.split(".") + parts[1:])
        if kind == "def":
            if scope.kind == "module" and len(parts) == 1:
                return ("function", f"{scope.prefix}.{parts[0]}")
            return None
        if kind == "class":
            return self.down(f"{scope.prefix}.{parts[0]}", parts[1:])
        return None

    # -- tying one call --

    def binds(self, module: str, name: str, seen: set) -> bool | None:
        """Whether a module of the package has the name at its top, bound there or brought in by its own star
        imports; None when that cannot be said (a star import from outside the package)."""
        if module in seen:
            return False
        seen.add(module)
        file = self.files[module]
        if name in file.top.names:
            return True
        for source in file.top.stars:
            if source not in self.files:
                return None
            inner = self.binds(source, name, seen)
            if inner is None or inner:
                return inner
        return False

    def brought(self, file: _File, name: str, depth: int = 0):
        """What the star imports of a file say of a name: None when none of them can bring it in, the one module
        that does (a str; the first, when several have it and it is the same thing in each by our own
        reading), or False when it cannot be said (a star import from outside the package, or two that have the name
        for different things). Every name at the top of the module counts, also one that __all__ or a leading
        underscore keeps back: where that makes our reading differ from mypy's, the call is not tied."""
        found = []
        for source in file.top.stars:
            has = self.binds(source, name, set()) if source in self.files else None
            if has is None:
                return False
            if has and source not in found:
                found.append(source)
        if len(found) > 1:
            if depth > 20:
                return False
            ends = {self.follow(source.split(".") + [name], depth + 1) for source in found}
            if len(ends) != 1 or None in ends:
                return False
        return found[0] if found else None

    def guard(self, file: _File, scopes: list[_Scope], name: str):
        """The one binding of a name as (scope, entry), (None, None) for a name no scope of the file binds, or a
        refusal (a dict) when the name is not to be trusted."""
        found = _look(scopes, name)
        brought = self.brought(file, name) if file.top.stars and (found is None or found[0] is file.top) else None
        if found is None:
            if brought is False:
                return _no("star-import", f"{name} is bound nowhere in the file, and a star import could bring it in")
            if brought is not None:
                return file.top, ("import", f"{brought}.{name}")
            return None, None
        if brought is not None:
            scope, entries = found
            same = None
            if brought and len(entries) == 1 and entries[0][0] == "import":       # an import of the very thing the star import brings
                same = self.follow(entries[0][1].split("."))
                same = same if same is not None and same == self.follow(brought.split(".") + [name]) else None
            if same is None:
                return _no("star-import", f"{name} is bound in the file and a star import could bring it in as well")
        scope, entries = found
        if scope == "nonlocal":
            return _no("global", f"{name} is declared nonlocal")
        if len(entries) != 1:
            return _no("rebound", f"{name} is bound {len(entries)} times in its scope")
        if scope.kind == "module" and name in file.declared_global:
            return _no("global", f"{name} is declared global in a function of the file")
        return scope, entries[0]

    def tie(self, file: _File, owner: dict, site: dict) -> dict:
        n = self.m.nodes
        call, scopes = site["_node"], site["_scopes"]
        func = call.func
        if isinstance(func, ast.Call):
            if isinstance(func.func, ast.Name) and func.func.id == "getattr":
                return _no("getattr", "what getattr(...) gives is called")
            return _no("call-result", "what another call returned is called")
        if isinstance(func, ast.Subscript):
            return _no("subscript", "an item of a container is called")
        if not isinstance(func, (ast.Name, ast.Attribute)):
            return _no("expression", f"a {type(func).__name__} is called")

        # the name the chain starts from must have one binding
        start, bound = _root(func), (None, None)
        if isinstance(start, ast.Name):
            bound = self.guard(file, scopes, start.id)
            if isinstance(bound, dict):
                return bound
        scope, entry = bound
        parts = _dotted(func)
        if entry is not None and parts is not None and len(parts) == 1:
            if entry[0] == "def" and scope.kind != "module":
                return _no("nested-function", f"{parts[0]} is a function defined inside this one")
            if entry[0] in ("store", "param"):
                return _no("variable", f"{parts[0]} is a variable; what it holds is called")

        if parts == ["super"] and entry is None:
            return {"tied": False, "reason": "outside", "why": "the builtin super", "to": "builtins.super", "by": "name"}
        made = self.calls.get(file.module, {}).get(site["_key"])
        if made is None:
            return self.known_import(parts, scope, entry) or _no("not-read", "mypy has no such call at this place (a file or block it did not read)")
        callee = made.callee
        if isinstance(callee, n.RefExpr) and callee.node is not None:       # a name: read twice, by mypy and by us
            return self.tie_name(file, callee, parts, scope, entry)
        if isinstance(callee, n.MemberExpr) and isinstance(callee.expr, n.RefExpr) and isinstance(callee.expr.node, n.TypeInfo):
            return self.tie_member(file, callee, func, scope, entry)        # Class.name(...): the class is a name
        # from here on the target rests on mypy's types
        codes = sorted(code for line in range(call.lineno, (call.end_lineno or call.lineno) + 1)
                       for code in self.errors[file.module].get(line, ()) if code in _ERROR_CODES)
        if codes:
            return self.known_import(parts, scope, entry) or _no("mypy-error", f"mypy reports an error on this line ({', '.join(dict.fromkeys(codes))})")
        if isinstance(callee, n.SuperExpr):
            return self.tie_super(owner, site, callee, func)
        if isinstance(callee, n.MemberExpr):
            return self.tie_member(file, callee, func, scope, entry) if not isinstance(callee.expr, n.SuperExpr) else _no("super", "an attribute of super() is called")
        return self.known_import(parts, scope, entry) or _no("not-read", "mypy did not say what the name is")

    def known_import(self, parts, scope, entry) -> dict | None:
        """A call mypy says nothing of, written as a name imported from outside the package, or one attribute of
        such a name (requests.get): it goes outside."""
        if parts is None or entry is None or entry[0] != "import":
            return None
        imported = entry[1].split(".")
        found = self.follow(imported)
        if found is not None and found[0] == "outside" and len(parts) <= 2:
            return {"tied": False, "reason": "outside", "why": "imported from outside the package", "to": ".".join(imported + parts[1:]), "by": "name"}
        return None

    def tie_name(self, file: _File, callee, parts, scope, entry) -> dict:
        """A call of a plain or dotted name that mypy bound to a definition."""
        n = self.m.nodes
        node = callee.node
        if isinstance(node, (n.Var, n.TypeAlias)):
            home = node.fullname.rpartition(".")[0]
            if home and home not in self.files and home in self.result.files:        # a name of a module outside the package
                return {"tied": False, "reason": "outside", "why": "a name of a module outside the package", "to": node.fullname, "by": "name"}
            if isinstance(node, n.Var):
                return _no("variable", f"{callee.name} is a variable; what it holds is called")
            return _no("alias", f"{callee.name} is another name given to a type")
        if isinstance(node, n.TypeInfo):
            return self.tie_class(node, parts, scope, entry)
        if not isinstance(node, (n.FuncDef, n.Decorator, n.OverloadedFuncDef)):
            return _no("not-read", f"mypy bound the name to a {type(node).__name__}")
        if isinstance(callee, n.NameExpr) and callee.kind == n.LDEF:
            return _no("nested-function", f"{callee.name} is a function defined inside this one")
        full = node.fullname
        module, _, name = full.rpartition(".")
        if module not in self.files:
            if module in self.result.files or not module:
                return {"tied": False, "reason": "outside", "why": "defined outside the package", "to": full, "by": "name"}
            return _no("not-read", f"mypy names {full}, in no file it read")
        target = self.files[module]
        entries = target.top.names.get(name, [])
        node = self.one_def(node, entries)
        if node is None:
            return _no("defined-twice", f"{full} is bound {len(entries)} times at the top of its module")
        if name in target.declared_global:
            return _no("global", f"{name} is declared global in a function of its module")
        if isinstance(node, n.Decorator):
            bad = self.decorators_ok(node.original_decorators)
            if bad is not None:
                return _no("decorated", f"{full} is decorated with {bad}, which may put something else under the name")
        mine = self.by_syntax(parts, scope, entry) if parts is not None and entry is not None else None
        if mine != ("function", full):
            return _no("disagree", f"mypy reads {full}; our own reading of the names does not end there")
        return {"tied": True, "to": full, "kind": "function", "by": "name"}

    def class_ok(self, info) -> dict | None:
        """A refusal when a class of the package is not to be trusted as mypy read it."""
        cid = self.cid.get(info.fullname)
        scopes = self.files_class(cid) if cid is not None else None
        if not scopes:
            return _no("not-read", f"our own reading has no class statement for {info.fullname}")
        if len(scopes) != 1:
            return _no("defined-twice", f"{cid} has {len(scopes)} class statements")
        return None

    def tie_class(self, info, parts, scope, entry) -> dict:
        """A class called by its name: an object of it is made."""
        if info.fullname not in self.cid:
            if info.module_name in self.files:
                return _no("not-read", f"our own reading has no class statement for {info.fullname}")
            return {"tied": False, "reason": "outside", "why": "a class defined outside the package", "to": info.fullname, "by": "name"}
        bad = self.class_ok(info) or self.class_by_name(info, parts, scope, entry)
        if bad is not None:
            return {**bad, "constructs": self.cid[info.fullname]}
        return self.construct(info, "name")

    def construct(self, info, by: str | None) -> dict:
        """A class of the package is called: the __init__ that runs, when that is certain (see "constructs" in the
        module notes)."""
        cid = self.cid[info.fullname]
        meta = info.metaclass_type
        if meta is not None and meta.type.fullname not in ("builtins.type", "abc.ABCMeta"):
            return _no("constructor", f"{cid} has the metaclass {meta.type.fullname}, which decides what calling the class does", constructs=cid)
        new = self.find(info, "__new__")
        if isinstance(new, dict):
            return {**new, "constructs": cid}
        if new[0] is not None and new[0].module_name != "builtins":       # object's, or that of a builtin base (BaseException, int, tuple ...)
            return _no("constructor", f"{self.name_of(new[0])} defines __new__, which decides what calling {cid} does", constructs=cid)
        found = self.tie_method([info], "__init__", exact=True)
        found["constructs"] = cid
        if found.get("tied") or found.get("reason") == "outside":
            found["by"] = by
            if found.get("tied"):
                found["receiver"] = cid
            else:
                found["why"] = f"an object of {cid} is made; the __init__ that runs is not of the package"
        return found

    def class_by_name(self, info, parts, scope, entry) -> dict | None:
        """A refusal when a class named in the code is not, by our own reading, the class mypy says."""
        cid = self.cid[info.fullname]
        bad = self.decorators_ok(info.defn.decorators)
        if bad is not None:
            return _no("decorated", f"{cid} is decorated with {bad}, which may put something else under the name")
        mine = self.by_syntax(parts, scope, entry) if parts is not None and entry is not None else None
        if mine != ("class", cid):
            return _no("disagree", f"mypy reads {cid}; our own reading of the names does not end there")
        return None

    def find(self, info, name: str, after=None):
        """The first class in the line of ancestors of a class that has the name (after one given class, for
        super()): (class, what the name is there), (None, None) when none has it, or a refusal when a base that
        mypy cannot see could have it first."""
        line = info.mro
        if after is not None:
            if after not in line:
                return None, None
            line = line[line.index(after) + 1:]
        for base in line:
            if name in base.names:
                if info.fallback_to_any and (base is not info or after is not None):
                    return _no("outside-base", f"{self.name_of(info)} has a base mypy cannot see, which could define {name}")
                return base, base.names[name].node
        if info.fallback_to_any:
            return _no("outside-base", f"{self.name_of(info)} has a base mypy cannot see, which could define {name}")
        return None, None

    def tie_method(self, infos: list, name: str, exact: bool, after=None) -> dict:
        """The one definition a method name reaches from the given classes: from each of them alone (exact, a class
        named in the code), or from each and every class of the package below it (an object, whose class may be
        any of those)."""
        n = self.m.nodes
        reached: dict[str, tuple] = {}
        for info in infos:
            if info.is_protocol:
                return _no("protocol", f"{self.name_of(info)} is a protocol: any class with the method could be meant")
            if not info.mro:
                return _no("untyped", f"mypy has no line of ancestors for {self.name_of(info)}")
            family = [info] if exact else [info] + [sub for sub in self.below.get(info.fullname, []) if sub is not info]
            for member in family:
                found = self.find(member, name, after)
                if isinstance(found, dict):
                    return found
                base, node = found
                if base is None:
                    if member is info:
                        return _no("no-member", f"{self.name_of(info)} has no {name} that mypy knows")
                    return _no("overridden", f"{self.name_of(member)} does not reach {name} the same way")
                reached.setdefault(base.fullname, (base, node))
        if len(reached) != 1:
            names = sorted(f"{self.name_of(base)}.{name}" for base, _ in reached.values())
            return _no("overridden", f"the object's class decides which is called: {', '.join(names)}", candidates=names)
        base, node = next(iter(reached.values()))
        full = f"{self.name_of(base)}.{name}"
        if isinstance(node, n.Var):
            return _no("attribute", f"{full} is an attribute; what it holds is called")
        if isinstance(node, n.Decorator) and node.func.is_property:
            return _no("property", f"{full} is a property; what it gives is called")
        if isinstance(node, n.TypeInfo):
            if node.fullname not in self.cid:
                return _no("not-read", f"{full} is a class our own reading does not list") if base.fullname in self.cid else \
                    {"tied": False, "reason": "outside", "why": "a class defined outside the package", "to": node.fullname}
            return self.class_ok(node) or self.construct(node, None)
        if not isinstance(node, (n.FuncDef, n.Decorator, n.OverloadedFuncDef)):
            return _no("attribute", f"{full} is no def ({type(node).__name__})")
        if base.fullname not in self.cid:
            if base.module_name in self.files:
                return _no("not-read", f"our own reading has no class statement for {base.fullname}")
            return {"tied": False, "reason": "outside", "why": "a method of a class defined outside the package", "to": full}
        bad = self.class_ok(base)
        if bad is not None:
            return bad
        entries = self.files_class(self.cid[base.fullname])[0].names.get(name, [])
        if not entries:
            return _no("no-def", f"{full} has no def in the class body (it is made by a decorator, or by mypy)")
        node = self.one_def(node, entries)
        if node is None:
            return _no("defined-twice", f"{full} is bound {len(entries)} times in the class body")
        if isinstance(node, n.Decorator):
            bad_decorator = self.decorators_ok(node.original_decorators)
            if bad_decorator is not None:
                return _no("decorated", f"{full} is decorated with {bad_decorator}, which may put something else under the name")
        related = {b.fullname for b in base.mro} | {sub.fullname for sub in self.below.get(base.fullname, [])}
        for written in self.assigned.get(name, []):
            if written is None or written & related:
                return _no("assigned", f"an attribute named {name} is assigned somewhere in the package" + ("" if written else " (on an object of unknown class)"))
        return {"tied": True, "to": full, "kind": "method"}

    def tie_member(self, file: _File, callee, func: ast.Attribute, scope, entry) -> dict:
        """A call written x.name(...), where mypy did not bind x.name to a definition of a module."""
        n = self.m.nodes
        parts = _dotted(func)
        target = callee.expr
        if isinstance(target, n.RefExpr) and isinstance(target.node, n.TypeInfo):      # Class.name(...): the class is named
            info = target.node
            if info.fullname in self.cid:
                bad = self.class_ok(info) or self.class_by_name(info, parts[:-1] if parts else None, scope, entry)
                if bad is not None:
                    return bad
            found = self.tie_method([info], callee.name, exact=True)
            if found.get("tied") or found.get("reason") == "outside":
                found["by"] = "name"
                if found.get("tied") and info.fullname in self.cid:
                    found["receiver"] = self.cid[info.fullname]
            return found
        for part in ast.walk(func.value):
            if isinstance(part, ast.Attribute) and part.attr in self.assigned_badly:
                return _no("mypy-error", f"the attribute {part.attr} is assigned on a line mypy reports an error on")
        bad = self.variables_ok(target)
        if bad is not None:
            return bad
        infos = self.classes_of(self.receiver_type(target))
        if isinstance(infos, dict):
            return self.known_import(parts, scope, entry) or infos
        found = self.tie_method(infos, callee.name, exact=False)
        if found.get("tied") or found.get("reason") == "outside":
            found["by"] = "type"
            mine = [self.cid[info.fullname] for info in infos if info.fullname in self.cid]
            if found.get("tied") and len(mine) == 1 and len(infos) == 1 and "constructs" not in found:
                found["receiver"] = mine[0]
        return found

    def variables_ok(self, expr) -> dict | None:
        """A refusal when the object a method is called on is reached through a variable of a module of the package
        (mod.registry.add(), or registry.add() after "from mod import registry") that its module binds more than
        once: mypy types it by the first binding."""
        n = self.m.nodes
        while expr is not None:
            if isinstance(expr, n.RefExpr) and isinstance(expr.node, n.Var):
                home, _, name = expr.node.fullname.rpartition(".")
                if home in self.files:
                    entries = self.files[home].top.names.get(name, [])
                    if len(entries) != 1 or name in self.files[home].declared_global:
                        return _no("rebound", f"{expr.node.fullname} is bound {len(entries)} times at the top of its module, or declared global")
            expr = expr.expr if isinstance(expr, n.MemberExpr) else expr.callee if isinstance(expr, n.CallExpr) else \
                expr.base if isinstance(expr, n.IndexExpr) else None
        return None

    def tie_super(self, owner: dict, site: dict, callee, func: ast.expr) -> dict:
        """super().name(...): the next class in line that has the name, when it is the same one in the class and in
        every class of the package below it."""
        inner = func.value if isinstance(func, ast.Attribute) else None
        if not (isinstance(inner, ast.Call) and isinstance(inner.func, ast.Name) and inner.func.id == "super"):
            return _no("super", "super is not called by its plain name")
        if inner.args or inner.keywords:
            return _no("super", "super(...) with arguments is not followed")
        if site["inner"] is not None:
            return _no("super", f"super() inside a {site['inner']}")
        info = callee.info
        if info is None or owner["class"] is None or self.cid.get(info.fullname) != owner["class"]:
            return _no("super", "mypy and our own reading do not agree on the class this super() is written in")
        bad = self.class_ok(info)
        if bad is not None:
            return bad
        found = self.tie_method([info], callee.name, exact=False, after=info)
        if found.get("tied") or found.get("reason") == "outside":
            found["by"], found["via"] = "type", "super"
        return found


def _read(root: Path) -> dict:
    reading = _Reading(root)
    functions: list[dict] = []
    for module in sorted(reading.files):
        functions += reading.files[module].owners
    defined: dict[str, int] = {}
    for owner in functions:
        defined[owner["id"]] = defined.get(owner["id"], 0) + 1
    counts = {"functions": len(functions), "sites": 0, "tied": 0, "outside": 0, "not_tied": 0, "straight": 0, "inner": 0, "constructs": 0,
              "by": {"name": 0, "type": 0}, "reasons": {}}
    out = []
    for owner in functions:
        file = reading.files[owner["module"]]
        sites = []
        for site in owner["sites"]:
            try:
                found = reading.tie(file, owner, site)
            except RecursionError:
                found = _no("not-read", "expression nested too deeply to read")
            if found.get("tied") and defined.get(found["to"], 1) != 1:
                found = _no("defined-twice", f"{found['to']} is defined {defined[found['to']]} times", **{k: found[k] for k in ("constructs",) if k in found})
            row = {"order": site["order"], "runs": site["runs"], "line": site["line"], "column": site["column"], "text": site["text"],
                   "straight": site["straight"], "inside": site["inside"], "inner": site["inner"],
                   "tied": bool(found.get("tied")), "to": found.get("to"), "kind": found.get("kind") if found.get("tied") else None,
                   "by": found.get("by"), "receiver": found.get("receiver"), "via": found.get("via"), "constructs": found.get("constructs"),
                   "reason": found.get("reason"), "why": found.get("why")}
            if "candidates" in found:
                row["candidates"] = found["candidates"]
            sites.append(row)
            counts["sites"] += 1
            counts["straight"] += row["straight"]
            counts["inner"] += row["inner"] is not None
            counts["constructs"] += row["constructs"] is not None
            if row["tied"]:
                counts["tied"] += 1
                counts["by"][row["by"]] += 1
            else:
                counts["outside" if row["reason"] == "outside" else "not_tied"] += 1
                counts["reasons"][row["reason"]] = counts["reasons"].get(row["reason"], 0) + 1
        out.append({"id": owner["id"], "module": owner["module"], "class": owner["class"], "name": owner["name"], "file": owner["file"],
                    "line": owner["line"], "defined": defined[owner["id"]], "sites": sites})
    counts["reasons"] = dict(sorted(counts["reasons"].items()))
    return {
        "root": root.name,
        "functions": out,
        "counts": counts,
        "source": {"tool": "mypy", "version": reading.m.version, "build": "pure-python",
                   "python_version": ".".join(str(v) for v in reading.options.python_version), "platform": reading.options.platform},
        "notes": {"mypy_errors": len(reading.result.errors),
                  "files_not_analysed": {reading.files[k].rel: v for k, v in sorted(reading.failed.items())},
                  "files_not_read": reading.skipped},
    }


def call_facts(root: str | Path) -> dict:
    """The call facts of a package (see the module notes). Reading the same files again in one process returns
    the same facts without running mypy again. Raises mypy_facts.MypyUnavailable without the pinned mypy."""
    root = Path(root).resolve()
    version = mypy_facts._Mypy().version
    key = (str(root), version) + tuple((str(p), hashlib.sha256(p.read_bytes()).hexdigest()) for p in sorted(root.rglob("*.py")))
    if key not in _SEEN:
        while len(_SEEN) >= 8:
            del _SEEN[next(iter(_SEEN))]
        _SEEN[key] = json.dumps(_read(root))
    return json.loads(_SEEN[key])


def tied_share(facts: dict) -> dict:
    """The share of call sites tied: of those that are tied or not tied (calls that go outside the package left
    out, as the figure of 2026-12-29 left them out), and of all sites."""
    c = facts["counts"]
    inside = c["tied"] + c["not_tied"]
    return {"tied": c["tied"], "not_tied": c["not_tied"], "outside": c["outside"], "sites": c["sites"],
            "share": round(c["tied"] / inside, 3) if inside else None,
            "share_of_all": round(c["tied"] / c["sites"], 3) if c["sites"] else None}


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) not in (1, 2):
        print("usage: python -m spectracer.callfacts <package-directory> [function or Class.method]", file=sys.stderr)
        return 2
    facts = call_facts(argv[0])
    if len(argv) == 2:
        wanted = [f for f in facts["functions"] if f["id"] == argv[1] or f["id"].endswith("." + argv[1])]
        json.dump(wanted, sys.stdout, indent=1)
    else:
        json.dump({"root": facts["root"], "counts": facts["counts"], "share": tied_share(facts), "source": facts["source"],
                   "notes": facts["notes"]}, sys.stdout, indent=1)
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
