"""A small local page for showing Spec Tracer. A demo aid, not part of the package.

    PYTHONPATH=src .venv/bin/python demo/app.py          then open http://localhost:8765

It does two things: writes a diagram from a codebase (spectracer.generate, no LLM), and checks a diagram
against the codebase (spectracer.check, verdict by the Lean checker). It also shows what was handed to the
Lean checker and what came back. Standard library only; it listens on this machine only.
"""
from __future__ import annotations

import json
import re
import sys
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from spectracer import check as check_module          # noqa: E402
from spectracer import generate                       # noqa: E402
from spectracer import graphcheck                     # noqa: E402
from spectracer.behaviour import state_machines       # noqa: E402
from spectracer.mypy_facts import mypy_facts          # noqa: E402

HERE = Path(__file__).resolve().parent
MERMAID = ROOT / ".external" / "demo" / "mermaid.min.js"
EXAMPLES = [
    ("Shop (small example written for the tests)", ROOT / "tests" / "fixtures" / "shop"),
    ("itsdangerous 2.2.0 (real open-source library)", ROOT / ".external" / "itsdangerous" / "src" / "itsdangerous"),
    ("tinydb 4.8.2 (real open-source library)", ROOT / ".external" / "tinydb" / "tinydb"),
    ("tenacity (real open-source library)", ROOT / ".external" / "tenacity" / "tenacity"),
    ("cachetools 5.5.2 (real open-source library)", ROOT / ".external" / "cachetools" / "src" / "cachetools"),
    ("websockets (real open-source library)", ROOT / ".external" / "survey" / "projects" / "websockets"),
    ("Spec Tracer itself", ROOT / "src" / "spectracer"),
]
# Diagrams an LLM (Claude) drew from reading the code, saved before the tool was run on them. Kept as drawn.
_REAL = ROOT / "tests" / "fixtures" / "real"
DRAFTS = [
    ("itsdangerous: classes, first draft", _REAL / "itsdangerous.first-draft.mmd", EXAMPLES[1][1]),
    ("tinydb: classes, first draft", _REAL / "tinydb.classes.first-draft.mmd", EXAMPLES[2][1]),
    ("tinydb: modules, first draft", _REAL / "tinydb.modules.first-draft.mmd", EXAMPLES[2][1]),
    ("tenacity: classes, first draft", _REAL / "tenacity.classes.first-draft.mmd", EXAMPLES[3][1]),
    ("tenacity: modules, first draft", _REAL / "tenacity.modules.first-draft.mmd", EXAMPLES[3][1]),
    ("cachetools: classes, first draft", _REAL / "cachetools.classes.first-draft.mmd", EXAMPLES[4][1]),
    ("cachetools: modules, first draft", _REAL / "cachetools.modules.first-draft.mmd", EXAMPLES[4][1]),
    ("websockets: states of the connection, first draft", _REAL / "websockets.protocol-state.first-draft.mmd", EXAMPLES[5][1]),
    ("itsdangerous: classes, corrected after the check", _REAL / "itsdangerous.mmd", EXAMPLES[1][1]),
]

_last_lean: dict = {}
_real_lean = check_module._lean


def _watched_lean(payload: dict) -> dict:
    """Keep a copy of what goes to the Lean checker and what comes back, to show on the page."""
    started = time.perf_counter()
    findings = _real_lean(payload)
    _last_lean.update(sent=payload, received=findings, seconds=round(time.perf_counter() - started, 3))
    return findings


check_module._lean = _watched_lean


def _theorem() -> str:
    text = (ROOT / "lean" / "SpecTracer" / "Structure.lean").read_text(encoding="utf-8")
    found = re.search(r"theorem check_clean_iff.*?(?=\n\n|\ntheorem |\Z)", text, re.S)
    return found.group(0).strip() if found else ""


def _projects() -> list[dict]:
    return [{"name": name, "path": str(path)} for name, path in EXAMPLES if path.is_dir()]


def _drafts() -> list[dict]:
    return [{"name": name, "project": str(root)} for name, path, root in DRAFTS if path.is_file() and root.is_dir()]


def api_draft(body: dict) -> dict:
    for name, path, root in DRAFTS:
        if name == body.get("name"):
            return {"text": path.read_text(encoding="utf-8"), "project": str(root)}
    raise ValueError("No such saved diagram.")


def _has(lines: list[str], a: str, arrow: str, b: str) -> bool:
    """Is the arrow a -> b already written in the text? (So that pressing the button again adds a different one.)"""
    wanted = re.compile(rf"\s*{re.escape(a)}\s*{re.escape(arrow)}\s*{re.escape(b)}\b")
    return any(wanted.match(line) for line in lines)


def _flat(value, prefix: str = "") -> list[str]:
    """Any list or dict of findings as plain lines."""
    out: list[str] = []
    if isinstance(value, dict):
        if "edge" in value:
            edge = value["edge"]
            line = f"{edge[0]}  →  {edge[1]}" + (f"  (by {edge[2]})" if len(edge) > 2 and edge[2] else "")
            where = value.get("at")
            return [prefix + line + (f"   [{where}]" if where else "")]
        if "from" in value and ("text" in value or "why" in value):
            return [prefix + f"{value.get('from')}: {value.get('text', '')} ({value.get('why') or value.get('kind', '')})"
                    + (f"   [{value.get('file')}:{value.get('line')}]" if value.get("file") else "")]
        for key, item in value.items():
            out += _flat(item, f"{key}: " if not prefix else prefix)
    elif isinstance(value, (list, tuple)):
        if value and all(isinstance(v, str) for v in value) and 2 <= len(value) <= 3 and prefix:
            return [prefix + "  →  ".join(str(v) for v in value)]
        for item in value:
            out += _flat(item, prefix)
    elif value not in (None, "", [], {}):
        out.append(prefix + str(value))
    return out


def _summary(result: dict) -> dict:
    outcomes = result.get("outcomes", {})
    return {
        "kind": result.get("kind"),
        "conforms": bool(result.get("conforms")),
        "decided_by": result.get("decided_by"),
        "confirmed": outcomes.get("confirmed", 0),
        "not_found": outcomes.get("not_found", 0),
        "cannot_confirm": outcomes.get("cannot_confirm", 0),
        "in_diagram_not_in_code": _flat(result.get("hallucinations")),
        "cannot_confirm_list": _flat(result.get("cannot_confirm")),
        "in_code_not_in_diagram": _flat(result.get("omissions")),
        "missing": len(_flat(result.get("omissions"))),
        "coverage": result.get("coverage"),
        "source": (result.get("facts_source") or {}).get("tool"),
    }


def api_generate(body: dict) -> dict:
    root, kind = body["project"], body.get("kind", "classes")
    if kind == "classes":
        return {"text": generate.class_diagram(root)}
    if kind == "modules":
        return {"text": generate.module_diagram(root)}
    return {"text": generate.state_diagram(root, kind)}


def api_subjects(body: dict) -> dict:
    out = []
    for s in generate.state_subjects(body["project"]):
        try:
            generate.state_diagram(body["project"], s["subject"])
            out.append(s["subject"])
        except generate.CannotWrite:
            pass
    return {"subjects": out}


def api_check(body: dict) -> dict:
    _last_lean.clear()
    started = time.perf_counter()
    result = graphcheck.check(body["text"], body["project"])       # Run 37: works under SPECTRACER_CHECK_FACTS=graph too
    return {"summary": _summary(result), "seconds": round(time.perf_counter() - started, 2),
            "lean": dict(_last_lean), "theorem": _theorem()}


def api_break(body: dict) -> dict:
    """Change the diagram on purpose: add an arrow the code does not have, or take one out."""
    text, root, how = body["text"], body["project"], body["how"]
    lines = text.rstrip("\n").split("\n")
    arrow = re.compile(r"\s*\w+\s*(<\|--|--\|>|\.\.>|<\.\.|-->|<--|-\.->)")
    is_state = any(l.strip().startswith("stateDiagram") for l in lines)
    is_flow = any(l.strip().startswith(("flowchart", "graph")) for l in lines)
    if how == "remove":
        for i in range(len(lines) - 1, -1, -1):
            if arrow.match(lines[i]) and not lines[i].strip().startswith("[*]"):
                gone = lines.pop(i).strip()
                return {"text": "\n".join(lines) + "\n", "note": f"Removed: {gone}"}
        return {"text": text, "note": "No arrow to remove."}
    if is_state:
        title = next((l.split(":", 1)[1].strip() for l in lines if l.strip().startswith("title:")), "")
        machine = None
        for s in generate.state_subjects(root):
            if s["subject"] == title:
                machine = next(m for m in state_machines(root) if m["class"] == s["class"] and str(m["field"]) == s["field"])
        if machine:
            have = {(str(t["from"]), str(t["to"])) for t in machine["transitions"]}
            states = [str(s) for s in machine["states"]]
            for a in reversed(states):
                for b in states:
                    if a != b and (a, b) not in have and not _has(lines, a, "-->", b):
                        new = f"    {a} --> {b}"
                        return {"text": "\n".join(lines + [new]) + "\n", "note": f"Added: {new.strip()}"}
        return {"text": text, "note": "Every pair of states already has a transition."}
    if is_flow:
        from spectracer.modules import extract_modules
        found = extract_modules(root)
        names = generate._aliases(sorted(m["id"] for m in found["modules"]))
        have = {(e["from"], e["to"]) for e in found["imports"]}
        ids = sorted(names)
        for a in ids:
            for b in reversed(ids):
                if (a != b and (a, b) not in have and (b, a) not in have and names[a] in text and names[b] in text
                        and not _has(lines, names[a], "-->", names[b])):
                    new = f"    {names[a]} --> {names[b]}"
                    return {"text": "\n".join(lines + [new]) + "\n", "note": f"Added: {new.strip()}"}
        return {"text": text, "note": "No pair of modules is free."}
    facts = mypy_facts(root)
    ids = sorted(c["id"] for c in facts["classes"])
    names = generate._aliases(ids)
    doubtful = {u["from"] for u in facts["unknown"]}
    linked = {(e["from"], e["to"]) for e in facts["uses"]} | {(e["from"], e["to"]) for e in facts["inherits"]}
    drawn = [i for i in ids if re.search(rf"\b{re.escape(names[i])}\b", text)]
    for a in drawn:
        if a in doubtful:
            continue
        for b in reversed(drawn):
            if a != b and (a, b) not in linked and (b, a) not in linked and not _has(lines, names[a], "..>", names[b]):
                new = f"    {names[a]} ..> {names[b]}"
                return {"text": "\n".join(lines + [new]) + "\n", "note": f"Added: {new.strip()}"}
    return {"text": text, "note": "No pair of classes is free."}


ROUTES = {"/api/draft": api_draft, "/api/generate": api_generate, "/api/subjects": api_subjects, "/api/check": api_check, "/api/break": api_break}


class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, body: bytes, kind: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        path = self.path.split("?", 1)[0]
        if path in ("/", "/index.html"):
            self._send(200, (HERE / "index.html").read_bytes(), "text/html; charset=utf-8")
        elif path == "/mermaid.min.js" and MERMAID.is_file():
            self._send(200, MERMAID.read_bytes(), "application/javascript")
        elif path == "/api/projects":
            self._send(200, json.dumps({"projects": _projects(), "drafts": _drafts(), "mermaid_local": MERMAID.is_file()}).encode(), "application/json")
        else:
            self._send(404, b"not found", "text/plain")

    def do_POST(self) -> None:
        handler = ROUTES.get(self.path)
        if handler is None:
            return self._send(404, b"not found", "text/plain")
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))) or b"{}")
            if handler is not api_draft and not Path(str(body.get("project", ""))).is_dir():
                raise ValueError("That folder does not exist.")
            self._send(200, json.dumps(handler(body), default=str).encode(), "application/json")
        except Exception as error:                      # shown on the page, in plain words
            self._send(200, json.dumps({"error": f"{type(error).__name__}: {error}"}).encode(), "application/json")

    def log_message(self, *args) -> None:
        pass


def main() -> int:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    print(f"Spec Tracer demo: http://localhost:{port}   (Ctrl+C to stop)")
    HTTPServer(("127.0.0.1", port), Handler).serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
