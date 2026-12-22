"""Strict parser for the Mermaid subsets that Spec Tracer checks. Built on lark.

The grammar below is the definition of what is accepted; anything else is an
error, never a guess.

Class diagrams:
    classDiagram
    class Name
    class Node["pkg.mod.Outer.Node"]    the same, naming the class in full (or by the end of its
                                        dotted name) when the short name fits more than one class
    Parent <|-- Child        Child --|> Parent        inheritance
    A ..> B    A --> B       B <.. A    B <-- A       "uses"
A relation may end with ": label".

Module diagrams (a flowchart whose nodes are modules; an arrow means "imports"):
    flowchart LR             (or: graph TD, and so on)
    check                    a module, named by the last part of its dotted name
    core["pkg.sub.core"]     a module, named in full by the quoted text
    check --> core           check imports core
    check -->|reads| core    the same, with a label

State diagrams (one field of one class; the title names it):
    ---
    title: Order.status
    ---
    stateDiagram-v2
    [*] --> NEW              the state an object starts in
    NEW --> PAID : pay       a transition; a one-word label names the method that makes it
    NEW                      a state on its own
Nested states are not supported yet. An arrow into [*] (an end state) is kept but not checked.

"%%" starts a comment. Labels are free text: they are kept and reported as
unchecked, because nothing verifies them.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from lark import Lark, Token, Tree
from lark.exceptions import UnexpectedInput

GRAMMAR = r"""
start: _NL? (class_diagram | flowchart | state_diagram)

class_diagram: "classDiagram" (_NL class_stmt)* _NL?
class_stmt: "class" NAME ("[" QUOTED "]")?       -> class_decl
          | NAME CLASS_ARROW NAME label?        -> class_relation
label: ":" TEXT

flowchart: _FLOW_HEAD DIRECTION? (_NL flow_stmt)* _NL?
flow_stmt: node                                 -> flow_node
         | node FLOW_ARROW pipe_label? node     -> flow_edge
node: NAME ("[" QUOTED "]")?
pipe_label: "|" PIPE_TEXT "|"

state_diagram: _STATE_HEAD (_NL state_stmt)* _NL?
state_stmt: (NAME | START) STATE_ARROW (NAME | START) label?   -> transition
          | NAME                                               -> state_decl

_STATE_HEAD: "stateDiagram-v2" | "stateDiagram"
START: "[*]"
STATE_ARROW: "-->"
_FLOW_HEAD: "flowchart" | "graph"
DIRECTION: "TB" | "TD" | "BT" | "RL" | "LR"
CLASS_ARROW: "<|--" | "--|>" | "..>" | "<.." | "-->" | "<--"
FLOW_ARROW: "-->" | "-.->"
NAME: /[A-Za-z_][A-Za-z0-9_]*/
TEXT: /[^\n]+/
PIPE_TEXT: /[^|\n]+/
QUOTED: /"[^"\n]*"/
_NL: /(\r?\n[ \t]*)+/
%ignore /[ \t]+/
"""

_PARSER = Lark(GRAMMAR, parser="lalr")
_HEADERS = ("classDiagram", "flowchart", "graph", "stateDiagram-v2", "stateDiagram")
_START = "[*]"


class DiagramError(ValueError):
    def __init__(self, line_no: int, text: str, reason: str) -> None:
        super().__init__(f"line {line_no}: {reason}: {text!r}")
        self.line_no = line_no
        self.reason = reason


@dataclass
class ClassDiagram:
    classes: list[str] = field(default_factory=list)
    inherits: list[tuple[str, str]] = field(default_factory=list)   # (child, parent)
    uses: list[tuple[str, str]] = field(default_factory=list)       # (user, used)
    unchecked_labels: list[dict] = field(default_factory=list)
    full_names: dict[str, str] = field(default_factory=dict)        # name as drawn -> quoted dotted name, when given


@dataclass
class ModuleDiagram:
    nodes: list[str] = field(default_factory=list)                  # node ids as written
    full_names: dict[str, str] = field(default_factory=dict)        # node id -> quoted dotted name, when given
    imports: list[tuple[str, str]] = field(default_factory=list)    # (importer, imported)
    unchecked_labels: list[dict] = field(default_factory=list)


@dataclass
class StateDiagram:
    subject: str | None = None                                       # "Class.field", from the title
    states: list[str] = field(default_factory=list)
    initial: list[str] = field(default_factory=list)
    transitions: list[tuple[str, str]] = field(default_factory=list)
    method_labels: list[dict] = field(default_factory=list)          # one-word labels: checked as method names
    unchecked_labels: list[dict] = field(default_factory=list)       # free-text labels and end states


def _front_matter(lines: list[str], raw_lines: list[str]) -> str | None:
    """Read and blank out a leading '---' block. Only 'title:' is accepted in it."""
    first = next((i for i, line in enumerate(lines) if line.strip()), None)
    if first is None or lines[first].strip() != "---":
        return None
    title = None
    for i in range(first + 1, len(lines)):
        text = lines[i].strip()
        if text == "---":
            for j in range(first, i + 1):
                lines[j] = ""
            return title
        key, colon, value = text.partition(":")
        if text and (not colon or key.strip() != "title" or not value.strip()):
            raise DiagramError(i + 1, raw_lines[i], "only 'title: ...' is accepted between the '---' lines")
        if text:
            title = value.strip()
    raise DiagramError(first + 1, raw_lines[first], "the '---' block is never closed")


def _strip_comments(text: str) -> list[str]:
    return [raw.split("%%", 1)[0].rstrip() for raw in text.splitlines()]


def parse(text: str) -> ClassDiagram | ModuleDiagram | StateDiagram:
    raw_lines = text.splitlines()
    lines = _strip_comments(text)
    title = _front_matter(lines, raw_lines)
    first = next((i for i, line in enumerate(lines) if line.strip()), None)
    if first is None:
        raise DiagramError(1, "", "empty diagram")
    head = lines[first].split()
    if head[0] not in _HEADERS or (head[0] == "classDiagram" and len(head) > 1):
        raise DiagramError(first + 1, raw_lines[first], "the first line must be 'classDiagram', 'flowchart' or 'stateDiagram-v2'")
    try:
        tree = _PARSER.parse("\n".join(lines))
    except UnexpectedInput as error:
        line_no = error.line if error.line and error.line > 0 else len(lines)
        raw = raw_lines[line_no - 1] if line_no <= len(raw_lines) else ""
        nested = "nested states are not supported yet" if head[0].startswith("stateDiagram") else "class members are not supported yet"
        reason = nested if "{" in raw or "}" in raw else "not part of the supported subset"
        raise DiagramError(line_no, raw, reason) from None
    body = tree.children[0]
    if body.data == "state_diagram":
        return _state_diagram(body, title)
    if title is not None:
        raise DiagramError(1, raw_lines[0], "a title block is only used by state diagrams")
    return _class_diagram(body) if body.data == "class_diagram" else _module_diagram(body)


def _state_diagram(body: Tree, title: str | None) -> StateDiagram:
    diagram = StateDiagram(subject=title)

    def add_state(name: str) -> None:
        if name != _START and name not in diagram.states:
            diagram.states.append(name)

    for stmt in body.children:
        if stmt.data == "state_decl":
            add_state(str(stmt.children[0]))
            continue
        left, _, right = (str(c) for c in stmt.children[:3])
        line = stmt.children[0].line
        text = str(stmt.children[3].children[0]).strip() if len(stmt.children) > 3 else None
        add_state(left)
        add_state(right)
        if left == _START and right == _START:
            raise DiagramError(line, "[*] --> [*]", "an arrow cannot join the start marker to the end marker")
        if right == _START:
            diagram.unchecked_labels.append({"line": line, "from": left, "to": _START, "label": "end state" + (f": {text}" if text else "")})
        elif left == _START:
            if right not in diagram.initial:
                diagram.initial.append(right)
            if text:
                diagram.unchecked_labels.append({"line": line, "from": _START, "to": right, "label": text})
        else:
            if (left, right) not in diagram.transitions:
                diagram.transitions.append((left, right))
            if text and text.isidentifier():
                diagram.method_labels.append({"line": line, "from": left, "to": right, "label": text})
            elif text:
                diagram.unchecked_labels.append({"line": line, "from": left, "to": right, "label": text})
    return diagram


def _class_diagram(body: Tree) -> ClassDiagram:
    diagram = ClassDiagram()

    def add_class(name: str) -> None:
        if name not in diagram.classes:
            diagram.classes.append(name)

    for stmt in body.children:
        if stmt.data == "class_decl":
            name = str(stmt.children[0])
            add_class(name)
            if len(stmt.children) > 1:
                full = str(stmt.children[1])[1:-1].strip()
                if diagram.full_names.setdefault(name, full) != full:
                    raise DiagramError(stmt.children[1].line, full, f"class {name!r} is given two different names")
            continue
        left, arrow, right = (str(c) for c in stmt.children[:3])
        add_class(left)
        add_class(right)
        if arrow == "<|--":
            edge, target = (right, left), diagram.inherits
        elif arrow == "--|>":
            edge, target = (left, right), diagram.inherits
        elif arrow in ("..>", "-->"):
            edge, target = (left, right), diagram.uses
        else:  # "<.." or "<--"
            edge, target = (right, left), diagram.uses
        if edge not in target:
            target.append(edge)
        if len(stmt.children) > 3:
            text: Token = stmt.children[3].children[0]
            diagram.unchecked_labels.append({"line": text.line, "from": edge[0], "to": edge[1], "label": str(text).strip()})
    return diagram


def _module_diagram(body: Tree) -> ModuleDiagram:
    diagram = ModuleDiagram()

    def add_node(node: Tree) -> str:
        name = str(node.children[0])
        if name not in diagram.nodes:
            diagram.nodes.append(name)
        if len(node.children) > 1:
            full = str(node.children[1])[1:-1].strip()
            if diagram.full_names.setdefault(name, full) != full:
                token: Token = node.children[1]
                raise DiagramError(token.line, full, f"node {name!r} is given two different names")
        return name

    for stmt in body.children:
        if isinstance(stmt, Token):      # the direction, e.g. LR
            continue
        if stmt.data == "flow_node":
            add_node(stmt.children[0])
            continue
        nodes = [c for c in stmt.children if isinstance(c, Tree) and c.data == "node"]
        edge = (add_node(nodes[0]), add_node(nodes[1]))
        if edge not in diagram.imports:
            diagram.imports.append(edge)
        for child in stmt.children:
            if isinstance(child, Tree) and child.data == "pipe_label":
                text: Token = child.children[0]
                diagram.unchecked_labels.append({"line": text.line, "from": edge[0], "to": edge[1], "label": str(text).strip()})
    return diagram
