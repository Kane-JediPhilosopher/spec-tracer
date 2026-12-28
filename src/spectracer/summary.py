"""How much of a package can be checked: an up-front summary, before any diagram is drawn."""
from __future__ import annotations

import ast
from pathlib import Path

from . import reader
from .behaviour import state_machines
from .extract import extract
from .modules import extract_modules


def checkability(root: str | Path) -> dict:
    root = Path(root).resolve()
    classes = extract(root)
    mods = extract_modules(root)
    linked = {e["from"] for e in classes["inherits"] if e["internal"]} | {e["to"] for e in classes["inherits"] if e["internal"]}
    linked |= {e["from"] for e in classes["uses"]} | {e["to"] for e in classes["uses"]}

    params = annotated = 0
    wide = reader.types_mode() == "on"      # Run 27: with the switch on, a file that cannot be read is left out
    for path in root.rglob("*.py"):
        tree = reader.read_file(path, wide)[1] if wide else ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree) if tree is not None else []:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for arg in node.args.posonlyargs + node.args.args + node.args.kwonlyargs:
                    if arg.arg in ("self", "cls"):
                        continue
                    params += 1
                    annotated += arg.annotation is not None

    sites = mods["call_sites"]
    counted = sites["internal"] + sites["external"] + sites["unresolved"]
    share = lambda part, whole: round(part / whole, 3) if whole else None
    return {
        "modules": len(mods["modules"]),
        "lines": sum(m["lines"] for m in mods["modules"]),
        "classes": len(classes["classes"]),
        "classes_with_links": len(linked),
        "functions": len(mods["functions"]),
        "internal_imports": len(mods["imports"]),
        "parameters": params,
        "parameters_annotated_share": share(annotated, params),
        "call_sites": sites,
        "calls_resolved_share": share(sites["internal"] + sites["external"], counted),
        "unresolved_names": len(classes["unknown"]),
        "state_fields": [{"class": m["class"], "field": m["field"], "states": len(m["states"]),
                          "transitions": len(m["transitions"]), "unknown": len(m["unknown"])} for m in state_machines(root)],
    }
