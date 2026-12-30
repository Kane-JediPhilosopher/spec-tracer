"""Check a Mermaid or PlantUML diagram against a Python package.

A text with a line that starts with '@startuml' is PlantUML and is read by spectracer.plantuml (class and
state diagrams); any other text is Mermaid, read by spectracer.mermaid. Both give the same diagram
objects, so the check is the same. A PlantUML result has two more keys: "notation" ("plantuml") and
"ignored" (how many constructs were read but carry no checked claim, by kind). Line numbers in a result
and in an error are lines of the text as given.

Two kinds of diagram are checked: class diagrams (classes, inheritance, "uses")
and module diagrams (modules and their imports).

Python only prepares the two sets of facts. The verdict comes from the Lean
program spectracer-check, whose check is proved equivalent to the definition
of conformance (see lean/SpecTracer/Structure.lean). The Lean program compares
named things and two kinds of link, so a module diagram is sent to it as things
with one kind of link.

A drawn arrow gets one of three outcomes, and Lean decides which:
  confirmed       a matching fact exists
  not found       no matching fact, and the arrow cannot be hiding: an error, reported
                  under "hallucinations"
  cannot confirm  no matching fact, both ends exist in the code, and the element the arrow
                  starts from is uncertain for that kind of arrow: reported under
                  "cannot_confirm", unverified, and not by itself a reason to fail
Python's part is to tell Lean which elements are uncertain:
  inheritance from a class   a base of the class could not be resolved
  "uses" from a class        a name in one of its annotations could not be resolved, or one
                             of its methods has a call site that could not be resolved
  import from a module       the module calls importlib.import_module or __import__
  transition of a field      the state machine for the field has any "unknown" entry

For "uses" arrows of a class diagram the rule is finer since Run 17 (cannot_confirm="fine", the
default): the arrow A to B is "cannot confirm" only if something unresolved in A could hide a link to
B. Python sends Lean the classes where a doubt could hide any link (an unresolved name; a call of an
unknown object) and, beside them, the single links a doubt could hide (a call x.m() on a value of
unknown type, where B, an ancestor or a descendant of B defines a member m); see hiding.py. Lean
still decides each arrow from those lists, but the lists themselves are unproved Python. The result
records the rule under "cannot_confirm_rule" and each arrow's reasons under "cannot_confirm_why".
cannot_confirm="coarse" (or SPECTRACER_CANNOT_CONFIRM=coarse) restores the rule above exactly: any
doubt in A makes every false "uses" arrow from A "cannot confirm". Inheritance arrows, module
diagrams and state diagrams always use the coarse rule.

State diagrams: what can be "cannot confirm" (Run 21). The switch is the state_cannot_confirm argument of
check, or the environment variable SPECTRACER_STATE_CANNOT_CONFIRM:
  "arrows"  exactly as before Run 21: only a drawn transition can be "cannot confirm". A drawn state that
            is not a state of the code, and a method label with no fact behind it, are always errors.
  "all"     (the default) two more things the tool knows it did not read are "cannot confirm" too:
    (a) A drawn state that names a member of the field's Enum which the tool listed as unread (the
        machine's "unread_members": names bound in the Enum's body by a statement it could not read). It
        is listed under "cannot_confirm_states", not under hallucinations. Such a state counts as one
        that may exist, so a drawn transition from or to it follows the ordinary rule for transitions
        (a machine with unread members always has an "unknown" entry, so it is "cannot confirm").
        A drawn state that is neither a state of the code nor an unread member is still an error.
    (b) A method label "A --> B : m" with no fact behind it, when A and B are states of the code (or
        unread members, or the start marker) and some "unknown" entry of the state machine could be
        method m making a transition. It is listed under cannot_confirm "labels". The exact rule, by
        the kind of the unknown entry:
          write, setattr, nested-write, recursion, property-write
              The analysis met this while following one method (an unreadable value written, or a call
              chain it gave up on), and the entry names that method. It can make the label uncertain
              only when the label names the same method: entry["method"] == m.
          subclass-write, outside-write, property-not-linked
              A write the analysis did not follow at all (in a subclass, on another object, or through
              a property it did not link). It does not know which method leads to that write, so the
              entry can make any label uncertain.
          initial, enum-member
              Never. "initial" is about the state at creation, not about a method. "enum-member" is a
              statement in the Enum's body; each write of such a member is listed again as its own
              "write" entry under its method.
          any other kind (none exists today)
              Treated like subclass-write: any label. A new kind must not turn doubt into an error.
        The value written is not looked at: an unknown entry could be a write of any state, so a label
        on any transition between existing states can be made uncertain by it. A label on a transition
        whose state does not exist is still an error, and so is a label with no such doubt.
  Lean still gives every verdict. Python's part is the encoding, and the lists of what is uncertain,
  which are unproved Python as in hiding.py. The encoding: the "inherits" channel of the Lean program
  (coarse rule: a link with no fact is "cannot confirm" when both its ends are among the code's elements
  and its start is listed as uncertain) carries two kinds of link, named so that neither can be a drawn
  name (each name holds a line break, which a drawn name never does):
    a label    "label\n[A, B, m]" to "method\nm"; a fact for each transition the code makes by m. The start
               is put among the code's elements when A and B exist or may exist, and is listed as
               uncertain when an unknown entry could be m by the rule above.
    a state    "state\nS" to "state\n"; a fact for each state of the code. The start is among the code's
               elements for states and unread members, and is uncertain for unread members.
  Unread members are also added to the code's elements, so that Lean does not call the drawn state
  missing outright; its outcome is the outcome of its "state" link. Python checks that the two ways Lean
  reports a missing state agree and stops if they do not.
  A result under "all" also has "label_outcomes" (labels by outcome), "cannot_confirm_why" (each
  uncertain label with the unknown entries that could be it), "cannot_confirm_states_because" and
  "state_cannot_confirm_rule". Under "arrows" a result is byte for byte what it was before Run 21.

State diagrams: the safety net (Run 25). The switch is the state_safety_net argument of check, or the
environment variable SPECTRACER_STATE_SAFETY_NET; it is passed on to behaviour.state_machines, whose notes
give the exact rule for what the code analysis cannot vouch for:
  "off"  exactly as before Run 25.
  "on"   (the default) the transitions the state machine lists as "unvouched" (each with an unknown entry of
         kind "argument-switched" that gives the reason) are not sent to Lean as facts: not as transitions,
         not as start arrows, not as labels. So a drawn arrow or label that has no other fact behind it is
         "cannot confirm" (such a machine always has an unknown entry, so every state is uncertain for
         transitions, and the entry names the method, so the label is uncertain by the Run 21 rule). A
         drawn arrow that some other, sure, transition also makes is still confirmed. Under
         state_cannot_confirm="arrows" a label cannot be "cannot confirm", so such a label is an error
         there, as is every label with no fact behind it.
         Omissions are as before: an unvouched transition that is not drawn is still reported as an
         omission (the code may make it; the list of omissions must not miss one), and its entry is
         marked "unvouched": true when no sure transition makes that arrow. So that both hold, a pair of
         states with only unvouched transitions behind it is withheld from Lean when the diagram draws it
         and sent when it does not; Lean gives every outcome from that list.
         Writes of kind "setter-not-read" and "setattr-override" give no transition at all (see
         behaviour.py), so arrows that rest on them are "cannot confirm" by the rule that was there before.
         A result has one more key, "state_safety_net": the rule and the unvouched transitions.

State diagrams: which labels an outside write or a subclass write makes uncertain (Run 30). The switch is the
state_label_doubt argument of check, or the environment variable SPECTRACER_STATE_LABEL_DOUBT:
  "any"     exactly as before Run 30: such an entry can make any label uncertain (the Run 21 rule above).
  "narrow"  (the default) an "unknown" entry of kind "subclass-write" or "outside-write" for which the code
            analysis could read the state written (its key "writes", say X; behaviour.py gives the conditions,
            and they hold only for a field of Enum members with the safety net on) can make the label
            "A --> B : m" uncertain only in one of these two cases:
              (1) X is B: the write itself could be the change to B that the label claims;
              (2) the class's own code could change the field to B after the write: m is a method the
                  analysis read in the class and its code (its body and the bodies of the methods of the
                  class it reaches by calls on self; the machine's "own_writes") holds a write of the field
                  that may be B, or a write or call whose effect on the field is not read ("any"); or m is
                  not a method read in the class (a method of a subclass, an inherited method, a function)
                  and the code of some method of the class does.
            In every other case that entry is not a reason for that label. An entry with no "writes" key (a
            value that is not a plain Enum.MEMBER, a field of strings or numbers, a write that may pass
            through a setter, the safety net off) can make any label uncertain, as before, and so can
            "property-not-linked", "unreadable-file" and any kind not named here. Entries that name their
            method are read as before. A label is "cannot confirm" when at least one entry is left as a
            reason, and an error when none is; a label with a fact behind it is confirmed either way, so the
            switch can never confirm anything.
            Why (2): what a label claims is the state after m as a whole. A write from outside can happen in
            the middle of m (m calls something the tool does not follow, which makes the write), after which
            m's own code moves the field on to B on a path the analysis took to be closed.
            Limits, stated and not guessed away: the tool does not follow calls that leave the class, so a
            write from outside followed by a call back into another method of the class, one that m does not
            reach by calls on self, is not seen as being behind m's label; and a write x.f = V is taken to
            leave the field at V, which a property or __setattr__ the tool has not seen (defined outside the
            package, or put on the class while the program runs) could change.
            A result has one more key, "state_label_doubt": the rule. Unproved Python, as the lists of Run 21.

The Run 27 route (the state_types argument of check, or SPECTRACER_STATE_TYPES; "on" is the default and "off"
gives every result exactly as before Run 27). The switch is passed on to every module that reads the package;
reader.py, extract.py, mypy_facts.py and behaviour.py say what each reads differently. What this module adds:
  - A file of the package that cannot be read no longer stops the check. It is left out, and the result names
    it under "skipped_files" ({"file", "line", "reason"}; the key is there only when a file was skipped). What
    is written in such a file is not in the facts: a drawn class or module that lives there is reported as not
    in the code, and for a state diagram the state machine has an "unknown" entry of kind "unreadable-file", so
    every arrow and label with no fact behind it is "cannot confirm", not an error.
  - State diagrams: a drawn state that is a second name for a member of the Enum (the machine's "aliases") is
    read as the state it names, before anything is sent to Lean; the result lists what was read so under
    "state_aliases" (drawn name -> state). A state result also has "state_types": the rule, who read the
    receivers of outside writes ("mypy, unproved"), and the outside writes that were set aside because mypy
    types their receiver as an unrelated class. For a state diagram the route is in use only where the pinned
    mypy can be used; without it the result is exactly that of "off".

Class links (inherits, uses) come from mypy by default (see mypy_facts.py); mypy must be installed,
and there is no fall-back when it is not. With facts="ast" (or SPECTRACER_FACTS=ast) they come from
spectracer.extract, as they did by default before 2026-12-23 (Run 15). A class-diagram result names
its source under "facts_source". Module imports, call sites and state machines always come from our
own code, so module diagrams never need mypy. State diagrams do not need it either: where it is installed the
state side asks it about the receivers of outside writes (Run 27), and where it is not, the state side reads as
it did before Run 27.

Everything must be drawn (Run 34). The switch is the complete argument of check, or the environment variable
SPECTRACER_COMPLETE:
  "off"  (the default) the rule as it always was: what a diagram leaves out is ignored and only counted, under
         "coverage". A result is byte for byte what it was.
  "on"   the classes, modules or states that the tool read in the code are handed to the Lean checker as
         "required"; one that the diagram does not draw is a finding, listed under "not_drawn", and the diagram
         does not conform. The Lean checker decides this too (lean/SpecTracer/Complete.lean: the result is clean
         exactly when the diagram conforms as before and every required element is drawn). Which elements are
         required is worked out here and is not proved: every class of the class facts; every module; the
         states of the state machine. A member of the Enum that could not be read is not a state of the
         machine and is not asked for, and neither is the start marker. A result has two more keys, "not_drawn"
         and "complete". One package drawn across several diagrams is not covered: each diagram is asked to
         hold everything.

Where the facts come from (Run 35; who builds the graph changed in Run 37). The switch is the check_facts argument of
check, or the environment variable SPECTRACER_CHECK_FACTS:
  "direct"  (the default) the check calls the readers itself, as it always did. A result is byte for byte what it was.
  "graph"   the check takes the same facts out of a fact graph (graph.py), which holds each reader's result as that
            reader gave it. The graph is handed in with the graph argument, already built. Since Run 37 this module
            does not import the graph module at all, so it cannot build a graph: with "graph" and no graph handed
            in, check stops with a GraphNotGiven (a GraphError) that names the way round,
            spectracer.graphcheck.check. That function takes the same arguments, builds a graph that fits when none
            is given, and then calls this check with it; under "direct" it is this check. graph_for is there too.
            The report command, the harness and the demo go through it.
            A graph that is handed in must fit, whoever hands it in and through whichever of the two functions: it
            must have been built under the settings this check runs under (the Run 27 switch; for a state diagram the
            safety net and the label rule; the SPECTRACER_* variables the readers obey) and must hold the source of
            class links that is asked for; otherwise the check stops with a GraphDoesNotFit (a GraphError) and says
            what differs. The test (_fits) is written here, once, and reads everything off the graph object itself;
            graphcheck uses the same function. It is not checked that the graph is of this very package beyond the
            folder's name, nor that the files are as they were when it was built: that is the caller's part
            (graph_for and the harness's own test of the files).
            Results are meant to be the same as under "direct", key for key; a result does not say which of the two
            was used. Building a graph reads everything every reader gives, so one check under "graph" with a graph
            built for it does more work than the same check under "direct", and a reader the check would not have
            called (the state reader, for a class diagram) can stop the build.
  Since Run 35 this module is in two parts. The functions that read the code (_check_classes, _check_modules,
  _check_states) only fetch the facts, from the readers or from the graph. The functions that take those facts
  (_class_result, _module_result, _state_result: "facts in, lists out") build the lists for the Lean checker, ask
  it, and write the result; they read no file of the package, and both settings go through them. One thing is
  different in the order of work under "direct", and in nothing else: the call sites and the members of classes
  are now read before the drawn names are bound, where they were read after; the facts are the same.

One writing of the lists (Run 37). Until Run 37 graph.py held a second writing of the lists for the Lean checker (its
cut_class, cut_module and cut_state, used by tests only). Now this module's is the only one, and each "facts in, lists
out" function is in two steps:
  _class_lists, _module_lists, _state_lists    the facts and the diagram in, the lists for the Lean checker out (and,
                                               beside them, what the second step needs of the work done). They ask
                                               nothing of the Lean checker and read no file.
  _class_result, _module_result, _state_result call the first step, ask the Lean checker, and write the result.
The graph's three cut functions import the first step from this module (inside those functions) and return its lists.
So that this is no circle of imports (the tool allows none, not even inside functions: tests/test_self.py), this
module no longer imports graph.py: graph_for moved to graphcheck.py, which imports both; the test that a graph fits
stayed here (_fits) and asks the graph object for what it needs.
No switch: the statements behind the lists are the ones that were there, in the order they were in, so every result is
byte for byte what it was. _state_result still finds the one state machine the diagram names and hands it to
_state_lists; _state_lists takes the start marker as an argument (behaviour.START unless a graph says otherwise)
because a graph names its own. The three small helpers _binder, _unique and _unique_text moved to rules.py, where
graph.py finds them too.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from .extract import extract
from .behaviour import START, _Field, _types_on, state_machines
from . import hiding, plantuml, reader
from .mermaid import ClassDiagram, DiagramError, ModuleDiagram, StateDiagram, parse
from .modules import extract_modules
from .mypy_facts import MypyUnavailable, differences, mypy_facts
# Run 35: the label rule and the two error classes have one home, rules.py, shared with graph.py. The names below are
# those very objects, importable from here as before.
from .rules import AmbiguousName, GraphDoesNotFit, GraphError, GraphNotGiven, SubjectNotFound, _BY_ITS_METHOD, _LABEL_DOUBT, _NARROWED, _NEVER_A_METHOD, _could_be  # noqa: F401
# Run 37: the three small helpers that graph.py also wrote have their one home there too; the old names are those very functions.
from .rules import _binder, _unique, _unique_text  # noqa: F401

_STATE_RULES = ("all", "arrows")
_CHECK_FACTS = ("direct", "graph")
_DEFAULT_CHECKER = Path(__file__).resolve().parents[2] / "lean" / ".lake" / "build" / "bin" / "spectracer-check"


def _checker_path() -> Path:
    path = Path(os.environ.get("SPECTRACER_CHECK", _DEFAULT_CHECKER))
    if not path.exists():
        raise FileNotFoundError(f"Lean checker not found at {path}; build it with 'lake build' in the lean/ directory")
    return path


def _lean(payload: dict) -> dict:
    done = subprocess.run([str(_checker_path())], input=json.dumps(payload), capture_output=True, text=True)
    if done.returncode not in (0, 1):
        raise RuntimeError(f"Lean checker failed: {done.stderr.strip()}")
    return json.loads(done.stdout)


def is_plantuml(diagram_text: str) -> bool:
    """True for a text with a line that starts with '@startuml'."""
    return any(line.strip().startswith("@startuml") for line in diagram_text.splitlines())


def _outcomes(findings: dict, kinds: tuple[str, ...]) -> dict:
    """Counts of drawn arrows by outcome, taken from the lists Lean returned."""
    count = lambda prefix: sum(len(findings[prefix + kind]) for kind in kinds)
    return {"confirmed": count("confirmed"), "not_found": count("hallucinated"), "cannot_confirm": count("cannotConfirm")}


def _because(doubt: dict[str, list[str]], edges: list[list[str]]) -> dict[str, list[str]]:
    """Why each element that starts a "cannot confirm" arrow is uncertain."""
    return {start: doubt[start] for start in sorted({e[0] for e in edges}) if start in doubt}


def _coverage(drawn: list[str], in_code: list[str]) -> dict:
    present = set(in_code)
    return {
        "drawn": len([d for d in set(drawn) if d in present]),
        "total": len(present),
        "not_drawn": sorted(present - set(drawn)),
    }


def check(diagram_text: str, package_dir: str | Path, uses: str | None = None,
          facts: str | None = None, cross_check: bool | None = None, record: str | None = None,
          notations: str | None = None, cannot_confirm: str | None = None,
          state_cannot_confirm: str | None = None, state_safety_net: str | None = None,
          state_types: str | None = None, state_label_doubt: str | None = None, complete: str | None = None,
          check_facts: str | None = None, graph=None) -> dict:
    """uses: "all" (the default) counts a class as using another when it names it in an
    annotation or anywhere in its body; "annotations" goes back to annotations only, the
    rule before 2026-12-22. The environment variable SPECTRACER_USES sets the default.

    facts (class diagrams only): "mypy" (the default since Run 15) reads class links with mypy,
    which must be installed (MypyUnavailable otherwise; there is no fall-back); "ast" reads
    them with our extractor, the default before. The environment variable SPECTRACER_FACTS
    sets the default.
    cross_check (class diagrams only): also list, under "cross_check", the links that only one
    of the two sources has. Needs mypy. SPECTRACER_CROSS_CHECK=1 sets the default.
    record (class diagrams only): "all" (the default) names the source of class links in every
    result, under "facts_source"; "legacy" writes results as they were written before Run 15,
    where a result made with the extractor has no such key (absent meant the extractor). With
    facts="ast" and record="legacy" a result is byte for byte what it was before Run 15.
    The environment variable SPECTRACER_RECORD sets the default.

    notations: "all" (the default since Run 16) also accepts PlantUML, recognised by a line that
    starts with '@startuml'; "mermaid" reads every text as Mermaid, as before Run 16 (a PlantUML
    text is then refused by the Mermaid parser). SPECTRACER_NOTATIONS sets the default.

    cannot_confirm (class diagrams only): "fine" (the default since Run 17): a false "uses" arrow A
    to B is "cannot confirm" only if a doubt in A could hide a link to B; "coarse": any doubt in A
    does, as before Run 17. SPECTRACER_CANNOT_CONFIRM sets the default. The result names the rule
    under "cannot_confirm_rule" (left out for "coarse" under record="legacy").

    state_cannot_confirm (state diagrams only): "all" (the default since Run 21): a drawn state that is
    an unread member of the Enum, and a method label that an unknown entry of the state machine could
    explain, are "cannot confirm"; "arrows": only transitions can be, as before Run 21.
    SPECTRACER_STATE_CANNOT_CONFIRM sets the default. See the module notes for the exact rule.

    state_safety_net (state diagrams only): "on" (the default since Run 25): a transition, start arrow
    or label that rests only on a state change the tool cannot vouch for is "cannot confirm", never
    "confirmed"; "off": as before Run 25. SPECTRACER_STATE_SAFETY_NET sets the default. See the module
    notes here and in behaviour.py.

    state_types (every kind of diagram, despite the name): "on" (the default since Run 27): the package is read
    by the Run 27 route (see the module notes); "off": as before Run 27. SPECTRACER_STATE_TYPES sets the default.

    state_label_doubt (state diagrams only): "narrow" (the default since Run 30): an outside write or a subclass
    write whose written state the tool can read makes uncertain only the labels it could be behind; "any": it
    makes every label uncertain, as before Run 30. SPECTRACER_STATE_LABEL_DOUBT sets the default. See the module
    notes for the exact rule.

    complete (every kind of diagram): "off" (the default): what the diagram leaves out is only counted; "on" (Run 34):
    a class, module or state read in the code and not drawn is a finding and the diagram does not conform.
    SPECTRACER_COMPLETE sets the default. See the module notes.

    check_facts (every kind of diagram; Run 35): "direct" (the default): the check calls the readers itself, as always;
    "graph": it takes the same facts from a fact graph (graph.py). SPECTRACER_CHECK_FACTS sets the default. Any other
    value is a ValueError.
    graph: a fact graph already built for this package (spectracer.graphcheck.graph_for gives one that fits), so that
    one build serves many checks. Giving one asks for check_facts="graph" when neither the argument nor the variable
    says anything; with check_facts "direct" it is a ValueError. A graph that does not fit this check is refused with
    GraphDoesNotFit. With "graph" and no graph, this function raises GraphNotGiven: spectracer.graphcheck.check, with
    the same arguments, builds the graph (Run 37; see the module notes)."""
    check_facts = facts_mode(check_facts, graph)
    state_types = reader.types_mode(state_types)
    complete = complete or os.environ.get("SPECTRACER_COMPLETE") or "off"
    if complete not in ("off", "on"):
        raise ValueError(f"complete must be 'off' or 'on', not {complete!r}")
    notations = notations or os.environ.get("SPECTRACER_NOTATIONS", "all")
    if notations not in ("all", "mermaid"):
        raise ValueError(f"notations must be 'all' or 'mermaid', not {notations!r}")
    if notations == "all" and is_plantuml(diagram_text):
        # the parser is used directly, so every line number is a line of the PlantUML text
        diagram = plantuml.parse(diagram_text)
        result = _check(diagram, package_dir, uses, facts, cross_check, record, "plantuml", cannot_confirm, state_cannot_confirm,
                        state_safety_net, state_types, state_label_doubt, complete, check_facts, graph)
        result["notation"] = "plantuml"
        result["ignored"] = plantuml.ignored_counts(diagram_text)
        return result
    return _check(parse(diagram_text), package_dir, uses, facts, cross_check, record, "mermaid", cannot_confirm, state_cannot_confirm,
                  state_safety_net, state_types, state_label_doubt, complete, check_facts, graph)


def facts_mode(check_facts: str | None = None, graph=None) -> str:
    """The setting of the Run 35 switch: the argument, else SPECTRACER_CHECK_FACTS, else "graph" when a graph is
    given and "direct" when none is."""
    chosen = check_facts or os.environ.get("SPECTRACER_CHECK_FACTS") or ("graph" if graph is not None else "direct")
    if chosen not in _CHECK_FACTS:
        raise ValueError(f"check_facts must be 'direct' or 'graph', not {chosen!r}")
    if chosen == "direct" and graph is not None:
        raise ValueError("a graph was given, but check_facts is 'direct': leave the graph out, or ask for check_facts='graph'")
    return chosen


def _class_settings(uses: str | None, facts: str | None, cross_check: bool | None, record: str | None, rule: str | None) -> tuple:
    """The switches of a class-diagram check as they resolve: (uses, facts, cross_check, record, cannot_confirm, and
    the source of class links as the caller or the environment chose it, None when neither did)."""
    uses = uses or os.environ.get("SPECTRACER_USES", "all")
    if uses not in ("all", "annotations"):
        raise ValueError(f"uses must be 'all' or 'annotations', not {uses!r}")
    chosen = facts or os.environ.get("SPECTRACER_FACTS")
    facts = chosen or "mypy"
    if facts not in ("ast", "mypy"):
        raise ValueError(f"facts must be 'ast' or 'mypy', not {facts!r}")
    if cross_check is None:
        cross_check = os.environ.get("SPECTRACER_CROSS_CHECK", "") == "1"
    record = record or os.environ.get("SPECTRACER_RECORD", "all")
    if record not in ("all", "legacy"):
        raise ValueError(f"record must be 'all' or 'legacy', not {record!r}")
    rule = rule or os.environ.get("SPECTRACER_CANNOT_CONFIRM", "fine")
    if rule not in ("fine", "coarse"):
        raise ValueError(f"cannot_confirm must be 'fine' or 'coarse', not {rule!r}")
    return uses, facts, cross_check, record, rule, chosen


def _state_settings(rule: str | None, net: str | None) -> tuple:
    """The first two switches of a state-diagram check as they resolve: (state_cannot_confirm, state_safety_net)."""
    rule = rule or os.environ.get("SPECTRACER_STATE_CANNOT_CONFIRM") or "all"
    if rule not in _STATE_RULES:
        raise ValueError(f"state_cannot_confirm must be one of {_STATE_RULES}, not {rule!r}")
    net = net or os.environ.get("SPECTRACER_STATE_SAFETY_NET") or "on"
    if net not in ("on", "off"):
        raise ValueError(f"state_safety_net must be 'on' or 'off', not {net!r}")
    return rule, net


def _label_setting(rule: str, label_doubt: str | None) -> str:
    """state_label_doubt as the state reader is asked: "any" under the rule "arrows", where no label can be uncertain."""
    label_doubt = label_doubt or os.environ.get("SPECTRACER_STATE_LABEL_DOUBT") or "narrow"
    if label_doubt not in _LABEL_DOUBT:
        raise ValueError(f"state_label_doubt must be one of {_LABEL_DOUBT}, not {label_doubt!r}")
    if rule != "all":           # labels are never uncertain under "arrows": nothing to narrow, and the result stays as it was
        label_doubt = "any"
    return label_doubt


def _given(graph, kind: str, package_dir: str | Path, types: str, mypy: bool = False, net: str | None = None, label_doubt: str | None = None):
    """Run 37: the graph a check under check_facts="graph" takes its facts from: the one handed in, after checking that
    it fits this check (_fits; GraphDoesNotFit when it does not). This module does not import the graph module, so it
    cannot build a graph: with no graph handed in the check stops here with a GraphNotGiven. The error carries what a
    fitting graph must be built under ("needs": the kind of diagram, the Run 27 switch, whether mypy's class links are
    needed, and for a state diagram the safety net and the label rule, all as this check resolved them), which is how
    graphcheck learns it. Both errors are raised at the very place where the graph was built or tested before Run 37,
    so every refusal that came earlier still comes first."""
    if graph is None:
        raise GraphNotGiven('check_facts is "graph", and no graph was given. spectracer.check does not build fact graphs: '
                            "call spectracer.graphcheck.check with the same arguments (or run python -m spectracer.graphcheck), "
                            "or hand in a graph built with spectracer.graphcheck.graph_for.",
                            {"kind": kind, "types": types, "mypy": mypy, "net": net, "label_doubt": label_doubt})
    return _fits(graph, package_dir, types, mypy, net, label_doubt)


def _fits(graph, package_dir: str | Path, types: str, mypy: bool = False, net: str | None = None, label_doubt: str | None = None):
    """The test that a fact graph handed in fits a check: it gives the graph back, or raises GraphDoesNotFit and says
    what differs. This is the one writing of the test (the statements of Run 35's _fitting); the check itself calls it
    for every graph it is handed, and graphcheck calls it too. The graph must be of a package of this folder's name,
    built under this check's settings (the Run 27 switch; for a state diagram the safety net and the label rule),
    under the SPECTRACER_* variables as they are set now, and hold the source of class links the check needs (mypy:
    the check needs mypy's class links). All of it is read off the graph itself: its root, its settings, and
    environment_now(), which gives the variables as they are now in the form the graph kept them in at build; the
    graph module is not imported. Not tested, and the caller's part: that the files are as they were at build."""
    wrong = []
    name = Path(package_dir).resolve().name
    if graph.root != name:
        wrong.append(f"it is of the package {graph.root!r}, not {name!r}")
    wanted = {"types": types, **({} if net is None else {"safety_net": net}), **({} if label_doubt is None else {"label_doubt": label_doubt})}
    for key, value in wanted.items():
        if graph.settings.get(key) != value:
            wrong.append(f"it was built with {key} {graph.settings.get(key)!r}, and this check runs with {value!r}")
    now = graph.environment_now()
    if graph.settings.get("environment") != now:
        wrong.append(f"it was built with the environment {graph.settings.get('environment')!r}, and this check runs with {now!r}")
    for source in ("ast", "mypy") if mypy else ("ast",):
        if source not in graph.settings.get("sources", []):
            wrong.append(f"it was built without the class links of {source!r}")
    if wrong:
        raise GraphDoesNotFit("the graph given does not fit this check: " + "; ".join(wrong) + ". Build one with spectracer.graphcheck.graph_for.")
    return graph


def _asked(payload: dict, required: list[str], complete: str) -> dict:
    """Run 34: under complete="on" the elements read in the code go to the Lean checker as "required"; under "off" the
    payload is what it always was."""
    return {**payload, "required": _unique_text(required)} if complete == "on" else payload


def _completeness(result: dict, findings: dict, complete: str) -> dict:
    """Run 34: under complete="on", what the Lean checker listed as required and not drawn. No key under "off"."""
    if complete == "on":
        result["not_drawn"] = findings["notDrawn"]
        result["complete"] = {"rule": "on", "decided_by": "lean", "required_worked_out_by": "unproved Python (spectracer.check)"}
    return result


def _check(diagram, package_dir: str | Path, uses: str | None, facts: str | None, cross_check: bool | None,
           record: str | None, notation: str, rule: str | None, state_rule: str | None = None,
           state_net: str | None = None, types: str = "off", label_doubt: str | None = None, complete: str = "off",
           check_facts: str = "direct", graph=None) -> dict:
    if isinstance(diagram, ModuleDiagram):
        return _check_modules(diagram, package_dir, types, complete, check_facts, graph)
    if isinstance(diagram, StateDiagram):
        return _check_states(diagram, package_dir, notation, state_rule, state_net, types, label_doubt, complete, check_facts, graph)
    uses, facts, cross_check, record, rule, chosen = _class_settings(uses, facts, cross_check, record, rule)
    try:
        return _check_classes(diagram, package_dir, uses, facts, cross_check, record, notation, rule, types, complete, check_facts, graph)
    except GraphNotGiven as need:           # Run 37: for graphcheck, should mypy turn out to be missing when it builds the graph
        need.needs["class_links"] = (facts, chosen)
        raise
    except MypyUnavailable as error:        # never a silent fall-back: say why mypy was needed, and both ways out
        raise _mypy_needed(error, facts, chosen) from error


def _mypy_needed(error: MypyUnavailable, facts: str, chosen: str | None) -> MypyUnavailable:
    """The error for a class-diagram check that needs mypy where mypy cannot be used: why it was needed, and both ways
    out. facts, chosen: the source of class links as resolved, and as the caller or the environment chose it."""
    if facts == "mypy":
        why = "" if chosen else "mypy is the default source of class links for a class diagram. "
        out = ('Or read class links with Spec Tracer\'s own extractor instead: set SPECTRACER_FACTS=ast, '
               'or pass facts="ast" to check().')
    else:
        why, out = "The cross-check compares the extractor with mypy. ", "Or leave the cross-check out."
    return MypyUnavailable(f"{why}{error} {out}")


def _check_classes(diagram: ClassDiagram, package_dir: str | Path, uses: str = "all",
                   source: str = "ast", cross_check: bool = False, record: str = "all", notation: str = "mermaid",
                   rule: str = "coarse", types: str = "off", complete: str = "off", check_facts: str = "direct", graph=None) -> dict:
    """The part that fetches the facts for a class diagram: from the readers ("direct") or from a fact graph ("graph").
    mods (call sites, always read by our own code) is fetched only under uses="all", and members (the names each class
    defines) only under the rule "fine", as before."""
    needs_mypy = source == "mypy" or cross_check
    if check_facts == "graph":
        graph = _given(graph, "class", package_dir, types, mypy=needs_mypy)
        own = graph.class_facts("ast")
        from_mypy = graph.class_facts("mypy") if needs_mypy else None
        mods = graph.module_facts() if uses != "annotations" else None
        members = graph.members() if rule == "fine" else None
    else:
        own = extract(package_dir, types)
        from_mypy = mypy_facts(package_dir, types=types) if needs_mypy else None
        mods = extract_modules(package_dir, own, types) if uses != "annotations" else None      # call sites are always read by our own code
        members = hiding.members(package_dir, types) if rule == "fine" else None
    return _class_result(diagram, own, from_mypy, mods, members, uses, source, cross_check, record, notation, rule, complete)


def _class_lists(diagram: ClassDiagram, facts: dict, mods: dict | None, members: dict | None, uses: str = "all",
                 notation: str = "mermaid", rule: str = "coarse") -> tuple:
    """Run 37: the lists for the Lean checker for a class diagram, and nothing else: the Lean checker is not asked.
    This is the one writing of these lists; _class_result and the graph's cut_class both get them here.
    facts: the class links of the source in use (changed here as before: under uses="annotations" its "uses" list is
    cut down to annotations); mods, members: as for _class_result. Returns (the lists, the doubts by kind of link
    and class, the split of the finer rule or None under "coarse")."""
    # Where a link from a class could be hiding, by kind of link: class -> the places.
    doubt: dict[str, dict[str, list[str]]] = {"inherits": {}, "uses": {}}
    # The same doubts about "uses" links, each with the kind of link it could hide (the finer rule, Run 17).
    hide: dict[str, list[dict]] = {}
    for u in facts["unknown"]:
        if uses == "annotations" and u.get("via") == "reference":
            continue            # (mypy facts only) something unknown in code cannot hide an annotation
        said = f'{u.get("why", "unresolved name")} {u["text"]!r} ({u["file"]}:{u["line"]})'
        doubt[u["kind"]].setdefault(u["from"], []).append(said)
        if u["kind"] == "uses":
            hide.setdefault(u["from"], []).append({"doubt": said, **hiding.kind_of(u)})
    if uses == "annotations":
        facts["uses"] = [e for e in facts["uses"] if e["via"] == "annotation"]
    else:       # a call cannot hide an annotation, so call sites count only under the "all" rule
        owner = {f["id"]: f["class"] for f in mods["functions"]}
        for call in mods["unresolved_calls"]:
            if owner.get(call["from"]):
                said = f'unresolved call {call["text"]!r} ({call["file"]}:{call["line"]})'
                doubt["uses"].setdefault(owner[call["from"]], []).append(said)
                hide.setdefault(owner[call["from"]], []).append({"doubt": said, **{k: call[k] for k in ("hide", "member") if k in call}})
    bind = _binder("class", [c["id"] for c in facts["classes"]], notation)
    bound = {name: bind(diagram.full_names.get(name, name)) for name in diagram.classes}
    drawn_uses = _unique([bound[a], bound[b]] for a, b in diagram.uses)
    payload = {
        "diagram": {
            "classes": [bound[c] for c in diagram.classes],
            "inherits": _unique([bound[a], bound[b]] for a, b in diagram.inherits),
            "uses": drawn_uses,
        },
        "code": {
            "classes": [c["id"] for c in facts["classes"]],
            "inherits": [[e["from"], e["to"]] for e in facts["inherits"] if e["internal"]],
            # a link to the class's own ancestor is optional: it counts only if the diagram draws it
            "uses": [[e["from"], e["to"]] for e in facts["uses"]
                     if not e.get("redundant") or [e["from"], e["to"]] in drawn_uses],
        },
        "uncertain": {kind: sorted(doubt[kind]) for kind in ("inherits", "uses")},
    }
    split = None
    if rule == "fine":          # under "coarse" the input to Lean is what it was before Run 17
        split = hiding.Split(hide, payload["code"]["classes"], [tuple(e) for e in payload["code"]["inherits"]], members)
        payload["uncertain"]["uses"] = split.anything
        payload["uncertain"]["usesPairs"] = split.pairs
    return payload, doubt, split


def _class_result(diagram: ClassDiagram, own: dict, from_mypy: dict | None, mods: dict | None, members: dict | None,
                  uses: str = "all", source: str = "ast", cross_check: bool = False, record: str = "all",
                  notation: str = "mermaid", rule: str = "coarse", complete: str = "off") -> dict:
    """Facts in, lists out, for a class diagram: no file of the package is read here. own: the class links our own
    extractor gave; from_mypy: those mypy gave (None when not asked for); mods: the result of the modules reader (None
    under uses="annotations"); members: class id -> the names it defines (None under the rule "coarse")."""
    facts = own if source == "ast" else from_mypy
    compared = differences(own, from_mypy) if cross_check else None
    payload, doubt, split = _class_lists(diagram, facts, mods, members, uses, notation, rule)
    findings = _lean(_asked(payload, payload["code"]["classes"], complete))
    unsure = findings["cannotConfirmUses"]
    why_uses = None if split is None else [{"edge": e, "because": split.reasons(*e)} for e in unsure]
    because_uses = _because(doubt["uses"], unsure) if split is None else {
        start: _unique_text(r["doubt"] for w in why_uses if w["edge"][0] == start for r in w["because"])
        for start in sorted({e[0] for e in unsure})}

    drawn = set(payload["diagram"]["classes"])
    where = {(e["from"], e["to"]): f'{e["file"]}:{e["line"]}' for e in facts["inherits"] + facts["uses"]}
    result = {
        "kind": "class",
        "uses_rule": uses,
        "conforms": findings["conforms"],
        "decided_by": "lean",
        "hallucinations": {
            "classes": findings["hallucinatedClasses"],
            "inherits": findings["hallucinatedInherits"],
            "uses": findings["hallucinatedUses"],
        },
        # No matching fact, but the link could be hiding. Unverified: neither an error nor checked.
        "cannot_confirm": {"inherits": findings["cannotConfirmInherits"], "uses": findings["cannotConfirmUses"]},
        "cannot_confirm_because": {"inherits": _because(doubt["inherits"], findings["cannotConfirmInherits"]),
                                   "uses": because_uses},
        "outcomes": _outcomes(findings, ("Inherits", "Uses")),
        "omissions": {
            "inherits": [{"edge": e, "at": where.get(tuple(e))} for e in findings["omittedInherits"]],
            "uses": [{"edge": e, "at": where.get(tuple(e))} for e in findings["omittedUses"]],
        },
        # Names the extractor could not resolve on a drawn class: an omission may hide here.
        "unknown": [{k: v for k, v in u.items() if k not in ("hide", "member")} for u in facts["unknown"] if u["from"] in drawn],
        "unchecked_labels": diagram.unchecked_labels,
        "coverage": _coverage(payload["diagram"]["classes"], payload["code"]["classes"]),
    }
    if source != "ast":
        result["facts_source"] = {**facts["source"], **facts["notes"]}
    elif record != "legacy":    # under "legacy", absent means our extractor, as before Run 15
        result["facts_source"] = {"tool": "spectracer.extract"}
    if rule != "coarse" or record != "legacy":      # under "legacy", absent means the coarse rule, as before Run 17
        result["cannot_confirm_rule"] = rule
    if why_uses is not None:
        # Each "cannot confirm" uses arrow with the doubts that could hide it. Worked out by hiding.py: unproved Python.
        result["cannot_confirm_why"] = {"uses": why_uses, "worked_out_by": "unproved Python (spectracer.hiding)"}
    if compared is not None:
        result["cross_check"] = compared
    if own.get("skipped_files"):        # Run 27: files nobody could read; never present with the switch off
        result["skipped_files"] = own["skipped_files"]
    return _completeness(result, findings, complete)


def _check_modules(diagram: ModuleDiagram, package_dir: str | Path, types: str = "off", complete: str = "off",
                   check_facts: str = "direct", graph=None) -> dict:
    """The part that fetches the facts for a module diagram: from the modules reader or from a fact graph."""
    if check_facts == "graph":
        facts = _given(graph, "module", package_dir, types).module_facts()
    else:
        facts = extract_modules(package_dir, types=types)
    return _module_result(diagram, facts, complete)


def _module_lists(diagram: ModuleDiagram, facts: dict) -> tuple:
    """Run 37: the lists for the Lean checker for a module diagram, and nothing else: the Lean checker is not asked.
    The one writing of these lists; _module_result and the graph's cut_module both get them here.
    Returns (the lists, module -> why its imports are uncertain)."""
    ids = [m["id"] for m in facts["modules"]]
    bind = _binder("module", ids)
    bound = {n: bind(diagram.full_names.get(n, n)) for n in diagram.nodes}
    doubt: dict[str, list[str]] = {}
    for d in facts["dynamic_imports"]:
        doubt.setdefault(d["from"], []).append(f'dynamic import {d["text"]!r} ({d["file"]}:{d["line"]})')
    payload = {
        "diagram": {"classes": [bound[n] for n in diagram.nodes], "inherits": [], "uses": _unique([bound[a], bound[b]] for a, b in diagram.imports)},
        "code": {"classes": ids, "inherits": [], "uses": [[e["from"], e["to"]] for e in facts["imports"]]},
        "uncertain": {"inherits": [], "uses": sorted(doubt)},
    }
    return payload, doubt


def _module_result(diagram: ModuleDiagram, facts: dict, complete: str = "off") -> dict:
    """Facts in, lists out, for a module diagram: no file of the package is read here. facts: the modules reader's result."""
    payload, doubt = _module_lists(diagram, facts)
    ids = payload["code"]["classes"]
    findings = _lean(_asked(payload, ids, complete))
    where = {(e["from"], e["to"]): f'{e["file"]}:{e["line"]}' for e in facts["imports"]}
    return _completeness({
        **({"skipped_files": facts["skipped_files"]} if facts.get("skipped_files") else {}),      # Run 27
        "kind": "module",
        "conforms": findings["conforms"],
        "decided_by": "lean",
        "hallucinations": {"modules": findings["hallucinatedClasses"], "imports": findings["hallucinatedUses"]},
        "cannot_confirm": {"imports": findings["cannotConfirmUses"]},
        "cannot_confirm_because": {"imports": _because(doubt, findings["cannotConfirmUses"])},
        "outcomes": _outcomes(findings, ("Uses",)),
        "omissions": {"imports": [{"edge": e, "at": where.get(tuple(e))} for e in findings["omittedUses"]]},
        "unknown": [],
        "unchecked_labels": diagram.unchecked_labels,
        "coverage": _coverage(payload["diagram"]["classes"], ids),
    }, findings, complete)


def _check_states(diagram: StateDiagram, package_dir: str | Path, notation: str = "mermaid", rule: str | None = None,
                  net: str | None = None, types: str = "off", label_doubt: str | None = None, complete: str = "off",
                  check_facts: str = "direct", graph=None) -> dict:
    """The part that fetches the facts for a state diagram: the state machines of the package, from the state reader
    or from a fact graph; and, where the Run 27 route is in use, the files nobody could read."""
    rule, net = _state_settings(rule, net)
    if not diagram.subject or "." not in diagram.subject:
        raise SubjectNotFound("a state diagram must name its subject in a title line, as 'title Class.field'" if notation == "plantuml" else
                              "a state diagram must name its subject in a title block, as 'title: Class.field'")
    label_doubt = _label_setting(rule, label_doubt)
    if check_facts == "graph":
        graph = _given(graph, "state", package_dir, types, net=net, label_doubt=label_doubt)
        found = [_two_names(m) for m in graph.machines()]
        skipped = graph.skipped_files
    else:
        found = state_machines(package_dir, safety_net=net, types=types, label_doubt=label_doubt)
        skipped = lambda: reader.skipped_files(package_dir)
    return _state_result(diagram, found, _types_on(types), skipped, rule, net, label_doubt, complete)


def _two_names(machine: dict) -> dict:
    """A state machine out of the graph, with the name of a field behind a property as the state reader gives it: one
    that also compares equal to the field's other name (behaviour._Field, Run 20), so that the field is found under
    either name. The graph keeps the name as plain text; the two names are in the machine's "property" entry."""
    names = machine.get("property")
    if names and not isinstance(machine["field"], _Field):
        other = [names[k] for k in ("property", "attribute") if names[k] != machine["field"]]
        if len(other) == 1:
            machine = {**machine, "field": _Field(machine["field"], other[0])}
    return machine


def _arrow(a: str, b: str) -> str:
    return f"{a} --> {b}"


def _state_link(s: str) -> list[str]:
    """Run 21: a drawn or real state as a link of the "inherits" channel (see the module notes)."""
    return [f"state\n{json.dumps(s)}", "state\n"]


def _label_link(a: str, b: str, m: str) -> list[str]:
    """Run 21: a method label as a link of the "inherits" channel (see the module notes)."""
    return [f"label\n{json.dumps([a, b, m])}", f"method\n{json.dumps(m)}"]


def _state_lists(diagram: StateDiagram, machine: dict, rule: str = "all", label_doubt: str = "narrow", start: str = START) -> tuple:
    """Run 37: the lists for the Lean checker for a state diagram, and nothing else: the Lean checker is not asked.
    The one writing of these lists; _state_result and the graph's cut_state both get them here.
    machine: the one state machine the diagram is about, already found. start: the start marker (a graph hands in its
    own). Returns (the lists; the diagram as it was read, with every drawn second name of a state replaced by the
    state; those second names; the reasons for doubt, one per "unknown" entry; the unvouched transitions as
    (from, to, method); and, under the rule "all", the drawn labels with their links and the unknown entries that
    could be behind each, None for both under "arrows")."""
    other_names = {drawn: state for drawn, state in machine.get("aliases", {}).items()
                   if drawn in diagram.states + [name for l in diagram.method_labels for name in (l["from"], l["to"])]}
    if other_names:                     # Run 27: a drawn second name of an Enum member is read as the state it names
        same = lambda name: other_names.get(name, name)
        diagram = StateDiagram(subject=diagram.subject, states=_unique_text(same(s) for s in diagram.states),
                               initial=_unique_text(same(s) for s in diagram.initial),
                               transitions=[tuple(t) for t in _unique([same(a), same(b)] for a, b in diagram.transitions)],
                               method_labels=[dict(l, **{"from": same(l["from"]), "to": same(l["to"])}) for l in diagram.method_labels],
                               unchecked_labels=diagram.unchecked_labels)
    arrow = _arrow
    drawn_start = [start] if diagram.initial else []
    doubt = [f'{u["kind"]} {u["text"]!r} ({u["file"]}:{u["line"]})' for u in machine["unknown"]]
    payload = {
        "diagram": {
            "classes": diagram.states + drawn_start,
            "uses": [list(t) for t in diagram.transitions] + [[start, s] for s in diagram.initial],
            "inherits": [[arrow(l["from"], l["to"]), l["label"]] for l in diagram.method_labels],
        },
        "code": {
            "classes": machine["states"] + [start],
            "uses": sorted({(t["from"], t["to"]) for t in machine["transitions"]}) + [(start, s) for s in machine["initial"]],
            "inherits": [[arrow(t["from"], t["to"]), t["method"]] for t in machine["transitions"]],
        },
        "uncertain": {"inherits": [], "uses": machine["states"] + [start] if doubt else []},
    }
    # Run 25: the transitions the code analysis could not vouch for (none with the safety net off) are not facts for Lean.
    facts = machine["transitions"]
    shaky = {(u["from"], u["to"], u["method"]) for u in machine.get("unvouched", [])}
    if shaky:
        if not doubt:
            raise RuntimeError("the state machine lists unvouched transitions with no unknown entry to explain them")
        facts = [t for t in facts if (t["from"], t["to"], t["method"]) not in shaky]
        drawn_pairs = {tuple(t) for t in diagram.transitions} | {(start, s) for s in diagram.initial}
        sure_pairs = {(t["from"], t["to"]) for t in facts} | {(start, s) for s in machine["initial"] if (start, s, "__init__") not in shaky}
        # a pair with no sure transition behind it is withheld when it is drawn (so it cannot be confirmed), and kept
        # when it is not drawn (so it is still reported as an omission, as before: the code may make it)
        held_back = drawn_pairs - sure_pairs
        payload["code"]["uses"] = [e for e in payload["code"]["uses"] if tuple(e) not in held_back]
        payload["code"]["inherits"] = [[arrow(t["from"], t["to"]), t["method"]] for t in facts]
    payload["code"]["uses"] = [list(e) for e in payload["code"]["uses"]]
    drawn_labels = could = None
    if rule == "all":           # Run 21: labels and states can be "cannot confirm"; Lean decides from these lists
        drawn_names = diagram.states + [l[key] for l in diagram.method_labels for key in ("from", "to", "label")]
        if any("\n" in name for name in drawn_names):
            raise ValueError("a state or method name in a diagram cannot hold a line break")
        unread = [name for name in machine.get("unread_members", []) if name not in machine["states"]]
        possible = machine["states"] + [start] + unread             # states that exist or may exist
        state_link, label_link = _state_link, _label_link
        drawn_labels = [(label_link(l["from"], l["to"], l["label"]), l) for l in diagram.method_labels]
        own = machine.get("own_writes") if label_doubt == "narrow" else None      # Run 30; None: every entry is read as before
        could = [_could_be(l["label"], machine["unknown"], l["to"], own) for _, l in drawn_labels]
        payload["diagram"]["inherits"] = [link for link, _ in drawn_labels] + [state_link(s) for s in diagram.states]
        payload["code"]["inherits"] = ([label_link(t["from"], t["to"], t["method"]) for t in facts]
                                       + [state_link(s) for s in machine["states"]])
        payload["code"]["classes"] = _unique_text(
            possible + [state_link(s)[0] for s in machine["states"] + unread] + ["state\n"]
            + [link[1] for link, _ in drawn_labels]
            + [link[0] for link, l in drawn_labels if l["from"] in possible and l["to"] in possible])
        payload["uncertain"] = {
            "inherits": _unique_text([state_link(s)[0] for s in unread] + [link[0] for (link, _), why in zip(drawn_labels, could) if why]),
            "uses": possible if doubt or unread else []}
    return payload, diagram, other_names, doubt, shaky, drawn_labels, could


def _state_result(diagram: StateDiagram, found: list[dict], typed: bool, skipped, rule: str = "all", net: str = "on",
                  label_doubt: str = "narrow", complete: str = "off") -> dict:
    """Facts in, lists out, for a state diagram: no file of the package is read here. found: the state machines of the
    package, as the state reader gives them under this safety net and label rule; typed: the Run 27 route is in use
    (the switch says "on" and mypy can be used, as in behaviour.py); skipped: a function that gives the files nobody
    could read. It is called only when typed, once, after the Lean checker has answered, which is when "direct" has
    always listed those files; under "graph" it reads the graph. rule, net, label_doubt: as resolved by the caller.

    States stand in for classes, transitions for "uses" links, and the start marker is
    one more state. A one-word label is sent as a link from the transition to the method.
    When the state machine has any "unknown" entry, every state (and the start marker) is
    uncertain for transitions. Under rule "arrows" a label is never uncertain: a label with no fact
    is an error, and so is every drawn state that is not a state of the code. Under "all" (Run 21) a
    label and a state can be "cannot confirm" as well; see the module notes."""
    class_name, _, field = diagram.subject.rpartition(".")
    machines = [m for m in found
                if m["field"] == field and (m["class"] == class_name or m["class"].split(".")[-1] == class_name)]
    if len(machines) != 1:
        raise SubjectNotFound(f"{len(machines)} state fields in the code match {diagram.subject!r}")
    machine = machines[0]
    payload, diagram, other_names, doubt, shaky, drawn_labels, could = _state_lists(diagram, machine, rule, label_doubt)
    findings = _lean(_asked(payload, machine["states"], complete))
    arrow, state_link = _arrow, _state_link
    said = {id(u): d for u, d in zip(machine["unknown"], doubt)}
    wrong_labels = None
    if rule == "all":
        label_of = {tuple(link): [arrow(l["from"], l["to"]), l["label"]] for link, l in drawn_labels}
        state_of = {tuple(state_link(s)): s for s in diagram.states}
        pick = lambda edges, table: [table[tuple(e)] for e in edges if tuple(e) in table]
        wrong_labels = pick(findings["hallucinatedInherits"], label_of)
        unsure_labels = pick(findings["cannotConfirmInherits"], label_of)
        unsure_states = pick(findings["cannotConfirmInherits"], state_of)
        if set(pick(findings["hallucinatedInherits"], state_of)) != set(findings["hallucinatedClasses"]):
            raise RuntimeError("the Lean checker reported the drawn states that are not in the code in two ways that disagree")
    made_by: dict[tuple, list] = {}
    for t in machine["transitions"]:
        made_by.setdefault((t["from"], t["to"]), []).append(t)
    omitted = []
    for edge in findings["omittedUses"]:
        makers = made_by.get(tuple(edge), [])
        omitted.append({"edge": edge, "at": f'{makers[0]["file"]}:{makers[0]["line"]}' if makers else f'{machine["file"]}:{machine["line"]}',
                        "by": sorted({t["method"] for t in makers}) or ["__init__"]})
        if shaky and all((edge[0], edge[1], m) in shaky for m in omitted[-1]["by"]):
            omitted[-1]["unvouched"] = True      # Run 25: the code may make it, but only on a path the tool cannot vouch for
    result = {
        "kind": "state",
        "subject": {"class": machine["class"], "field": machine["field"], "enum": machine["enum"]},
        "conforms": findings["conforms"],
        "decided_by": "lean",
        "hallucinations": {
            "states": findings["hallucinatedClasses"],
            "transitions": findings["hallucinatedUses"],
            "labels": findings["hallucinatedInherits"] if wrong_labels is None else wrong_labels,
        },
        "cannot_confirm": {"transitions": findings["cannotConfirmUses"]},
        "cannot_confirm_because": {"transitions": {e[0]: doubt for e in findings["cannotConfirmUses"]}},
        "outcomes": _outcomes(findings, ("Uses",)),     # arrows only; labels are not counted here
        "omissions": {"transitions": omitted},
        "unknown": [{"from": machine["class"], **u} for u in machine["unknown"]],
        "unchecked_labels": diagram.unchecked_labels,
        "coverage": _coverage(diagram.states, machine["states"]),
        "code_transitions": machine["transitions"],
    }
    if rule == "all":
        why = [{"label": label_of[tuple(link)], "because": [said[id(u)] for u in entries]}
               for (link, _), entries in zip(drawn_labels, could) if label_of[tuple(link)] in unsure_labels]
        result["cannot_confirm"]["labels"] = unsure_labels
        result["cannot_confirm_because"]["labels"] = {
            drawn: _unique_text(d for w in why if w["label"][0] == drawn for d in w["because"]) for drawn in _unique_text(w["label"][0] for w in why)}
        # A drawn state that is an unread member of the Enum: unverified, neither an error nor checked.
        result["cannot_confirm_states"] = unsure_states
        result["cannot_confirm_states_because"] = {s: [said[id(u)] for u in machine["unknown"] if u["kind"] == "enum-member"]
                                                   for s in _unique_text(unsure_states)}
        result["label_outcomes"] = {"confirmed": len(pick(findings["confirmedInherits"], label_of)),
                                    "not_found": len(wrong_labels), "cannot_confirm": len(unsure_labels)}
        # Each "cannot confirm" label with the unknown entries that could be it. Worked out in this module: unproved Python.
        result["cannot_confirm_why"] = {"labels": why, "worked_out_by": "unproved Python (spectracer.check)"}
        result["state_cannot_confirm_rule"] = rule
    if typed:                   # Run 27; with "off", or without mypy, a result has none of these keys
        result["state_types"] = {"rule": "on", "receivers_read_by": "mypy (unproved)", "outside_writes_set_aside": machine.get("set_aside", [])}
        if other_names:
            result["state_aliases"] = other_names
        unread_files = skipped()
        if unread_files:
            result["skipped_files"] = unread_files
    if label_doubt == "narrow" and rule == "all":       # Run 30; with "any" a result has no such key
        result["state_label_doubt"] = {"rule": label_doubt, "in_use": "own_writes" in machine,
                                       "worked_out_by": "unproved Python (spectracer.check, spectracer.behaviour)"}
    if net == "on":             # Run 25; with "off" a result has none of these keys
        # the rule, and what the code analysis listed as resting on logic it does not follow: no drawn arrow or label was
        # confirmed on the strength of these
        result["state_safety_net"] = {"rule": net, "unvouched": machine.get("unvouched", [])}
    return _completeness(result, findings, complete)


def main(argv: list[str] | None = None, run=None, command: str = "spectracer.check") -> int:
    """The check command. run, command (Run 37): the function that checks and the name in the usage line; graphcheck's
    command hands in its own. With SPECTRACER_CHECK_FACTS=graph this module's own command cannot build the graph: it
    prints the GraphNotGiven message, which names spectracer.graphcheck, and returns 2."""
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2:
        print(f"usage: python -m {command} <diagram.mmd or diagram.puml> <package-directory>", file=sys.stderr)
        return 2
    try:
        result = (run or check)(Path(argv[0]).read_text(encoding="utf-8"), argv[1])
    except (DiagramError, AmbiguousName, SubjectNotFound, FileNotFoundError, MypyUnavailable, GraphNotGiven) as error:
        print(f"spectracer: {error}", file=sys.stderr)
        return 2
    json.dump(result, sys.stdout, indent=2)
    print()
    return 0 if result["conforms"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
