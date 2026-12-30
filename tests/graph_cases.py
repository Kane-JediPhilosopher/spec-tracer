"""Helpers for the tests of the fact graph (Run 31). Not a test file.

sent() gives the lists that check.py sends to the Lean checker today for a diagram, by standing in for
check._lean and keeping what it is handed; the checker is not run. cut() gives the lists the graph rebuilds
for the same diagram. same_lists() holds the two equal, as JSON text.

Since Run 37 the graph's cut functions get their lists from check.py's own code, so same_lists() can no longer catch
a slip in a second writing of the encoding (there is none). What it still holds: that a cut hands the check's code the
right facts, the right state machine and the right settings, and names the errors as before. fixture_cuts() and
tests/saved_cuts_run37.json hold the cuts to what the graph's own encoding gave before it was removed.
"""
import contextlib
import copy
import hashlib
import json
from pathlib import Path
from unittest import mock

from spectracer import check as check_module
from spectracer import graph as graph_module
from spectracer import mermaid, plantuml
from spectracer.mermaid import ClassDiagram, ModuleDiagram, StateDiagram
from spectracer.mypy_facts import available

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"
SOURCES = ("ast", "mypy") if available() else ("ast",)
CLASS_SETTINGS = [(uses, rule) for uses in ("all", "annotations") for rule in ("fine", "coarse")]
STATE_SETTINGS = [(rule, net) for rule in ("all", "arrows") for net in ("on", "off")]
_GRAPHS: dict = {}
_READ: dict = {}


class _Kept(Exception):
    pass


_READERS = {"extract": check_module.extract, "extract_modules": check_module.extract_modules, "state_machines": check_module.state_machines,
            "members": check_module.hiding.members, "mypy_facts": check_module.mypy_facts}


def read(name: str, package, *args, **kwargs):
    """What one of the existing readers gives for a package, read once per set of arguments in this process; a fresh
    copy is handed out each time, since the check changes what it is given. The readers are deterministic, and one run
    of mypy on a package costs seconds, so the tests read each package once and compare everything against that."""
    key = (name, str(package), json.dumps([a if isinstance(a, (str, type(None))) else "given" for a in args]), json.dumps(kwargs, sort_keys=True))
    if key not in _READ:
        _READ[key] = _READERS[name](package, *args, **kwargs)
    return copy.deepcopy(_READ[key])


def graph_of(package, net: str = "on"):
    """The graph of a package, built once per test process, with the safety net on and with it off (only the state
    side differs). What the check will ask of mypy and of the state reader is read at the same time, while mypy's
    own answer for the package is still at hand."""
    if (str(package), net) not in _GRAPHS:
        for setting in ("on", "off"):
            _GRAPHS[(str(package), setting)] = graph_module.build(package, safety_net=setting)
            read("state_machines", package, safety_net=setting, types="on")
        if "mypy" in SOURCES:
            read("mypy_facts", package, types="on")
    return _GRAPHS[(str(package), net)]


def parsed(text: str):
    return plantuml.parse(text) if check_module.is_plantuml(text) else mermaid.parse(text)


def sent(diagram, package, source: str = "mypy", uses: str = "all", rule: str = "fine", state_rule: str = "all", net: str = "on",
         notation: str = "mermaid"):
    """("lists", what check.py hands to the Lean checker) or ("error", the error's class name, its text).
    The check's own code builds the lists; its readers are stood in for by read() above, and the Lean checker by a
    function that keeps what it is handed."""
    kept = []

    def keep(payload):
        kept.append(json.dumps(payload))
        raise _Kept()

    graph_of(package)
    with contextlib.ExitStack() as stack:
        stack.enter_context(mock.patch.object(check_module, "_lean", keep))
        for name in ("extract", "extract_modules", "state_machines", "mypy_facts"):
            stack.enter_context(mock.patch.object(check_module, name, lambda package, *a, _name=name, **k: read(_name, package, *a, **k)))
        stack.enter_context(mock.patch.object(check_module.hiding, "members", lambda package, *a, **k: read("members", package, *a, **k)))
        try:
            check_module._check(diagram, package, uses, source, False, "all", notation, rule, state_rule, net, "on")
        except _Kept:
            return ("lists", kept[0])
        except (check_module.AmbiguousName, check_module.SubjectNotFound) as error:
            return ("error", type(error).__name__, str(error))
    raise AssertionError("the check did not reach the Lean checker")


def cut(graph, diagram, source: str = "mypy", uses: str = "all", rule: str = "fine", state_rule: str = "all", notation: str = "mermaid"):
    try:
        if isinstance(diagram, ModuleDiagram):
            lists = graph.cut_module(diagram)
        elif isinstance(diagram, StateDiagram):
            lists = graph.cut_state(diagram, state_rule)
        else:
            lists = graph.cut_class(diagram, source, uses, rule, notation)
    except (graph_module.AmbiguousDrawnName, graph_module.SubjectNotInGraph) as error:       # the graph's names for the check's two errors
        return ("error", {"AmbiguousDrawnName": "AmbiguousName", "SubjectNotInGraph": "SubjectNotFound"}[type(error).__name__], str(error))
    return ("lists", json.dumps(lists))


SAVED_CUTS = ROOT / "tests" / "saved_cuts_run37.json"
MODULE_CUTS_OF = ("shop", "typed")


def saved_form(call) -> list:
    """What a cut function gives, in the form Run 37 saved it in: ["lists", the JSON text], or ["error", the error's own
    class name, its words]."""
    try:
        return ["lists", json.dumps(call())]
    except Exception as error:
        return ["error", type(error).__name__, str(error)]


def fixture_cuts() -> dict:
    """Run 37: what the cut functions give today for every diagram file written for a fixture package, under every
    setting that changes the lists (class diagrams: each source of links that can be read here, both "uses" rules, both
    "cannot confirm" rules; state diagrams: both rules, the safety net on and off), and for the made-up module
    diagrams of two packages. Case -> the sha256 of its saved form. tests/saved_cuts_run37.json holds the same, as the
    graph's own encoding gave it before Run 37 removed that encoding (taken from .external/run37/cuts37.py's file)."""
    out = {}
    keep = lambda key, call: out.__setitem__(key, hashlib.sha256(json.dumps(saved_form(call)).encode("utf-8")).hexdigest())
    for path in sorted(FIXTURES.rglob("*.mmd")) + sorted(FIXTURES.rglob("*.puml")):
        if path.parent.name == "real":
            continue
        package = path.parent if (path.parent / "__init__.py").exists() else FIXTURES / path.name.split(".")[0]
        diagram = parsed(path.read_text(encoding="utf-8"))
        tag = f"fixture file {path.relative_to(FIXTURES).as_posix()}"
        if isinstance(diagram, StateDiagram):
            for rule, net in STATE_SETTINGS:
                keep(f"{tag}|state|{rule}|{net}", lambda: graph_of(package, net).cut_state(diagram, rule))
        elif isinstance(diagram, ClassDiagram):
            notation = "plantuml" if path.suffix == ".puml" else "mermaid"
            for source in SOURCES:
                for uses, rule in CLASS_SETTINGS:
                    keep(f"{tag}|class|{source}|{uses}|{rule}|{notation}", lambda: graph_of(package).cut_class(diagram, source, uses, rule, notation))
    for name in MODULE_CUTS_OF:
        for n, diagram in enumerate(drawn_modules(graph_of(FIXTURES / name).module_facts())):
            keep(f"fixture package {name}/made-up module {n}|module", lambda: graph_of(FIXTURES / name).cut_module(diagram))
    return out


def same_lists(test, package, diagram, notation: str = "mermaid") -> int:
    """Hold the graph's lists equal to today's for one diagram under every setting that bears on it; returns how many were compared."""
    compared = 0
    if isinstance(diagram, ModuleDiagram):
        test.assertEqual(cut(graph_of(package), diagram), sent(diagram, package))
        return 1
    if isinstance(diagram, StateDiagram):
        for state_rule, net in STATE_SETTINGS:
            want = sent(diagram, package, state_rule=state_rule, net=net, notation=notation)
            got = cut(graph_of(package, net), diagram, state_rule=state_rule)
            if want[0] == "error" and "must name its subject" in want[2]:
                want, got = want[:2], got[:2]           # the check words this one by notation; the graph does not know the notation
            test.assertEqual(got, want, (diagram.subject, state_rule, net))
            compared += 1
        return compared
    for source in SOURCES:
        for uses, rule in CLASS_SETTINGS:
            want = sent(diagram, package, source, uses, rule, notation=notation)
            test.assertEqual(cut(graph_of(package), diagram, source, uses, rule, notation=notation), want, (source, uses, rule))
            compared += 1
    return compared


def drawn_classes(facts: dict) -> list:
    """Class diagrams made from the facts themselves, so that every list has something in it: one with half the
    links, some false links and a class that is not there; one that names classes by their last word; an empty one."""
    ids = [c["id"] for c in facts["classes"]]
    inherits = [(e["from"], e["to"]) for e in facts["inherits"] if e["internal"]]
    uses = [(e["from"], e["to"]) for e in facts["uses"]]
    redundant = [(e["from"], e["to"]) for e in facts["uses"] if e.get("redundant")]
    out = [ClassDiagram()]
    if ids:
        out.append(ClassDiagram(classes=ids + ["Ghost"], inherits=inherits[::2] + [(b, a) for a, b in inherits[:1]],
                                uses=uses[::2] + redundant[::2] + [(c, ids[0]) for c in ids[:40]] + [(c, ids[-1]) for c in ids[:40]] + [("Ghost", ids[0])]))
        last = [i.split(".")[-1] for i in ids]
        short = {i: i.split(".")[-1] for i in ids if last.count(i.split(".")[-1]) == 1}
        out.append(ClassDiagram(classes=list(short.values()), inherits=[(short[a], short[b]) for a, b in inherits if a in short and b in short],
                                uses=[(short[a], short[b]) for a, b in uses if a in short and b in short]))
        twice = [name for name in sorted(set(last)) if last.count(name) > 1]
        if twice:
            out.append(ClassDiagram(classes=twice[:1]))         # a name that matches several classes: both sides must refuse it
    return out


def drawn_modules(facts: dict) -> list:
    ids = [m["id"] for m in facts["modules"]]
    imports = [(e["from"], e["to"]) for e in facts["imports"]]
    return [ModuleDiagram(), ModuleDiagram(nodes=ids + ["ghost"], imports=imports[::2] + [(b, a) for a, b in imports[:3]] + [("ghost", ids[0])])]


def drawn_states(machine: dict, start: str) -> list:
    """State diagrams for one state machine: one that draws about half of what the code does, with unvouched
    transitions, labels that only an unknown entry could explain, other names of states, and false states, arrows
    and labels; one that draws exactly what the code does; and, for a field behind a property, one under its other name."""
    states = list(machine["states"])
    subject = f'{machine["class"]}.{machine["field"]}'
    pairs = [(t["from"], t["to"]) for t in machine["transitions"]]
    shaky = machine.get("unvouched", [])
    more = list(machine.get("unread_members", [])) + list(machine.get("aliases", {}))
    label = lambda a, b, m: {"line": 1, "from": a, "to": b, "label": m}
    labels = [label(t["from"], t["to"], t["method"]) for t in machine["transitions"][::2]]
    labels += [label(u["from"], u["to"], u["method"]) for u in shaky if u["from"] != start]
    methods = sorted({u["method"] for u in machine["unknown"] if u.get("method")}) + ["no_such_method"]
    false_pairs = []
    if states:
        labels += [label(states[0], states[-1], m) for m in methods] + [label(states[0], "Nowhere", methods[0])]
        labels += [label(name, states[0], methods[0]) for name in more]
        false_pairs = [(states[-1], states[0]), (states[0], "Nowhere")] + [(states[0], name) for name in more]
    seen: list = []
    for pair in pairs[::2] + [(u["from"], u["to"]) for u in shaky if u["from"] != start] + false_pairs:
        if pair not in seen:
            seen.append(pair)
    initial = list(dict.fromkeys(list(machine["initial"]) + [u["to"] for u in shaky if u["from"] == start] + states[:1]))
    out = [StateDiagram(subject=subject, states=states + more + ["Nowhere"], initial=initial, transitions=seen, method_labels=labels),
           StateDiagram(subject=subject, states=states, initial=list(machine["initial"]), transitions=list(dict.fromkeys(pairs)),
                        method_labels=[label(t["from"], t["to"], t["method"]) for t in machine["transitions"]])]
    if "property" in machine:
        for name in (machine["property"]["property"], machine["property"]["attribute"]):
            out.append(StateDiagram(subject=f'{machine["class"].split(".")[-1]}.{name}', states=states, initial=states[:1], transitions=pairs[:3]))
    return out


def all_drawn(test, package) -> dict:
    """Every made-up diagram of a package compared; returns how many comparisons of each kind were made."""
    graph = graph_of(package)
    done = {"class": 0, "module": 0, "state": 0}
    for source in SOURCES:
        for diagram in drawn_classes(graph.class_facts(source)):
            done["class"] += same_lists(test, package, diagram)
    for diagram in drawn_modules(graph.module_facts()):
        done["module"] += same_lists(test, package, diagram)
    for machine in graph.machines():            # each diagram is compared with the safety net on and off
        for diagram in drawn_states(machine, graph.settings["start"]):
            done["state"] += same_lists(test, package, diagram)
    test.assertEqual(same_lists(test, package, StateDiagram(subject="NoSuchClass.nothing")), 4)
    test.assertEqual(same_lists(test, package, StateDiagram(subject=None)), 4)
    return done


def readers_come_back(test, package) -> None:
    """Each reader's result, rebuilt from the graph alone, is the result the reader gives: the same JSON text."""
    from spectracer import behaviour, hiding
    from spectracer.extract import extract
    from spectracer.modules import extract_modules
    graph = graph_of(package)
    text = lambda value: json.dumps(value)
    test.assertEqual(text(graph.class_facts("ast")), text(extract(package)))
    if "mypy" in SOURCES:
        test.assertEqual(text(graph.class_facts("mypy")), text(read("mypy_facts", package, types="on")))
    test.assertEqual(text(graph.module_facts()), text(extract_modules(package)))
    test.assertEqual(graph.members(), hiding.members(package))
    test.assertEqual(text(graph.effects()), text(behaviour.effects(package)))
    test.assertEqual(text(graph.machines()), text(read("state_machines", package, safety_net="on", types="on")))
    test.assertEqual(text(graph_of(package, "off").machines()), text(read("state_machines", package, safety_net="off", types="on")))


def unknown_counts(package) -> dict:
    """How many unknown entries each reader gives, counted from the readers themselves."""
    from collections import Counter
    from spectracer.extract import extract
    from spectracer.modules import extract_modules
    graph_of(package)
    out = {}
    links = {"extract": extract(package)}
    if "mypy" in SOURCES:
        links["mypy"] = read("mypy_facts", package, types="on")
    for name, facts in links.items():
        out[name] = dict(Counter(u["kind"] for u in facts["unknown"]))
        if name == "extract" and facts.get("skipped_files"):
            out[name]["file"] = len(facts["skipped_files"])
    mods = extract_modules(package)
    out["modules"] = {"calls": len(mods["unresolved_calls"]), "imports": len(mods["dynamic_imports"]), "file": len(mods.get("skipped_files", []))}
    out["state_machines"] = {"changes-state": sum(len(m["unknown"]) for m in read("state_machines", package, safety_net="on", types="on"))}
    return {name: {k: n for k, n in counts.items() if n} for name, counts in out.items() if any(counts.values())}
