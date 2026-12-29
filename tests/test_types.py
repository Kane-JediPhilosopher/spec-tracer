"""Run 27: the state side asks mypy before it matches shapes, and code the tool used to skip is read or named.
One switch for the whole route: SPECTRACER_STATE_TYPES ("on" by default; "off" is the reading before Run 27).
The expectations were written by hand from reading tests/fixtures/typed and tests/fixtures/typed_broken, where a
comment "# at: name" marks each line a test looks up."""
import os
import unittest
from pathlib import Path
from unittest import mock

from spectracer import hiding, reader
from spectracer.behaviour import state_machines
from spectracer.check import check
from spectracer.extract import TWICE_BOUND, TWICE_DEFINED, extract
from spectracer.modules import extract_modules
from spectracer.mypy_facts import BY_NAME, STORED, available, mypy_facts, receivers
from spectracer.report import render

HERE = Path(__file__).parent
FIXTURES = HERE / "fixtures"
TYPED = FIXTURES / "typed"
BROKEN = FIXTURES / "typed_broken"
REAL = HERE.parent / ".external" / "survey" / "projects"
HTML5LIB = REAL / "html5lib" / "html5lib-python-1.1" / "html5lib"
ANYIO = REAL / "anyio" / "anyio-4.8.0" / "src" / "anyio"
MOPIDY = REAL / "mopidy" / "mopidy-4.0.5" / "src" / "mopidy"
SWITCHES = ("SPECTRACER_STATE_VALUES", "SPECTRACER_STATE_ENUMS", "SPECTRACER_STATE_PROPERTIES", "SPECTRACER_STATE_CANNOT_CONFIRM",
            "SPECTRACER_STATE_SAFETY_NET", "SPECTRACER_STATE_TYPES", "SPECTRACER_FACTS", "SPECTRACER_CALL_RESULTS",
            "SPECTRACER_SCOPE_CHECK", "SPECTRACER_CANNOT_CONFIRM", "SPECTRACER_USES")
MYPY = unittest.skipUnless(available(), "needs the pinned pure-Python mypy")
P = "typed."
L = "typed.links."
S = "typed.states."


def setUpModule():
    """These tests describe the default; a switch left set in the shell must not change them."""
    global _environment
    _environment = mock.patch.dict(os.environ)
    _environment.start()
    for name in SWITCHES:
        os.environ.pop(name, None)


def tearDownModule():
    _environment.stop()


def at(file: str, marker: str, package: Path = TYPED) -> int:
    """The line of a fixture file that carries the comment "# at: marker"."""
    found = [number for number, line in enumerate((package / file).read_text(encoding="utf-8").splitlines(), 1)
             if line.rstrip().endswith(f"# at: {marker}")]
    assert len(found) == 1, (file, marker, found)
    return found[0]


def machine(cls, field, package=TYPED, **kw):
    found = [m for m in state_machines(package, **kw) if m["class"].endswith("." + cls) and m["field"] == field]
    assert len(found) == 1, found
    return found[0]


def triples(m):
    return {(t["from"], t["to"], t["method"]) for t in m["transitions"]}


def state_diagram(subject, *lines):
    return f"---\ntitle: {subject}\n---\nstateDiagram-v2\n" + "".join(f"    {line}\n" for line in lines)


def class_diagram(*lines):
    return "classDiagram\n" + "".join(f"    {line}\n" for line in lines)


def links(facts, kind):
    return {(e["from"], e["to"]) for e in facts[kind]}


def unknown(facts, cid):
    return [(u["kind"], u["text"], u["line"], u.get("why")) for u in facts["unknown"] if u["from"] == cid]


class Switch(unittest.TestCase):
    def test_default_is_on_and_a_wrong_value_is_refused(self):
        self.assertEqual(reader.types_mode(), "on")
        self.assertEqual(reader.types_mode("off"), "off")
        with mock.patch.dict(os.environ, {"SPECTRACER_STATE_TYPES": "off"}):
            self.assertEqual(reader.types_mode(), "off")
            self.assertEqual(reader.types_mode("on"), "on")      # the argument comes first
        for call in (lambda: reader.types_mode("yes"), lambda: extract(TYPED, types="yes"), lambda: state_machines(TYPED, types="yes"),
                     lambda: check(class_diagram("class Base"), TYPED, state_types="yes")):
            with self.assertRaises(ValueError):
                call()

    def test_the_environment_variable_switches_every_reader(self):
        with mock.patch.dict(os.environ, {"SPECTRACER_STATE_TYPES": "off"}):
            self.assertEqual(extract(TYPED), extract(TYPED, types="off"))
            self.assertEqual(extract_modules(TYPED), extract_modules(TYPED, types="off"))
            self.assertEqual(state_machines(TYPED), state_machines(TYPED, types="off"))
        self.assertEqual(extract(TYPED), extract(TYPED, types="on"))
        self.assertNotEqual(extract(TYPED, types="on"), extract(TYPED, types="off"))

    def test_off_gives_a_result_none_of_the_new_keys(self):
        r = check(state_diagram("Job.status", "[*] --> NEW", "NEW --> DONE : finish"), TYPED, state_types="off")
        self.assertFalse({"state_types", "state_aliases", "skipped_files"} & set(r))
        self.assertTrue(all("receiver" not in u for u in r["unknown"]))
        r = check(class_diagram("class Base", "Base <|-- Car"), TYPED, facts="ast", state_types="off")
        self.assertNotIn("skipped_files", r)


class UnreadableFile(unittest.TestCase):
    """Fault 12. typed_broken/bad.py does not parse. Before, every command stopped on it."""

    GONE = [{"file": "typed_broken/bad.py", "line": 3, "reason": "'(' was never closed"}]

    def test_off_stops_as_before(self):
        for call in (lambda: extract(BROKEN, types="off"), lambda: extract_modules(BROKEN, types="off"),
                     lambda: state_machines(BROKEN, types="off"), lambda: hiding.members(BROKEN, types="off"),
                     lambda: check(class_diagram("class Signal"), BROKEN, facts="ast", state_types="off")):
            with self.assertRaises(SyntaxError):
                call()

    def test_the_one_reader_names_it_and_reads_the_rest(self):
        files, skipped = reader.package_files(BROKEN.resolve(), True)
        self.assertEqual([path.name for path, _, _ in files], ["__init__.py", "good.py"])
        self.assertEqual(skipped, self.GONE)
        self.assertEqual(reader.skipped_files(BROKEN), self.GONE)
        self.assertEqual(reader.skipped_files(TYPED), [])
        with self.assertRaises(SyntaxError):
            reader.package_files(BROKEN.resolve(), False)

    def test_every_reader_carries_on(self):
        facts = extract(BROKEN)
        self.assertEqual(facts["skipped_files"], self.GONE)
        self.assertEqual([c["id"] for c in facts["classes"]], ["typed_broken.good.Lamp", "typed_broken.good.Light", "typed_broken.good.Signal"])
        mods = extract_modules(BROKEN)
        self.assertEqual(mods["skipped_files"], self.GONE)
        self.assertEqual([m["id"] for m in mods["modules"]], ["typed_broken", "typed_broken.good"])
        self.assertEqual(sorted(hiding.members(BROKEN)), ["typed_broken.good.Lamp", "typed_broken.good.Light", "typed_broken.good.Signal"])
        self.assertNotIn("skipped_files", extract(TYPED))        # the key is there only when a file was skipped
        self.assertNotIn("skipped_files", extract_modules(TYPED))

    def test_class_and_module_checks_name_the_file(self):
        r = check(class_diagram("class Signal", "class Light", "Signal ..> Light"), BROKEN, facts="ast")
        self.assertEqual((r["skipped_files"], r["outcomes"]["confirmed"]), (self.GONE, 1))
        r = check("flowchart LR\n    typed_broken\n    good\n", BROKEN)
        self.assertEqual((r["kind"], r["skipped_files"]), ("module", self.GONE))
        text = render(r, "flowchart LR\n    typed_broken\n    good\n", "modules.mmd")
        self.assertIn("**Files not read (1):**", text)
        self.assertIn("- typed_broken/bad.py, line 3: '(' was never closed", text)

    @MYPY
    def test_class_check_with_mypy_names_the_file(self):
        facts = mypy_facts(BROKEN)
        self.assertEqual(facts["notes"]["files_not_read"], self.GONE)
        r = check(class_diagram("class Signal", "class Light", "Signal ..> Light"), BROKEN)
        self.assertEqual((r["skipped_files"], r["outcomes"]["confirmed"], r["facts_source"]["files_not_read"]), (self.GONE, 1, self.GONE))
        with self.assertRaises(SyntaxError):
            mypy_facts(BROKEN, types="off")

    @MYPY
    def test_state_check_names_the_file_and_confirms_nothing_it_did_not_read(self):
        m = machine("Signal", "light", BROKEN)
        self.assertEqual([(u["kind"], u["file"], u["line"]) for u in m["unknown"]], [("unreadable-file", "typed_broken/bad.py", 3)])
        # the unread file writes signal.light: GREEN to RED may happen there. The tool did not read it, so it must not say "not in the code".
        text = state_diagram("Signal.light", "[*] --> RED", "RED --> GREEN : go", "GREEN --> RED : poke")
        r = check(text, BROKEN)
        self.assertEqual(r["skipped_files"], self.GONE)
        self.assertEqual(r["outcomes"], {"confirmed": 2, "not_found": 0, "cannot_confirm": 1})
        self.assertEqual(r["cannot_confirm"]["transitions"], [["GREEN", "RED"]])
        self.assertEqual(r["cannot_confirm"]["labels"], [["GREEN --> RED", "poke"]])
        self.assertIn("**Files not read (1):**", render(r, text, "light.mmd"))

    @unittest.skipUnless(MOPIDY.exists(), "mopidy is not fetched")
    def test_mopidy_is_read_apart_from_its_one_newer_file(self):
        with self.assertRaises(SyntaxError):
            extract(MOPIDY, types="off")
        facts = extract(MOPIDY)
        self.assertEqual([(s["file"], s["line"]) for s in facts["skipped_files"]], [("mopidy/config/types.py", 267)])
        self.assertGreater(len(facts["classes"]), 50)


class ClassesInsideFunctions(unittest.TestCase):
    """Fault 6. links.py: build() defines Inner(Base) and Deeper(Inner); rebinding() binds Twice twice."""

    NEW = {L + "build.<locals>.Inner", L + "build.<locals>.Deeper", L + "rebinding.<locals>.Twice", L + "rebinding.<locals>.Leans",
           S + "local_child.<locals>.Quiet"}

    def expect(self, facts, doubt):
        ids = {c["id"] for c in facts["classes"]}
        self.assertLessEqual(self.NEW, ids)
        where = {c["id"]: (c["file"], c["line"]) for c in facts["classes"]}
        self.assertEqual(where[L + "build.<locals>.Inner"], ("typed/links.py", at("links.py", "local-class")))
        self.assertEqual(where[L + "rebinding.<locals>.Twice"], ("typed/links.py", at("links.py", "local-twice")))
        self.assertLessEqual({(L + "build.<locals>.Inner", L + "Base"), (L + "build.<locals>.Deeper", L + "build.<locals>.Inner"),
                              (S + "local_child.<locals>.Quiet", P + "parts.Job")}, links(facts, "inherits"))
        self.assertIn((L + "build.<locals>.Inner", P + "parts.Engine"), links(facts, "uses"))
        # Twice is bound twice in its function: what Leans inherits from is not known, and is not guessed
        self.assertNotIn(L + "rebinding.<locals>.Leans", {a for a, _ in links(facts, "inherits")})
        self.assertEqual([(k, t, w) for k, t, _, w in unknown(facts, L + "rebinding.<locals>.Leans")], [("inherits", "Twice", doubt)])

    def test_extractor(self):
        self.expect(extract(TYPED), TWICE_BOUND)
        self.assertFalse(self.NEW & {c["id"] for c in extract(TYPED, types="off")["classes"]})

    @MYPY
    def test_mypy(self):
        self.expect(mypy_facts(TYPED), "local name, not the class")
        self.assertFalse(self.NEW & {c["id"] for c in mypy_facts(TYPED, types="off")["classes"]})

    def test_check_confirms_the_true_arrows_and_not_a_false_one(self):
        for kw in ({"facts": "ast"}, {}) if available() else ({"facts": "ast"},):
            with self.subTest(kw=kw):
                r = check(class_diagram("class Base", "class Inner", "class Deeper", "class Engine", "class Wheel",
                                        "Base <|-- Inner", "Inner <|-- Deeper", "Inner ..> Engine", "Inner ..> Wheel", "Base <|-- Deeper"), TYPED, **kw)
                self.assertEqual(r["hallucinations"]["classes"], [])
                self.assertEqual(r["outcomes"]["confirmed"], 3)
                self.assertEqual(r["hallucinations"]["uses"] + r["cannot_confirm"]["uses"], [[L + "build.<locals>.Inner", P + "parts.Wheel"]])
                self.assertEqual(r["hallucinations"]["inherits"], [[L + "build.<locals>.Deeper", L + "Base"]])
                off = check(class_diagram("class Base", "class Inner", "Base <|-- Inner"), TYPED, state_types="off", **kw)
                self.assertEqual(off["hallucinations"]["classes"], ["Inner"])       # before: the class did not exist for the tool

    @unittest.skipUnless(HTML5LIB.exists(), "html5lib is not fetched")
    def test_html5lib_classes_of_the_habit_audit(self):
        """The six classes of treebuilders/etree.py that the audit of 2026-12-24 found missing."""
        facts = extract(HTML5LIB)
        prefix = "html5lib.treebuilders.etree.getETreeBuilder.<locals>."
        names = ("Element", "Comment", "DocumentType", "Document", "DocumentFragment", "TreeBuilder")
        self.assertLessEqual({prefix + name for name in names}, {c["id"] for c in facts["classes"]})
        self.assertLessEqual({(prefix + name, prefix + "Element") for name in names[1:5]}, links(facts, "inherits"))
        self.assertIn((prefix + "Element", "html5lib.treebuilders.base.Node"), links(facts, "inherits"))
        self.assertFalse([c for c in extract(HTML5LIB, types="off")["classes"] if "<locals>" in c["id"]])


@MYPY
class StoredClass(unittest.TestCase):
    """Fault 7. A class kept in an attribute and then called: the link where mypy types the attribute, an unknown entry where it does not."""

    @classmethod
    def setUpClass(cls):
        cls.on, cls.off = mypy_facts(TYPED), mypy_facts(TYPED, types="off")

    def test_typed_attribute_gives_the_link(self):
        found = [e for e in self.on["uses"] if (e["from"], e["to"]) == (L + "User", P + "parts.Wheel")]
        self.assertEqual([(e["via"], e["line"]) for e in found], [("result", at("links.py", "stored-typed"))])
        self.assertNotIn((L + "User", P + "parts.Wheel"), links(self.off, "uses"))
        self.assertEqual(self.on["source"]["stored_classes"], "mypy")       # labelled: it rests on mypy's type
        self.assertNotIn("stored_classes", self.off["source"])

    def test_untyped_attribute_gives_an_unknown_entry_at_its_line(self):
        self.assertEqual([u for u in unknown(self.on, L + "Car") if u[3] == STORED],
                         [("uses", "self.factory", at("links.py", "stored-none"), STORED), ("uses", "self.kind", at("links.py", "stored-type"), STORED)])
        self.assertFalse([u for u in self.off["unknown"] if u["why"] == STORED])
        self.assertEqual({u["line"] for u in self.off["unknown"] if u["from"] == L + "Car"}, {at("links.py", "setter")})     # before: silence

    def test_a_suspected_link_is_never_a_link(self):
        self.assertFalse({e["to"] for e in self.on["uses"] if e["from"] == L + "Car"} - {L + "Base"})
        text = class_diagram("class User", "class Car", "class Wheel", "class Engine", "User ..> Wheel", "Car ..> Wheel", "Car ..> Engine")
        r = check(text, TYPED)
        self.assertEqual(r["outcomes"], {"confirmed": 1, "not_found": 0, "cannot_confirm": 2})
        self.assertEqual(r["cannot_confirm"]["uses"], [[L + "Car", P + "parts.Wheel"], [L + "Car", P + "parts.Engine"]])
        off = check(text, TYPED, state_types="off")
        self.assertEqual(off["outcomes"]["confirmed"], 0)
        self.assertNotIn([L + "User", P + "parts.Wheel"], [o["edge"] for o in off["omissions"]["uses"]])       # before: the true link was not a fact


class LookupByName(unittest.TestCase):
    """Fault 9. getattr with a constant name is the attribute; with a computed name it is listed where it could hide a class."""

    def test_extractor_reads_the_constant_name(self):
        on, off = extract(TYPED), extract(TYPED, types="off")
        self.assertLessEqual({(L + "ByName", P + "parts.Engine"), (L + "ByName", P + "parts.Wheel.Rim")}, links(on, "uses"))
        self.assertFalse({(L + "ByName", P + "parts.Engine"), (L + "ByName", P + "parts.Wheel.Rim")} & links(off, "uses"))

    @MYPY
    def test_mypy_reads_the_constant_name_and_lists_the_computed_one(self):
        on, off = mypy_facts(TYPED), mypy_facts(TYPED, types="off")
        lines = {(e["to"], e["line"]) for e in on["uses"] if e["from"] == L + "ByName"}
        self.assertLessEqual({(P + "parts.Engine", at("links.py", "getattr-constant")), (P + "parts.Wheel.Rim", at("links.py", "getattr-nested"))}, lines)
        self.assertFalse({(L + "ByName", P + "parts.Engine"), (L + "ByName", P + "parts.Wheel.Rim")} & links(off, "uses"))
        self.assertEqual(unknown(on, L + "Computed"), [("uses", "getattr(parts, ...)", at("links.py", "getattr-computed"), BY_NAME)])
        self.assertEqual(unknown(off, L + "Computed"), [])
        self.assertEqual(unknown(on, L + "Plain"), [])          # asked of an object whose class holds no class
        self.assertEqual({e["to"] for e in on["uses"] if e["from"] == L + "Computed"}, set())      # suspected only: never a link

    @MYPY
    def test_check(self):
        text = class_diagram("class ByName", "class Computed", "class Engine", "ByName ..> Engine", "Computed ..> Engine")
        r = check(text, TYPED)
        self.assertEqual(r["outcomes"], {"confirmed": 1, "not_found": 0, "cannot_confirm": 1})
        self.assertEqual(r["cannot_confirm"]["uses"], [[L + "Computed", P + "parts.Engine"]])
        self.assertEqual(check(text, TYPED, state_types="off")["outcomes"], {"confirmed": 0, "not_found": 2, "cannot_confirm": 0})

    def test_the_rewrite_leaves_other_forms_alone(self):
        import ast
        tree = ast.parse("a = getattr(x, 'y')\nb = getattr(x, n)\nc = getattr(x, 'z', 1)\nd = getattr(x, 'not a name')\ne = getattr(x, 'class')")
        self.assertEqual(reader.rewrite_getattr(tree), 1)
        self.assertEqual(ast.unparse(tree).splitlines(), ["a = x.y", "b = getattr(x, n)", "c = getattr(x, 'z', 1)", "d = getattr(x, 'not a name')", "e = getattr(x, 'class')"])
        for own in ("def getattr(a, b): pass", "getattr = print", "from tools import getattr", "def f(getattr): pass"):
            tree = ast.parse(own + "\na = getattr(x, 'y')")
            self.assertEqual(reader.rewrite_getattr(tree), 0)
            self.assertIn("getattr(x, 'y')", ast.unparse(tree))

    @MYPY
    def test_state_side_reads_it_as_the_field_and_the_member(self):
        self.assertEqual({t for t in triples(machine("Fan", "speed")) if t[2] == "stop"}, {("SLOW", "STOPPED", "stop")})
        self.assertGreater(len({t for t in triples(machine("Fan", "speed", types="off")) if t[2] == "stop"}), 1)


@MYPY
class SetterAndSuper(unittest.TestCase):
    """Fault 15. Needless unknown entries."""

    def test_setter_decorator(self):
        line = at("links.py", "setter")
        self.assertEqual([u for u in unknown(mypy_facts(TYPED, types="off"), L + "Car") if u[2] == line], [("uses", "size", line, "unresolved name")])
        self.assertEqual([u for u in unknown(mypy_facts(TYPED), L + "Car") if u[2] == line], [])

    def test_init_through_super_under_call_results(self):
        line = at("links.py", "super")
        off = mypy_facts(TYPED, call_results="on", types="off", super_calls="off")      # Run 30: pinned to super calls as before; counterpart in test_small_fixes.py (SuperCalls)
        on = mypy_facts(TYPED, call_results="on")
        self.assertEqual([u for u in unknown(off, L + "Car") if u[2] == line], [("uses", "super().__init__", line, "call with untyped result")])
        self.assertEqual([u for u in unknown(on, L + "Car") if u[2] == line], [])
        self.assertFalse([u for u in on["unknown"] if u["text"].endswith("__init__")])
        # a call through super that hands something back is still listed: it could be a class
        self.assertEqual([u for u in unknown(on, L + "Car") if u[2] == line + 1], [("uses", "super().go", line + 1, "call with untyped result")])


@MYPY
class UnderIfOrTry(unittest.TestCase):
    """Fault 8. states.py: Phase and Worker under "if", Fallback under "try"; Twin has a definition in each branch."""

    def test_the_state_fields_get_their_machines(self):
        m = machine("Worker", "phase")
        self.assertEqual((m["states"], m["initial"], m["line"]), (["IDLE", "BUSY"], ["IDLE"], at("states.py", "under-if")))
        self.assertEqual(triples(m), {("IDLE", "BUSY", "start"), ("IDLE", "IDLE", "finish"), ("BUSY", "IDLE", "finish")})
        self.assertEqual(m["unknown"], [])
        m = machine("Fallback", "phase")
        self.assertEqual((triples(m), m["line"]), ({("IDLE", "BUSY", "run"), ("BUSY", "BUSY", "run")}, at("states.py", "under-try")))

    def test_off_has_none_of_them(self):
        self.assertFalse([m for m in state_machines(TYPED, types="off") if m["class"].split(".")[-1] in ("Worker", "Fallback", "Twin")])

    def test_a_class_with_a_definition_in_each_branch_is_not_read(self):
        self.assertFalse([m for m in state_machines(TYPED) if m["class"].endswith(".Twin")])
        for facts in (extract(TYPED), mypy_facts(TYPED)):
            self.assertIn(S + "Twin", {c["id"] for c in facts["classes"]})
            self.assertFalse([e for e in facts["uses"] + facts["inherits"] if e["from"] == S + "Twin"])
            self.assertLessEqual({("inherits", TWICE_DEFINED), ("uses", TWICE_DEFINED)}, {(k, w) for k, _, _, w in unknown(facts, S + "Twin")})

    def test_check(self):
        text = state_diagram("Worker.phase", "[*] --> IDLE", "IDLE --> BUSY : start", "BUSY --> IDLE : finish", "BUSY --> BUSY : start")
        r = check(text, TYPED)
        self.assertEqual(r["outcomes"], {"confirmed": 3, "not_found": 1, "cannot_confirm": 0})
        self.assertEqual(r["hallucinations"]["transitions"], [["BUSY", "BUSY"]])
        from spectracer.check import SubjectNotFound
        with self.assertRaises(SubjectNotFound):
            check(text, TYPED, state_types="off")

    @unittest.skipUnless(ANYIO.exists(), "anyio is not fetched")
    def test_anyio_runner(self):
        """anyio/_backends/_asyncio.py: _State and Runner are written under "else:" of a version test."""
        m = machine("Runner", "_state", ANYIO)
        self.assertEqual((m["class"], m["states"], m["initial"]), ("anyio._backends._asyncio.Runner", ["CREATED", "INITIALIZED", "CLOSED"], ["CREATED"]))
        self.assertIn(("INITIALIZED", "CLOSED", "close"), triples(m))
        self.assertFalse([x for x in state_machines(ANYIO, types="off") if x["class"].endswith(".Runner")])


@MYPY
class EnumAliases(unittest.TestCase):
    """Fault 11. Speed: FAST = QUICK, SLOW = CRAWL = 2, and MAX has TOP's value. Each pair is one member at run time."""

    def test_two_names_are_one_state(self):
        m = machine("Fan", "speed")
        self.assertEqual(m["states"], ["STOPPED", "QUICK", "SLOW", "TOP"])
        self.assertEqual(m["aliases"], {"FAST": "QUICK", "CRAWL": "SLOW", "MAX": "TOP"})
        self.assertEqual({t for t in triples(m) if t[2] == "spin"}, {("STOPPED", "QUICK", "spin"), ("SLOW", "QUICK", "spin"), ("TOP", "QUICK", "spin")})
        self.assertEqual({t for t in triples(m) if t[2] == "top"}, {("TOP", "TOP", "top")})
        self.assertEqual({t[1] for t in triples(m) if t[2] == "crawl"}, {"SLOW"})
        self.assertEqual(m["unknown"], [])

    def test_off_reads_them_as_before(self):
        m = machine("Fan", "speed", types="off")
        self.assertEqual(m["states"], ["STOPPED", "QUICK", "FAST", "SLOW", "CRAWL", "TOP", "MAX"])
        self.assertNotIn("aliases", m)
        self.assertIn(("FAST", "FAST", "spin"), triples(m))         # cannot happen: FAST is QUICK, and spin returns at QUICK

    def test_the_transition_that_cannot_happen_is_no_longer_confirmed(self):
        text = state_diagram("Fan.speed", "[*] --> STOPPED", "STOPPED --> FAST : spin", "FAST --> FAST : spin")
        off = check(text, TYPED, state_types="off")
        self.assertEqual(off["outcomes"]["confirmed"], 3)           # the false confirmation the fault is about
        r = check(text, TYPED)
        self.assertEqual(r["state_aliases"], {"FAST": "QUICK"})
        self.assertEqual(r["outcomes"], {"confirmed": 2, "not_found": 1, "cannot_confirm": 0})
        self.assertEqual(r["hallucinations"]["transitions"], [["QUICK", "QUICK"]])
        self.assertEqual(r["hallucinations"]["states"], [])
        self.assertIn("is another name for the state", render(r, text, "fan.mmd"))

    def test_where_equal_values_may_not_be_an_alias_nothing_is_guessed(self):
        m = machine("Dial", "code")
        self.assertEqual((m["states"], m["unread_members"]), (["A"], ["B"]))
        self.assertNotIn("aliases", m)
        self.assertEqual([(u["kind"], u["line"]) for u in m["unknown"]],
                         [("enum-member", at("states.py", "odd-alias")), ("write", at("states.py", "odd-write"))])
        r = check(state_diagram("Dial.code", "[*] --> A", "A --> B : turn", "A --> A : back"), TYPED)
        self.assertEqual(r["outcomes"], {"confirmed": 2, "not_found": 0, "cannot_confirm": 1})


@MYPY
class OutsideWrites(unittest.TestCase):
    """Fault 16. Writes "x.status = ..." outside Job. Before, each counted against Job by the field's name alone."""

    def test_off_counts_every_one(self):
        m = machine("Job", "status", types="off")
        self.assertEqual([(u["kind"], u["line"]) for u in m["unknown"]],
                         [("outside-write", at("states.py", name)) for name in ("write-job", "write-special", "write-other", "write-untyped",
                                                                               "write-class", "write-optional", "write-optional-other")])
        self.assertNotIn("set_aside", m)

    def test_a_typed_receiver_counts_only_against_its_class(self):
        m = machine("Job", "status")
        got = [(u["kind"], u["line"], u.get("receiver")) for u in m["unknown"]]
        self.assertEqual(got, [("outside-write", at("states.py", "write-job"), [P + "parts.Job"]),
                               ("outside-write", at("states.py", "write-special"), [P + "parts.Special"]),      # a subclass is a Job
                               ("outside-write", at("states.py", "write-untyped"), None),                       # untyped: as before
                               ("outside-write", at("states.py", "write-class"), [P + "parts.Job"]),
                               ("outside-write", at("states.py", "write-optional"), [P + "parts.Job"]),
                               ("subclass-write", at("states.py", "write-local-child"), None)])
        self.assertEqual([(u["line"], u["receiver"], u["read_by"]) for u in m["set_aside"]],
                         [(at("states.py", "write-other"), [P + "parts.Other"], "mypy (unproved)"),
                          (at("states.py", "write-optional-other"), [P + "parts.Other"], "mypy (unproved)")])

    def test_check_says_who_read_the_receivers(self):
        text = state_diagram("Job.status", "[*] --> NEW", "NEW --> DONE : finish", "DONE --> NEW : reopen")
        r = check(text, TYPED)
        self.assertEqual(r["state_types"]["receivers_read_by"], "mypy (unproved)")
        self.assertEqual(len(r["state_types"]["outside_writes_set_aside"]), 2)
        self.assertEqual(r["outcomes"], {"confirmed": 2, "not_found": 0, "cannot_confirm": 1})     # Job is still written from outside
        self.assertIn("**Writes set aside (2):**", render(r, text, "job.mmd"))

    def test_setting_aside_never_confirms(self):
        """Setting a write aside removes a doubt and adds no fact: the arrows confirmed are those confirmed before."""
        text = state_diagram("Job.status", "[*] --> NEW", "NEW --> DONE : finish", "DONE --> DONE : finish", "DONE --> NEW : reopen", "NEW --> NEW : reopen")
        on, off = check(text, TYPED), check(text, TYPED, state_types="off")
        self.assertEqual(on["outcomes"]["confirmed"], off["outcomes"]["confirmed"])
        self.assertEqual(on["code_transitions"], off["code_transitions"])

    def test_what_receivers_gives(self):
        r = receivers(TYPED)
        self.assertEqual(r["read_by"].split()[0], "mypy")
        self.assertIn(f"typed/states.py:{at('states.py', 'write-other')}:4:status", r["writes"])
        self.assertNotIn(f"typed/states.py:{at('states.py', 'write-untyped')}:4:status", r["writes"])

    def test_a_doubted_class_keeps_the_old_reading(self):
        """Where a guard spoke against reading a name as one of the classes involved, mypy's type is not used."""
        real = receivers(TYPED)
        with mock.patch("spectracer.behaviour.mypy_facts.receivers", lambda root: dict(real, doubted=[P + "parts.Other"])):
            m = machine("Job", "status")
        self.assertNotIn("set_aside", m)
        self.assertEqual(len([u for u in m["unknown"] if u["kind"] == "outside-write"]), 7)

    def test_mypy_failing_keeps_the_old_reading(self):
        def boom(root):
            raise RuntimeError("mypy could not analyse the package")
        with mock.patch("spectracer.behaviour.mypy_facts.receivers", boom):
            m = machine("Job", "status")
        self.assertNotIn("set_aside", m)
        self.assertEqual(len([u for u in m["unknown"] if u["kind"] == "outside-write"]), 7)


@MYPY
class Repinned(unittest.TestCase):
    """The five older tests whose numbers Run 27 changes are pinned to SPECTRACER_STATE_TYPES=off where they stand.
    These are their counterparts under the default."""

    PYPARSING = HERE.parent / ".external" / "pyparsing"
    TINYDB = HERE.parent / ".external" / "tinydb" / "tinydb"

    @unittest.skipUnless((HERE.parent / ".external" / "pyparsing" / "docs" / "pyparsing_class_diagram.puml").exists(), "pyparsing is not fetched")
    def test_pyparsing_published_diagram(self):
        """test_plantuml.PyparsingPublishedDiagram.test_check_outcome and test_default_source...test_pyparsing_published_diagram:
        the same outcomes; the classes not drawn now include the one written inside a function (and, for the extractor,
        one written under a try, which mypy listed already)."""
        from spectracer.plantuml import to_mermaid
        text = to_mermaid((self.PYPARSING / "docs" / "pyparsing_class_diagram.puml").read_text(encoding="utf-8"))
        r = check(text, self.PYPARSING / "pyparsing", facts="ast")
        self.assertEqual(r["outcomes"], {"confirmed": 52, "not_found": 8, "cannot_confirm": 3})
        self.assertEqual(r["hallucinations"]["classes"], ["globals", "_PositionToken"])
        self.assertEqual({k: len(v) for k, v in r["omissions"].items()}, {"inherits": 0, "uses": 71})
        self.assertEqual((r["coverage"]["drawn"], r["coverage"]["total"]), (64, 106))       # with the switch off: 104
        self.assertIn("pyparsing.helpers.infix_notation.<locals>._FB", r["coverage"]["not_drawn"])
        r = check(text, self.PYPARSING / "pyparsing")
        self.assertEqual(r["outcomes"], {"confirmed": 55, "not_found": 8, "cannot_confirm": 0})
        self.assertEqual({k: len(v) for k, v in r["omissions"].items()}, {"inherits": 0, "uses": 111})
        self.assertEqual((r["coverage"]["drawn"], r["coverage"]["total"]), (64, 106))       # with the switch off: 105

    @unittest.skipUnless((HERE.parent / ".external" / "tinydb" / "tinydb").exists(), "tinydb is not fetched")
    def test_tinydb_class_diagram(self):
        """test_real.Tinydb.test_class_diagram_has_only_the_true_finding (also run under the coarse rule) and
        test_helpers.RealCode.test_tinydb_same_verdict_more_listed: the same verdict, and one more unknown entry,
        the getattr with a computed name in Middleware.__getattr__ (tinydb/middlewares.py:73)."""
        text = (FIXTURES / "real" / "tinydb.classes.first-draft.mmd").read_text(encoding="utf-8")
        for rule in ("fine", "coarse"):
            for results, count in (("off", 20), ("on", 56)):
                with self.subTest(rule=rule, call_results=results), mock.patch.dict(os.environ, {"SPECTRACER_CALL_RESULTS": results}):
                    r = check(text, self.TINYDB, cannot_confirm=rule)
                    self.assertTrue(r["conforms"])
                    self.assertEqual(r["hallucinations"], {"classes": [], "inherits": [], "uses": []})
                    self.assertEqual(r["cannot_confirm"], {"inherits": [["tinydb.database.TinyDB", "tinydb.table.Table"]], "uses": []})
                    self.assertEqual(r["outcomes"], {"confirmed": 14, "not_found": 0, "cannot_confirm": 1})
                    self.assertEqual(r["omissions"], {"inherits": [], "uses": []})
                    others = [u for u in r["unknown"] if u["kind"] != "inherits"]
                    self.assertEqual((len(others), len({u["from"] for u in others})), (count, 5 if results == "off" else 8))
                    self.assertEqual([(u["from"], u["line"]) for u in others if u["why"] == BY_NAME], [("tinydb.middlewares.Middleware", 73)])

    def test_cross_check_on_the_mypy_fixture(self):
        """test_mypy_facts.CrossCheck.test_lists_links_only_one_source_has: OtherPlatform is written under a platform
        test. mypy skips that block; the extractor now lists the class, so it is no longer a class only mypy has, and
        its base is a link only the extractor has."""
        C, WHEEL = "mypy_unknowns.cases.", "mypy_unknowns.parts.Wheel"
        text = class_diagram("class Plain", "class Engine", "Plain ..> Engine")
        cross = check(text, FIXTURES / "mypy_unknowns", facts="ast", cross_check=True)["cross_check"]
        self.assertEqual(cross["only_mypy"], {"classes": [], "inherits": [], "uses": [{"edge": [C + "ThroughAlias", WHEEL], "at": "mypy_unknowns/cases.py:63"}]})
        self.assertEqual(cross["only_extractor"]["classes"], [])
        self.assertEqual([e["edge"] for e in cross["only_extractor"]["inherits"]], [[C + "OtherPlatform", "mypy_unknowns.parts.Base"]])
        self.assertEqual([e["edge"] for e in cross["only_extractor"]["uses"]], [["mypy_unknowns.broken.Broken", WHEEL], [C + "SkippedBlock", WHEEL]])


class WithoutMypy(unittest.TestCase):
    """With mypy not installed the state side reads exactly as before Run 27, whatever the switch says."""

    def test_state_side_is_the_base(self):
        base = state_machines(TYPED, types="off")
        with mock.patch("spectracer.behaviour.mypy_facts.available", lambda: False):
            self.assertEqual(state_machines(TYPED, types="on"), base)
            self.assertEqual(state_machines(TYPED), base)
            with self.assertRaises(SyntaxError):
                state_machines(BROKEN)
            text = state_diagram("Job.status", "[*] --> NEW", "NEW --> DONE : finish")
            self.assertEqual(check(text, TYPED), check(text, TYPED, state_types="off"))


if __name__ == "__main__":
    unittest.main()
