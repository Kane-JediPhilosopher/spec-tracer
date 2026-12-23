"""Deterministic extraction of structural facts from a Python package.

Reads source with the standard-library parser only; nothing here calls a model.
Facts produced:
  classes   every class defined in the package, with file and line
  inherits  class -> base class
  uses      class -> class it names, either in an annotation (parameters, returns,
            attributes) or by reference in its body (a call, a default value, a raise);
            each edge records which, under "via". A reference to the class's own
            ancestor is marked "redundant": the inheritance link already shows it
  Classes defined inside another class are included, named Outer.Inner.
  unknown   names that could not be resolved to a class in the package or to an import

A link the extractor cannot resolve is reported under "unknown" and never dropped.
"""
from __future__ import annotations

import ast
import builtins
import json
import symtable
import sys
from pathlib import Path

_BUILTINS = set(dir(builtins)) | {"None", "Self"}


def _module_name(root: Path, path: Path) -> str:
    rel = path.relative_to(root.parent).with_suffix("")
    parts = list(rel.parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def _imports(tree: ast.Module, module: str, is_package: bool, wanted=lambda node: True) -> dict[str, str]:
    """Map each imported local name to the dotted name it stands for. wanted: which import statements count."""
    names: dict[str, str] = {}
    for node in ast.walk(tree):
        if not wanted(node):
            continue
        if isinstance(node, ast.Import):
            for alias in node.names:
                names[alias.asname or alias.name.split(".")[0]] = alias.name if alias.asname else alias.name.split(".")[0]
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                parts = module.split(".")
                keep = len(parts) - node.level + (1 if is_package else 0)
                base = ".".join(parts[:keep] + ([base] if base else []))
            for alias in node.names:
                names[alias.asname or alias.name] = f"{base}.{alias.name}" if base else alias.name
    return names


def _dotted(node: ast.expr) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        left = _dotted(node.value)
        return f"{left}.{node.attr}" if left else None
    return None


def _annotation_names(node: ast.expr | None) -> list[str]:
    """Every dotted name mentioned in an annotation, including inside list[...] and "quoted" forms."""
    if node is None:
        return []
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        try:
            return _annotation_names(ast.parse(node.value, mode="eval").body)
        except SyntaxError:
            return []
    found: list[str] = []
    for sub in ast.walk(node):
        if isinstance(sub, ast.Attribute):
            name = _dotted(sub)
            if name:
                found.append(name)
        elif isinstance(sub, ast.Name):
            found.append(sub.id)
    # drop the pieces of a dotted name that were also collected on their own
    dotted = [n for n in found if "." in n]
    return [n for n in found if not any(d != n and d.startswith(n + ".") or d.endswith("." + n) for d in dotted)] or found


class _Scopes:
    """Where each name in a module is bound, by Python's own scope analysis (symtable).

    The syntax tree is walked alongside the symbol tables, so that every node knows the
    scopes it sits in. Only function scopes hide a module-level name here: a name bound
    in a class body is still looked up at module level, as before.

    A comprehension is handled here and not through its symbol table, because Python 3.12
    compiles comprehensions into the function around them and then gives them no table.
    Its scope binds exactly the names its "for" clauses assign, so those are read from the tree."""

    _COMPREHENSIONS = ("listcomp", "setcomp", "dictcomp", "genexpr")

    def __init__(self, source: str, tree: ast.Module, filename: str) -> None:
        self._chains: dict[int, tuple] = {}
        self._taken: set[int] = set()
        self._visit(tree, (symtable.symtable(source, filename, "exec"),))

    def _table(self, parent, kind: str, name: str, node: ast.AST):
        """The symbol table of the scope that node opens: same kind, name and line, and for a
        lambda the same parameters (two lambdas can share a line)."""
        params = tuple(a.arg for a in ast.walk(node.args) if isinstance(a, ast.arg)) if isinstance(node, ast.Lambda) else None
        todo = list(next(t for t in reversed(parent) if not isinstance(t, frozenset)).get_children())
        while todo:
            table = todo.pop(0)
            if table.get_type() == kind:
                if (table.get_name() == name and table.get_lineno() == node.lineno and table.get_id() not in self._taken
                        and (params is None or sorted(table.get_parameters()) == sorted(params))):
                    self._taken.add(table.get_id())
                    return table
            if table.get_type() not in ("function", "class") or table.get_name() in self._COMPREHENSIONS:
                todo += table.get_children()      # scopes for type parameters and comprehensions wrap the real one
        raise RuntimeError(f"no symbol table for {name!r} at line {node.lineno}")

    def _visit(self, node: ast.AST, chain: tuple) -> None:
        self._chains[id(node)] = chain
        children = list(ast.iter_child_nodes(node))
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            kind, name, inside = ("class" if isinstance(node, ast.ClassDef) else "function"), node.name, node.body
        elif isinstance(node, ast.Lambda):
            kind, name, inside = "function", "lambda", [node.body]
        elif isinstance(node, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
            first = node.generators[0]         # its iterable belongs to the scope around the comprehension
            inside = [c for c in children if c is not first] + [first.target] + first.ifs
            bound = frozenset(n.id for g in node.generators for n in ast.walk(g.target)
                              if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store))
            for child in inside:
                self._visit(child, chain + (bound,))
            self._visit(first.iter, chain)
            return
        else:
            for child in children:
                self._visit(child, chain)
            return
        inner = chain + (self._table(chain, kind, name, node),)
        within = {id(c) for c in inside}
        for child in children:
            self._visit(child, inner if id(child) in within else chain)

    def in_function(self, node: ast.AST) -> bool:
        return any(isinstance(t, frozenset) or t.get_type() == "function" for t in self._chains.get(id(node), ())[1:])

    def binding(self, node: ast.AST | None, name: str) -> str:
        """What a name written at node refers to: "global" (module level or a builtin), "local"
        (a variable of an enclosing function) or "import" (local, and bound there by an import)."""
        chain = self._chains.get(id(node), ())
        for depth in range(len(chain) - 1, 0, -1):
            table = chain[depth]
            if isinstance(table, frozenset):        # a comprehension: the names its "for" clauses bind
                if name in table:
                    return "local"
                continue
            is_class = table.get_type() == "class"
            if is_class and depth != len(chain) - 1:
                continue                # a class body is not visible from the functions inside it
            try:
                symbol = table.lookup(name)
            except KeyError:
                continue                # not in the table (a quoted annotation): look further out
            if symbol.is_free():
                continue                # bound in a function further out
            if is_class or symbol.is_global():
                return "global"
            return "import" if symbol.is_imported() else "local"
        return "global"


def _follow(full: str, known, all_imports: dict[str, dict[str, str]]) -> str:
    """Follow re-exports. "pkg.Name", where pkg/__init__.py itself has "from .core import Name",
    becomes "pkg.core.Name". Stops when the name is known, or when there is nothing to follow."""
    for _ in range(5):
        if full in known:
            return full
        parts = full.split(".")
        step = None
        for i in range(len(parts) - 1, 0, -1):
            module = ".".join(parts[:i])
            if module in all_imports:
                target = all_imports[module].get(parts[i])
                step = ".".join([target] + parts[i + 1:]) if target else None
                break
        if step is None or step == full:
            return full
        full = step
    return full


def _class_nodes(tree: ast.Module, module: str) -> list[tuple[str, ast.ClassDef]]:
    """Every class in a module as (id, node), including classes defined inside classes."""
    out = []
    todo = [(module, n) for n in tree.body if isinstance(n, ast.ClassDef)]
    while todo:
        prefix, node = todo.pop(0)
        cid = f"{prefix}.{node.name}"
        out.append((cid, node))
        todo += [(cid, n) for n in node.body if isinstance(n, ast.ClassDef)]
    return out


def extract(root: str | Path) -> dict:
    root = Path(root).resolve()
    files = sorted(p for p in root.rglob("*.py"))
    parsed = []
    classes: dict[str, dict] = {}
    scopes: dict[str, _Scopes] = {}
    for path in files:
        module = _module_name(root, path)
        text = path.read_text(encoding="utf-8")
        tree = ast.parse(text, filename=str(path))
        scopes[module] = _Scopes(text, tree, str(path))
        rel = path.relative_to(root.parent).as_posix()
        parsed.append((module, path.name == "__init__.py", tree, rel))
        for cid, node in _class_nodes(tree, module):
            classes[cid] = {"id": cid, "name": node.name, "file": rel, "line": node.lineno}

    inherits, uses, unknown = [], [], []
    all_imports = {module: _imports(tree, module, is_package) for module, is_package, tree, _ in parsed}

    for module, is_package, tree, rel in parsed:
        # An import made inside a function binds the name in that function only, so the two kinds are
        # kept apart: True holds the imports made inside functions, False the module's own.
        in_function = scopes[module].in_function
        imports = {True: _imports(tree, module, is_package, in_function),
                   False: _imports(tree, module, is_package, lambda n: not in_function(n))}
        # names bound at module level that are not classes (functions, type variables, constants)
        local_names = set()
        todo = list(tree.body)
        while todo:   # module level, including inside "if TYPE_CHECKING:" and try blocks
            n = todo.pop()
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                local_names.add(n.name)
            elif isinstance(n, (ast.If, ast.Try, ast.With)):
                todo += n.body + getattr(n, "orelse", []) + getattr(n, "finalbody", [])
                todo += [s for h in getattr(n, "handlers", []) for s in h.body]
            else:
                targets = n.targets if isinstance(n, ast.Assign) else [n.target] if isinstance(n, ast.AnnAssign) else []
                local_names |= {t.id for t in targets if isinstance(t, ast.Name)}

        def resolve(name: str, at: ast.AST | None = None) -> tuple[str, str]:
            """at: the node where the name is written; its scope decides what the name is bound to."""
            head, _, rest = name.partition(".")
            bound = scopes[module].binding(at, head)
            if bound == "local":         # a variable of a function, whatever class shares its name
                return "unknown", name
            if bound == "global" and f"{module}.{name}" in classes:
                return "internal", f"{module}.{name}"
            if head in imports[bound == "import"]:
                full = _follow(imports[bound == "import"][head] + (f".{rest}" if rest else ""), classes, all_imports)
                return ("internal" if full in classes else "external"), full
            if head in _BUILTINS:
                return "builtin", name
            if head in local_names:
                return "local", name
            return "unknown", name

        for cid, node in _class_nodes(tree, module):
            for base in node.bases:
                # Parent[str] inherits from Parent: the part in brackets only fills in type parameters
                name = _dotted(base.value if isinstance(base, ast.Subscript) else base)
                if name is None:
                    unknown.append({"from": cid, "kind": "inherits", "text": ast.unparse(base), "file": rel, "line": base.lineno})
                    continue
                kind, full = resolve(name)
                if kind in ("unknown", "local"):     # "local": a module-level variable, so the real base is not known here
                    unknown.append({"from": cid, "kind": "inherits", "text": name, "file": rel, "line": base.lineno})
                elif kind != "builtin":
                    inherits.append({"from": cid, "to": full, "internal": kind == "internal", "file": rel, "line": base.lineno})
            seen: set[str] = set()
            for sub in ast.walk(node):
                annotations: list[ast.expr | None] = []
                if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    args = sub.args
                    annotations += [a.annotation for a in args.posonlyargs + args.args + args.kwonlyargs]
                    annotations += [args.vararg.annotation if args.vararg else None, args.kwarg.annotation if args.kwarg else None, sub.returns]
                elif isinstance(sub, ast.AnnAssign):
                    annotations.append(sub.annotation)
                for ann in annotations:
                    for name in _annotation_names(ann):
                        kind, full = resolve(name, ann)
                        if kind == "internal" and full != cid and full not in seen:
                            seen.add(full)
                            uses.append({"from": cid, "to": full, "via": "annotation", "file": rel, "line": ann.lineno})
                        elif kind == "unknown":
                            unknown.append({"from": cid, "kind": "uses", "text": name, "file": rel, "line": ann.lineno})
            # references by value inside the class body: Other(...), default = Other, raise Other(...)
            consumed: set[int] = set()
            for stmt in node.body:
                for sub in ast.walk(stmt):
                    if not isinstance(sub, (ast.Name, ast.Attribute)) or id(sub) in consumed:
                        continue
                    name = _dotted(sub)
                    if name is None:
                        continue
                    kind, full = resolve(name, sub)
                    if kind != "internal":
                        continue
                    inner = sub          # in Outer.Inner the "Outer" in front is not a use of Outer
                    while isinstance(inner, ast.Attribute):
                        inner = inner.value
                        consumed.add(id(inner))
                    if full != cid and full not in seen:
                        seen.add(full)
                        uses.append({"from": cid, "to": full, "via": "reference", "file": rel, "line": sub.lineno})

    # A subclass that names its own ancestor in its body (Parent.__init__(self)) depends on it
    # only in the way the inheritance link already shows. Such links are kept but marked.
    parents: dict[str, set[str]] = {}
    for e in inherits:
        if e["internal"]:
            parents.setdefault(e["from"], set()).add(e["to"])

    def ancestors(cid: str) -> set[str]:
        found, todo = set(), list(parents.get(cid, ()))
        while todo:
            current = todo.pop()
            if current not in found:
                found.add(current)
                todo += parents.get(current, ())
        return found

    for e in uses:
        if e["via"] == "reference" and e["to"] in ancestors(e["from"]):
            e["redundant"] = True

    key = lambda e: (e["from"], e.get("to", e.get("text", "")), e["line"])
    return {
        "root": root.name,
        "classes": sorted(classes.values(), key=lambda c: c["id"]),
        "inherits": sorted(inherits, key=key),
        "uses": sorted(uses, key=key),
        "unknown": sorted(unknown, key=key),
    }


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print("usage: python -m spectracer.extract <package-directory>", file=sys.stderr)
        return 2
    json.dump(extract(argv[0]), sys.stdout, indent=2)
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
