"""Module, import, function and call facts for a Python package.

Deterministic and standard-library only; nothing here calls a model.
Facts produced:
  modules           every .py file as a dotted module name, with its line count
  imports           module -> module, inside the package
  external_imports  module -> top-level name of something outside the package
  functions         module-level functions and methods
  calls             function -> function or class, where the target could be resolved
  unresolved_calls  call sites whose target could not be resolved (kept, never dropped); each says under
                    "hide" what it could be hiding ("object" or "member", see hiding.py; since Run 17)
  call_sites        how many call sites fell into each group
  dynamic_imports   calls to importlib.import_module or __import__, by module: what such a
                    call imports is not known here, so the module's imports may be incomplete

A call is resolved only when the code names its target plainly: a function or
class by name, a method on self, or a method on a parameter or attribute whose
annotation names a class in the package. Calls made at module level, outside
any function, are not collected.
"""
from __future__ import annotations

import ast
import builtins
from pathlib import Path

from . import reader
from .extract import _annotation_names, _class_nodes, _dotted, _follow, _imports, _module_name, _Scopes, extract

_BUILTINS = set(dir(builtins))
_FUNC = (ast.FunctionDef, ast.AsyncFunctionDef)
_LITERALS = (ast.Constant, ast.JoinedStr, ast.List, ast.Dict, ast.Set, ast.Tuple, ast.ListComp, ast.DictComp, ast.SetComp)
_DYNAMIC_IMPORTS = {"importlib.import_module", "__import__", "builtins.__import__"}


def _longest_module(dotted: str, modules: dict) -> str | None:
    parts = dotted.split(".")
    for i in range(len(parts), 0, -1):
        candidate = ".".join(parts[:i])
        if candidate in modules:
            return candidate
    return None


def _direct(annotation: ast.expr | None) -> ast.expr | None:
    """Strip quoting and "or None"; return None for containers such as list[X], whose values are not an X."""
    if isinstance(annotation, ast.Constant) and isinstance(annotation.value, str):
        try:
            return _direct(ast.parse(annotation.value, mode="eval").body)
        except SyntaxError:
            return None
    if isinstance(annotation, ast.BinOp) and isinstance(annotation.op, ast.BitOr):
        sides = [s for s in (annotation.left, annotation.right) if not (isinstance(s, ast.Constant) and s.value is None)]
        return _direct(sides[0]) if len(sides) == 1 else None
    if isinstance(annotation, ast.Subscript) and (_dotted(annotation.value) or "").split(".")[-1] == "Optional":
        return _direct(annotation.slice)
    return annotation if isinstance(annotation, (ast.Name, ast.Attribute)) else None


def extract_modules(root: str | Path, class_facts: dict | None = None, types: str | None = None, super_calls: str | None = None) -> dict:
    """class_facts: the result of extract(root), when the caller already has it.
    types (Run 27, see reader.py): "on" (the default) reads through the guarded reader, so that a file that
    cannot be read is left out and listed under "skipped_files" (the key is there only then); reads
    getattr(x, "name") as x.name; and also reads the methods of classes written under an if or try and
    inside functions, each under its class (the call sites of a class inside a function are counted once,
    with the function around it, as before). "off": exactly as before Run 27.
    super_calls (Run 30; SPECTRACER_SUPER_CALLS sets the default): "on" (the default): in super(Class, self).m(...)
    the method is looked for above Class, not above the class the call is written in, when Class is one of that
    class's ancestors in the package (named by its plain name, which exactly one class of that line carries). Any
    other first argument is read as the class itself, as before. "off": every super call is looked up above the
    class it is written in, as before Run 30. A call super().m(...) is resolved, under either setting, to the first
    class above that defines m in the package; when none does it is "external" if the class itself has a base
    outside the package and listed as unresolved otherwise."""
    root = Path(root).resolve()
    supers = reader.switch(super_calls, "SPECTRACER_SUPER_CALLS", "super_calls") == "on"
    wide = reader.types_mode(types) == "on"
    class_facts = class_facts or extract(root, "on" if wide else "off")
    class_ids = {c["id"] for c in class_facts["classes"]}
    bases: dict[str, list[str]] = {}
    for e in class_facts["inherits"]:
        if e["internal"]:
            bases.setdefault(e["from"], []).append(e["to"])
    has_outside_base = {e["from"] for e in class_facts["inherits"] if not e["internal"]}

    parsed, modules, scopes = [], {}, {}
    read, skipped = reader.package_files(root, wide, plain_getattr=wide)
    more: dict[str, list] = {}              # Run 27: module -> its classes under an if or try, and inside functions
    for path, text, tree in read:
        module = _module_name(root, path)
        rel = path.relative_to(root.parent).as_posix()
        modules[module] = {"id": module, "file": rel, "lines": len(text.splitlines())}
        parsed.append((module, path.name == "__init__.py", tree, rel))
        scopes[module] = _Scopes(text, parsed[-1][2], str(path))
        plain = {id(node) for _, node in _class_nodes(tree, module)}
        more[module] = [(cid, node) for cid, node in _class_nodes(tree, module, wide, wide) if id(node) not in plain]

    functions: dict[str, dict] = {}
    methods: dict[str, dict[str, str]] = {}
    for module, _, tree, rel in parsed:
        for node in tree.body:
            if isinstance(node, _FUNC):
                fid = f"{module}.{node.name}"
                functions[fid] = {"id": fid, "module": module, "class": None, "name": node.name, "file": rel, "line": node.lineno}
        for cid, node in _class_nodes(tree, module) + more[module]:       # includes classes defined inside classes
            for sub in node.body:
                if isinstance(sub, _FUNC):
                    fid = f"{cid}.{sub.name}"
                    functions[fid] = {"id": fid, "module": module, "class": cid, "name": sub.name, "file": rel, "line": sub.lineno}
                    methods.setdefault(cid, {})[sub.name] = fid

    def lineage(cid: str) -> list[str]:
        out, todo = [], [cid]
        while todo:
            current = todo.pop(0)
            if current not in out:
                out.append(current)
                todo += bases.get(current, [])
        return out

    def find_method(cid: str, name: str) -> str | None:
        for owner in lineage(cid):
            if name in methods.get(owner, {}):
                return methods[owner][name]
        return None

    all_names = {module: _imports(tree, module, is_package) for module, is_package, tree, _ in parsed}
    known = set(functions) | class_ids
    imports, external, calls, unresolved, dynamic = {}, {}, {}, [], []
    sites = {"internal": 0, "external": 0, "builtin": 0, "unresolved": 0}

    for module, is_package, tree, rel in parsed:
        names: dict[str, str] = {}
        # An import made inside a function binds the name in that function only: scoped[True] holds
        # those imports, scoped[False] the module's own. "names" keeps both, for the import facts.
        scoped: dict[bool, dict[str, str]] = {True: {}, False: {}}
        in_function = scopes[module].in_function
        # "global", "local" or "import": what a name written at a node is bound to, by Python's scoping.
        # A "local" name is a variable of a function, whatever class, function or module shares its name.
        binding = scopes[module].binding

        def add_import(full: str, line: int) -> None:
            target = _longest_module(full, modules)
            if target is None:
                external.setdefault((module, full.split(".")[0]), {"from": module, "to": full.split(".")[0], "file": rel, "line": line})
            elif target != module:
                imports.setdefault((module, target), {"from": module, "to": target, "file": rel, "line": line})

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    head = alias.name.split(".")[0]
                    names[alias.asname or head] = alias.name if alias.asname else head
                    scoped[in_function(node)][alias.asname or head] = names[alias.asname or head]
                    add_import(alias.name, node.lineno)
            elif isinstance(node, ast.ImportFrom):
                base = node.module or ""
                if node.level:
                    parts = module.split(".")
                    keep = len(parts) - node.level + (1 if is_package else 0)
                    base = ".".join(parts[:keep] + ([base] if base else []))
                for alias in node.names:
                    full = f"{base}.{alias.name}" if base else alias.name
                    names[alias.asname or alias.name] = full
                    scoped[in_function(node)][alias.asname or alias.name] = full
                    add_import(full, node.lineno)

        # anywhere in the module, including module level: a call that imports by a computed name
        for node in ast.walk(tree):
            callee = _dotted(node.func) if isinstance(node, ast.Call) else None
            if callee:
                head, _, rest = callee.partition(".")
                full = names[head] + (f".{rest}" if rest else "") if head in names else callee
                if full in _DYNAMIC_IMPORTS:
                    dynamic.append({"from": module, "text": ast.unparse(node)[:80], "file": rel, "line": node.lineno})

        def class_of(annotation: ast.expr | None) -> str | None:
            """The class in the package that an annotation names directly (X, "X", Optional[X], X | None)."""
            found = set()
            for name in _annotation_names(_direct(annotation)):
                head, _, rest = name.partition(".")
                bound = binding(annotation, head)
                if bound == "global" and f"{module}.{name}" in class_ids:
                    found.add(f"{module}.{name}")
                elif bound != "local" and head in scoped[bound == "import"]:
                    full = _follow(scoped[bound == "import"][head] + (f".{rest}" if rest else ""), class_ids, all_names)
                    if full in class_ids:
                        found.add(full)
            return found.pop() if len(found) == 1 else None

        def param_types(func: ast.FunctionDef | ast.AsyncFunctionDef) -> dict[str, str]:
            out = {}
            for arg in func.args.posonlyargs + func.args.args + func.args.kwonlyargs:
                cls = class_of(arg.annotation)
                if cls:
                    out[arg.arg] = cls
            return out

        attr_types: dict[str, dict[str, str]] = {}
        for cid, node in _class_nodes(tree, module) + more[module]:
            known = attr_types.setdefault(cid, {})
            for sub in node.body:
                if isinstance(sub, ast.AnnAssign) and isinstance(sub.target, ast.Name):
                    cls = class_of(sub.annotation)
                    if cls:
                        known[sub.target.id] = cls
                elif isinstance(sub, _FUNC):
                    local = param_types(sub)
                    for stmt in ast.walk(sub):
                        target, value, cls = None, None, None
                        if isinstance(stmt, ast.AnnAssign):
                            target, value, cls = stmt.target, stmt.value, class_of(stmt.annotation)
                        elif isinstance(stmt, ast.Assign) and len(stmt.targets) == 1:
                            target, value = stmt.targets[0], stmt.value
                        if not (isinstance(target, ast.Attribute) and isinstance(target.value, ast.Name) and target.value.id == "self"):
                            continue
                        if cls is None and isinstance(value, ast.Name):
                            cls = local.get(value.id)
                        if cls is None and isinstance(value, ast.Call):
                            callee = _dotted(value.func)
                            bound = binding(value, callee.split(".")[0]) if callee else "global"
                            if callee and bound == "global" and f"{module}.{callee}" in class_ids:
                                cls = f"{module}.{callee}"
                            elif callee and bound != "local" and callee.split(".")[0] in scoped[bound == "import"]:
                                head, _, rest = callee.partition(".")
                                full = _follow(scoped[bound == "import"][head] + (f".{rest}" if rest else ""), class_ids, all_names)
                                cls = full if full in class_ids else None
                        if cls:
                            known.setdefault(target.attr, cls)

        def attr_type(cid: str, attr: str) -> str | None:
            for owner in lineage(cid):
                if attr in attr_types.get(owner, {}):
                    return attr_types[owner][attr]
            return None

        def classify(func: ast.expr, cid: str | None, local: dict[str, str]) -> tuple[str, str]:
            text = ast.unparse(func)
            if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Call) and isinstance(func.value.func, ast.Name) and func.value.func.id == "super" and cid:
                start = cid
                first = func.value.args[0] if supers and len(func.value.args) == 2 and not func.value.keywords else None
                if isinstance(first, ast.Name) and first.id != cid.rpartition(".")[2]:      # Run 30: super(Ancestor, self)
                    named = [c for c in lineage(cid)[1:] if c.rpartition(".")[2] == first.id]
                    if len(named) == 1:
                        start = named[0]
                if start != cid:
                    for base in bases.get(start, []):
                        found = find_method(base, func.attr)
                        if found:
                            return "internal", found
                    return ("external" if start in has_outside_base or cid in has_outside_base else "unresolved"), text
                for base in bases.get(cid, []):
                    found = find_method(base, func.attr)
                    if found:
                        return "internal", found
                return ("external" if cid in has_outside_base else "unresolved"), text
            dotted = _dotted(func)
            if dotted is None:
                root_node = func
                while isinstance(root_node, ast.Attribute):
                    root_node = root_node.value
                return ("builtin" if isinstance(root_node, _LITERALS) else "unresolved"), text
            parts = dotted.split(".")
            head = parts[0]

            def method(owner: str, name: str) -> tuple[str, str]:
                found = find_method(owner, name)
                return ("internal", found) if found else ("unresolved", text)

            if head == "self" and cid:
                if len(parts) == 2:
                    return method(cid, parts[1])
                if len(parts) == 3 and attr_type(cid, parts[1]):
                    return method(attr_type(cid, parts[1]), parts[2])
                return "unresolved", text
            if head in local:
                return method(local[head], parts[1]) if len(parts) == 2 else ("unresolved", text)
            here = f"{module}.{dotted}"
            bound = binding(func, head)
            if bound == "global" and (here in functions or here in class_ids):
                return "internal", here
            if bound != "local" and head in scoped[bound == "import"]:
                full = _follow(scoped[bound == "import"][head] + ("." + ".".join(parts[1:]) if len(parts) > 1 else ""), known, all_names)
                if full in functions or full in class_ids:
                    return "internal", full
                if _longest_module(full, modules) is None:
                    return "external", full
                return "unresolved", text
            if head in _BUILTINS:
                return "builtin", dotted
            return "unresolved", text

        def could_hide(func: ast.expr, cid: str | None, local: dict[str, str]) -> dict:
            """For a call that classify left unresolved: what it could be hiding (Run 17; see hiding.py).
            "object": a call of an unknown object, which could be any class being constructed: f(), f()(),
            table[key](), and a call of an attribute that the known class of its owner does not define as a
            method, such as self.factory(). "member": a call x.m() on a value x of unknown type."""
            if not isinstance(func, ast.Attribute):
                return {"hide": "object"}
            member = {"hide": "member", "member": func.attr}
            dotted = _dotted(func)
            if dotted is None:                  # super().m(), f().m(), table[key].m(): the value is not a plain name
                return member
            parts = dotted.split(".")
            head = parts[0]
            if head == "self" and cid:
                known_owner = len(parts) == 2 or (len(parts) == 3 and attr_type(cid, parts[1]) is not None)
                return {"hide": "object"} if known_owner else member
            if head in local:                   # a parameter annotated with a class of the package
                return {"hide": "object"} if len(parts) == 2 else member
            bound = binding(func, head)
            if bound != "local" and head in scoped[bound == "import"]:
                owner = _follow(".".join([scoped[bound == "import"][head]] + parts[1:-1]), modules, all_names)
                return {"hide": "object"} if owner in modules else member     # module.name(): a name of that module we could not resolve
            return member

        def scan(func: ast.FunctionDef | ast.AsyncFunctionDef, fid: str, cid: str | None, counted: bool = True) -> None:
            local = param_types(func)
            for node in ast.walk(func):
                if not isinstance(node, ast.Call):
                    continue
                kind, target = classify(node.func, cid, local)
                sites[kind] += counted
                if kind == "internal":
                    calls.setdefault((fid, target), {"from": fid, "to": target, "file": rel, "line": node.lineno})
                elif kind == "unresolved":
                    unresolved.append({"from": fid, "text": target[:80], "file": rel, "line": node.lineno, **could_hide(node.func, cid, local)})

        for node in tree.body:
            if isinstance(node, _FUNC):
                scan(node, f"{module}.{node.name}", None)
        for cid, node in _class_nodes(tree, module):
            for sub in node.body:
                if isinstance(sub, _FUNC):
                    scan(sub, f"{cid}.{sub.name}", cid)
        for cid, node in more[module]:      # Run 27; a class inside a function was already counted with that function
            for sub in node.body:
                if isinstance(sub, _FUNC):
                    scan(sub, f"{cid}.{sub.name}", cid, not reader.is_local(cid))

    order = lambda e: (e["from"], e.get("to", e.get("text", "")), e["line"])
    return {
        "root": root.name,
        "modules": sorted(modules.values(), key=lambda m: m["id"]),
        "imports": sorted(imports.values(), key=order),
        "external_imports": sorted(external.values(), key=order),
        "functions": sorted(functions.values(), key=lambda f: f["id"]),
        "calls": sorted(calls.values(), key=order),
        "unresolved_calls": sorted(unresolved, key=order),
        "call_sites": sites,
        "dynamic_imports": sorted(dynamic, key=order),
        **({"skipped_files": skipped} if skipped else {}),      # Run 27; never present with the switch off
    }
