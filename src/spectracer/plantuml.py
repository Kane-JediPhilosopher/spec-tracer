"""Strict parser for the PlantUML subset that Spec Tracer checks. Built on lark.

It produces the same diagram objects as spectracer.mermaid (ClassDiagram, StateDiagram), so a
PlantUML diagram is checked exactly as its Mermaid equivalent would be. Anything outside the
subset is refused with the line number; nothing is skipped without being counted.

    parse(text)       -> ClassDiagram or StateDiagram
    to_mermaid(text)  -> the same diagram in the Mermaid subset (how a PlantUML text was checked before Run 16;
                         spectracer.check.check now takes the PlantUML text itself and calls parse)
    ignored(text)     -> the constructs that were read but carry no checked claim, one entry each
    ignored_counts(text) -> the same, counted by kind

The text must start with '@startuml' and end with '@enduml'. A line starting with ' is a
comment, and so is a /' ... '/ block; comments are dropped, as Mermaid's %% comments are.

Class diagrams:
    class Name                          also: abstract class Name, abstract Name, interface Name
    class Name { ... }                  the body is read; each member line is ignored and counted
    class "pkg.mod.Name" as Name        the class named in full, drawn as Name (also: class Name as "pkg.mod.Name");
                                        the same as Mermaid's  class Name["pkg.mod.Name"]
    class "Name"                        a quoted plain name is the name
    Parent <|-- Child    Child --|> Parent        inheritance
    A ..> B    B <.. A                            "uses"
    A --> B    B <-- A                            refused: an association (see ASSOCIATION_AS_USES below)
    Name : text                         declares the class; the text is a member, ignored and counted
    package core { ... }                grouping only, see "Packages and namespaces"
A relation may end with ": label" (kept and reported as unchecked, as in Mermaid). Arrows may be
longer (<|---, ...>) and may carry a direction (-up->, -l->); neither changes the meaning.

State diagrams (one field of one class; the title names it):
    title Order.status                  the subject, "Class.field"
    [*] --> NEW                         the state an object starts in
    NEW --> PAID : pay                  a transition; a one-word label names the method that makes it
    NEW -> PAID                         the same arrow, drawn short; -right-> and ---> also
    state NEW                           a state on its own
    state "Waiting" as NEW              the same; the description is ignored and counted
    NEW : text                          declares the state; the text is a description, ignored and counted
An arrow into [*] (an end state) is kept but not checked, as in Mermaid.

Which kind a text is. PlantUML has no header line, so: a text that uses '[*]' or the word
'state' is a state diagram; otherwise a text that declares a class or a package, or draws an
arrow that only class diagrams have (<|--, ..>, <--, *--, o--), is a class diagram. A text with
only plain '-->' arrows could be either and is refused.

Arrows in class diagrams. Mermaid's parser reads four meanings and so does this one:
inheritance (<|--), and "uses" for both the dotted dependency (..>) and the solid arrow (-->).
In UML a solid arrow is a directed association and a dashed arrow is a dependency, and this
parser follows that: '..>' is "uses", while '-->' and '<--' are refused, because an association
is not yet a claim the tool can check. (spectracer.mermaid reads Mermaid's '-->' as "uses"; that
is a known inconsistency.) Set ASSOCIATION_AS_USES to True to read '-->' and '<--' as "uses". Refused always, because the claim cannot be checked: composition (*--),
aggregation (o--), a line with no arrowhead (-- or ..: it has no direction), realization
(<|.. : not in the Mermaid subset either), an arrow with two heads, multiplicities, and arrow
styles such as -[#red]->. In a state diagram '-->' and '->' are transitions and every other
arrow is refused.

Packages and namespaces. 'package X { ... }' and 'namespace X { ... }' are flattened: the
statements inside are read as if the braces were not there, and a class keeps the name it is
written with. The grouping does NOT become part of the class's name (PlantUML has treated the
two words as synonyms since version 1.2023.2, and real diagrams use them for boxes that are not
code packages). Each group is counted as ignored. To name a class in full, quote it:
class "pkg.mod.Name" as Name. A dotted name written without quotes is refused with that hint.

Reserved words. A line that starts with note, skinparam, hide, show or title is read as that
command, as PlantUML reads it, and class, abstract, interface, state, package, namespace and as
are keywords. A class with such a name is written in quotes: "note" <|-- Sticky.

Ignored and counted (kind in brackets): notes [note], skinparam lines and blocks [skinparam],
hide and show lines [hide/show], 'left to right direction' and 'top to bottom direction'
[direction], arrows marked [hidden] [hidden arrow], member lines [member], a title in a class
diagram [title], package and namespace groups [group], colours such as #ffffff on a declaration
[colour], stereotypes such as <<x>> on a class or group [stereotype], the words 'abstract' and
'interface' [abstract/interface: the class is checked, the claim that it is abstract is not],
a class whose quoted name is blank [blank name: it names nothing, so there is nothing to check],
state descriptions [description].
"""
from __future__ import annotations

import re

from lark import Lark, Token, Tree
from lark.exceptions import UnexpectedInput

from .mermaid import ClassDiagram, DiagramError, StateDiagram

ASSOCIATION_AS_USES = False     # '-->' and '<--' between classes are UML associations: refused (user's decision, 2026-12-23)

_DIRECTION = r"(?:up|u|down|dow|do|d|left|lef|le|l|right|righ|rig|ri|r)"
_ARROW = (r"(?:<\||<|\*|o)?[-.]+(?:(?:" + _DIRECTION + r"(?=[-.\[]))?(?:\[[^\]\n]*\])?(?:" + _DIRECTION
          + r"(?=[-.]))?[-.]*)?(?:\|>|>|\*|o(?![A-Za-z0-9_]))?")

GRAMMAR = r"""
start: _NL? stmt (_NL stmt)* _NL?
?stmt: class_decl | relation | state_decl | describe | block

class_decl: (ABSTRACT CLASS? | CLASS | INTERFACE) name (AS name)? STEREOTYPE? COLOUR?
relation: end ARROW end label?
state_decl: STATE name (AS name)?
describe: NAME label
block: (PACKAGE | NAMESPACE) name (AS NAME)? STEREOTYPE? COLOUR? "{" _NL? (stmt (_NL stmt)* _NL?)? "}"
label: ":" TEXT
name: NAME | DOTTED | QUOTED
end: NAME | DOTTED | QUOTED | START

ABSTRACT: "abstract"
CLASS: "class"
INTERFACE: "interface"
STATE: "state"
PACKAGE: "package"
NAMESPACE: "namespace"
AS: "as"
START: "[*]"
ARROW: /__ARROW__/
STEREOTYPE: /<<[^>\n]*>>/
COLOUR: /#[A-Za-z0-9]+/
DOTTED.2: /[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)+/
NAME: /[A-Za-z_][A-Za-z0-9_]*/
TEXT: /[^\n]+/
QUOTED: /"[^"\n]*"/
_NL: /(\r?\n[ \t]*)+/
%ignore /[ \t]+/
""".replace("__ARROW__", _ARROW)

_PARSER = Lark(GRAMMAR, parser="lalr")
_START = "[*]"
_ARROW_PARTS = re.compile(r"(<\||<|\*|o)?([-.]+)(" + _DIRECTION + r")?(\[[^\]]*\])?(" + _DIRECTION + r")?([-.]*)(\|>|>|\*|o)?")
_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_OTHER_DECLARATIONS = ("enum", "annotation", "entity", "struct", "protocol", "exception", "object", "circle", "diamond",
                       "metaclass", "stereotype", "record", "dataclass", "map", "json")


def _why(raw: str) -> str:
    """The reason given for a line the grammar does not accept."""
    words = raw.split()
    first = words[0] if words else ""
    if first == "state" and ("{" in raw or "}" in raw):
        return "nested states are not supported yet"
    if first == "state" and "<<" in raw:
        return "state stereotypes (choice, fork, join and so on) are not supported"
    if re.search(r"\b(extends|implements)\b", raw):
        return "'extends' and 'implements' are not supported; draw the arrow instead"
    if first in _OTHER_DECLARATIONS:
        return "only 'class', 'abstract class' and 'interface' declarations are supported"
    if first.startswith("!"):
        return "preprocessor lines are not supported"
    if re.match(r'\s*\S+\s+"[^"]*"\s*[<*o]?[-.]', raw) or re.search(r'[-.][|>*o]*\s*"[^"]*"\s+\S', raw):
        return "multiplicities on an arrow are not supported"
    return "not part of the supported subset"


def _prepass(text: str) -> tuple[list[str], list[str], list[dict], list[tuple[int, str]], int]:
    """Blank out comments and everything that is ignored by whole lines (and count it), and take
    the trailing '{' off class bodies. What is left, line for line, goes to the grammar.
    Returns: raw lines, lines for the grammar, ignored entries, titles, line of @startuml."""
    raw = text.splitlines()
    lines = [""] * len(raw)
    ignored: list[dict] = []
    titles: list[tuple[int, str]] = []
    mode: tuple[str, int] | None = None         # inside a block: (what, the line it opened on)
    started = ended = None

    def note(line: int, kind: str, end: int | None = None) -> None:
        entry = {"line": line, "kind": kind, "text": raw[line - 1].strip()}
        if end is not None and end != line:
            entry["end"] = end
        ignored.append(entry)

    for i, raw_line in enumerate(raw):
        n, s = i + 1, raw_line.strip()
        if mode:
            what, opened = mode
            if what == "comment":
                if "'/" in s:
                    if s.split("'/", 1)[1].strip():
                        raise DiagramError(n, raw_line, "text after the end of a block comment is not supported")
                    mode = None
            elif what == "note":
                if re.fullmatch(r"end ?note", s):
                    note(opened, "note", n)
                    mode = None
            elif what == "skinparam":
                if s == "}":
                    note(opened, "skinparam", n)
                    mode = None
            elif s == "}":                       # the end of a class body
                mode = None
            elif s and not s.startswith("'"):
                note(n, "member")
            continue
        if not s or s.startswith("'"):
            continue
        if s.startswith("/'"):
            if "'/" not in s[2:]:
                mode = ("comment", n)
            elif s[2:].split("'/", 1)[1].strip():
                raise DiagramError(n, raw_line, "text after the end of a block comment is not supported")
            continue
        if started is None:
            if not re.fullmatch(r"@startuml(\s.*)?", s):
                raise DiagramError(n, raw_line, "the first line must be '@startuml'")
            started = n
            continue
        if ended is not None:
            raise DiagramError(n, raw_line, "nothing may follow '@enduml'")
        if s == "@enduml":
            ended = n
            continue
        first = s.split()[0]
        if first == "note":
            one_line = ":" in re.sub(r'"[^"]*"', "", s) or re.fullmatch(r'note\s+"[^"]*"\s+as\s+\w+(\s+#\w+)?', s)
            if one_line:
                note(n, "note")
            else:
                mode = ("note", n)
        elif first == "skinparam":
            if s.endswith("{"):
                mode = ("skinparam", n)
            else:
                note(n, "skinparam")
        elif first in ("hide", "show"):
            note(n, "hide/show")
        elif re.fullmatch(r"(top\s+to\s+bottom|left\s+to\s+right)\s+direction", s):
            note(n, "direction")
        elif first == "title":
            if len(s.split()) == 1:
                raise DiagramError(n, raw_line, "a title must be on one line, as 'title Class.field'")
            titles.append((n, s[len("title"):].strip()))
        elif first in ("abstract", "class", "interface") and re.search(r"\{\s*\}$", s):
            lines[i] = re.sub(r"\{\s*\}\s*$", "", raw_line)
        elif first in ("abstract", "class", "interface") and s.endswith("{"):
            lines[i] = raw_line.rstrip()[:-1]
            mode = ("body", n)
        else:
            lines[i] = raw_line
    if mode:
        names = {"comment": "block comment", "note": "note", "skinparam": "skinparam block", "body": "class body"}
        raise DiagramError(mode[1], raw[mode[1] - 1], f"the {names[mode[0]]} is never closed")
    if started is None:
        raise DiagramError(1, "", "empty diagram")
    if ended is None:
        raise DiagramError(len(raw), raw[-1], "'@enduml' is missing")
    return raw, lines, ignored, titles, started


def _line(tree: Tree) -> int:
    return next(tree.scan_values(lambda v: isinstance(v, Token))).line


def _arrow(text: str) -> dict:
    left, line1, dir1, style, dir2, line2, right = _ARROW_PARTS.fullmatch(text).groups()
    return {"left": left or "", "right": right or "", "line": line1 + line2, "style": style,
            "hidden": style is not None and style[1:-1].strip() == "hidden"}


def _class_only(arrow: dict) -> bool:
    """True for an arrow that only a class diagram can have (anything but a plain '-->')."""
    return not (arrow["left"] == "" and arrow["right"] == ">" and set(arrow["line"]) == {"-"} and arrow["style"] is None)


def _read(text: str) -> tuple[ClassDiagram | StateDiagram, list[dict], str]:
    raw, lines, ignored, titles, started = _prepass(text)
    if not any(line.strip() for line in lines):
        raise DiagramError(started, raw[started - 1], "empty diagram")
    try:
        tree = _PARSER.parse("\n".join(lines))
    except UnexpectedInput as error:
        line_no = error.line if error.line and 0 < error.line <= len(raw) else len(raw)
        if getattr(getattr(error, "token", None), "type", "") == "$END":        # ran out of text: a group left open
            opener: list[int] = []
            for i, line in enumerate(lines):
                if line.split()[:1] and line.split()[0] in ("package", "namespace") and line.rstrip().endswith("{"):
                    opener.append(i + 1)
                elif line.strip() == "}" and opener:
                    opener.pop()
            if opener:
                raise DiagramError(opener[-1], raw[opener[-1] - 1], "the group is never closed") from None
        raise DiagramError(line_no, raw[line_no - 1], _why(raw[line_no - 1])) from None

    flat: list[Tree] = []

    def flatten(children: list) -> None:
        for child in children:
            if isinstance(child, Tree) and child.data == "block":
                flat.append(child)
                flatten([c for c in child.children if isinstance(c, Tree) and c.data != "name"])
            elif isinstance(child, Tree):
                flat.append(child)

    flatten(tree.children)
    arrows = {id(s): _arrow(str(s.children[1])) for s in flat if s.data == "relation"}
    ends = lambda s: [c.children[0] for c in s.children if isinstance(c, Tree) and c.data == "end"]
    is_state = any(s.data == "state_decl" or (s.data == "relation" and not arrows[id(s)]["hidden"]
                                                and any(e.type == "START" for e in ends(s))) for s in flat)
    is_class = any(s.data in ("class_decl", "block") or (s.data == "relation" and not arrows[id(s)]["hidden"]
                                                           and _class_only(arrows[id(s)])) for s in flat)
    if not is_state and not is_class:
        line_no = _line(flat[0])
        raise DiagramError(line_no, raw[line_no - 1], "cannot tell whether this is a class diagram or a state diagram: "
                           "declare a class, or use 'state' or '[*]'")
    emitted: dict[int, str] = {}                # PlantUML line -> the Mermaid statement for it
    if is_state:
        diagram: ClassDiagram | StateDiagram = _state_diagram(flat, arrows, raw, ignored, titles, emitted)
    else:
        diagram = _class_diagram(flat, arrows, raw, ignored, titles, emitted)
    ignored.sort(key=lambda entry: entry["line"])
    return diagram, ignored, _mermaid(diagram, emitted, raw, ignored, started)


def _plain(token: Token, raw: list[str], what: str) -> str:
    """The name a NAME or QUOTED token stands for, where only a plain name is allowed."""
    if token.type == "NAME":
        return str(token)
    inner = str(token)[1:-1].strip() if token.type == "QUOTED" else ""
    if token.type == "QUOTED" and _NAME.fullmatch(inner):
        return inner
    if token.type == "START":
        raise DiagramError(token.line, raw[token.line - 1], "'[*]' belongs to state diagrams, and this is a class diagram")
    hint = (f'declare it as: class "{str(token)}" as {str(token).split(".")[-1]}, and use the short name' if token.type == "DOTTED"
            else 'give it an alias, as: class "..." as Name, and use the alias')
    raise DiagramError(token.line, raw[token.line - 1], f"{what} must be a plain name; {hint}")


def _class_diagram(flat: list[Tree], arrows: dict, raw: list[str], ignored: list[dict], titles: list, emitted: dict) -> ClassDiagram:
    diagram = ClassDiagram()

    def skip(line: int, kind: str, text: str | None = None) -> None:
        ignored.append({"line": line, "kind": kind, "text": raw[line - 1].strip() if text is None else text})

    def add_class(name: str) -> None:
        if name not in diagram.classes:
            diagram.classes.append(name)

    for line, _ in titles:
        skip(line, "title")
    for stmt in flat:
        line = _line(stmt)
        tokens = [c for c in stmt.children if isinstance(c, Token)]
        for token in tokens:
            if token.type in ("STEREOTYPE", "COLOUR"):
                skip(line, "stereotype" if token.type == "STEREOTYPE" else "colour", str(token))
            elif token.type in ("ABSTRACT", "INTERFACE"):
                skip(line, "abstract/interface", str(token))
        if stmt.data == "block":
            skip(line, "group")
            continue
        if stmt.data == "state_decl":           # cannot happen: 'state' makes it a state diagram
            raise DiagramError(line, raw[line - 1], "a state declaration in a class diagram")
        if stmt.data == "describe":
            name = str(stmt.children[0])
            add_class(name)
            skip(line, "member")
            emitted[line] = f"class {name}"
            continue
        if stmt.data == "class_decl":
            names = [c.children[0] for c in stmt.children if isinstance(c, Tree)]
            full = None
            if len(names) == 1:
                if names[0].type == "QUOTED" and not str(names[0])[1:-1].strip():
                    skip(line, "blank name")
                    continue
                name = _plain(names[0], raw, "a class name")
            else:
                kinds = sorted(t.type for t in names)
                if kinds != ["NAME", "QUOTED"]:
                    raise DiagramError(line, raw[line - 1], "an alias joins one quoted name and one plain name, "
                                       'as: class "pkg.mod.Name" as Name')
                name = str(next(t for t in names if t.type == "NAME"))
                full = str(next(t for t in names if t.type == "QUOTED"))[1:-1].strip()
                if not full:
                    raise DiagramError(line, raw[line - 1], "a class with an alias needs a name between the quotes")
            add_class(name)
            if full is not None and diagram.full_names.setdefault(name, full) != full:
                raise DiagramError(line, full, f"class {name!r} is given two different names")
            emitted[line] = f'class {name}["{full}"]' if full is not None else f"class {name}"
            continue
        arrow = arrows[id(stmt)]
        if arrow["hidden"]:
            skip(line, "hidden arrow")
            continue
        refuse = lambda reason: DiagramError(line, raw[line - 1], reason)
        if arrow["style"] is not None:
            raise refuse("arrow styles other than [hidden] are not supported")
        left, right = (_plain(c.children[0], raw, "a class in an arrow") for c in stmt.children if isinstance(c, Tree) and c.data == "end")
        heads, dashes = (arrow["left"], arrow["right"]), set(arrow["line"])
        if "*" in heads:
            raise refuse("composition (*--) is not checked: nothing in the code can confirm it")
        if "o" in heads:
            raise refuse("aggregation (o--) is not checked: nothing in the code can confirm it")
        if len(dashes) > 1:
            raise refuse("an arrow is drawn with '-' or with '.', not both")
        if heads == ("", ""):
            raise refuse("a line with no arrowhead (plain association) has no direction and is not checked")
        if heads[0] and heads[1]:
            raise refuse("an arrow with two heads is not part of the supported subset")
        if "<|" in heads or "|>" in heads:
            if dashes == {"."}:
                raise refuse("realization (<|.. or ..|>) is not part of the supported subset; draw inheritance (<|--) if the class subclasses it")
            edge, target, shape = ((right, left), diagram.inherits, "<|--") if heads[0] else ((left, right), diagram.inherits, "--|>")
        else:
            if dashes == {"-"} and not ASSOCIATION_AS_USES:
                raise refuse("association (-->) is not checked; draw a dependency (..>) for \"uses\"")
            body = ".." if dashes == {"."} else "--"
            edge, target, shape = ((right, left), diagram.uses, "<" + body) if heads[0] else ((left, right), diagram.uses, body + ">")
        add_class(left)
        add_class(right)
        if edge not in target:
            target.append(edge)
        emitted[line] = f"{left} {shape} {right}"
        label = [c for c in stmt.children if isinstance(c, Tree) and c.data == "label"]
        if label:
            text = str(label[0].children[0]).strip()
            diagram.unchecked_labels.append({"line": line, "from": edge[0], "to": edge[1], "label": text})
            emitted[line] += f" : {text}"
    return diagram


def _state_diagram(flat: list[Tree], arrows: dict, raw: list[str], ignored: list[dict], titles: list, emitted: dict) -> StateDiagram:
    if len(titles) > 1:
        raise DiagramError(titles[1][0], raw[titles[1][0] - 1], "a state diagram has one title, naming its subject")
    diagram = StateDiagram(subject=titles[0][1] if titles else None)

    def skip(line: int, kind: str) -> None:
        ignored.append({"line": line, "kind": kind, "text": raw[line - 1].strip()})

    def add_state(name: str) -> None:
        if name != _START and name not in diagram.states:
            diagram.states.append(name)

    for stmt in flat:
        line = _line(stmt)
        refuse = lambda reason: DiagramError(line, raw[line - 1], reason)
        if stmt.data in ("class_decl", "block"):
            raise refuse("a class or package in a state diagram (the text uses 'state' or '[*]')")
        if stmt.data == "describe":
            add_state(str(stmt.children[0]))
            skip(line, "description")
            emitted[line] = str(stmt.children[0])
            continue
        if stmt.data == "state_decl":
            names = [c.children[0] for c in stmt.children if isinstance(c, Tree)]
            kinds = sorted(t.type for t in names)
            if kinds not in (["NAME"], ["NAME", "QUOTED"]):
                raise refuse('a state is declared as: state NAME, or: state "description" as NAME')
            name = str(next(t for t in names if t.type == "NAME"))
            if len(names) == 2:
                skip(line, "description")
            add_state(name)
            emitted[line] = name
            continue
        arrow = arrows[id(stmt)]
        if arrow["hidden"]:
            skip(line, "hidden arrow")
            continue
        if arrow["style"] is not None:
            raise refuse("arrow styles other than [hidden] are not supported")
        if _class_only(arrow):
            raise refuse("in a state diagram only '-->' (or '->') is a transition")
        tokens = [c.children[0] for c in stmt.children if isinstance(c, Tree) and c.data == "end"]
        if any(t.type not in ("NAME", "START") for t in tokens):
            raise refuse("a state in a transition must be a plain name or '[*]'")
        left, right = (str(t) for t in tokens)
        label = [c for c in stmt.children if isinstance(c, Tree) and c.data == "label"]
        text = str(label[0].children[0]).strip() if label else None
        add_state(left)
        add_state(right)
        if left == _START and right == _START:
            raise refuse("an arrow cannot join the start marker to the end marker")
        emitted[line] = f"{left} --> {right}" + (f" : {text}" if text else "")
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


def _counts(entries: list[dict]) -> dict[str, int]:
    out: dict[str, int] = {}
    for entry in entries:
        out[entry["kind"]] = out.get(entry["kind"], 0) + 1
    return dict(sorted(out.items()))


def _mermaid(diagram: ClassDiagram | StateDiagram, emitted: dict[int, str], raw: list[str], ignored: list[dict], started: int) -> str:
    """Every statement is written on the line it has in the PlantUML text, so line numbers in a
    check result point at the PlantUML text. A state diagram needs four header lines in Mermaid;
    when its first statement is before line 5, everything moves down and the last line says by how much."""
    for line, text in list(emitted.items()) + ([(started, diagram.subject)] if isinstance(diagram, StateDiagram) and diagram.subject else []):
        if "%%" in text:
            raise DiagramError(line, raw[line - 1], "'%%' cannot be carried into Mermaid, where it starts a comment")
    shift = 0
    out = [""] * len(raw)
    if isinstance(diagram, StateDiagram):
        head = ["---", f"title: {diagram.subject}", "---", "stateDiagram-v2"] if diagram.subject else ["stateDiagram-v2"]
        first = min(emitted)
        if first > len(head):                   # the header fits above the first statement
            out[first - 1 - len(head):first - 1] = head
        else:
            shift = len(head) + 1 - first
            out = head + [""] * (len(raw) + shift - len(head))
    else:
        out[started - 1] = "classDiagram"
    for line, text in emitted.items():
        out[line + shift - 1] = "    " + text
    while out and not out[-1]:
        out.pop()
    out.append("%% Converted from PlantUML by Spec Tracer. " + ("Each statement is on its PlantUML line." if not shift
               else f"Each statement is {shift} line(s) below its PlantUML line."))
    if ignored:
        out.append("%% Ignored in the PlantUML text, not checked: " + ", ".join(f"{count} {kind}" for kind, count in _counts(ignored).items()))
    return "\n".join(out) + "\n"


def parse(text: str) -> ClassDiagram | StateDiagram:
    return _read(text)[0]


def ignored(text: str) -> list[dict]:
    """What was read but carries no checked claim: {"line", "kind", "text"} each, and "end" for a block."""
    return _read(text)[1]


def ignored_counts(text: str) -> dict[str, int]:
    return _counts(_read(text)[1])


def to_mermaid(text: str) -> str:
    return _read(text)[2]
