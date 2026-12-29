"""One guarded reader for the files of a package, and the switch of Run 27.

Before Run 27 five modules opened and parsed the files of a package each in its own way, and none of them
handled a file that will not parse: one such file stopped every command. They now all read through
package_files() here.

The switch of Run 27 is one for the route as a whole: the "types" argument of the functions that read a
package (extract, extract_modules, state_machines, mypy_facts, check), or the environment variable
SPECTRACER_STATE_TYPES:
  "off"  exactly as before Run 27. A file that cannot be read raises, as it did.
  "on"   (the default)
         - a file that cannot be read (it does not decode, it does not parse, or Python's own scope
           analysis refuses it) is left out and named: package_files() returns it in a second list, each
           module hands that list on, and the check and the report show it;
         - getattr(x, "name") with two arguments and a constant name that is a plain identifier is read as
           x.name by the modules that read the syntax tree (the call is replaced by the attribute before
           anything looks at the tree), unless the file binds the name "getattr" itself;
         - the other parts of the route are described where they are built: extract.py (classes inside
           functions and under a module-level if / try), behaviour.py (state side), mypy_facts.py.

Standard library only; this module imports nothing from the package.
"""
from __future__ import annotations

import ast
import keyword
import os
import symtable
import warnings
from pathlib import Path

MODES = ("on", "off")
_FUNC = (ast.FunctionDef, ast.AsyncFunctionDef)


def types_mode(types: str | None = None) -> str:
    """The setting of the Run 27 switch: the argument, else SPECTRACER_STATE_TYPES, else "on"."""
    chosen = types if types is not None else (os.environ.get("SPECTRACER_STATE_TYPES") or "on")
    if chosen not in MODES:
        raise ValueError(f"state types must be one of {MODES}, not {chosen!r}")
    return chosen


def switch(value: str | None, variable: str, what: str) -> str:
    """One of the Run 30 switches: "on" (the default) or "off", from the argument or else the environment."""
    chosen = value if value is not None else (os.environ.get(variable) or "on")
    if chosen not in ("on", "off"):
        raise ValueError(f"{what} must be 'on' or 'off', not {chosen!r}")
    return chosen


def read_file(path: Path, guarded: bool = True, raw: bool = False, scopes: bool = True, quiet: bool = False):
    """(text, tree, None) for a file that can be read, (None, None, (line, reason)) for one that cannot.
    guarded False: nothing is caught, as before Run 27. raw: the file is given to the parser as bytes (so
    that a coding line is obeyed) and the text returned is None; quiet: warnings of the parser are not
    shown; scopes: a file that Python's scope analysis (symtable) refuses also counts as unreadable."""
    if not guarded:
        text = path.read_text(encoding="utf-8")
        return text, ast.parse(text, filename=str(path)), None
    try:
        with warnings.catch_warnings():
            if quiet:
                warnings.simplefilter("ignore")
            if raw:
                text, tree = None, ast.parse(path.read_bytes(), filename=str(path))
            else:
                text = path.read_text(encoding="utf-8")
                tree = ast.parse(text, filename=str(path))
                if scopes:
                    symtable.symtable(text, str(path), "exec")
        return text, tree, None
    except SyntaxError as error:
        return None, None, (error.lineno or 1, error.msg or "syntax error")
    except (ValueError, RecursionError, OSError) as error:
        return None, None, (1, str(error) or type(error).__name__)


def package_files(root: Path, guarded: bool, plain_getattr: bool = False) -> tuple[list[tuple[Path, str, ast.Module]], list[dict]]:
    """Every .py file under root, in sorted order, as (path, text, tree); beside them the files that could
    not be read, as {"file", "line", "reason"} with the file written relative to the folder that holds
    the package. guarded False: as before Run 27, the first unreadable file raises and the second list is
    empty. plain_getattr: getattr(x, "name") is rewritten to x.name in each tree (see plain_getattr)."""
    files, skipped = [], []
    for path in sorted(root.rglob("*.py")):
        text, tree, failure = read_file(path, guarded)
        if failure is not None:
            skipped.append({"file": path.relative_to(root.parent).as_posix(), "line": failure[0], "reason": failure[1]})
            continue
        if plain_getattr:
            rewrite_getattr(tree)
        files.append((path, text, tree))
    return files, skipped


def skipped_files(root: str | Path) -> list[dict]:
    """The files of a package that cannot be read, as package_files gives them."""
    return package_files(Path(root).resolve(), True)[1]


def said(skipped: dict) -> str:
    """One skipped file as a line of text."""
    return f'{skipped["file"]}:{skipped["line"]}: not read ({skipped["reason"]})'


class _Getattr(ast.NodeTransformer):
    def visit_Call(self, node: ast.Call) -> ast.AST:
        self.generic_visit(node)
        if isinstance(node.func, ast.Name) and node.func.id == "getattr" and len(node.args) == 2 and not node.keywords \
                and not isinstance(node.args[0], ast.Starred) and isinstance(node.args[1], ast.Constant) \
                and isinstance(node.args[1].value, str) and node.args[1].value.isidentifier() and not keyword.iskeyword(node.args[1].value):
            return ast.copy_location(ast.Attribute(value=node.args[0], attr=node.args[1].value, ctx=ast.Load()), node)
        return node


def rewrite_getattr(tree: ast.Module) -> int:
    """Replace each getattr(x, "name") in the tree by x.name; returns how many were replaced. Only the
    two-argument form with a constant name that is an identifier: with a default the two differ when the
    attribute is missing. Nothing is replaced in a file that binds the name "getattr" anywhere (an
    assignment, a def, a class, an import, a parameter), since the call may then not be the builtin. A name
    brought in by a star import is not seen."""
    calls = 0
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and node.id == "getattr":
            if not isinstance(node.ctx, ast.Load):
                return 0
            calls += 1
        elif isinstance(node, (*_FUNC, ast.ClassDef)) and node.name == "getattr":
            return 0
        elif isinstance(node, ast.arg) and node.arg == "getattr":
            return 0
        elif isinstance(node, (ast.Import, ast.ImportFrom)) and any((a.asname or a.name.split(".")[0]) == "getattr" for a in node.names):
            return 0
        elif isinstance(node, (ast.Global, ast.Nonlocal)) and "getattr" in node.names:
            return 0
    if not calls:
        return 0
    before = sum(isinstance(n, ast.Call) for n in ast.walk(tree))
    _Getattr().visit(tree)
    return before - sum(isinstance(n, ast.Call) for n in ast.walk(tree))


def bindings(body: list[ast.stmt]) -> dict[str, int]:
    """How many times each name is bound in one scope (a module, class body or function body), not
    counting what happens inside the functions and classes defined there."""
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


def _blocks(stmt: ast.stmt) -> list[ast.stmt]:
    """The statements written inside a compound statement that opens no scope (if, try, with, for, while, match)."""
    out: list[ast.stmt] = []
    for name in ("body", "orelse", "finalbody"):
        out += getattr(stmt, name, []) or []
    for handler in getattr(stmt, "handlers", []) or []:
        out += handler.body
    for case in getattr(stmt, "cases", []) or []:
        out += case.body
    return out


def class_nodes(tree: ast.Module, module: str, blocks: bool = False, local: bool = False,
                owners: dict[int, list[ast.stmt]] | None = None) -> list[tuple[str, ast.ClassDef]]:
    """Every class of a module as (id, node), in the order written. Always: the classes written at the top
    of the file and those written directly in the body of such a class (Outer.Inner), as before Run 27.
    blocks: also the classes written under a compound statement (if, try, with, for, while, match) at the
            top of the file or in a class body. Two definitions of one name then give one id twice.
    local:  also the classes written inside functions, at any depth, named as Python names them:
            module.function.<locals>.Name, module.Class.method.<locals>.Name.
    owners: filled with id(class node) -> the body of the module, class or function whose scope binds the
            class's name."""
    out: list[tuple[str, ast.ClassDef]] = []

    def scan(body: list[ast.stmt], prefix: str, inside: bool, blocked: bool, scope: list[ast.stmt]) -> None:
        """inside: reached through a function; blocked: reached through a compound statement."""
        for stmt in body:
            if isinstance(stmt, ast.ClassDef):
                if inside or blocks or not blocked:
                    cid = f"{prefix}.{stmt.name}"
                    out.append((cid, stmt))
                    if owners is not None:
                        owners[id(stmt)] = scope
                    scan(stmt.body, cid, inside, False, stmt.body)
            elif isinstance(stmt, _FUNC):
                if local:
                    scan(stmt.body, f"{prefix}.{stmt.name}.<locals>", True, False, stmt.body)
            else:
                inner = _blocks(stmt)
                if inner:
                    scan(inner, prefix, inside, True, scope)
    scan(tree.body, module, False, False, tree.body)
    return out


def is_local(cid: str) -> bool:
    """True for the id of a class written inside a function."""
    return ".<locals>." in cid


def enclosing(tree: ast.Module) -> dict[int, ast.AST]:
    """id(node) -> its parent node, for every node of a tree."""
    parent: dict[int, ast.AST] = {}
    for node in ast.walk(tree):
        for child in ast.iter_child_nodes(node):
            parent[id(child)] = node
    return parent
