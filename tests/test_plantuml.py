"""The PlantUML parser (Run 14): the same diagram objects and check results as the Mermaid parser.

The real file, pyparsing's own docs/pyparsing_class_diagram.puml (MIT), is not kept in this
repository; it is read from .external/pyparsing and those tests are skipped when it is absent.
"""
import os
import re
import unittest
from pathlib import Path
from unittest import mock

from spectracer import mermaid, plantuml
from spectracer.check import AmbiguousName, SubjectNotFound, check
from spectracer.mermaid import ClassDiagram, DiagramError, StateDiagram
from spectracer.plantuml import ignored, ignored_counts, parse, to_mermaid

from default_source import setUpModule, tearDownModule      # without mypy: tests that need the default source are skipped

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"
PUML = FIXTURES / "plantuml"
EXTERNAL = ROOT / ".external"


def rewrite(mmd: str) -> str:
    """A Mermaid class or state diagram of the supported subset, rewritten in PlantUML line for line."""
    out, seen_header, in_front = [], False, False
    for raw in mmd.splitlines():
        line = raw.split("%%", 1)[0].rstrip()
        s = line.strip()
        comment = "' " + raw.split("%%", 1)[1].strip() if "%%" in raw and not s else "'"
        if not s:
            out.append(comment if "%%" in raw else "")
        elif s == "---":
            out.append("@startuml" if not seen_header else "'")
            seen_header, in_front = True, not in_front
        elif in_front:
            out.append("title " + s.partition(":")[2].strip())
        elif s in ("classDiagram", "stateDiagram-v2", "stateDiagram"):
            out.append("'" if seen_header else "@startuml")
            seen_header = True
        elif re.fullmatch(r'class (\w+)\["([^"]*)"\]', s):
            out.append(re.sub(r'class (\w+)\["([^"]*)"\]', r'class "\2" as \1', s))
        elif re.fullmatch(r"\w+", s):
            out.append("state " + s)
        else:
            out.append(s)
    return "\n".join(out + ["@enduml"]) + "\n"


def outcome(text: str, package: Path, **options):
    """The check result, or the refusal, so that two diagrams can be compared either way."""
    try:
        return check(text, package, **options)
    except (AmbiguousName, SubjectNotFound) as error:
        return (type(error).__name__, str(error))


class HandWrittenEquivalents(unittest.TestCase):
    """Every Mermaid fixture diagram for classes and states, rewritten by hand in PlantUML."""
    PAIRS = [
        ("shop.correct.puml", "shop.correct.mmd", "shop"),
        ("shop.correct.dressed.puml", "shop.correct.mmd", "shop"),
        ("shop.order-status.puml", "shop.order-status.mmd", "shop"),
        ("flows.ticket-phase.puml", "flows.ticket-phase.mmd", "flows"),
    ]

    def test_equal_diagram_object_and_identical_check_result(self):
        for puml, mmd, package in self.PAIRS:
            with self.subTest(diagram=puml):
                ours = (PUML / puml).read_text(encoding="utf-8")
                theirs = (FIXTURES / mmd).read_text(encoding="utf-8")
                self.assertEqual(parse(ours), mermaid.parse(theirs))
                self.assertEqual(mermaid.parse(to_mermaid(ours)), mermaid.parse(theirs))
                self.assertEqual(check(to_mermaid(ours), FIXTURES / package), check(theirs, FIXTURES / package))

    def test_the_dressed_fixture_counts_everything_it_adds(self):
        self.assertEqual(ignored_counts((PUML / "shop.correct.dressed.puml").read_text(encoding="utf-8")), {
            "abstract/interface": 2, "blank name": 1, "colour": 1, "direction": 1, "group": 2, "hidden arrow": 1,
            "hide/show": 1, "member": 3, "note": 2, "skinparam": 1, "stereotype": 1, "title": 1})
        self.assertEqual(ignored_counts((PUML / "shop.correct.puml").read_text(encoding="utf-8")), {})
        self.assertEqual(ignored_counts((PUML / "flows.ticket-phase.puml").read_text(encoding="utf-8")), {"description": 1, "note": 1})


class MechanicalEquivalents(unittest.TestCase):
    """The diagrams written inline in the other tests, the real-repo fixtures and Spec Tracer's own
    class diagram, each rewritten by rewrite() above."""
    INLINE = [      # (Mermaid text, fixture package, options for check)
        ("classDiagram\n A <|-- B\n C --|> A\n D ..> A\n A <.. E\n", "shop", {}),
        ("classDiagram\n    Base <|-- Chain\n    Chain ..> Node\n", "nesting", {}),
        ("classDiagram\n    Base <|-- Chain\n    Chain ..> Node\n    Chain ..> Base\n", "nesting", {}),
        ("classDiagram\n    Base <|-- Chain\n    class Node\n", "nesting", {}),
        ("classDiagram\n    Base <|-- Chain\n    class Node\n", "nesting", {"uses": "annotations"}),
        ("classDiagram\n    Base <|-- Chain\n    Chain ..> Node\n", "nesting", {"uses": "annotations"}),
        ("classDiagram\n    Base <|-- Chain\n    Chain ..> Node\n    Base ..> Chain\n", "nesting", {}),
        ("classDiagram\n    class Item\n", "dupes", {}),                                             # AmbiguousName
        ('classDiagram\n    class ItemA["dupes.a.Item"]\n    class ItemB["b.Item"]\n    Box ..> ItemA\n    Box ..> ItemB\n', "dupes", {}),
        ('classDiagram\n    class ItemA["dupes.a.Item"]\n    class Box\n    class Ghost["dupes.c.Item"]\n', "dupes", {}),
        ("classDiagram\n    Car ..> Engine\n", "outcomes", {}),
        ("classDiagram\n    Car ..> Engine\n    Car ..> Wheel\n", "outcomes", {}),
        ("classDiagram\n    class Car\n    class Engine\n", "outcomes", {}),
        ("classDiagram\n    class Engine\n    Depot ..> Wheel\n", "outcomes", {}),
        ("classDiagram\n    Depot ..> Engine\n    Depot ..> Wheel\n", "outcomes", {}),
        ("classDiagram\n    Garage ..> Car\n    Catalogue ..> Wheel\n", "outcomes", {"uses": "annotations"}),
        ("classDiagram\n    Engine <|-- Turbo\n    Garage ..> Engine\n    Shed ..> Engine\n    class Odd\n    Engine <|-- Odd\n", "reexport", {}),
        ("classDiagram\n    OnlyRead ..> Wheel\n    DeclaredGlobal ..> Wheel\n    LazyImport ..> Engine\n", "scoping", {}),
        ('classDiagram\n    class X["imports.FunctionImport"]\n    X ..> Wheel\n', "scoping", {}),
        ("classDiagram\n    BoundAfterUse ..> Wheel\n", "scoping", {}),
        ("classDiagram\n    class LocalAssignment\n    class Parameter\n    class Wheel\n", "scoping", {}),
        ("---\ntitle: Door.lock\n---\nstateDiagram-v2\n    [*] --> CLOSED\n    CLOSED --> OPEN : open\n", "flows", {}),
        ("stateDiagram-v2\n    [*] --> NEW\n", "shop", {}),                                           # SubjectNotFound
        ("---\ntitle: Order.colour\n---\nstateDiagram-v2\n    [*] --> A\n    A --> B\n", "shop", {}),     # SubjectNotFound
        ("---\ntitle: Job.mode\n---\nstateDiagram-v2\n    [*] --> IDLE\n    IDLE --> BUSY : run\n", "nested_state", {}),
        ("---\ntitle: Lamp.mode\n---\nstateDiagram-v2\n    [*] --> OFF\n    OFF --> ON : switch_on\n    ON --> OFF : switch_off\n", "outcomes", {}),
        ("---\ntitle: Dimmer.level\n---\nstateDiagram-v2\n    [*] --> OFF\n    OFF --> ON : switch_on\n", "outcomes", {}),
        ("---\ntitle: Dimmer.level\n---\nstateDiagram-v2\n    [*] --> OFF\n    ON --> BROKEN\n", "outcomes", {}),
        ("---\ntitle: Order.status\n---\nstateDiagram-v2\n    [*] --> NEW\n    NEW --> PAID : pay\n    SHIPPED\n    PAID --> [*] : gone\n"
         "    NEW --> PAID : when the customer pays\n    [*] --> NEW : created\n", "shop", {}),
    ]
    REAL = [        # (Mermaid fixture, package under .external)
        ("itsdangerous.mmd", "itsdangerous/src/itsdangerous"),
        ("itsdangerous.first-draft.mmd", "itsdangerous/src/itsdangerous"),
        ("cachetools.classes.first-draft.mmd", "cachetools/src/cachetools"),
        ("tinydb.classes.first-draft.mmd", "tinydb/tinydb"),
        ("tenacity.classes.first-draft.mmd", "tenacity/tenacity"),
        ("pyparsing.classes.first-draft.mmd", "pyparsing/pyparsing"),
        ("pyparsing.classes.published.mmd", "pyparsing/pyparsing"),
    ]

    def same(self, mmd: str, package: Path | None, options: dict) -> None:
        puml = rewrite(mmd)
        self.assertEqual(parse(puml), mermaid.parse(mmd))
        self.assertEqual(mermaid.parse(to_mermaid(puml)), mermaid.parse(mmd))
        if package is not None:
            self.assertEqual(outcome(to_mermaid(puml), package, **options), outcome(mmd, package, **options))

    def test_inline_diagrams(self):
        for mmd, package, options in self.INLINE:
            with self.subTest(diagram=mmd, options=options):
                self.same(mmd, FIXTURES / package, options)

    def test_fixture_files_through_the_rewriter_too(self):
        for name, package in (("shop.correct.mmd", "shop"), ("shop.order-status.mmd", "shop"), ("flows.ticket-phase.mmd", "flows")):
            with self.subTest(diagram=name):
                self.same((FIXTURES / name).read_text(encoding="utf-8"), FIXTURES / package, {})

    def test_own_class_diagram(self):
        self.same((ROOT / "docs" / "diagrams" / "spectracer.classes.mmd").read_text(encoding="utf-8"), ROOT / "src" / "spectracer", {})

    def test_real_repo_class_diagrams(self):
        for name, package in self.REAL:
            with self.subTest(diagram=name):
                present = (EXTERNAL / package).exists()
                self.same((FIXTURES / "real" / name).read_text(encoding="utf-8"), EXTERNAL / package if present else None, {})


def wrap(*lines: str) -> str:
    return "\n".join(("@startuml",) + lines + ("@enduml",)) + "\n"


class Subset(unittest.TestCase):
    def test_class_declarations(self):
        d = parse(wrap("class A", "abstract class B", "abstract C", "interface D", 'class "E"', "class F {", "  x: int", "}", "class G {}",
                       'class "pkg.mod.H" as H', 'class I as "mod.I"', "class A"))
        self.assertIsInstance(d, ClassDiagram)
        self.assertEqual(d.classes, list("ABCDEFGHI"))
        self.assertEqual(d.full_names, {"H": "pkg.mod.H", "I": "mod.I"})
        self.assertEqual((d.inherits, d.uses, d.unchecked_labels), ([], [], []))

    def test_arrows_lengths_and_directions(self):
        d = parse(wrap("A <|-- B", "C --|> A", "A <|---- D", "E -up-|> A", "A <|-d- F", "A <|- G",
                       "H ..> A", "A <.. I", "J ...> A", "K .left.> A", "A <.r. L", "M ..> A : by hand"))
        self.assertEqual(d.inherits, [(x, "A") for x in "BCDEFG"])
        self.assertEqual(d.uses, [(x, "A") for x in "HIJKLM"])
        self.assertEqual(d.classes, list("ABCDEFGHIJKLM"))
        self.assertEqual(d.unchecked_labels, [{"line": 13, "from": "M", "to": "A", "label": "by hand"}])

    def test_quoted_plain_name_in_an_arrow(self):
        self.assertEqual(parse(wrap('"A" <|-- B')).inherits, [("B", "A")])

    def test_a_class_named_like_a_keyword_is_quoted(self):
        d = parse(wrap('class "state"', '"note" <|-- Sticky', '"title" ..> "package"'))
        self.assertIsInstance(d, ClassDiagram)
        self.assertEqual((d.classes, d.inherits, d.uses), (["state", "note", "Sticky", "title", "package"], [("Sticky", "note")], [("title", "package")]))
        self.assertEqual(ignored(wrap('class "state"', '"note" <|-- Sticky')), [])

    def test_packages_and_namespaces_are_flattened_and_do_not_rename(self):
        text = wrap('package "The core" as core <<Frame>> #DDDDDD {', "  class A", "  namespace pkg.inner {", "    class B", "    A <|-- B",
                    "  }", "}", "package empty {", "}", "namespace one { class C }", "C ..> A")
        d = parse(text)
        self.assertEqual((d.classes, d.inherits, d.uses, d.full_names), (["A", "B", "C"], [("B", "A")], [("C", "A")], {}))
        self.assertEqual(ignored_counts(text), {"colour": 1, "group": 4, "stereotype": 1})
        self.assertEqual(mermaid.parse(to_mermaid(text)), d)

    def test_state_diagram(self):
        text = wrap("title Order.status", "[*] --> NEW", "NEW -> PAID : pay", "PAID -right-> SHIPPED : when it leaves", "state LOST",
                    'state "Money back" as REFUNDED', "state GONE as \"no more\"", "SHIPPED : on its way", "SHIPPED ---> [*] : done", "PAID --> [*]",
                    "[*] --> NEW : created")
        d = parse(text)
        self.assertIsInstance(d, StateDiagram)
        self.assertEqual(d.subject, "Order.status")
        self.assertEqual(d.states, ["NEW", "PAID", "SHIPPED", "LOST", "REFUNDED", "GONE"])
        self.assertEqual((d.initial, d.transitions), (["NEW"], [("NEW", "PAID"), ("PAID", "SHIPPED")]))
        self.assertEqual(d.method_labels, [{"line": 4, "from": "NEW", "to": "PAID", "label": "pay"}])
        self.assertEqual(d.unchecked_labels, [
            {"line": 5, "from": "PAID", "to": "SHIPPED", "label": "when it leaves"},
            {"line": 10, "from": "SHIPPED", "to": "[*]", "label": "end state: done"},
            {"line": 11, "from": "PAID", "to": "[*]", "label": "end state"},
            {"line": 12, "from": "[*]", "to": "NEW", "label": "created"}])
        self.assertEqual(ignored_counts(text), {"description": 3})

    def test_comments_are_dropped_and_not_counted(self):
        text = "' before the start\n\n/' a block\n   class Hidden\n'/\n@startuml my diagram\n' a comment\n/' one line '/\nclass A\n@enduml\n\n' after\n"
        self.assertEqual(parse(text).classes, ["A"])
        self.assertEqual(ignored(text), [])

    def test_which_kind_of_diagram(self):
        self.assertIsInstance(parse(wrap("A ..> B", "class A")), ClassDiagram)
        self.assertIsInstance(parse(wrap("A <|-- B", "B ..> C")), ClassDiagram)
        self.assertIsInstance(parse(wrap("A --> B", "state A")), StateDiagram)
        self.assertIsInstance(parse(wrap("A --> B", "B --> [*]")), StateDiagram)
        with self.assertRaises(DiagramError) as caught:
            parse(wrap("' nothing says which", "A --> B", "B -> C : go"))
        self.assertEqual(caught.exception.line_no, 3)
        self.assertIn("cannot tell", caught.exception.reason)

    def test_solid_arrow_is_refused_between_classes_and_a_transition_between_states(self):
        # UML: a solid arrow between classes is an association, which the tool cannot check yet
        # (user's decision, 2026-12-23). The Mermaid parser still reads its '-->' as "uses".
        for bad in ("A --> B", "B <-- A", "A -up-> B", "A -> B"):
            with self.assertRaises(DiagramError) as caught:
                parse(wrap("class A", bad))
            self.assertEqual(caught.exception.line_no, 3)
            self.assertIn("association", caught.exception.reason)
        self.assertEqual(parse(wrap("class A", "A ..> B")).uses, [("A", "B")])
        self.assertEqual(parse(wrap("state A", "A --> B")).transitions, [("A", "B")])
        self.assertEqual(mermaid.parse("classDiagram\n A --> B\n").uses, [("A", "B")])          # the Mermaid parser reads it the same way

    def test_solid_arrow_can_be_switched_to_uses(self):
        plantuml.ASSOCIATION_AS_USES = True
        try:
            self.assertEqual(parse(wrap("class A", "A --> B", "C <-- A", "A -up-> D")).uses, [("A", "B"), ("A", "C"), ("A", "D")])
            self.assertEqual(parse(wrap("[*] --> A", "A --> B")).transitions, [("A", "B")])
        finally:
            plantuml.ASSOCIATION_AS_USES = False


class IgnoredAndCounted(unittest.TestCase):
    CASES = [       # (lines added to a small class diagram, kind, how many entries)
        (["note left of A : a short note"], "note", 1),
        (['note "floating" as N1'], "note", 1),
        (["note as N2", "  A *-- B", "  class Ghost", "end note"], "note", 1),
        (["note right of A", "  several", "  lines", "endnote"], "note", 1),
        (["skinparam classAttributeIconSize 0"], "skinparam", 1),
        (["skinparam class {", "  BackgroundColor PaleGreen", "}"], "skinparam", 1),
        (["hide circle"], "hide/show", 1),
        (["hide empty members", "show A methods"], "hide/show", 2),
        (["left to right direction"], "direction", 1),
        (["top to bottom direction"], "direction", 1),
        (["A -[hidden]-> B"], "hidden arrow", 1),
        (["B <-[hidden] A", "N1 -[hidden]up- A", "A -[hidden]- Elsewhere"], "hidden arrow", 3),
        (["class A {", "  +name: str", "  {static} make()", "  --", "  class Inner", "  ' a comment, not a member", "", "}"], "member", 4),
        (["A : size()"], "member", 1),
        (["title The classes"], "title", 1),
        (["package p {", "}"], "group", 1),
        (["namespace n {", "}"], "group", 1),
        (["class A #ffffff"], "colour", 1),
        (["class A <<Entity>>"], "stereotype", 1),
        (["abstract class A", "abstract B", "interface A"], "abstract/interface", 3),
        (['class " "', 'class "" {', "  loose()", "}"], "blank name", 2),
    ]

    def test_each_construct_is_counted_and_adds_no_claim(self):
        plain = parse(wrap("class A", "A <|-- B"))
        for lines, kind, count in self.CASES:
            with self.subTest(construct=lines[0]):
                text = wrap("class A", "A <|-- B", *lines)
                self.assertEqual(parse(text), plain)
                found = [e for e in ignored(text) if e["kind"] == kind]
                self.assertEqual(len(found), count)
                self.assertGreaterEqual(found[0]["line"], 4)
                self.assertEqual(mermaid.parse(to_mermaid(text)), plain)
                self.assertIn(f"{count} {kind}", to_mermaid(text).splitlines()[-1])

    def test_entries_name_their_lines(self):
        text = wrap("class A {", "  x", "}", "note as N", "  words", "end note", "class B <<s>> #fff")
        self.assertEqual(ignored(text), [
            {"line": 3, "kind": "member", "text": "x"},
            {"line": 5, "kind": "note", "text": "note as N", "end": 7},
            {"line": 8, "kind": "stereotype", "text": "<<s>>"},
            {"line": 8, "kind": "colour", "text": "#fff"}])

    def test_state_diagram_constructs(self):
        text = wrap("title Order.status", "hide empty description", "[*] --> NEW", "NEW : fresh", 'state "Paid up" as PAID', "NEW -[hidden]-> PAID",
                    "note left of NEW : hello", "skinparam shadowing false", "left to right direction")
        self.assertEqual(ignored_counts(text), {"description": 2, "direction": 1, "hidden arrow": 1, "hide/show": 1, "note": 1, "skinparam": 1})
        self.assertEqual(parse(text), StateDiagram(subject="Order.status", states=["NEW", "PAID"], initial=["NEW"]))

    def test_a_title_in_a_state_diagram_is_the_subject_not_ignored(self):
        text = wrap("title Order.status", "[*] --> NEW")
        self.assertEqual((parse(text).subject, ignored(text)), ("Order.status", []))


class Refused(unittest.TestCase):
    CLASS_CASES = [     # (lines after "@startuml" and "class A", line number of the refusal, part of the reason)
        (["A *-- B"], 3, "composition"),
        (["B --* A"], 3, "composition"),
        (["A o-- B"], 3, "aggregation"),
        (["B --o A"], 3, "aggregation"),
        (["class B", "", "A -- B"], 5, "no arrowhead"),
        (["A .. B"], 3, "no arrowhead"),
        (["A <--> B"], 3, "two heads"),
        (["A <|..  B"], 3, "realization"),
        (["B ..|> A"], 3, "realization"),
        (["A -[#red]-> B"], 3, "arrow styles"),
        (["A -.-> B"], 3, "not both"),
        (['A "1" --> "many" B'], 3, "multiplicities"),
        (['A "1" *-- "many" B : contains'], 3, "multiplicities"),
        (["class B extends A"], 3, "extends"),
        (["class B implements A"], 3, "extends"),
        (["enum Colour"], 3, "only 'class'"),
        (["class B<T>"], 3, "not part of the supported subset"),
        (["class pkg.mod.B"], 3, "plain name"),
        (["A <|-- pkg.B"], 3, "plain name"),
        (['class "pkg.mod.B"'], 3, "alias"),
        (['A <|-- "some class"'], 3, "alias"),
        (["class B as C"], 3, "alias"),
        (['class " " as B'], 3, "needs a name"),
        (['class "x.B" as B', "class B", 'class "y.B" as B'], 5, "two different names"),
        (["class B { +x }"], 3, "not part of the supported subset"),
        (["class B {", "  x"], 3, "never closed"),
        (["package p {", "class B"], 3, "never closed"),
        (["package p"], 3, "not part of the supported subset"),
        (["together {", "class B", "}"], 3, "not part of the supported subset"),
        (["note as N", "words"], 3, "never closed"),
        (["skinparam class {", "x y"], 3, "never closed"),
        (["/' open"], 3, "never closed"),
        (["title"], 3, "one line"),
        (["!include other.puml"], 3, "preprocessor"),
        (["remove B"], 3, "not part of the supported subset"),
        (["legend", "words", "end legend"], 3, "not part of the supported subset"),
        (["A -->"], 3, "not part of the supported subset"),
        (["A <|-- B :"], 3, "not part of the supported subset"),
        (["A ..> B : 100%% sure"], 3, "'%%'"),
        (["}"], 3, "not part of the supported subset"),
    ]
    STATE_CASES = [     # (lines after "@startuml" and "[*] --> A")
        (["state B {", "  [*] --> C", "}"], 3, "nested states"),
        (["state c <<choice>>"], 3, "stereotypes"),
        (["A ..> B"], 3, "only '-->'"),
        (["B <-- A"], 3, "only '-->'"),
        (["A <|-- B"], 3, "only '-->'"),
        (["A -[#red]-> B"], 3, "arrow styles"),
        (["A --> B", "class B"], 4, "class or package in a state diagram"),
        (["package p {", "}"], 3, "class or package in a state diagram"),
        (["[*] --> [*]"], 3, "start marker to the end marker"),
        (["A --> [H]"], 3, "not part of the supported subset"),
        (['A --> "B"'], 3, "plain name"),
        (['state "long"'], 3, "a state is declared as"),
        (["state a.b"], 3, "a state is declared as"),
        (["title A.b", "title C.d"], 4, "one title"),
        (["B"], 3, "not part of the supported subset"),
    ]

    def refused(self, text: str, line: int, reason: str) -> None:
        for reader in (parse, to_mermaid, ignored):
            with self.assertRaises(DiagramError) as caught:
                reader(text)
            self.assertEqual(caught.exception.line_no, line, caught.exception)
            self.assertIn(reason, caught.exception.reason)

    def test_class_diagram_refusals_name_the_line(self):
        for lines, line, reason in self.CLASS_CASES:
            with self.subTest(construct=lines):
                self.refused(wrap("class A", *lines), line, reason)

    def test_state_diagram_refusals_name_the_line(self):
        for lines, line, reason in self.STATE_CASES:
            with self.subTest(construct=lines):
                self.refused(wrap("[*] --> A", *lines), line, reason)

    def test_the_wrapper_is_required(self):
        for text, line, reason in (("class A\n", 1, "@startuml"), ("", 1, "empty"), ("' only a comment\n", 1, "empty"),
                                   ("@startuml\nclass A\n", 2, "@enduml"), ("@startuml\nclass A\n@enduml\nclass B\n", 4, "@enduml"),
                                   ("@startuml\n\n' nothing\n@enduml\n", 1, "empty"), ("\n@startuml\ntitle only a title\n@enduml\n", 2, "empty"),
                                   ("classDiagram\n    class A\n", 1, "@startuml"), ("@startuml\nA : x()\n@enduml\n", 2, "cannot tell")):
            with self.subTest(text=text):
                self.refused(text, line, reason)

    def test_line_numbers_count_comments_and_blank_lines(self):
        self.refused("' one\n\n@startuml\n\nclass A {\n  x\n}\n' six\nA *-- B\n@enduml\n", 9, "composition")


class ToMermaid(unittest.TestCase):
    def test_class_statements_keep_their_plantuml_lines(self):
        text = "' drawn by hand\n@startuml\nnote as N\n  words\nend note\nclass A {\n  x\n}\n\nB ..> A : reads\n@enduml\n"
        out = to_mermaid(text).splitlines()
        self.assertEqual(out[1], "classDiagram")
        self.assertEqual((out[5], out[9]), ("    class A", "    B ..> A : reads"))
        self.assertEqual(mermaid.parse(to_mermaid(text)).unchecked_labels, [{"line": 10, "from": "B", "to": "A", "label": "reads"}])
        self.assertEqual(mermaid.parse(to_mermaid(text)), parse(text))

    def test_state_statements_keep_their_lines_when_the_header_fits(self):
        text = wrap("title Order.status", "", "", "[*] --> NEW", "NEW --> PAID : pay", "PAID --> [*]")
        back = mermaid.parse(to_mermaid(text))
        self.assertEqual(back, parse(text))
        self.assertEqual(back.method_labels[0]["line"], 6)
        self.assertIn("Each statement is on its PlantUML line.", to_mermaid(text))

    def test_state_statements_move_down_when_it_does_not_and_the_text_says_so(self):
        text = wrap("[*] --> NEW", "title Order.status", "NEW --> PAID : pay")
        back, ours = mermaid.parse(to_mermaid(text)), parse(text)
        self.assertEqual(ours.method_labels[0]["line"], 4)                  # the parser itself always gives PlantUML lines
        self.assertEqual(back.method_labels[0]["line"], 4 + 3)
        self.assertIn("Each statement is 3 line(s) below its PlantUML line.", to_mermaid(text))
        for label in back.method_labels:
            label["line"] -= 3
        self.assertEqual(back, ours)

    def test_state_diagram_without_a_title_has_no_subject(self):
        text = wrap("[*] --> NEW")
        self.assertIsNone(parse(text).subject)
        self.assertEqual(mermaid.parse(to_mermaid(text)), parse(text))
        with self.assertRaises(SubjectNotFound):
            check(to_mermaid(text), FIXTURES / "shop")

    def test_check_runs_on_the_converted_text(self):
        r = check(to_mermaid(wrap("package shop {", "  class Order", "  PaymentGateway <|-- CardGateway", "}", "Order ..> CardGateway : invented")),
                  FIXTURES / "shop")
        self.assertFalse(r["conforms"])
        self.assertEqual(len(r["hallucinations"]["uses"]), 1)
        self.assertEqual(r["unchecked_labels"], [{"line": 6, "from": "Order", "to": "CardGateway", "label": "invented"}])


PYPARSING = EXTERNAL / "pyparsing"


@unittest.skipUnless((PYPARSING / "docs" / "pyparsing_class_diagram.puml").exists(), "pyparsing is not fetched")
class PyparsingPublishedDiagram(unittest.TestCase):
    """pyparsing 3.0.9's own class diagram, read unchanged, beside the hand transcription used in Run 9."""

    @classmethod
    def setUpClass(cls):
        cls.text = (PYPARSING / "docs" / "pyparsing_class_diagram.puml").read_text(encoding="utf-8")
        cls.by_hand = mermaid.parse((FIXTURES / "real" / "pyparsing.classes.published.mmd").read_text(encoding="utf-8"))

    def test_the_file_parses_unchanged(self):
        d = parse(self.text)
        self.assertEqual((len(d.classes), len(d.inherits), len(d.uses), d.full_names, d.unchecked_labels), (66, 63, 0, {}, []))

    def test_what_was_ignored(self):
        self.assertEqual(ignored_counts(self.text), {"blank name": 1, "colour": 7, "direction": 1, "group": 3, "hidden arrow": 3,
                                                     "hide/show": 2, "member": 153, "note": 1, "skinparam": 1})
        self.assertEqual([(e["line"], e["text"]) for e in ignored(self.text) if e["kind"] in ("blank name", "hidden arrow", "group")], [
            (17, "N1 <-[hidden]- unicode"), (19, "package core {"), (270, "package common {"), (271, 'class " " {'),
            (300, "package unicode {"), (346, "ParserElement <-[hidden] ParseBaseException"), (349, "CJK <-[hidden]-- common")])

    def test_differences_from_the_hand_transcription(self):
        d = parse(self.text)
        self.assertEqual(d.inherits, self.by_hand.inherits)                 # the same 63 arrows, in the same order
        # "class X" lines inside another class's braces: PlantUML reads them as member text, the transcription guessed classes
        self.assertEqual(sorted(set(self.by_hand.classes) - set(d.classes)), ["Hiragana", "IndentedBlock", "Kanji", "Katakana", "List", "OpAssoc"])
        members = {e["text"] for e in ignored(self.text) if e["kind"] == "member"}
        for name in ("Hiragana", "IndentedBlock", "Kanji", "Katakana", "List", "OpAssoc"):
            self.assertIn(f"class {name}", members)
        # "class globals { ... }" is a class to PlantUML; the transcription dropped it as a pseudo-class
        self.assertEqual(sorted(set(d.classes) - set(self.by_hand.classes)), ["globals"])

    @mock.patch.dict(os.environ, {"SPECTRACER_STATE_TYPES": "off"})      # the facts before Run 27; what the default gives now: test_types.py (class Repinned)
    def test_check_outcome(self):
        package = PYPARSING / "pyparsing"
        # Pinned to the extractor (Run 15): these are Run 14's recorded numbers, measured with it.
        # What the default source (mypy) gives for the same file is in test_default_source.py.
        r = check(to_mermaid(self.text), package, facts="ast")
        self.assertEqual(r["outcomes"], {"confirmed": 52, "not_found": 8, "cannot_confirm": 3})
        self.assertEqual(r["hallucinations"]["classes"], ["globals", "_PositionToken"])
        self.assertEqual({k: len(v) for k, v in r["omissions"].items()}, {"inherits": 0, "uses": 71})
        self.assertEqual((r["coverage"]["drawn"], r["coverage"]["total"]), (64, 104))
        hand = check((FIXTURES / "real" / "pyparsing.classes.published.mmd").read_text(encoding="utf-8"), package, facts="ast")
        self.assertEqual(hand["outcomes"], r["outcomes"])
        self.assertEqual((hand["hallucinations"]["inherits"], hand["cannot_confirm"]), (r["hallucinations"]["inherits"], r["cannot_confirm"]))
        edges = lambda result: {tuple(o["edge"]) for kind in result["omissions"] for o in result["omissions"][kind]}
        self.assertEqual(len(edges(hand)), 84)
        self.assertLess(edges(r), edges(hand))
        gone = ("IndentedBlock", "ParseResults.List", "Japanese.Hiragana", "Japanese.Kanji", "Japanese.Katakana", "OpAssoc")
        missing = edges(hand) - edges(r)                                    # every one touches a class that is no longer drawn
        self.assertEqual(len(missing), 13)
        self.assertTrue(all(any(end.endswith("." + name) for end in edge for name in gone) for edge in missing))


if __name__ == "__main__":
    unittest.main()
