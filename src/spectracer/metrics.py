"""Coupling metrics over the extracted facts. Values only: no pass or fail thresholds.

For each node (a module or a class):
  in           how many other nodes depend on it        (afferent coupling, Ca)
  out          how many other nodes it depends on       (efferent coupling, Ce)
  instability  out / (in + out); None when both are 0   (Martin)
For the whole graph:
  cycles            groups of nodes that all depend on each other, directly or not
  propagation_cost  share of ordered pairs (a, b) where a change to b can reach a,
                    each node counted as reaching itself (MacCormack, Rusnak, Baldwin)
"""
from __future__ import annotations

from pathlib import Path

from .extract import extract
from .modules import extract_modules


def coupling(nodes: list[str], edges: list[tuple[str, str]]) -> dict:
    nodes = sorted(set(nodes))
    known = set(nodes)
    out: dict[str, set[str]] = {n: set() for n in nodes}
    into: dict[str, set[str]] = {n: set() for n in nodes}
    for a, b in edges:
        if a in known and b in known and a != b:
            out[a].add(b)
            into[b].add(a)

    reach: dict[str, set[str]] = {}
    for start in nodes:
        seen, todo = {start}, [start]
        while todo:
            for nxt in out[todo.pop()]:
                if nxt not in seen:
                    seen.add(nxt)
                    todo.append(nxt)
        reach[start] = seen

    cycles, placed = [], set()
    for n in nodes:
        if n in placed:
            continue
        group = sorted(m for m in reach[n] if n in reach[m])
        if len(group) > 1:
            cycles.append(group)
            placed.update(group)

    per_node = {}
    for n in nodes:
        ca, ce = len(into[n]), len(out[n])
        per_node[n] = {"in": ca, "out": ce, "instability": round(ce / (ca + ce), 3) if ca + ce else None}
    total = len(nodes) ** 2
    return {
        "nodes": per_node,
        "cycles": cycles,
        "propagation_cost": round(sum(len(r) for r in reach.values()) / total, 3) if total else None,
    }


def package_metrics(root: str | Path) -> dict:
    classes = extract(root)
    mods = extract_modules(root)
    owner = {f["id"]: f["class"] for f in mods["functions"]}
    class_ids = [c["id"] for c in classes["classes"]]
    class_edges = [(e["from"], e["to"]) for e in classes["inherits"] if e["internal"]]
    class_edges += [(e["from"], e["to"]) for e in classes["uses"]]
    for call in mods["calls"]:
        source = owner.get(call["from"])
        target = call["to"] if call["to"] in class_ids else owner.get(call["to"])
        if source and target:
            class_edges.append((source, target))
    return {
        "modules": coupling([m["id"] for m in mods["modules"]], [(e["from"], e["to"]) for e in mods["imports"]]),
        "classes": coupling(class_ids, class_edges),
    }
