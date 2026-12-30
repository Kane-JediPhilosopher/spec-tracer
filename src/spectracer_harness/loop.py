"""Draw, check, send the findings back; at most ROUNDS times.

A "drawer" is anything that turns a prompt into a reply: a function, or a command that reads the prompt on
standard input and writes its reply on standard output (command_drawer). This module names no provider and
makes no network call. Whatever the drawer command is, the prompt goes to it: with context="inline" that
prompt holds the source of the package, so the choice of command is also the choice of where the code goes.

What the first prompt holds: the task, the notation rules, and the source (or only the folder and the list
of files). It holds none of the facts Spec Tracer reads from the code: the drawer has to read the code itself.
Later prompts add the previous diagram and the findings of the check, which is the point of the loop.
Every prompt is complete in itself, so a drawer with no memory works.

Rules of the loop:
- A reply that is not a diagram the core accepts is sent back with the reason and counts as a round.
- A reply of another kind of diagram than the one asked for is refused the same way.
- No pass by deletion: a class, module or state that exists in the code and was drawn in an earlier round
  must stay drawn. A round that conforms without it is not accepted.
- The written diagram is labelled "conforms" only if the core's check of that exact labelled text conforms.
- Everything must be drawn (Run 34; the user's choice of 2026-12-29): the loop asks the core for its stricter rule,
  complete="on", so a diagram that leaves out a class, module or state the tool read in the code does not conform,
  and the findings name what is left out. run(..., complete="off") and --allow-partial give the core's own default,
  under which a first draft may leave things out.

Where the check takes its facts from (Run 35). run(..., check_facts=...), or SPECTRACER_CHECK_FACTS, as for the core;
with neither, "graph" (the default of the loop since Run 36, the user's choice of 2026-12-30; the core's own default
stays "direct"):
  "direct"  every check of every round reads the package again, as before Run 35. Nothing here is different.
  "graph"   (the default here) the core takes its facts from a fact graph. With reuse "on" (the default; run(..., reuse="off"),
            SPECTRACER_HARNESS_REUSE=off or --no-reuse turn it off) one graph is built in the first round and used by
            every later check of the run, for as long as the package's files are as they were: before each check the
            path and the content of every .py and .pyi file under the package are hashed, and the graph is built again
            when the hash or one of the SPECTRACER_* settings has changed. With reuse "off" the core builds a graph
            for every check. The result of a run then has one more key, "facts": the two settings and how many times
            a graph was built and reused. What is not watched: files outside the package's folder (mypy also reads
            what the package imports).
"""
from __future__ import annotations

import hashlib
import os
import re
import shlex
import subprocess
from pathlib import Path
from typing import Callable

from spectracer.graphcheck import GraphDoesNotFit, GraphError, check, facts_mode, graph_for     # Run 37: the check through graphcheck, which builds the graph

Drawer = Callable[[str], str]
ROUNDS = 5                      # the cap accepted on 2026-12-21
INLINE_LIMIT = 200_000          # characters of source that go into one prompt; above it, use context="path"
_HEADERS = ("classDiagram", "flowchart", "graph", "stateDiagram", "---", "@startuml")
_KIND_OF = {"classes": "class", "modules": "module"}

NOTATION = {
    "class": """classDiagram
    class Name                          one line for every class
    class Node["pkg.mod.Outer.Node"]    the same, naming the class in full when two classes share a short name
    Parent <|-- Child                   Child inherits from Parent
    A ..> B                             class A uses class B: A names B in an annotation or anywhere in its body""",
    "module": """flowchart LR
    check                               one line for every module, named by the last part of its dotted name
    core["pkg.sub.core"]                the same, naming the module in full
    check --> core                      module check imports module core""",
    "state": """---
title: Class.field
---
stateDiagram-v2
    [*] --> NEW                         the state an object starts in
    NEW --> PAID : pay                  a change of state; the one-word label is the method that makes it
    NEW                                 a state on its own""",
}
TASK = {
    "class": "Draw a class diagram of the package: every class defined in it, every inheritance link between "
             "those classes, and a 'uses' arrow wherever one of them uses another.",
    "module": "Draw a module diagram of the package: every module (each .py file) and an arrow wherever one "
              "module of the package imports another.",
    "state": "Draw a state diagram of the field {subject}: every state it can hold, the state an object starts "
             "in, and every change of state a method can make. The title must be exactly {subject}.",
}


def fingerprint(package_dir: str | Path) -> str:
    """One value for the package as it is now (Run 35): a hash of the path and the content of every .py and .pyi file
    under its folder, in sorted order. Two calls give the same value exactly when no such file was added, removed,
    renamed or changed in between. A file that cannot be opened counts by its path and the reason."""
    root = Path(package_dir).resolve()
    seen = hashlib.sha256()
    for path in sorted(p for pattern in ("*.py", "*.pyi") for p in root.rglob(pattern)):
        try:
            content = path.read_bytes()
        except OSError as error:
            content = f"cannot be read: {type(error).__name__}".encode()
        name = path.relative_to(root).as_posix().encode()
        seen.update(len(name).to_bytes(8, "big") + name + len(content).to_bytes(8, "big") + content)
    return seen.hexdigest()


class Facts:
    """Run 35: the fact graph of one run of the loop. graph() gives a graph that fits a check of a diagram of the
    kind asked for ("class", "module" or "state"), building it only when there is none yet or when the package's files
    or the SPECTRACER_* settings are not what they were at the last build. builds and reused count the two cases."""

    def __init__(self, package_dir: str | Path, what: str) -> None:
        self.package_dir, self.what = package_dir, what
        self.builds = self.reused = 0
        self._graph = self._mark = None

    def mark(self) -> tuple:
        return (fingerprint(self.package_dir), tuple(sorted((k, v) for k, v in os.environ.items() if k.startswith("SPECTRACER_"))))

    def graph(self):
        mark = self.mark()              # taken before the build: a file changed while building shows at the next check
        if self._graph is None or mark != self._mark:
            self._graph, self._mark = None, mark
            self._graph = graph_for(self.package_dir, self.what)
            self.builds += 1
        else:
            self.reused += 1
        return self._graph


class DrawerFailed(RuntimeError):
    """The drawer gave no usable reply (the command failed, printed nothing, or ran out of time)."""


def command_drawer(command: str, timeout: float = 600) -> Drawer:
    """A drawer that runs a command: the prompt on its standard input, its reply on its standard output.
    The command is split like a shell would split it but is run without a shell."""
    argv = shlex.split(command)
    if not argv:
        raise ValueError("The drawer command is empty.")

    def draw(prompt: str) -> str:
        try:
            done = subprocess.run(argv, input=prompt, text=True, capture_output=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            raise DrawerFailed(f"the drawer command gave no reply within {timeout:g} seconds") from None
        except OSError as error:
            raise DrawerFailed(f"the drawer command could not be started: {error}") from None
        if done.returncode != 0:
            said = (done.stderr or done.stdout or "").strip().splitlines()[-3:]
            raise DrawerFailed(f"the drawer command ended with code {done.returncode}: {' | '.join(said)}")
        if not done.stdout.strip():
            raise DrawerFailed("the drawer command printed nothing")
        return done.stdout

    return draw


def _kind(kind: str) -> str:
    """'classes' or 'modules', or a state subject written Class.field."""
    if kind in _KIND_OF:
        return _KIND_OF[kind]
    if re.fullmatch(r"[A-Za-z_][\w.]*\.[A-Za-z_]\w*", kind):
        return "state"
    raise ValueError(f"kind must be 'classes', 'modules' or a field written Class.field, not {kind!r}")


def _files(root: Path) -> list[Path]:
    return sorted(p for p in root.rglob("*.py") if "__pycache__" not in p.parts)


def draft_prompt(package_dir: str | Path, kind: str, context: str = "inline") -> str:
    """The first prompt. context="inline" puts the source in the prompt; "path" gives only the folder and
    the list of files, for a drawer that can read files itself."""
    root = Path(package_dir).resolve()
    if not root.is_dir():
        raise ValueError(f"{root} is not a folder")
    if context not in ("inline", "path"):
        raise ValueError(f"context must be 'inline' or 'path', not {context!r}")
    what = _kind(kind)
    files = _files(root)
    parts = [
        "You are drawing a diagram of a Python package. A tool will check your diagram against the code, "
        "arrow by arrow, so draw only what the code shows and leave nothing out between the things you draw.",
        "Task: " + TASK[what].format(subject=kind),
        "Notation: Mermaid, and only these forms (anything else is refused). The text on the right of each "
        "line is an explanation, not part of the notation. '%%' starts a comment.\n" + NOTATION[what],
        "Reply with the whole diagram and nothing else, in one ```mermaid block.",
        f"The package is '{root.name}'. Its files:\n" + "\n".join(f"  {p.relative_to(root.parent).as_posix()}" for p in files),
    ]
    if context == "path":
        parts.append(f"Read the files yourself. The folder is: {root}")
    else:
        source = [f"=== {p.relative_to(root.parent).as_posix()} ===\n{p.read_text(encoding='utf-8', errors='replace')}" for p in files]
        size = sum(len(s) for s in source)
        if size > INLINE_LIMIT:
            raise ValueError(f"The source is {size} characters, above the limit of {INLINE_LIMIT} for one prompt. "
                             'Use context="path" (--context path) with a drawer that can read files.')
        parts.append("The source:\n\n" + "\n\n".join(source))
    return "\n\n".join(parts) + "\n"


def extract_diagram(reply: str) -> str:
    """The diagram inside a reply: the first fenced block that starts like a diagram, else the whole reply."""
    for block in re.findall(r"```[A-Za-z]*[ \t]*\n(.*?)```", reply, flags=re.S):
        if block.strip().startswith(_HEADERS):
            return block.strip("\n") + "\n"
    return reply.strip("\n") + "\n"


def _lines(value, prefix: str = "") -> list[str]:
    """Any list or dict of findings as plain lines."""
    out: list[str] = []
    if isinstance(value, dict):
        if "edge" in value:
            edge = value["edge"]
            line = f"{edge[0]} -> {edge[1]}" + (f" (by {edge[2]})" if len(edge) > 2 and edge[2] else "")
            return [prefix + line + (f"   [{value['at']}]" if value.get("at") else "")]
        for key, item in value.items():
            out += _lines(item, prefix or f"{key}: ")
    elif isinstance(value, (list, tuple)):
        if value and prefix and 2 <= len(value) <= 3 and all(isinstance(v, str) for v in value):
            return [prefix + " -> ".join(value)]
        for item in value:
            out += _lines(item, prefix)
    elif value not in (None, ""):
        out.append(prefix + str(value))
    return out


def findings(result: dict, dropped: list[str]) -> str:
    """The result of one check as plain text for the drawer."""
    said = []
    left_out = [name for name in result.get("not_drawn") or [] if name not in dropped]
    wrong = _lines(result.get("hallucinations"))
    missing = _lines(result.get("omissions"))
    doubt = _lines(result.get("cannot_confirm"))
    if wrong:
        said.append("In your diagram but not in the code (remove or correct each):\n" + "\n".join("  - " + w for w in wrong))
    if missing:
        said.append("In the code, between things you drew, but missing from your diagram (add each; the place in "
                    "the code is in brackets):\n" + "\n".join("  - " + m for m in missing))
    if left_out:
        said.append("In the code but not in your diagram at all (draw each, with its links to the rest):\n"
                    + "\n".join("  - " + name for name in left_out))
    if dropped:
        said.append("You drew these before and they exist in the code, so they must stay in the diagram (put them "
                    "back, with their links):\n" + "\n".join("  - " + d for d in dropped))
    if doubt:
        said.append("The tool could not confirm these, because it could not read everything at that place. They do "
                    "not fail the check; keep each only if the code shows it:\n" + "\n".join("  - " + d for d in doubt))
    return "\n\n".join(said)


def _next_prompt(first: str, diagram: str, told: str, round_no: int, rounds: int) -> str:
    return (f"{first}\nThis is round {round_no} of {rounds}. Your previous diagram was:\n\n```mermaid\n{diagram}```\n\n"
            f"The tool checked it and it was not accepted.\n\n{told}\n\n"
            "Reply with the whole corrected diagram and nothing else, in one ```mermaid block.\n")


def labelled(diagram: str, note: str) -> str:
    """The diagram with a comment line after its heading line."""
    lines = diagram.rstrip("\n").split("\n")
    for i, line in enumerate(lines):
        if line.strip().startswith(("classDiagram", "flowchart", "graph", "stateDiagram")):
            return "\n".join(lines[: i + 1] + [f"    %% {note}"] + lines[i + 1:]) + "\n"
    return diagram.rstrip("\n") + f"\n%% {note}\n"


def run(package_dir: str | Path, kind: str, drawer: Drawer, rounds: int = ROUNDS, context: str = "inline",
        complete: str = "on", check_facts: str | None = None, reuse: str | None = None) -> dict:
    """The loop. Returns: conforms, stopped ("conforms", "cap" or "drawer failed"), rounds, cap, kind, complete,
    diagram (the last text, labelled), result (the core's last check, or None), history (one entry per round),
    and reason when the drawer failed.
    complete: "on" (the default here): everything the tool read in the code must be drawn; "off": the core's own
    default, where what a diagram leaves out is only counted.
    check_facts, reuse (Run 35; see the module notes): "graph" (the default here since Run 36) or "direct"; and, under "graph", "on" (the
    default: one graph for the run, built again only when the package's files change) or "off". Under "graph" the
    returned dict also has "facts"."""
    if rounds < 1:
        raise ValueError("rounds must be at least 1")
    if complete not in ("on", "off"):
        raise ValueError(f"complete must be 'on' or 'off', not {complete!r}")
    check_facts = facts_mode(check_facts or os.environ.get("SPECTRACER_CHECK_FACTS") or "graph")      # Run 36: the loop's own default
    reuse = reuse or os.environ.get("SPECTRACER_HARNESS_REUSE") or "on"
    if reuse not in ("on", "off"):
        raise ValueError(f"reuse must be 'on' or 'off', not {reuse!r}")
    what = _kind(kind)
    kept = Facts(package_dir, what) if check_facts == "graph" and reuse == "on" else None

    def ask(diagram_text: str) -> dict:
        """One check by the core. Under "direct" this is the call the loop always made."""
        try:
            if kept is None:
                return check(diagram_text, package_dir, complete=complete, check_facts=check_facts)
            try:
                return check(diagram_text, package_dir, complete=complete, check_facts="graph", graph=kept.graph())
            except GraphDoesNotFit:         # the reply is of another kind than the graph was built for: let the core build its own
                return check(diagram_text, package_dir, complete=complete, check_facts="graph")
        except GraphError as error:         # a fault of the tool, not of the drawing: never told to the drawer as a refusal
            raise RuntimeError(f"the fact graph could not be used: {error}") from error
        finally:
            if check_facts == "graph":
                out["facts"] = {"check_facts": "graph", "reuse": reuse, "graph_builds": kept.builds if kept else None,
                                "graph_reused": kept.reused if kept else None}

    first = draft_prompt(package_dir, kind, context)
    prompt, history, never_drawn, last, text = first, [], None, None, None
    out = {"conforms": False, "stopped": "cap", "rounds": 0, "cap": rounds, "kind": kind, "complete": complete, "diagram": None,
           "result": None, "history": history}
    for round_no in range(1, rounds + 1):
        try:
            reply = drawer(prompt)
        except DrawerFailed as error:
            out.update(stopped="drawer failed", reason=str(error))
            break
        out["rounds"] = round_no
        text = extract_diagram(reply)
        entry = {"round": round_no, "diagram": text}
        history.append(entry)
        try:
            result = ask(text)
            if result["kind"] != what:
                raise ValueError(f"This is a {result['kind']} diagram; a {what} diagram was asked for.")
            subject = result.get("subject")
            if what == "state" and kind not in (f"{subject['class']}.{subject['field']}", f"{subject['class'].split('.')[-1]}.{subject['field']}"):
                raise ValueError(f"This diagram is of {subject['class']}.{subject['field']}; {kind} was asked for.")
        except ValueError as error:                     # not a diagram the core accepts: say why, count the round
            told = f"The tool refused the text: {error}"
            entry.update(outcome="refused", told=told)
        else:
            last = result
            not_drawn = set(result["coverage"]["not_drawn"])
            dropped = sorted(not_drawn - never_drawn) if never_drawn is not None else []
            never_drawn = not_drawn if never_drawn is None else never_drawn & not_drawn
            entry.update(outcome="conforms" if result["conforms"] and not dropped else "does not conform",
                         counts=dict(result["outcomes"]), missing=len(_lines(result.get("omissions"))), dropped=dropped,
                         not_drawn=list(result.get("not_drawn") or []),
                         drawn=result["coverage"]["drawn"], total=result["coverage"]["total"])
            if entry["outcome"] == "conforms":
                note = (f"Drawn by an LLM; checked by Spec Tracer: conforms to the code as it was at the check, after {round_no} "
                        f"round{'s' if round_no > 1 else ''}. {result['coverage']['drawn']} of {result['coverage']['total']} drawn.")
                final = labelled(text, note)
                again = ask(final)       # the label is only true of the text it sits in
                if again["conforms"] and again["outcomes"] == result["outcomes"]:
                    out.update(conforms=True, stopped="conforms", diagram=final, result=again)
                    return out
                told = "The tool could not re-check the labelled diagram with the same result."
                entry.update(outcome="does not conform", told=told)
            else:
                told = findings(result, dropped)
                entry["told"] = told
        prompt = _next_prompt(first, text, told, round_no + 1, rounds)
    out["result"] = last
    if text is not None:
        why = (f"the drawer stopped replying in round {out['rounds'] + 1}" if out["stopped"] == "drawer failed"
               else f"differences remained after {out['rounds']} round{'s' if out['rounds'] != 1 else ''}")
        out["diagram"] = labelled(text, f"Drawn by an LLM. NOT conforming: Spec Tracer did not accept it ({why}). Do not rely on it.")
    return out
