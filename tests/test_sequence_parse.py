"""Run 38, part B, first slice: the two parsers for sequence diagrams (Mermaid and PlantUML) and the one
parsed form they share. Nothing here asks the checker: the parsers are not wired into spectracer.check yet.
Every expectation was written by hand from the rule accepted on 2026-12-30 (docs/PLAN.md)."""
import dataclasses
import unittest
from pathlib import Path

from spectracer import mermaid, plantuml
from spectracer.mermaid import DiagramError
from spectracer.sequence import (BLOCKS, Message, Participant, SequenceDiagram, is_sequence, parse, parse_mermaid,
                                 parse_plantuml)

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"


def mmd(*body: str) -> str:
    return "\n".join(("sequenceDiagram",) + body) + "\n"


def puml(*body: str) -> str:
    return "\n".join(("@startuml",) + body + ("@enduml",)) + "\n"


def calls(diagram: SequenceDiagram) -> list[tuple]:
    return [(m.sender, m.receiver, m.method, m.line) for m in diagram.messages]


def names(diagram: SequenceDiagram) -> list[str]:
    return [p.name for p in diagram.participants]


def kinds(diagram: SequenceDiagram) -> list[tuple]:
    return [(entry["line"], entry["kind"]) for entry in diagram.unchecked]


class Refusals(unittest.TestCase):
    def refused(self, parser, text: str, line: int, reason: str) -> None:
        with self.assertRaises(DiagramError) as caught:
            parser(text)
        self.assertEqual(caught.exception.line_no, line, str(caught.exception))
        self.assertIn(reason, caught.exception.reason)
        self.assertTrue(str(caught.exception).startswith(f"line {line}: "), str(caught.exception))


class MermaidAccepted(unittest.TestCase):
    def test_participants_declared_and_from_messages(self):
        d = parse_mermaid(mmd("participant Order", "participant G as the payment gateway", "Order->>G: charge()", "G->>Ledger: record()"))
        self.assertEqual(d.participants, [Participant("Order", None, False, True, 2),
                                          Participant("G", "the payment gateway", False, True, 3),
                                          Participant("Ledger", None, False, False, 5)])

    def test_a_participant_declared_after_its_first_message(self):
        d = parse_mermaid(mmd("A->>B: m()", "participant B as late"))
        self.assertEqual(d.participants, [Participant("A", None, False, False, 2), Participant("B", "late", False, True, 2)])

    def test_method_name_forms(self):
        d = parse_mermaid(mmd("A->>B: m()", "A->>B: n(x, y=2)", "A->>B: bare", "A->>B: spaced ()", "A->>B: _p1(f(x))"))
        self.assertEqual([(m.method, m.text) for m in d.messages],
                         [("m", "m()"), ("n", "n(x, y=2)"), ("bare", "bare"), ("spaced", "spaced ()"), ("_p1", "_p1(f(x))")])
        self.assertEqual(d.unchecked, [])

    def test_messages_in_order_with_lines_and_arrows(self):
        d = parse_mermaid(mmd("A->>B: one()", "", "B->C: two()", "%% a comment", "C-)A: three()", "A->>A: own()"))
        self.assertEqual(d.messages, [Message("A", "B", "one", "one()", 2, "->>"), Message("B", "C", "two", "two()", 4, "->"),
                                      Message("C", "A", "three", "three()", 6, "-)"), Message("A", "A", "own", "own()", 7, "->>")])

    def test_spaces_around_the_arrow_and_a_comment_after_the_text(self):
        d = parse_mermaid(mmd("    A  ->>  B :  m()   %% why"))
        self.assertEqual(d.messages, [Message("A", "B", "m", "m()", 2, "->>")])

    def test_text_that_names_no_method_is_counted_not_a_message(self):
        d = parse_mermaid(mmd("A->>B: please pay", "A->>B: obj.m()", "A->>B: x = m()", "A->>B: 2fast"))
        self.assertEqual(d.messages, [])
        self.assertEqual(d.counts(), {"message without a method name": 4})
        self.assertEqual(d.unchecked[0], {"line": 2, "kind": "message without a method name", "text": "A->>B: please pay"})
        self.assertEqual(names(d), ["A", "B"])

    def test_return_arrows_are_counted(self):
        d = parse_mermaid(mmd("A->>B: m()", "B-->>A: ok", "B-->A: done()", "B--)A: later"))
        self.assertEqual(calls(d), [("A", "B", "m", 2)])
        self.assertEqual(kinds(d), [(3, "return"), (4, "return"), (5, "return")])

    def test_a_participant_seen_only_in_a_return_arrow(self):
        self.assertEqual(names(parse_mermaid(mmd("B-->>U: done"))), ["B", "U"])

    def test_notes_are_counted_and_make_no_participant(self):
        d = parse_mermaid(mmd("A->>B: m()", "Note over A: one", "Note over A,B: two", "Note left of A: three", "note right of Z: four"))
        self.assertEqual(kinds(d), [(3, "note"), (4, "note"), (5, "note"), (6, "note")])
        self.assertEqual(names(d), ["A", "B"])

    def test_activations_are_counted(self):
        d = parse_mermaid(mmd("A->>+B: m()", "B-->>-A: ok", "activate B", "deactivate B"))
        self.assertEqual(calls(d), [("A", "B", "m", 2)])
        self.assertEqual(kinds(d), [(2, "activation"), (3, "activation"), (3, "return"), (4, "activation"), (5, "activation")])
        self.assertEqual(d.counts(), {"activation": 4, "return": 1})

    def test_every_block_kind(self):
        for kind in BLOCKS:
            with self.subTest(kind=kind):
                d = parse_mermaid(mmd("A->>B: before()", f"{kind} some text", "A->>B: inside()", "end", "A->>B: after()"))
                self.assertEqual([(m.method, m.in_block, m.blocks) for m in d.messages],
                                 [("before", False, ()), ("inside", True, (kind,)), ("after", False, ())])
                self.assertEqual(d.unchecked, [{"line": 3, "kind": kind, "text": f"{kind} some text", "end": 5}])

    def test_block_without_text_and_empty_block(self):
        d = parse_mermaid(mmd("loop", "end", "opt", "A->>B: m()", "end"))
        self.assertEqual(kinds(d), [(2, "loop"), (4, "opt")])
        self.assertEqual(d.messages[0].blocks, ("opt",))

    def test_branches_of_alt_par_and_critical(self):
        d = parse_mermaid(mmd("alt paid", "A->>B: a()", "else failed", "A->>B: b()", "else", "A->>B: c()", "end",
                              "par one", "A->>B: d()", "and two", "A->>B: e()", "end",
                              "critical must", "A->>B: f()", "option down", "A->>B: g()", "end"))
        self.assertEqual([(m.method, m.blocks) for m in d.messages],
                         [("a", ("alt",)), ("b", ("alt",)), ("c", ("alt",)), ("d", ("par",)), ("e", ("par",)),
                          ("f", ("critical",)), ("g", ("critical",))])
        self.assertEqual(d.counts(), {"alt": 1, "critical": 1, "par": 1})

    def test_nested_blocks(self):
        d = parse_mermaid(mmd("A->>B: top()", "alt x", "A->>B: one()", "loop each", "A->>B: two()", "opt maybe", "A->>B: three()",
                              "end", "A->>B: four()", "end", "else y", "A->>B: five()", "end", "A->>B: last()"))
        self.assertEqual([(m.method, m.in_block, m.blocks) for m in d.messages],
                         [("top", False, ()), ("one", True, ("alt",)), ("two", True, ("alt", "loop")),
                          ("three", True, ("alt", "loop", "opt")), ("four", True, ("alt", "loop")), ("five", True, ("alt",)),
                          ("last", False, ())])
        self.assertEqual(d.unchecked, [{"line": 3, "kind": "alt", "text": "alt x", "end": 14},
                                       {"line": 5, "kind": "loop", "text": "loop each", "end": 11},
                                       {"line": 7, "kind": "opt", "text": "opt maybe", "end": 9}])

    def test_everything_else_inside_a_block_is_still_counted(self):
        d = parse_mermaid(mmd("loop x", "participant P", "B-->>A: ok", "Note over A: n", "activate A", "A->>B: words here", "end"))
        self.assertEqual(d.counts(), {"activation": 1, "loop": 1, "message without a method name": 1, "note": 1, "return": 1})
        self.assertEqual(names(d), ["P", "B", "A"])

    def test_outside_parties(self):
        d = parse_mermaid(mmd("actor U", "actor Bank as the bank", "participant Order", "U->>Order: pay()", "Order->>Bank: charge()"))
        self.assertEqual([(p.name, p.label, p.outside) for p in d.participants],
                         [("U", None, True), ("Bank", "the bank", True), ("Order", None, False)])
        self.assertEqual(calls(d), [("U", "Order", "pay", 5), ("Order", "Bank", "charge", 6)])

    def test_title_with_a_starting_method(self):
        d = parse_mermaid("---\ntitle: Order.pay\n---\n" + mmd("A->>B: m()"))
        self.assertEqual((d.start, d.title, d.unchecked), ("Order.pay", "Order.pay", []))
        self.assertEqual(d.messages[0].line, 5)
        self.assertEqual(parse_mermaid("---\ntitle: pkg.mod.Order.pay\n---\n" + mmd()).start, "pkg.mod.Order.pay")

    def test_no_title(self):
        d = parse_mermaid(mmd("A->>B: m()"))
        self.assertEqual((d.start, d.title), (None, None))

    def test_title_that_names_no_method_is_counted(self):
        for title in ("Checkout", "How an order is paid", "Order.pay()", "Order."):
            with self.subTest(title=title):
                d = parse_mermaid(f"%% drawn by hand\n---\ntitle: {title}\n---\n" + mmd("A->>B: m()"))
                self.assertEqual((d.start, d.title), (None, title))
                self.assertEqual(d.unchecked, [{"line": 3, "kind": "title", "text": f"title: {title}"}])

    def test_header_alone_is_an_empty_diagram_object(self):
        self.assertEqual(parse_mermaid("sequenceDiagram"), SequenceDiagram())
        self.assertEqual(parse_mermaid("\n%% nothing yet\nsequenceDiagram\n\n"), SequenceDiagram())

    def test_words_that_only_start_like_a_keyword_are_names(self):
        d = parse_mermaid(mmd("looper->>ender: m()", "actors->>notes: n()"))
        self.assertEqual(calls(d), [("looper", "ender", "m", 2), ("actors", "notes", "n", 3)])

    def test_every_arrow_with_every_sign_and_text(self):
        for arrow, reply in (("->>", False), ("->", False), ("-)", False), ("-->>", True), ("-->", True), ("--)", True)):
            for sign in ("", "+", "-"):
                for text, method in (("m()", "m"), ("m(a)", "m"), ("m", "m"), ("two words", None)):
                    with self.subTest(arrow=arrow, sign=sign, text=text):
                        d = parse_mermaid(mmd(f"A{arrow}{sign}B: {text}"))
                        expected = [] if reply or method is None else [Message("A", "B", method, text, 2, arrow)]
                        self.assertEqual(d.messages, expected)
                        counted = ({"activation": 1} if sign else {}) | ({"return": 1} if reply else
                                                                         {"message without a method name": 1} if method is None else {})
                        self.assertEqual(d.counts(), counted)
                        self.assertEqual(names(d), ["A", "B"])


class MermaidRefused(Refusals):
    def no(self, text: str, line: int, reason: str) -> None:
        self.refused(parse_mermaid, text, line, reason)

    def test_empty_text(self):
        self.no("", 1, "empty diagram")
        self.no("\n  \n%% only a comment\n", 1, "empty diagram")

    def test_another_header(self):
        self.no("classDiagram\nclass A\n", 1, "the first line must be 'sequenceDiagram'")
        self.no("\nsequenceDiagram x\n", 2, "the first line must be 'sequenceDiagram'")
        self.no("A->>B: m()\n", 1, "the first line must be 'sequenceDiagram'")

    def test_title_block(self):
        self.no("---\ntitle: Order.pay\nsequenceDiagram\nA->>B: m()\n", 3, "only 'title: ...' is accepted")
        self.no("---\ntitle: Order.pay\n", 1, "never closed")
        self.no("---\nconfig: x\n---\nsequenceDiagram\n", 2, "only 'title: ...' is accepted")

    def test_title_line_in_the_body(self):
        self.no(mmd("title: Order.pay", "A->>B: m()"), 2, "the title is written above 'sequenceDiagram'")
        self.no(mmd("title Order.pay"), 2, "the title is written above 'sequenceDiagram'")

    def test_arrows_outside_the_subset(self):
        self.no(mmd("A->>B: m()", "A-xB: m()"), 3, "a lost message (-x)")
        self.no(mmd("A--xB: m()"), 2, "a lost message (--x)")
        self.no(mmd("A<<->>B: m()"), 2, "an arrow with two heads (<<->>)")
        self.no(mmd("A<<-->>B: m()"), 2, "an arrow with two heads (<<-->>)")
        self.no(mmd("A=>>B: m()"), 2, "not part of the supported subset")

    def test_message_without_text(self):
        self.no(mmd("A->>B: m()", "", "A->>B"), 4, "a message needs ': text'")
        self.no(mmd("A->>B:"), 2, "a message is written as")
        self.no(mmd("A->>B", "A->>B: m()"), 2, "a message needs ': text'")

    def test_names_that_are_not_plain(self):
        self.no(mmd("A->>pkg.B: m()"), 2, "with plain names")
        self.no(mmd("participant Web App"), 2, "a declaration is written as 'participant Name'")
        self.no(mmd("actor 9lives"), 2, "a declaration is written as 'actor Name'")
        self.no(mmd("participant"), 2, "a declaration is written as")
        self.no(mmd("participant A as"), 2, "a declaration is written as")
        self.no(mmd("activate"), 2, "written as 'activate Name'")
        self.no(mmd("deactivate A B"), 2, "written as 'deactivate Name'")

    def test_declared_twice(self):
        self.no(mmd("participant A", "A->>B: m()", "actor A"), 4, "participant 'A' is declared twice")
        self.no(mmd("participant A", "participant A"), 3, "declared twice")

    def test_notes_outside_the_subset(self):
        self.no(mmd("Note over A"), 2, "a note is written as")
        self.no(mmd("Note above A: x"), 2, "a note is written as")
        self.no(mmd("Note over A,B,C: x"), 2, "a note is written as")

    def test_statements_outside_the_subset(self):
        for line in ("autonumber", "rect rgb(0, 0, 0)", "box Group", "create participant C", "destroy B",
                     "link A: Dashboard @ https://example.org", "par_over x"):
            with self.subTest(line=line):
                self.no(mmd("A->>B: m()", line), 3, f"{line.split()[0]!r} is not part of the supported subset")
        self.no(mmd("A->>B: m()", "class A"), 3, "not part of the supported subset")
        self.no(mmd("A->>B: m()", "A --> B"), 3, "a message needs ': text'")

    def test_end_without_a_block(self):
        self.no(mmd("A->>B: m()", "end"), 3, "'end' without a block to close")
        self.no(mmd("loop x", "end", "end", "A->>B: m()"), 4, "'end' without a block to close")

    def test_block_never_closed(self):
        self.no(mmd("loop each", "A->>B: m()"), 2, "the block is never closed")
        self.no(mmd("alt a", "loop b", "A->>B: m()", "end"), 2, "the block is never closed")
        self.no(mmd("alt a", "A->>B: m()", "end", "", "opt b", "loop c"), 7, "the block is never closed")

    def test_branch_in_the_wrong_place(self):
        self.no(mmd("A->>B: m()", "else x"), 3, "'else' is only used directly inside a block of kind 'alt'")
        self.no(mmd("loop x", "else y", "end"), 3, "'else' is only used directly inside a block of kind 'alt'")
        self.no(mmd("alt x", "and y", "end"), 3, "'and' is only used directly inside a block of kind 'par'")
        self.no(mmd("par x", "option y", "end"), 3, "'option' is only used directly inside a block of kind 'critical'")
        self.no(mmd("alt x", "loop y", "else z", "end", "end"), 4, "'else' is only used directly inside")

    def test_reserved_word_as_a_sender(self):
        self.no(mmd("A->>B: m()", "loop->>B: m()"), 3, "'loop' is a reserved word")
        self.no(mmd("actor->>B: m()"), 2, "'actor' is a reserved word")
        self.no(mmd("end ->> B: m()"), 2, "'end' is a reserved word")
        self.no(mmd("loop x", "end->>B: m()", "end"), 3, "'end' is a reserved word")
        self.assertEqual(calls(parse_mermaid(mmd("A->>end: m()"))), [("A", "end", "m", 2)])
        self.assertEqual(kinds(parse_mermaid(mmd("loop - until done", "end"))), [(2, "loop")])


class PlantUMLAccepted(unittest.TestCase):
    def test_participants_declared_and_from_messages(self):
        d = parse_plantuml(puml("participant Order", 'participant "the payment gateway" as G', 'participant L as "the ledger"',
                                "participant Clock as C", 'participant "Plain"', "Order -> G: charge()", "G -> Other: m()"))
        self.assertEqual(d.participants, [Participant("Order", None, False, True, 2),
                                          Participant("G", "the payment gateway", False, True, 3),
                                          Participant("L", "the ledger", False, True, 4),
                                          Participant("C", "Clock", False, True, 5),
                                          Participant("Plain", None, False, True, 6),
                                          Participant("Other", None, False, False, 8)])

    def test_a_participant_declared_after_its_first_message(self):
        d = parse_plantuml(puml("A -> B: m()", 'participant "late" as B'))
        self.assertEqual(d.participants, [Participant("A", None, False, False, 2), Participant("B", "late", False, True, 2)])

    def test_method_name_forms(self):
        d = parse_plantuml(puml("A -> B: m()", "A -> B: n(x, y=2)", "A -> B: bare", "A -> B : spaced ()"))
        self.assertEqual([(m.method, m.text) for m in d.messages], [("m", "m()"), ("n", "n(x, y=2)"), ("bare", "bare"), ("spaced", "spaced ()")])
        self.assertEqual(d.unchecked, [])

    def test_messages_in_order_with_lines_and_arrows(self):
        d = parse_plantuml(puml("A -> B: one()", "", "B ->> C: two()", "' a comment", "A <- C: three()", "A <<- C: four()",
                                "A->A: own()", "/' a block", "comment '/", "A -> B: last()"))
        self.assertEqual(d.messages, [Message("A", "B", "one", "one()", 2, "->"), Message("B", "C", "two", "two()", 4, "->>"),
                                      Message("C", "A", "three", "three()", 6, "<-"), Message("C", "A", "four", "four()", 7, "<<-"),
                                      Message("A", "A", "own", "own()", 8, "->"), Message("A", "B", "last", "last()", 11, "->")])

    def test_message_without_text_or_without_a_method_name_is_counted(self):
        d = parse_plantuml(puml("A -> B", "A -> B: please pay", "A -> B: obj.m()"))
        self.assertEqual(d.messages, [])
        self.assertEqual(kinds(d), [(2, "message without a method name"), (3, "message without a method name"),
                                    (4, "message without a method name")])
        self.assertEqual(names(d), ["A", "B"])

    def test_return_arrows_are_counted(self):
        d = parse_plantuml(puml("A -> B: m()", "B --> A: ok", "B -->> A: done()", "A <-- B", "A <<-- B: x", "return", "return the total"))
        self.assertEqual(calls(d), [("A", "B", "m", 2)])
        self.assertEqual(kinds(d), [(n, "return") for n in range(3, 9)])

    def test_notes_are_counted_and_make_no_participant(self):
        d = parse_plantuml(puml("A -> B: m()", "note left: one", "note right: two", "note left of A: three", "note right of A: four",
                                "note over A: five", "note over A, Z: six", "note over B", "  participant X", "  A -> Y: hidden()",
                                "end note", "note left", "words", "endnote"))
        self.assertEqual(d.unchecked[:6], [{"line": n, "kind": "note", "text": t} for n, t in
                                           ((3, "note left: one"), (4, "note right: two"), (5, "note left of A: three"),
                                            (6, "note right of A: four"), (7, "note over A: five"), (8, "note over A, Z: six"))])
        self.assertEqual(d.unchecked[6:], [{"line": 9, "kind": "note", "text": "note over B", "end": 12},
                                           {"line": 13, "kind": "note", "text": "note left", "end": 15}])
        self.assertEqual(names(d), ["A", "B"])
        self.assertEqual(calls(d), [("A", "B", "m", 2)])

    def test_activations_are_counted(self):
        d = parse_plantuml(puml("A -> B ++: m()", "B --> A --: ok", "activate B", "deactivate B", "A -> B ++"))
        self.assertEqual(calls(d), [("A", "B", "m", 2)])
        self.assertEqual(kinds(d), [(2, "activation"), (3, "activation"), (3, "return"), (4, "activation"), (5, "activation"),
                                    (6, "activation"), (6, "message without a method name")])

    def test_every_block_kind(self):
        for kind in BLOCKS:
            with self.subTest(kind=kind):
                d = parse_plantuml(puml("A -> B: before()", f"{kind} some text", "A -> B: inside()", "end", "A -> B: after()"))
                self.assertEqual([(m.method, m.in_block, m.blocks) for m in d.messages],
                                 [("before", False, ()), ("inside", True, (kind,)), ("after", False, ())])
                self.assertEqual(d.unchecked, [{"line": 3, "kind": kind, "text": f"{kind} some text", "end": 5}])

    def test_branches_of_alt_par_and_critical(self):
        d = parse_plantuml(puml("alt paid", "A -> B: a()", "else failed", "A -> B: b()", "else", "A -> B: c()", "end",
                                "par", "A -> B: d()", "else", "A -> B: e()", "end",
                                "critical must", "A -> B: f()", "else down", "A -> B: g()", "end"))
        self.assertEqual([(m.method, m.blocks) for m in d.messages],
                         [("a", ("alt",)), ("b", ("alt",)), ("c", ("alt",)), ("d", ("par",)), ("e", ("par",)),
                          ("f", ("critical",)), ("g", ("critical",))])
        self.assertEqual(d.counts(), {"alt": 1, "critical": 1, "par": 1})

    def test_nested_blocks_with_a_note_inside(self):
        d = parse_plantuml(puml("A -> B: top()", "alt x", "A -> B: one()", "loop each", "note over A", "end", "end note",
                                "A -> B: two()", "end", "else y", "A -> B: three()", "end", "A -> B: last()"))
        self.assertEqual([(m.method, m.in_block, m.blocks, m.line) for m in d.messages],
                         [("top", False, (), 2), ("one", True, ("alt",), 4), ("two", True, ("alt", "loop"), 9),
                          ("three", True, ("alt",), 12), ("last", False, (), 14)])
        self.assertEqual(d.unchecked, [{"line": 3, "kind": "alt", "text": "alt x", "end": 13},
                                       {"line": 5, "kind": "loop", "text": "loop each", "end": 10},
                                       {"line": 6, "kind": "note", "text": "note over A", "end": 8}])

    def test_outside_parties(self):
        d = parse_plantuml(puml("actor U", 'actor "the bank" as Bank', "participant Order", "U -> Order: pay()", "Order -> Bank: charge()"))
        self.assertEqual([(p.name, p.label, p.outside) for p in d.participants],
                         [("U", None, True), ("Bank", "the bank", True), ("Order", None, False)])
        self.assertEqual(calls(d), [("U", "Order", "pay", 5), ("Order", "Bank", "charge", 6)])

    def test_title_with_a_starting_method(self):
        d = parse_plantuml(puml("title Order.pay", "A -> B: m()"))
        self.assertEqual((d.start, d.title, d.unchecked), ("Order.pay", "Order.pay", []))
        self.assertEqual(parse_plantuml(puml("A -> B: m()", "title   pkg.mod.Order.pay")).start, "pkg.mod.Order.pay")

    def test_no_title(self):
        d = parse_plantuml(puml("A -> B: m()"))
        self.assertEqual((d.start, d.title), (None, None))

    def test_title_that_names_no_method_is_counted(self):
        for title in ("Checkout", "How an order is paid", "Order.pay()"):
            with self.subTest(title=title):
                d = parse_plantuml(puml(f"title {title}", "A -> B: m()"))
                self.assertEqual((d.start, d.title), (None, title))
                self.assertEqual(d.unchecked, [{"line": 2, "kind": "title", "text": f"title {title}"}])

    def test_skinparam_hide_and_show_are_counted(self):
        d = parse_plantuml(puml("skinparam monochrome true", "skinparam sequence {", "ArrowColor black", "}", "hide footbox",
                                "show footbox", "A -> B: m()"))
        self.assertEqual(d.unchecked, [{"line": 2, "kind": "skinparam", "text": "skinparam monochrome true"},
                                       {"line": 3, "kind": "skinparam", "text": "skinparam sequence {", "end": 5},
                                       {"line": 6, "kind": "hide/show", "text": "hide footbox"},
                                       {"line": 7, "kind": "hide/show", "text": "show footbox"}])
        self.assertEqual(calls(d), [("A", "B", "m", 8)])

    def test_startuml_with_a_name_and_comments_around(self):
        d = parse_plantuml("' first\n\n@startuml flow\nA -> B: m()\n@enduml\n' last\n")
        self.assertEqual(calls(d), [("A", "B", "m", 4)])

    def test_every_arrow_with_every_sign_and_text(self):
        for arrow, reply, back in (("->", False, False), ("->>", False, False), ("<-", False, True), ("<<-", False, True),
                                   ("-->", True, False), ("-->>", True, False), ("<--", True, True), ("<<--", True, True)):
            for sign in ("", " ++", " --"):
                for text, method in (("m()", "m"), ("m(a)", "m"), ("m", "m"), ("two words", None), (None, None)):
                    with self.subTest(arrow=arrow, sign=sign, text=text):
                        d = parse_plantuml(puml(f"A {arrow} B{sign}" + (f": {text}" if text else "")))
                        sender, receiver = ("B", "A") if back else ("A", "B")
                        expected = [] if reply or method is None else [Message(sender, receiver, method, text, 2, arrow)]
                        self.assertEqual(d.messages, expected)
                        counted = ({"activation": 1} if sign else {}) | ({"return": 1} if reply else
                                                                         {"message without a method name": 1} if method is None else {})
                        self.assertEqual(d.counts(), counted)
                        self.assertEqual(names(d), [sender, receiver])


class PlantUMLRefused(Refusals):
    def no(self, text: str, line: int, reason: str) -> None:
        self.refused(parse_plantuml, text, line, reason)

    def test_empty(self):
        self.no("", 1, "empty diagram")
        self.no("@startuml\n@enduml\n", 1, "empty diagram")
        self.no("\n@startuml\ntitle Order.pay\nnote left: x\nhide footbox\n' c\n@enduml\n", 2, "empty diagram")

    def test_start_and_end_lines(self):
        self.no("A -> B: m()\n@enduml\n", 1, "the first line must be '@startuml'")
        self.no("@startuml\nA -> B: m()\n", 2, "'@enduml' is missing")
        self.no("@startuml\nA -> B: m()\n@enduml\nB -> A: n()\n", 4, "nothing may follow '@enduml'")

    def test_comments(self):
        self.no(puml("A -> B: m()", "/' open"), 3, "the block comment is never closed")
        self.no(puml("/' x '/ A -> B: m()"), 2, "text after the end of a block comment")

    def test_titles(self):
        self.no(puml("title Order.pay", "A -> B: m()", "title Order.cancel"), 4, "a sequence diagram has one title")
        self.no(puml("title", "A -> B: m()"), 2, "a title must be on one line")

    def test_arrows_outside_the_subset(self):
        self.no(puml("A -> B: m()", "A - B: m()"), 3, "a line with no arrowhead (-)")
        self.no(puml("A -- B: m()"), 2, "a line with no arrowhead (--)")
        self.no(puml("A <-> B: m()"), 2, "an arrow with two heads (<->)")
        self.no(puml("A <<-->> B: m()"), 2, "an arrow with two heads (<<-->>)")
        self.no(puml("A ---> B: m()"), 2, "an arrow is drawn with one dash")
        for arrow in ("->x", "->o", "-\\", "-/", "-[#red]>", "-[hidden]->", "x<-", "..>", "=>"):
            with self.subTest(arrow=arrow):
                self.no(puml("A -> B: m()", f"A {arrow} B: m()"), 3, "only '->' and '->>'" if arrow not in ("..>", "=>")
                        else "not part of the supported subset")
        self.no(puml("[-> A: m()"), 2, "only '->' and '->>'")
        self.no(puml("A ->]: m()"), 2, "only '->' and '->>'")

    def test_names_that_are_not_plain(self):
        self.no(puml('"Web App" -> B: m()'), 2, "a participant in an arrow must be a plain name")
        self.no(puml('A -> "Web App": m()'), 2, "a participant in an arrow must be a plain name")
        self.no(puml("A -> pkg.B: m()"), 2, "between plain names")
        self.no(puml('participant "Web App"'), 2, "needs a plain name")
        self.no(puml('participant "a" as "b"'), 2, "an alias joins a label and one plain name")
        self.no(puml('participant "  " as A'), 2, "needs a label between the quotes")
        self.no(puml("participant A as"), 2, "a declaration is written as 'participant Name'")
        self.no(puml("participant A B"), 2, "a declaration is written as")
        self.no(puml("participant A <<service>>"), 2, "a declaration is written as")
        self.no(puml("actor A #red"), 2, "a declaration is written as 'actor Name'")
        self.no(puml("activate"), 2, "written as 'activate Name'")
        self.no(puml('deactivate "A"'), 2, "written as 'deactivate Name'")

    def test_declared_twice(self):
        self.no(puml("participant A", "A -> B: m()", "actor A"), 4, "participant 'A' is declared twice")
        self.no(puml("participant A", 'participant "x" as A'), 3, "declared twice")

    def test_other_declarations(self):
        for kind in ("boundary", "control", "entity", "database", "collections", "queue"):
            with self.subTest(kind=kind):
                self.no(puml("A -> B: m()", f"{kind} D"), 3, "only 'participant' and 'actor' declarations are supported")

    def test_notes_outside_the_subset(self):
        self.no(puml("A -> B: m()", "note as N1"), 3, "a note is written as")
        self.no(puml('note "floating" as N1', "A -> B: m()"), 2, "a note is written as")
        self.no(puml("note above A: x", "A -> B: m()"), 2, "a note is written as")
        self.no(puml("note over A:", "A -> B: m()"), 2, "needs its text after the ':'")
        self.no(puml("A -> B: m()", "note over A", "words"), 3, "the note is never closed")

    def test_skinparam_block_never_closed(self):
        self.no(puml("skinparam sequence {", "A -> B: m()"), 2, "the skinparam block is never closed")

    def test_statements_outside_the_subset(self):
        for line in ("autonumber", "create C", "destroy B", "group retry", "box Internal", "ref over A, B: init", "newpage",
                     "hnote over A: x", "rnote over A: x", "autoactivate on"):
            with self.subTest(line=line):
                self.no(puml("A -> B: m()", line), 3, f"{line.split()[0]!r} is not part of the supported subset")
        for line in ("== later ==", "...", "... five minutes ...", "|||"):
            with self.subTest(line=line):
                self.no(puml("A -> B: m()", line), 3, "dividers (== x ==), delays (...) and spacing (|||)")
        self.no(puml("!include x.puml", "A -> B: m()"), 2, "preprocessor lines are not supported")
        self.no(puml("A -> B: m()", "class A"), 3, "not part of the supported subset")
        self.no(puml("A -> B: m()", "A -> B:"), 3, "only '->' and '->>'")

    def test_end_without_a_block(self):
        self.no(puml("A -> B: m()", "end"), 3, "'end' without a block to close")
        self.no(puml("loop x", "end", "end", "A -> B: m()"), 4, "'end' without a block to close")

    def test_block_never_closed(self):
        self.no(puml("loop each", "A -> B: m()"), 2, "the block is never closed")
        self.no(puml("alt a", "loop b", "A -> B: m()", "end"), 2, "the block is never closed")

    def test_branch_in_the_wrong_place(self):
        self.no(puml("A -> B: m()", "else x"), 3, "'else' is only used directly inside a block of kind 'alt' or 'par' or 'critical'")
        self.no(puml("loop x", "else y", "end"), 3, "'else' is only used directly inside")
        self.no(puml("alt x", "opt y", "else z", "end", "end"), 4, "'else' is only used directly inside")

    def test_reserved_word_at_the_start_of_an_arrow(self):
        self.no(puml("A -> B: m()", "loop -> B: m()"), 3, "'loop' is a reserved word")
        self.no(puml("return <- B: m()"), 2, "'return' is a reserved word")
        self.no(puml("actor --> B"), 2, "'actor' is a reserved word")
        self.no(puml("end <- B: m()"), 2, "'end' is a reserved word")
        self.assertEqual(calls(parse_plantuml(puml("A -> end: m()"))), [("A", "end", "m", 2)])
        self.assertEqual(kinds(parse_plantuml(puml("loop - until done", "end"))), [(2, "loop")])

    def test_mermaid_words_are_not_plantuml(self):
        self.no(puml("par", "A -> B: m()", "and", "end"), 4, "not part of the supported subset")
        self.no(puml("A ->> B: m()", "Note over A: x"), 3, "not part of the supported subset")


SAME_M = """
---
title: Order.pay
---
sequenceDiagram
participant Order
actor U
%% the gateway is a class
participant G
U->>Order: pay(amount)
activate Order
Order->>G: charge
G-->>Order: ok
note over Order: now paid
alt paid
  Order->>Ledger: record()
  loop each line
    Order->>Ledger: add(line)
    opt big
      Order->>Order: flag()
    end
  end
else refused
  Order->>U: tell the user
  critical once
    Order->>G: refund()
  end
end
par
  Order->>G: close()
  break stop
    Order->>Ledger: close()
  end
end
deactivate Order
Order-->>U: done
"""

SAME_P = """
@startuml
title Order.pay

'
participant Order
actor U
' the gateway is a class
participant G
U->>Order: pay(amount)
activate Order
Order->>G: charge
G-->>Order: ok
note over Order: now paid
alt paid
  Order->>Ledger: record()
  loop each line
    Order->>Ledger: add(line)
    opt big
      Order->>Order: flag()
    end
  end
else refused
  Order->>U: tell the user
  critical once
    Order->>G: refund()
  end
end
par
  Order->>G: close()
  break stop
    Order->>Ledger: close()
  end
end
deactivate Order
Order-->>U: done
@enduml
"""


def claims(diagram: SequenceDiagram) -> dict:
    """The parsed form without what is only spelling: the arrows as written and the text of the counted lines."""
    out = dataclasses.asdict(diagram)
    for message in out["messages"]:
        del message["arrow"]
    out["unchecked"] = [{key: value for key, value in entry.items() if key != "text"} for entry in out["unchecked"]]
    return out


class BothNotations(unittest.TestCase):
    def test_the_same_diagram_gives_the_same_parsed_form(self):
        m, p = parse_mermaid(SAME_M), parse_plantuml(SAME_P)
        self.assertEqual(m, p)
        self.assertEqual(m.start, "Order.pay")
        self.assertEqual(names(m), ["Order", "U", "G", "Ledger"])
        self.assertEqual([(x.method, x.line, x.blocks) for x in m.messages],
                         [("pay", 10, ()), ("charge", 12, ()), ("record", 16, ("alt",)), ("add", 18, ("alt", "loop")),
                          ("flag", 20, ("alt", "loop", "opt")), ("refund", 26, ("alt", "critical")), ("close", 30, ("par",)),
                          ("close", 32, ("par", "break"))])
        self.assertEqual(m.counts(), {"activation": 2, "alt": 1, "break": 1, "critical": 1, "loop": 1,
                                      "message without a method name": 1, "note": 1, "opt": 1, "par": 1, "return": 2})

    def test_each_notation_in_its_own_spelling(self):
        m = parse_mermaid(mmd("participant O as the order", "actor U as a user", "U->>O: pay()", "O->>+G: charge(1)", "G-->>-O: ok",
                              "Note right of G: slow", "par a", "O-)L: log()", "and b", "O->>L: flush()", "end",
                              "critical c", "O->>G: settle", "option d", "O->>U: say sorry", "end"))
        p = parse_plantuml(puml('participant "the order" as O', 'actor U as "a user"', "U -> O: pay()", "O -> G ++: charge(1)",
                                "G --> O --: ok", "note right of G: slow", "par a", "L <- O: log()", "else b", "O ->> L: flush()",
                                "end", "critical c", "O -> G: settle", "else d", "O -> U: say sorry", "end"))
        self.assertEqual(claims(m), claims(p))
        self.assertEqual([x.arrow for x in m.messages], ["->>", "->>", "-)", "->>", "->>"])
        self.assertEqual([x.arrow for x in p.messages], ["->", "->", "<-", "->>", "->"])

    def test_parse_picks_the_notation(self):
        self.assertEqual(parse(SAME_M), parse_mermaid(SAME_M))
        self.assertEqual(parse(SAME_P), parse_plantuml(SAME_P))
        with self.assertRaises(DiagramError) as caught:
            parse(puml("A->>B: m()", "A-)B: n()"))
        self.assertEqual(caught.exception.line_no, 3)

    def test_refusals_in_both_name_the_same_line(self):
        for bad in ("end", "else x", "participant A B", "A->>B.c: m()", "autonumber"):
            with self.subTest(bad=bad):
                lines = set()
                for parser, text in ((parse_mermaid, mmd("A->>B: m()", "", bad, "A->>B: n()")),
                                     (parse_plantuml, puml("A->>B: m()", "", bad, "A->>B: n()"))):
                    with self.assertRaises(DiagramError) as caught:
                        parser(text)
                    lines.add(caught.exception.line_no)
                self.assertEqual(lines, {4})


class WhichKind(unittest.TestCase):
    def test_mermaid_sequence_diagrams(self):
        self.assertTrue(is_sequence(mmd("A->>B: m()")))
        self.assertTrue(is_sequence(SAME_M))
        self.assertTrue(is_sequence("%% c\n\n  sequenceDiagram  %% d\n"))
        self.assertTrue(is_sequence(mmd("this line is refused by the parser")))

    def test_plantuml_sequence_diagrams(self):
        self.assertTrue(is_sequence(SAME_P))
        self.assertTrue(is_sequence(puml("A -> B: m()", 'actor "a user" as U')))
        self.assertTrue(is_sequence(puml("  participant A as \"x\"  ")))

    def test_other_texts(self):
        for text in ("", "\n", "classDiagram\nclass A\n", "stateDiagram-v2\n[*] --> NEW\n", "flowchart LR\na --> b\n",
                     "---\ntitle: Order.status\n---\nstateDiagram-v2\nNEW --> PAID\n", "---\ntitle: never closed\nsequenceDiagram\n",
                     "classDiagram\nclass sequenceDiagram\n", "%% sequenceDiagram\nclassDiagram\n", "sequenceDiagram x\n"):
            with self.subTest(text=text):
                self.assertFalse(is_sequence(text))

    def test_plantuml_without_a_declaration_is_not_recognised(self):
        self.assertFalse(is_sequence(puml("A -> B: m()")))
        self.assertEqual(calls(parse_plantuml(puml("A -> B: m()"))), [("A", "B", "m", 2)])

    def test_plantuml_class_and_state_texts_with_the_words_in_them(self):
        texts = (puml("class actor", "actor <|-- Hero"),
                 puml("participant : name", "class A"),
                 puml("class A {", "  participant B", "  actor C", "}"),
                 puml("class A", "note left of A", "participant B", "end note"),
                 puml("class A", "/' participant B", "actor C '/"),
                 puml("class A", "' participant B"),
                 puml("package actors {", "class A", "}"),
                 puml("state NEW", "NEW --> PAID : participant"),
                 puml("class A", "skinparam class {", "participant B", "}"))
        for text in texts:
            with self.subTest(text=text):
                plantuml.parse(text)                    # accepted today as a class or state diagram
                self.assertFalse(is_sequence(text))

    def test_no_existing_diagram_is_a_sequence_diagram(self):
        """Every diagram file of the repository: none is taken for a sequence diagram."""
        files = [p for p in list(FIXTURES.glob("*.mmd")) + list(FIXTURES.glob("*.puml")) + list((FIXTURES / "plantuml").glob("*"))
                 + list((FIXTURES / "real").glob("*")) + list((ROOT / "docs" / "diagrams").glob("*.mmd")) if p.is_file()]
        self.assertGreater(len(files), 50)
        for path in files:
            with self.subTest(file=path.name):
                self.assertFalse(is_sequence(path.read_text(encoding="utf-8")))

    def test_the_existing_parsers_still_refuse_a_sequence_diagram(self):
        with self.assertRaises(DiagramError) as caught:
            mermaid.parse(SAME_M)
        self.assertEqual(str(caught.exception), "line 5: the first line must be 'classDiagram', 'flowchart' or 'stateDiagram-v2': 'sequenceDiagram'")
        with self.assertRaises(DiagramError) as caught:
            plantuml.parse(SAME_P)
        self.assertEqual(str(caught.exception), "line 6: not part of the supported subset: 'participant Order'")

    def test_what_a_plantuml_parser_accepts_is_never_a_sequence_diagram(self):
        """Lines of both kinds mixed in every pair: whenever spectracer.plantuml accepts the text, is_sequence says no."""
        pieces = ("class A", "A <|-- B", "A ..> B", "[*] --> NEW", "state NEW", "NEW --> PAID : pay", "participant A",
                  "actor A", 'participant "x" as A', "actor : a member", "participant <|-- B", "note left: participant A",
                  "A -> B: m()", "package p {\nclass C\n}", "class A {\nparticipant B\n}", "note as N\nactor A\nend note")
        accepted = 0
        for one in pieces:
            for two in pieces:
                text = puml(one, two)
                try:
                    plantuml.parse(text)
                except DiagramError:
                    continue
                accepted += 1
                with self.subTest(text=text):
                    self.assertFalse(is_sequence(text))
        self.assertGreater(accepted, 30)


if __name__ == "__main__":
    unittest.main()
