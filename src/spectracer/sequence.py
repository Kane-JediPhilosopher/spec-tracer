"""Strict parsers for sequence diagrams, in Mermaid and in PlantUML. Built on lark.

Both notations give ONE parsed form, SequenceDiagram (below), so a later check reads a PlantUML
sequence diagram exactly as its Mermaid equivalent. Nothing here checks anything against code, and
nothing here is called by spectracer.check yet (Run 38, part B, first slice: the parsers only).

    is_sequence(text)     -> True for a text that these parsers are meant for (see "Which kind a text is")
    parse(text)           -> SequenceDiagram; PlantUML when a line starts with '@startuml', else Mermaid
    parse_mermaid(text)   -> SequenceDiagram
    parse_plantuml(text)  -> SequenceDiagram

The grammars below are the definition of what is accepted; anything else is refused with a
DiagramError (the error class of spectracer.mermaid) naming the line, never guessed at and never
skipped without being counted.

The parsed form
    SequenceDiagram
        start         "Class.method" (or "module.function"): the starting method, from the title; None when
                      there is no title, or the title is not a dotted name
        title         the title as written, or None
        participants  [Participant], in order of first appearance
        messages      [Message], in the order drawn
        unchecked     [{"line", "kind", "text"}]: everything that was read but carries no checked claim, by
                      line; a construct of several lines also has "end" (its last line)
        counts()      the same, counted by kind
    Participant
        name          the name used in messages
        label         the text shown for it ('participant A as label'), or None
        outside       True for an 'actor': an outside party, accepted and to be listed as unchecked
        declared      True when a 'participant' or 'actor' line declares it; False when it only appears in arrows
        line          the line it first appears on
    Message           one solid arrow whose text names a method
        sender, receiver   participant names
        method        the method name: from 'm()', 'm(args)' or a bare 'm'
        text          the text after the colon, as written
        line          its line in the text
        arrow         the arrow as written ('->>', '->', '-)', '<-', ...)
        in_block      True when it sits inside an alt, opt, loop, par, critical or break block
        blocks        the kinds of the blocks around it, outermost first; () when in_block is False

What is read and counted, carrying no checked claim (kind in brackets): a dashed arrow, a reply
[return]; a solid arrow whose text is not 'm', 'm()' or 'm(args)', or that has no text
[message without a method name]; notes [note]; 'activate' and 'deactivate' lines and the '+'/'-'
(PlantUML: '++'/'--') written on an arrow [activation]; the blocks, one entry each from the opening
line to its 'end' [alt] [opt] [loop] [par] [critical] [break]; a title that is not a dotted name
[title]. A participant comes from a declaration or from an arrow (solid or dashed); a note or an
'activate' line does not make one.

Mermaid (comments start with '%%'):
    ---
    title: Order.pay                    optional; a dotted name is the starting method
    ---
    sequenceDiagram
    participant A                       also: participant A as some label
    actor U                             an outside party; also: actor U as some label
    A->>B: m()                          a message; also '->' and '-)'. '+' or '-' before the receiver
                                        (A->>+B: m()) is an activation
    B-->>A: text                        a reply; also '-->' and '--)'
    Note over A: text                   also: Note over A,B: ...   Note left of A: ...   Note right of A: ...
                                        ('note' in small letters too)
    activate B        deactivate B
    alt text ... else text ... end      opt ... end    loop ... end    par ... and ... end
    critical ... option ... end         break ... end                  (blocks may be nested)
Refused: '-x', '--x' and '<<->>', '<<-->>' arrows; a message with no ': text'; autonumber, rect, box,
create, destroy, link(s), a 'title' line in the body; names that are not plain (letters, digits, '_');
a participant declared twice; 'else', 'and' or 'option' outside its block; 'end' with no block; a
block never closed; a text with nothing in it.

PlantUML ('@startuml' ... '@enduml'; a line starting with ' is a comment, and so is /' ... '/):
    title Order.pay                     optional, one line; a dotted name is the starting method
    participant A                       also: participant "some label" as A, participant A as "some label",
                                        participant Label as A (PlantUML's order: the name used in messages is last)
    actor U                             an outside party; the same forms
    A -> B: m()                         a message; also '->>'; also written right to left: B <- A: m()
    B --> A: text                       a reply; also '-->>', '<--', '<<--'; the text may be left out
    return text                         a reply
    A -> B ++: m()                      '++' or '--' after the receiver is an activation
    note over A: text                   also: note over A, B: ...   note left: ...   note right: ...
                                        note left of A: ...   note right of A: ...; without ': text' the note
                                        runs to a line 'end note'
    activate B        deactivate B
    alt text ... else text ... end      opt ... end    loop ... end    par ... else ... end
    critical ... else ... end           break ... end                  (blocks may be nested)
    skinparam ..., hide ..., show ...   read and counted [skinparam] [hide/show], as spectracer.plantuml does
Refused: any other arrow (no head, two heads, three dashes or more, '->x', '->o', '-\\', '[->', styles
such as -[#red]>); quoted names in an arrow; boundary, control, entity, database, collections and queue
declarations; autonumber, dividers (== x ==), delays (...), spacing (|||), create, destroy, group, box,
ref, newpage, preprocessor lines; two titles; a participant declared twice; 'else' outside an alt, par
or critical block; 'end' with no block; a block or note never closed; a text with no statement in it.

Reserved words. In both notations a line that starts with participant, actor, note, activate,
deactivate, alt, opt, loop, par, critical, break, else, end (Mermaid also: Note, and, option;
PlantUML also: return, title, skinparam, hide, show) is read as that command. A line that starts an
arrow with one of the words of the first list (or Note, and, option, return) is refused, saying so.

Which kind a text is (is_sequence). Mermaid: the first line that is not blank, a comment or a
'---' title block is 'sequenceDiagram'. PlantUML has no header line, so: the text declares a
'participant' or an 'actor' on a line of its own, outside comments, notes and '{ ... }' bodies. No
text that spectracer.mermaid or spectracer.plantuml accepts as a class, module or state diagram
is a sequence diagram by this test. parse_plantuml itself does not ask for a declaration.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from lark import Lark, Token, Tree
from lark.exceptions import UnexpectedInput

from .mermaid import DiagramError, _front_matter, _strip_comments

_COMMON = r"""
activation: (ACTIVATE | DEACTIVATE) NAME
block: OPENER TEXT? (_NL item)* _NL END
branch: BRANCH TEXT?

PARTICIPANT.2: /participant\b/
ACTOR.2: /actor\b/
ACTIVATE.2: /activate\b/
DEACTIVATE.2: /deactivate\b/
OPENER.2: /(alt|opt|loop|par|critical|break)\b/
END.2: /end\b/
_AS: /as\b/
NAME: /[A-Za-z_][A-Za-z0-9_]*/
TEXT: /[^\n]+/
_NL: /(\r?\n[ \t]*)+/
%ignore /[ \t]+/
"""

MERMAID_GRAMMAR = r"""
start: _NL? _HEAD (_NL item)* _NL?
?item: declare | message | note | activation | block | branch

declare: (PARTICIPANT | ACTOR) NAME (_AS TEXT)?
message: NAME ARROW SIGN? NAME ":" TEXT
note: _NOTE (SIDE | OVER) NAME ("," NAME)? ":" TEXT

_HEAD: "sequenceDiagram"
ARROW: /<<-->>|<<->>|-->>|->>|--x|-x|--\)|-\)|-->|->/
SIGN: /[+-]/
_NOTE.2: /[Nn]ote\b/
SIDE: /(right|left)[ \t]+of\b/
OVER: /over\b/
BRANCH.2: /(else|and|option)\b/
""" + _COMMON

PLANTUML_GRAMMAR = r"""
start: _NL? item (_NL item)* _NL?
?item: declare | message | returning | activation | block | branch

declare: (PARTICIPANT | ACTOR) pname (_AS pname)?
pname: NAME | QUOTED
message: NAME ARROW NAME SIGN? label?
label: ":" TEXT
returning: RETURN TEXT?

ARROW: /(<<|<)?-+(>>|>)?/
SIGN: /\+\+|--/
RETURN.2: /return\b/
BRANCH.2: /else\b/
QUOTED: /"[^"\n]*"/
""" + _COMMON

_MERMAID = Lark(MERMAID_GRAMMAR, parser="lalr")
_PLANTUML = Lark(PLANTUML_GRAMMAR, parser="lalr")

BLOCKS = ("alt", "opt", "loop", "par", "critical", "break")
_MERMAID_BRANCH = {"alt": "else", "par": "and", "critical": "option"}       # block -> the word that starts its next part
_PLANTUML_BRANCH = {"alt": "else", "par": "else", "critical": "else"}
_MERMAID_CALLS, _MERMAID_REPLIES = ("->>", "->", "-)"), ("-->>", "-->", "--)")
_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_METHOD = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)\s*(?:\(.*\))?")
_DOTTED = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)+")
_MERMAID_OTHER = ("autonumber", "rect", "box", "create", "destroy", "link", "links", "properties", "details",
                  "accTitle", "accDescr", "par_over")
_PLANTUML_KINDS = ("boundary", "control", "entity", "database", "collections", "queue")
_PLANTUML_OTHER = ("autonumber", "create", "destroy", "group", "box", "ref", "newpage", "hnote", "rnote", "header",
                   "footer", "legend", "caption", "mainframe", "autoactivate", "partition")
_MERMAID_RESERVED = re.compile(r"\s*(participant|actor|[Nn]ote|activate|deactivate|alt|opt|loop|par|critical|break|else|and|option|end)"
                               r"\s*(?:<<)?--?(?:>>|>|\)|x)")
_PLANTUML_RESERVED = re.compile(r"\s*(participant|actor|activate|deactivate|alt|opt|loop|par|critical|break|else|end|return)"
                                r"\s*(?:(?:<<|<)-|-+>)")
_PLANTUML_NOTE = re.compile(r"note\s+(?:(?:left|right)(?:\s+of\s+[A-Za-z_][A-Za-z0-9_]*)?"
                            r"|over\s+[A-Za-z_][A-Za-z0-9_]*(?:\s*,\s*[A-Za-z_][A-Za-z0-9_]*)*)\s*(:.*)?")
_PLANTUML_DECLARATION = re.compile(r'(?:participant|actor)\s+(?:[A-Za-z_][A-Za-z0-9_]*|"[^"]*")'
                                   r'(?:\s+as\s+(?:[A-Za-z_][A-Za-z0-9_]*|"[^"]*"))?')


@dataclass
class Participant:
    name: str
    label: str | None = None
    outside: bool = False               # an 'actor': accepted, listed as unchecked
    declared: bool = False
    line: int = 0


@dataclass
class Message:
    sender: str
    receiver: str
    method: str
    text: str
    line: int
    arrow: str
    in_block: bool = False
    blocks: tuple[str, ...] = ()


@dataclass
class SequenceDiagram:
    start: str | None = None                                        # "Class.method", from the title
    title: str | None = None
    participants: list[Participant] = field(default_factory=list)
    messages: list[Message] = field(default_factory=list)
    unchecked: list[dict] = field(default_factory=list)            # read, counted, carrying no checked claim

    def counts(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for entry in self.unchecked:
            out[entry["kind"]] = out.get(entry["kind"], 0) + 1
        return dict(sorted(out.items()))


def _is_plantuml(text: str) -> bool:
    """As spectracer.check.is_plantuml (not imported: check will import this module)."""
    return any(line.strip().startswith("@startuml") for line in text.splitlines())


def is_sequence(text: str) -> bool:
    """True for a text that is a sequence diagram by the rule at the top of this module. Never raises."""
    if _is_plantuml(text):
        return _plantuml_declares(text)
    lines = [line.strip() for line in _strip_comments(text)]
    rest = [line for line in lines if line]
    if rest and rest[0] == "---":
        rest = rest[rest.index("---", 1) + 1:] if "---" in rest[1:] else []
    return bool(rest) and rest[0] == "sequenceDiagram"


def _plantuml_declares(text: str) -> bool:
    """True when a line of its own, outside comments, notes and '{ ... }' bodies, declares a participant or an actor.
    Comments and notes are skipped by the rules of spectracer.plantuml, so that a line it ignores is never counted."""
    mode, depth = None, 0
    for raw_line in text.splitlines():
        s = raw_line.strip()
        if mode == "comment":
            mode = None if "'/" in s else mode
        elif mode == "note":
            mode = None if re.fullmatch(r"end ?note", s) else mode
        elif not s or s.startswith("'"):
            pass
        elif s.startswith("/'"):
            mode = None if "'/" in s[2:] else "comment"
        elif depth:
            depth += (1 if s.endswith("{") else 0) - (1 if s == "}" else 0)
        elif s.split()[0] == "note":
            one_line = ":" in re.sub(r'"[^"]*"', "", s) or re.fullmatch(r'note\s+"[^"]*"\s+as\s+\w+(\s+#\w+)?', s)
            mode = None if one_line else "note"
        elif s.endswith("{"):
            depth = 1
        elif _PLANTUML_DECLARATION.fullmatch(s):
            return True
    return False


def parse(text: str) -> SequenceDiagram:
    return parse_plantuml(text) if _is_plantuml(text) else parse_mermaid(text)


def _line(tree: Tree) -> int:
    return next(tree.scan_values(lambda v: isinstance(v, Token))).line


def _no_reserved_sender(lines: list[str], raw: list[str], reserved: re.Pattern) -> None:
    """Refuse a line that starts an arrow with a reserved word, before the grammar reads the word as its command."""
    for i, line in enumerate(lines):
        found = reserved.match(line)
        if found:
            raise DiagramError(i + 1, raw[i], f"{found.group(1)!r} is a reserved word and cannot be the name at the start of an arrow")


def _unclosed(lines: list[str]) -> int | None:
    """The line of the innermost block that no 'end' closes, if any."""
    open_at: list[int] = []
    for i, line in enumerate(lines):
        words = line.split()
        if words and words[0] in BLOCKS:
            open_at.append(i + 1)
        elif words == ["end"] and open_at:
            open_at.pop()
    return open_at[-1] if open_at else None


class _Builder:
    """Fills a SequenceDiagram from the statements of either grammar."""

    def __init__(self, raw: list[str], shown: list[str], branches: dict[str, str]) -> None:
        self.diagram = SequenceDiagram()
        self.raw, self.shown, self.branches = raw, shown, branches
        self.known: dict[str, Participant] = {}

    def refuse(self, line: int, reason: str) -> DiagramError:
        return DiagramError(line, self.raw[line - 1], reason)

    def skip(self, line: int, kind: str, end: int | None = None) -> None:
        entry = {"line": line, "kind": kind, "text": self.shown[line - 1].strip()}
        if end is not None and end != line:
            entry["end"] = end
        self.diagram.unchecked.append(entry)

    def title(self, text: str | None, line: int) -> None:
        self.diagram.title = text
        if text is not None and _DOTTED.fullmatch(text):
            self.diagram.start = text
        elif text is not None:
            self.skip(line, "title")

    def appear(self, name: str, line: int) -> None:
        if name not in self.known:
            self.known[name] = Participant(name, line=line)
            self.diagram.participants.append(self.known[name])

    def declare(self, name: str, label: str | None, outside: bool, line: int) -> None:
        if name in self.known and self.known[name].declared:
            raise self.refuse(line, f"participant {name!r} is declared twice")
        self.appear(name, line)
        found = self.known[name]
        found.declared, found.label, found.outside = True, label, outside

    def arrow(self, sender: str, receiver: str, arrow: str, reply: bool, text: str | None, line: int, around: tuple[str, ...]) -> None:
        self.appear(sender, line)
        self.appear(receiver, line)
        named = _METHOD.fullmatch(text) if text else None
        if reply:
            self.skip(line, "return")
        elif named is None:
            self.skip(line, "message without a method name")
        else:
            self.diagram.messages.append(Message(sender, receiver, named.group(1), text, line, arrow, bool(around), around))

    def walk(self, items: list[Tree], statement, around: tuple[str, ...] = ()) -> None:
        for stmt in items:
            line = _line(stmt)
            if stmt.data == "branch":
                word = str(stmt.children[0])
                if not around or self.branches.get(around[-1]) != word:
                    fits = " or ".join(repr(block) for block, branch in self.branches.items() if branch == word)
                    raise self.refuse(line, f"{word!r} is only used directly inside a block of kind {fits}")
            elif stmt.data == "block":
                kind = str(stmt.children[0])
                self.skip(line, kind, stmt.children[-1].line)
                self.walk([c for c in stmt.children if isinstance(c, Tree)], statement, around + (kind,))
            elif stmt.data == "activation":
                self.skip(line, "activation")
            else:
                statement(self, stmt, line, around)

    def done(self) -> SequenceDiagram:
        self.diagram.unchecked.sort(key=lambda entry: entry["line"])
        return self.diagram


# ---------------------------------------------------------------------------------------------- Mermaid

def _why_mermaid(shown: str) -> str:
    """The reason given for a line the Mermaid grammar does not accept."""
    s = shown.strip()
    first = s.split()[0] if s else ""
    if s == "end":
        return "'end' without a block to close"
    if first in ("title", "title:"):
        return "the title is written above 'sequenceDiagram', between '---' lines, as 'title: Class.method'"
    if first in _MERMAID_OTHER or first.rstrip(":") in _MERMAID_OTHER:
        return f"{first.rstrip(':')!r} is not part of the supported subset"
    if first in ("participant", "actor"):
        return f"a declaration is written as '{first} Name' or '{first} Name as label', with a plain name"
    if first in ("Note", "note"):
        return "a note is written as 'Note over A: text', 'Note over A,B: text', 'Note left of A: text' or 'Note right of A: text'"
    if first in ("activate", "deactivate"):
        return f"written as '{first} Name', with a plain name"
    if re.search(r"-[>)x]", s):
        if ":" not in s:
            return "a message needs ': text' after the receiver"
        return "a message is written as 'A->>B: text', with plain names"
    return "not part of the supported subset"


def _mermaid_statement(build: _Builder, stmt: Tree, line: int, around: tuple[str, ...]) -> None:
    tokens = [c for c in stmt.children if isinstance(c, Token)]
    if stmt.data == "declare":
        label = str(tokens[2]).strip() if len(tokens) > 2 else None
        build.declare(str(tokens[1]), label, tokens[0].type == "ACTOR", line)
    elif stmt.data == "note":
        build.skip(line, "note")
    else:                                       # message
        arrow = str(tokens[1])
        if arrow in ("-x", "--x"):
            raise build.refuse(line, f"a lost message ({arrow}) is not part of the supported subset")
        if arrow.startswith("<<"):
            raise build.refuse(line, f"an arrow with two heads ({arrow}) is not part of the supported subset")
        if tokens[2].type == "SIGN":
            build.skip(line, "activation")
        build.arrow(str(tokens[0]), str(tokens[-2]), arrow, arrow in _MERMAID_REPLIES, str(tokens[-1]).strip(), line, around)


def parse_mermaid(text: str) -> SequenceDiagram:
    raw = text.splitlines()
    lines = _strip_comments(text)
    shown = list(lines)                         # as written, without comments; 'lines' loses its title block next
    title = _front_matter(lines, raw)
    first = next((i for i, line in enumerate(lines) if line.strip()), None)
    if first is None:
        raise DiagramError(1, "", "empty diagram")
    if lines[first].strip() != "sequenceDiagram":
        raise DiagramError(first + 1, raw[first], "the first line must be 'sequenceDiagram'")
    _no_reserved_sender(lines, raw, _MERMAID_RESERVED)
    try:
        tree = _MERMAID.parse("\n".join(lines))
    except UnexpectedInput as error:
        line_no = error.line if error.line and 0 < error.line <= len(raw) else len(raw)
        if getattr(getattr(error, "token", None), "type", "") == "$END" and _unclosed(lines):
            line_no = _unclosed(lines)
            raise DiagramError(line_no, raw[line_no - 1], "the block is never closed") from None
        raise DiagramError(line_no, raw[line_no - 1], _why_mermaid(lines[line_no - 1])) from None
    build = _Builder(raw, shown, _MERMAID_BRANCH)
    if title is not None:
        build.title(title, next(i + 1 for i in range(first) if shown[i].strip().partition(":")[0].strip() == "title"
                                and shown[i].strip().partition(":")[2].strip() == title))
    build.walk(tree.children, _mermaid_statement)
    return build.done()


# ---------------------------------------------------------------------------------------------- PlantUML

def _why_plantuml(shown: str) -> str:
    """The reason given for a line the PlantUML grammar does not accept."""
    s = shown.strip()
    first = s.split()[0] if s else ""
    if s == "end":
        return "'end' without a block to close"
    if first in _PLANTUML_KINDS:
        return "only 'participant' and 'actor' declarations are supported"
    if first in _PLANTUML_OTHER:
        return f"{first!r} is not part of the supported subset"
    if first.startswith("!"):
        return "preprocessor lines are not supported"
    if s.startswith("==") or s.startswith("...") or s.startswith("|||"):
        return "dividers (== x ==), delays (...) and spacing (|||) are not part of the supported subset"
    if first in ("participant", "actor"):
        return (f"a declaration is written as '{first} Name', '{first} \"label\" as Name' or '{first} Name as \"label\"', "
                "with a plain name")
    if first in ("activate", "deactivate"):
        return f"written as '{first} Name', with a plain name"
    if re.search(r"<?-+>?", s) and re.search(r"-\s*>|<\s*-|-[\[\\/]|[\\/]-", s):
        if '"' in s.split(":", 1)[0]:
            return 'a participant in an arrow must be a plain name; declare it as: participant "..." as Name, and use Name'
        return ("only '->' and '->>' (a call) and '-->' and '-->>' (a reply) are supported, between plain names, "
                "also written right to left")
    return "not part of the supported subset"


def _plantuml_prepass(text: str) -> tuple[list[str], list[str], list[str], list[dict], list[tuple[int, str]], int]:
    """Blank out comments, notes, titles and the lines that are ignored whole (and count them). What is left, line
    for line, goes to the grammar. Returns: raw lines, the lines without comments, the lines for the grammar, the
    counted entries, the titles, the line of '@startuml'. The comment and '@startuml' rules are spectracer.plantuml's."""
    raw = text.splitlines()
    shown = [""] * len(raw)
    lines = [""] * len(raw)
    counted: list[dict] = []
    titles: list[tuple[int, str]] = []
    mode: tuple[str, int] | None = None         # inside a block: (what, the line it opened on)
    started = ended = None

    def note(line: int, kind: str, end: int | None = None) -> None:
        entry = {"line": line, "kind": kind, "text": raw[line - 1].strip()}
        if end is not None and end != line:
            entry["end"] = end
        counted.append(entry)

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
            elif s == "}":                       # the end of a skinparam block
                note(opened, "skinparam", n)
                mode = None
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
        shown[i] = raw_line.rstrip()
        first = s.split()[0]
        if first == "note":
            found = _PLANTUML_NOTE.fullmatch(s)
            if found is None:
                raise DiagramError(n, raw_line, "a note is written as 'note over A: text', 'note over A, B: text', 'note left: text', "
                                   "'note right: text', 'note left of A: text' or 'note right of A: text'; "
                                   "without ': text' it runs to a line 'end note'")
            if found.group(1) is not None and not found.group(1)[1:].strip():
                raise DiagramError(n, raw_line, "a note on one line needs its text after the ':'")
            if found.group(1) is not None:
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
        elif first == "title":
            if len(s.split()) == 1:
                raise DiagramError(n, raw_line, "a title must be on one line, as 'title Class.method'")
            titles.append((n, s[len("title"):].strip()))
        else:
            lines[i] = raw_line.rstrip()
    if mode:
        names = {"comment": "block comment", "note": "note", "skinparam": "skinparam block"}
        raise DiagramError(mode[1], raw[mode[1] - 1], f"the {names[mode[0]]} is never closed")
    if started is None:
        raise DiagramError(1, "", "empty diagram")
    if ended is None:
        raise DiagramError(len(raw), raw[-1], "'@enduml' is missing")
    return raw, shown, lines, counted, titles, started


def _plantuml_name(build: _Builder, token: Token, line: int) -> str:
    if token.type == "NAME":
        return str(token)
    inner = str(token)[1:-1].strip()
    if not _NAME.fullmatch(inner):
        raise build.refuse(line, 'a participant used in arrows needs a plain name; give it one, as: participant "..." as Name')
    return inner


def _plantuml_statement(build: _Builder, stmt: Tree, line: int, around: tuple[str, ...]) -> None:
    if stmt.data == "declare":
        outside = stmt.children[0].type == "ACTOR"
        names = [c.children[0] for c in stmt.children if isinstance(c, Tree)]
        if len(names) == 1:
            build.declare(_plantuml_name(build, names[0], line), None, outside, line)
            return
        kinds = [t.type for t in names]
        if kinds == ["QUOTED", "QUOTED"]:
            raise build.refuse(line, 'an alias joins a label and one plain name, as: participant "some label" as Name')
        if kinds == ["NAME", "NAME"]:           # PlantUML's order: participant Label as Name
            name, label = str(names[1]), str(names[0])
        else:
            name = str(next(t for t in names if t.type == "NAME"))
            label = str(next(t for t in names if t.type == "QUOTED"))[1:-1].strip()
            if not label:
                raise build.refuse(line, "a participant with an alias needs a label between the quotes")
        build.declare(name, label, outside, line)
    elif stmt.data == "returning":
        build.skip(line, "return")
    else:                                       # message
        tokens = [c for c in stmt.children if isinstance(c, Token)]
        label = [c for c in stmt.children if isinstance(c, Tree)]
        arrow = str(tokens[1])
        left, dashes, right = re.fullmatch(r"(<<|<)?(-+)(>>|>)?", arrow).groups()
        if left and right:
            raise build.refuse(line, f"an arrow with two heads ({arrow}) is not part of the supported subset")
        if not left and not right:
            raise build.refuse(line, f"a line with no arrowhead ({arrow}) has no direction and is not part of the supported subset")
        if len(dashes) > 2:
            raise build.refuse(line, "an arrow is drawn with one dash (a call: ->) or with two (a reply: -->)")
        sender, receiver = (str(tokens[2]), str(tokens[0])) if left else (str(tokens[0]), str(tokens[2]))
        if len(tokens) > 3:
            build.skip(line, "activation")
        text = str(label[0].children[0]).strip() if label else None
        build.arrow(sender, receiver, arrow, len(dashes) == 2, text, line, around)


def parse_plantuml(text: str) -> SequenceDiagram:
    raw, shown, lines, counted, titles, started = _plantuml_prepass(text)
    if not any(line.strip() for line in lines):
        raise DiagramError(started, raw[started - 1], "empty diagram")
    if len(titles) > 1:
        raise DiagramError(titles[1][0], raw[titles[1][0] - 1], "a sequence diagram has one title, naming its starting method")
    _no_reserved_sender(lines, raw, _PLANTUML_RESERVED)
    try:
        tree = _PLANTUML.parse("\n".join(lines))
    except UnexpectedInput as error:
        line_no = error.line if error.line and 0 < error.line <= len(raw) else len(raw)
        if getattr(getattr(error, "token", None), "type", "") == "$END" and _unclosed(lines):
            line_no = _unclosed(lines)
            raise DiagramError(line_no, raw[line_no - 1], "the block is never closed") from None
        raise DiagramError(line_no, raw[line_no - 1], _why_plantuml(lines[line_no - 1])) from None
    build = _Builder(raw, shown, _PLANTUML_BRANCH)
    build.diagram.unchecked.extend(counted)
    if titles:
        build.title(titles[0][1], titles[0][0])
    build.walk(tree.children, _plantuml_statement)
    return build.done()
