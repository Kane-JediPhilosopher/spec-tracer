"""Behaviour facts read from code. Deterministic and standard-library only.

effects(root)         per method: which fields of self it reads and writes
state_machines(root)  for each field that holds one of a named set of values: the
                      states, the initial state, and every transition the code
                      allows, each with the method that makes it
slice_field(...)      the lines of a class that can affect one field

How transitions are found. Each method is treated as a function from the state
before the call to the state after it. The analysis starts a method with "any
state", narrows that set at each test of the field (is, is not, ==, !=, in,
not in, joined by and / or / not), ends a path at raise or return, and at each
assignment "self.field = Enum.MEMBER" records a transition from every state
still possible. Conditions it does not understand narrow nothing, so the result
can include transitions that never happen, but should not miss one, provided
the field is only written in the ways listed below.

What is reported under "unknown" instead of being guessed:
  a write whose value is not a plain Enum member; a write through setattr (under
  the "enum" switch only in a method that also writes the field directly or
  calls one that does, as before Run 18); a write inside a nested function; a write to the same field name on another
  object or in a subclass; an initial state that cannot be determined.
Not seen at all: writes through aliases of self, and methods added at run time.
A private helper (name starting with "_") that the class itself calls is
analysed where it is called, not as an entry point of its own.

What counts as a value of a state field (Run 18). The switch is the "values"
argument of state_machines, or the environment variable SPECTRACER_STATE_VALUES:
  "enum"   only "Enum.MEMBER", exactly as before Run 18;
  "named"  (the default) also:
    - a module-level name bound once to an Enum member (OPEN = State.OPEN); the
      state is the Enum member, under the member's name;
    - a constant: an upper-case name bound once, at module level or in a class
      body, to a string or integer literal, written as NAME, module.NAME,
      Class.NAME or self.NAME; the state is named after the constant;
    - a string literal; the state is named by the string itself.
  A field with no Enum write becomes a state field only when the class writes at
  least two different such values to it, all strings or all integers, and at
  least one of those writes is in a method other than __init__. Its states are
  the values the class writes to it or tests it against, in source order. Two
  spellings of one run-time value (a constant and its literal, or two constants
  with the same value) are one state. True, False, None and bare integers are
  not values; a write of one of them, like any other write that is not in the
  set, is listed under "unknown" (kind "write"), never dropped.
  A string that is not a plain word ([A-Za-z_][A-Za-z0-9_]*) is kept as the
  state's name unchanged and listed in the machine's "values" entry under
  "not_plain_words"; a Mermaid diagram cannot draw such a state, so it shows up
  as not drawn. A name that would collide with another state or with the start
  marker is replaced by the constant's dotted name or the quoted string.

How Enums are read (Run 19). The switch is the "enums" argument of state_machines,
or the environment variable SPECTRACER_STATE_ENUMS:
  "plain"  exactly as in Run 18: a member is a name bound on its own line
           (A = 1), and a member is reached only as Enum.MEMBER, with the Enum
           named directly, through an import, or as Owner.Nested;
  "full"   (the default) also:
    - members bound by unpacking on one line of the Enum's body:
      A, B, C = range(3);  A, B = 1, 2;  (A, B) = ...;  [A, B] = ...;
      A, *REST = range(4)  (one starred name). The right-hand side must have a
      length that can be read off the code: a tuple or list display with no
      starred element, a string or bytes literal, or range(...) with integer
      literals (and "range" not rebound in the module or the Enum's body), and
      the length must fit the targets. Otherwise the names are not taken as
      members: every state field of that Enum gets an "unknown" entry of kind
      "enum-member" for the statement, and a write of such a name is an
      "unknown" entry of kind "write". They are never added to the states; the
      machine lists them apart, under "unread_members".
    - a member reached through the object or the class: self.Status.X,
      cls.Status.X, type(self).Status.X, self.__class__.Status.X and
      Owner.Status.X, where Status is, in the class or the nearest ancestor (in
      the package) that binds the name, an Enum class defined in the class body
      or a name bound there once to an Enum class (Status = SomeEnum). "cls" is
      accepted in a method whose first parameter is cls, or where the method
      binds it exactly once as cls = type(self) or cls = self.__class__.
      In a class body, Status.X with Status bound in that body means that
      binding, not a module-level Status.
      Not read, so the write stays "unknown": the name is bound more than once
      or in another way in the class, is assigned as an attribute anywhere in
      the package, or is bound again in the body of any subclass.
  The switch has no effect when the values switch is "enum": that setting is
  exactly the behaviour before Run 18.

State fields behind a property (Run 20). The switch is the "properties" argument of
state_machines, or the environment variable SPECTRACER_STATE_PROPERTIES:
  "off"     exactly as before Run 20: a property and the attribute it returns are two
            unrelated names;
  "strict"  (the default until the user chose "loose", 2026-12-24) when a class body defines a property whose getter does nothing
            but return one attribute of the object,
                @property
                def state(self):
                    return self._state
            the property and the attribute are one state field: a test of either name
            narrows the state, and a write to either name is a write of the field.
            - A write to the attribute is read as any write was before.
            - A write through the property (self.state = X) is a plain write only when
              the property has a setter that is one plain assignment and nothing else
              (a docstring apart):
                  @state.setter
                  def state(self, value):
                      self._state = value
              That setter is then not an entry point of its own; each use of it is read
              where it is written. With any other setter, or with none, every write
              through the property is an "unknown" entry of kind "property-write" (the
              state after it is taken to be any state), and such a setter is still
              analysed as a method named after the property, as it was before.
            - A write to either name from a subclass or from outside the class is listed
              under "unknown" (kinds "subclass-write", "outside-write"), as before for
              the one name.
            Not linked, so both names are read as before Run 20:
            - a getter that is anything else (it computes, tests, calls, counts, or
              returns an attribute of another object), or carries any decorator other
              than exactly @property, or takes more than self; "property" bound again in
              the module or the class body;
            - the property's name bound in the class body by anything besides the getter
              and one setter decorated exactly @name.setter (a deleter, a second
              definition, an assignment), or bound in the body of a subclass; the
              attribute's name defined in the class body by def or class;
            - two or more properties of the class returning the same attribute: none of
              them is linked, and every state machine of the class on one of those names
              gets an "unknown" entry of kind "property-not-linked" saying so.
            Only the class that defines the property is read this way; a subclass that
            inherits the property keeps the reading it had before.
  "loose"   (the default) as "strict", and a setter is also taken as a plain write when it holds, beside
            its one assignment "self._state = value" (a direct statement of the body, value
            being the setter's parameter), only expression statements and "if" statements
            made of them, in which: no name is bound; "self" appears only as "self.name" being
            read, with no name starting with two underscores; no method of self is called
            (self.log.debug(...) calls a method of a field, which the analysis ignores
            everywhere); and there is no lambda, yield or await. The property entry of the
            machine then says setter "quiet". Not the default: the Run 20 bar asks that a
            setter doing anything besides one plain assignment makes writes unknown.
  A linked field is listed once. Its "field" is the name the class writes state values
  under (the property's name when it writes under both), and the machine has a "property"
  entry: {"property": name, "attribute": name, "setter": "none", "plain", "quiet" or
  "other"}. So that a diagram can name the field either way without check.py changing, the
  "field" value of a linked machine is a str that also compares equal to the other name
  (see _Field); it is written to JSON as the plain first name.
  The switch has no effect when the values switch is "enum". slice_field and effects are
  unchanged: they still read one name.

A safety net for state changes the analysis cannot vouch for (Run 25). The switch is the "safety_net"
argument of state_machines, or the environment variable SPECTRACER_STATE_SAFETY_NET:
  "off"  exactly as before Run 25;
  "on"   (the default) no logic is followed that was not followed before; the analysis only says where a
         state change rests on logic it does not follow, in three new kinds of "unknown" entry, each with
         a "because" text that gives the reason and the place:
    "setter-not-read"    a write "self.name = VALUE" where the class, or an ancestor of it in the package,
         binds that name in its body by a def or a class (a property that Run 20 did not link), or by
         an assignment whose value holds a call or a lambda (property(get, set), any descriptor made
         in the class body). A property that only stores (plain getter, and a setter that is "plain",
         or "quiet" unless the properties switch is "strict") is not odd, and nor is a default that
         is a named state value. The write gives no transition; the state after it is any state.
    "setattr-override"   any write to the field, when the class or an ancestor of it in the package
         defines __setattr__. Same treatment. (In __init__, after either kind the field counts as not
         known to be set, so no initial state is given for it.)
    "argument-switched"  a transition recorded while following a call self.m(...) made by the method
         under analysis, on a path decided by a parameter of m whose value that call fixes in the
         source text. The analysis does not carry arguments into a call it follows and does not work
         out tests of them, so it reads both branches; when the call fixes the argument, one of the two
         branches is never taken from there, and the analysis cannot say which. The exact rule:
         - A parameter of m (not the first) is "fixed" by a call when the call does not pass it (the
           default applies) or passes it as a literal (None, True, False, a number, a string). A
           parameter given any other expression is free: its value is worked out at run time, and
           both branches stay plain facts, as for the parameters of the method under analysis
           itself (some caller may pass any value). A call with * or ** fixes nothing.
         - Inside the followed m, a branch (if / elif / else, while, for, match, and a followed call
           that an "and", "or", conditional expression or comprehension may skip) whose test, loop
           head or subject reads a fixed parameter by name is a switched branch. A state value written
           inside a switched branch, at any depth of further followed calls, is held "in doubt".
         - After the branch a state is held for sure only if every way through the branch ends with
           it held for sure; if one way does not come back (return, raise, break, continue, or a
           field test that excludes it), every state after it is in doubt, and that doubt goes back
           to the caller with the call's result. A write reached only with states in doubt gives a
           state in doubt.
         - A transition is "unvouched" when every recording of it (method, from, to) was made inside a
           switched branch or from a state in doubt; one sure recording makes it a plain fact.
         The same is done for the initial state when __init__ follows such a call.
  Unvouched transitions stay in "transitions" (the list is the same as with the net off unless a
  "setter-not-read" or "setattr-override" write removed some), and are listed again under the machine's
  "unvouched" key (present only when there are any), each with from, to, method, file, line and kind;
  an initial state in doubt has "from" equal to the start marker. check.py does not send them to Lean
  as facts, so a drawn one is "cannot confirm", never "confirmed".
  What the net does not catch (nothing here is followed, so these can still give a false transition):
  a test of anything that is not a fixed parameter read by name (a local computed from it, another
  field, a global, a value stored from an argument in a field); an argument that is fixed in fact but
  not written as a literal (a constant's name, an object built in the call); a property or __setattr__ inherited from a class outside the package, or
  defined in a subclass; descriptors attached after the class body; metaclasses.
  The switch has no effect when the values switch is "enum".

The state side asks mypy before it matches shapes (Run 27). The switch is the "types" argument of
state_machines (and of effects and slice_field), or the environment variable SPECTRACER_STATE_TYPES; it is
the one switch of the whole Run 27 route (see reader.py, extract.py and mypy_facts.py for its other parts):
  "off"  exactly as before Run 27;
  "on"   (the default) the reading below, but only where the pinned mypy can be used (mypy_facts.available()).
         Where it cannot, the state side reads exactly as with "off": nothing here is done by halves.
    Read by the syntax tree alone:
    - Files are read through the one guarded reader. A file that cannot be read is left out, and every state
      machine of the package gets an "unknown" entry of kind "unreadable-file" naming it: the file could
      write the field, and nobody looked.
    - getattr(x, "name") with a constant name is x.name: a test of getattr(self, "state") narrows the state,
      and getattr(State, "OPEN") is the member.
    - A class written under a compound statement (if, try, with, for, while, match) at the top of a file or
      in a class body is read like any other class, when its id is defined only once in the package. A
      class with two definitions (one per branch) is left out, as before: which one holds is decided when
      the program runs. An Enum written so counts only when its name is bound exactly once where it is
      written, and a class whose name is bound more than once there is not used to look up constants.
    - Two names for one Enum member are one state. In an Enum's body a name whose value is the value of an
      earlier member is an alias of it at run time: A = B = 1; FAST = QUICK (the name of an earlier member);
      B = 1 after A = 1 (the same literal: a number, a string, a tuple of them, or small integer arithmetic
      on them); A, B = 1, 1. The state is named after the first name; a write or a test of the alias is a
      write or a test of that state, and the machine lists the aliases under "aliases" (alias -> state).
      Where the tool cannot be sure that equal values make an alias (the Enum, or an ancestor of it in the
      package, defines __new__ or _generate_next_value_, has a metaclass keyword, a base from outside the
      package that is not one of the enum module's classes, or a base that could not be resolved) the
      later names are not taken as members: they go to "unread_members" with an "unknown" entry of kind
      "enum-member", as an unreadable statement does. Not seen: an alias hidden behind a value the tool
      cannot read (auto() beside a literal 1, a call, a name from outside the body).
    - A write "self.field = ..." in a class written inside a function that descends from the class of the
      state machine, or whose base could not be resolved, is listed as "subclass-write".
    Read from mypy's types (mypy_facts.receivers; unproved, and labelled so):
    - An "outside-write" entry (a write "x.field = ..." where x is not self) was matched by the field's name
      alone. Now mypy is asked for the type of x. Where it gives one or more classes (None apart) and none
      of them can be an object of the state machine's class (it is not that class, not an ancestor, not a
      descendant, and no class of the package descends from both), the write is not counted against this
      machine; it is listed under the machine's "set_aside" with the classes mypy gave. Where the receiver
      can be such an object the entry stays and names the classes under "receiver". Where mypy has no
      type for x (Any), gives a protocol, a type variable or anything else that is not a plain class, did
      not analyse the file, or where one of the guards of Runs 11 and 22 spoke anywhere in the package
      against reading a name as one of the classes involved, the entry stays exactly as before.
      Setting an entry aside can never confirm anything: it only stops an unrelated write from making this
      machine's missing arrows "cannot confirm".
  The switch has no effect when the values switch is "enum".

Run 30: what an outside write or a subclass write is known to write (the label_doubt argument of
state_machines, or the environment variable SPECTRACER_STATE_LABEL_DOUBT):
  "any"     exactly as before Run 30: such an entry says nothing about the value written.
  "narrow"  (the default) two things are added, for a field whose values are members of an Enum, and only
            with the safety net (Run 25) on. Nothing else in a machine changes, and no transition is added
            or taken away; check.py uses the two to decide which method labels such a write could be
            behind, and gives the exact rule.
    - An "unknown" entry of kind "subclass-write" or "outside-write" gets a key "writes": the state the
      statement leaves the field in. It is given only when all of this holds; otherwise the key is left
      out and the entry is read as before (it could write any state):
        the statement is a plain assignment and the field is a whole target of it (x.f = V, a.f = b.f = V;
        not "x.f += ...", not "del x.f", not one part of an unpacking);
        V is written as Enum.MEMBER (or a second name of that member), of this machine's Enum, or as one plain
        name that some module of the package binds exactly once, at module level, to such a member
        (OPEN = State.OPEN; the constants the "named" values switch reads), in this file or imported into it;
        and the first name of V is bound exactly once in the whole file where the write is (one import, one
        class statement or that one assignment; no parameter, local variable or other binding of that name
        anywhere in the file, and no star import);
        the name written to is not one a write to which may pass through a setter: not a property name
        whose setter is more than a plain store, and no "setter-not-read", "setattr-override" or
        "property-not-linked" entry stands against the field;
        no class of the package that descends from the machine's class, and no class written inside a
        function, binds one of the field's names in its body (it could be a property there).
    - The machine gets "own_writes": for each method of the class that the analysis reads, the states its
      code may leave the field in, read off the statements alone (no path is followed): {"states": [...],
      "any": true or false}. A method's code is its own body with the bodies of the methods of the class it
      reaches by calls on self. "any" is true when one of them holds a write of the field whose value is
      not read as a state, a write through a name that may pass through a setter, a setattr on self that
      could name the field, a call self.name(...) of something that is not a method of this class body (an
      inherited method, whose body is not read here), or a call through super().
  The switch has no effect when the values switch is "enum" or the safety net is off.
"""
from __future__ import annotations

import ast
import os
import re
from pathlib import Path

from . import mypy_facts, reader
from .extract import _class_nodes, _dotted, _follow, _imports, _module_name, extract

_FUNC = (ast.FunctionDef, ast.AsyncFunctionDef)
_ENUM_BASES = {"Enum", "IntEnum", "StrEnum", "Flag", "IntFlag"}
_LOOPS = (ast.For, ast.AsyncFor, ast.While)
_UNSET = "<unset>"
START = "[*]"
_VALUE_MODES = ("enum", "named")
_ENUM_MODES = ("plain", "full")
_PROPERTY_MODES = ("off", "strict", "loose")
_NET_MODES = ("on", "off")
_DOUBT = "\x00?"          # Run 25: ends the name of a state that is current only if an argument has a value the analysis did not follow
_PLAIN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\Z")


def _self_attr(node: ast.AST) -> str | None:
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "self":
        return node.attr
    return None


def _types_on(types: str | None) -> bool:
    """Run 27: the switch says "on" and the pinned mypy can be used. Without mypy the state side reads as before."""
    return reader.types_mode(types) == "on" and mypy_facts.available()


def _load(root: str | Path, wide: bool = False):
    """wide (Run 27): read through the guarded reader, with getattr(x, "name") as x.name, and list the classes
    written under compound statements as well. Returns the facts, the files and the files that were skipped."""
    root = Path(root).resolve()
    facts = extract(root, "on" if wide else "off")
    files = []
    read, skipped = reader.package_files(root, wide, plain_getattr=wide)
    for path, text, tree in read:
        module = _module_name(root, path)
        files.append({"module": module, "rel": path.relative_to(root.parent).as_posix(), "tree": tree,
                      "imports": _imports(tree, module, path.name == "__init__.py"), "lines": text.splitlines(),
                      "classes": _class_nodes(tree, module), "local": [], "shaky": set()})     # includes classes defined inside classes
    if wide:
        seen: dict[str, int] = {}
        found = []
        for f in files:
            owners: dict[int, list[ast.stmt]] = {}
            plain = {id(node) for _, node in f["classes"]}
            every = _class_nodes(f["tree"], f["module"], True, True, owners)
            for cid, _ in every:
                seen[cid] = seen.get(cid, 0) + 1
            found.append((f, plain, every, owners))
        for f, plain, every, owners in found:
            counts: dict[int, dict[str, int]] = {}
            for cid, node in every:
                if id(node) in plain:
                    continue
                if reader.is_local(cid):
                    f["local"].append((cid, node))
                elif seen[cid] == 1:            # written under an if or try, and defined only there
                    f["classes"].append((cid, node))
                    scope = owners[id(node)]
                    if id(scope) not in counts:
                        counts[id(scope)] = reader.bindings(scope)
                    if counts[id(scope)].get(node.name) != 1:
                        f["shaky"].add(cid)
    return facts, files, skipped


def _classes(files):
    for f in files:
        for cid, node in f["classes"]:
            yield f, cid, node


def _methods(node: ast.ClassDef) -> dict[str, ast.FunctionDef]:
    return {sub.name: sub for sub in node.body if isinstance(sub, _FUNC)}


def _stores(node: ast.AST):
    """Every (target expression, value or None, statement) that is assigned to under node."""
    for sub in ast.walk(node):
        if isinstance(sub, ast.Assign):
            for target in sub.targets:
                for part in ast.walk(target):
                    if isinstance(part, ast.Attribute) and isinstance(part.ctx, ast.Store):
                        yield part, (sub.value if part is target else None), sub
        elif isinstance(sub, (ast.AnnAssign, ast.AugAssign)) and isinstance(sub.target, ast.Attribute):
            yield sub.target, (sub.value if isinstance(sub, ast.AnnAssign) else None), sub
        elif isinstance(sub, ast.Delete):
            for target in sub.targets:
                if isinstance(target, ast.Attribute):
                    yield target, None, sub


def effects(root: str | Path, types: str | None = None) -> dict:
    _, files, _ = _load(root, _types_on(types))
    out: dict[str, dict] = {}
    for f, cid, node in _classes(files):
        methods = _methods(node)
        per_method = {}
        for name, func in methods.items():
            called = {id(c.func) for c in ast.walk(func) if isinstance(c, ast.Call)}
            reads, writes, touches = set(), set(), set()
            for sub in ast.walk(func):
                attr = _self_attr(sub)
                if attr is None:
                    continue
                if isinstance(sub.ctx, (ast.Store, ast.Del)):
                    writes.add(attr)
                elif id(sub) in called:
                    continue                      # self.method(...): a call, not a field read
                else:
                    reads.add(attr)
            for sub in ast.walk(func):
                if isinstance(sub, ast.AugAssign) and _self_attr(sub.target):
                    reads.add(sub.target.attr)
                if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Attribute) and _self_attr(sub.func.value):
                    touches.add(f"{sub.func.value.attr}.{sub.func.attr}")   # self.items.append(...): may change the field's contents
            per_method[name] = {"line": func.lineno, "reads": sorted(reads), "writes": sorted(writes), "calls_on_fields": sorted(touches)}
        out[cid] = {"file": f["rel"], "line": node.lineno, "methods": per_method}
    return out


class _Field(str):
    """The name of a state field that has a second name (Run 20): the property, or the attribute
    behind it. It is the first name in every way (text, hash, order, JSON), and also compares equal
    to the second, so that "machine['field'] == name" finds the field under either name."""

    def __new__(cls, name: str, other: str | None = None):      # other is optional only so that copying works
        self = super().__new__(cls, name)
        self.other = other
        return self

    def __eq__(self, value):
        return str.__eq__(self, value) is True or (self.other is not None and isinstance(value, str) and str.__eq__(self.other, value) is True)

    def __ne__(self, value):
        return not self.__eq__(value)

    __hash__ = str.__hash__


def _without_docstring(body: list[ast.stmt]) -> list[ast.stmt]:
    first = body[0] if body else None
    return body[1:] if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str) else body


def _only_self(args: ast.arguments, extra: int = 0) -> list[str] | None:
    """The parameter names when a function takes exactly self and "extra" more plain parameters."""
    if args.posonlyargs or args.kwonlyargs or args.vararg or args.kwarg or args.defaults or args.kw_defaults:
        return None
    names = [a.arg for a in args.args]
    return names if len(names) == 1 + extra and names[0] == "self" else None


def _plain_getter(func: ast.AST) -> str | None:
    """The attribute name when func is "@property def name(self): return self.attribute" and nothing else."""
    if not isinstance(func, ast.FunctionDef) or len(func.decorator_list) != 1 or _only_self(func.args) is None:
        return None
    decorator = func.decorator_list[0]
    if not (isinstance(decorator, ast.Name) and decorator.id == "property"):
        return None
    body = _without_docstring(func.body)
    if len(body) == 1 and isinstance(body[0], ast.Return) and body[0].value is not None:
        return _self_attr(body[0].value)
    return None


def _assigns_parameter(stmt: ast.stmt, attribute: str, parameter: str) -> bool:
    """self.attribute = parameter (with or without an annotation)"""
    if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1:
        target = stmt.targets[0]
    elif isinstance(stmt, ast.AnnAssign):
        target = stmt.target
    else:
        return False
    return _self_attr(target) == attribute and isinstance(stmt.value, ast.Name) and stmt.value.id == parameter


def _writes_nothing(stmt: ast.stmt) -> bool:
    """True for an expression statement, "pass", or an "if" made of them, that by the reading this
    module gives every method body cannot change a field of self (the "loose" setter rule)."""
    if isinstance(stmt, ast.If):
        if not all(_writes_nothing(s) for s in stmt.body + stmt.orelse):
            return False
        expressions: list[ast.AST] = [stmt.test]
    elif isinstance(stmt, ast.Expr):
        expressions = [stmt.value]
    else:
        return isinstance(stmt, ast.Pass)
    for expression in expressions:
        read_from_self = set()
        for sub in ast.walk(expression):
            if isinstance(sub, (ast.Lambda, ast.NamedExpr, ast.Yield, ast.YieldFrom, ast.Await)):
                return False
            if isinstance(sub, (ast.Name, ast.Attribute)) and not isinstance(sub.ctx, ast.Load):
                return False
            if isinstance(sub, ast.Attribute) and isinstance(sub.value, ast.Name) and sub.value.id == "self":
                if sub.attr.startswith("__"):
                    return False
                read_from_self.add(id(sub.value))
            if isinstance(sub, ast.Call) and _self_attr(sub.func):
                return False
        if any(isinstance(sub, ast.Name) and sub.id == "self" and id(sub) not in read_from_self for sub in ast.walk(expression)):
            return False
    return True


def _setter_kind(func: ast.AST, prop: str, attribute: str, loose: bool) -> str | None:
    """None when func is not "@prop.setter def prop(...)"; else "plain" for a setter that is one
    assignment "self.attribute = parameter" and nothing else, "quiet" (under "loose" only) for one
    that also holds statements that write nothing, and "other" for every other setter."""
    if not isinstance(func, ast.FunctionDef) or len(func.decorator_list) != 1:
        return None
    decorator = func.decorator_list[0]
    if not (isinstance(decorator, ast.Attribute) and decorator.attr == "setter"
            and isinstance(decorator.value, ast.Name) and decorator.value.id == prop):
        return None
    names = _only_self(func.args, 1)
    if names is None:
        return "other"
    body = _without_docstring(func.body)
    if len(body) == 1 and _assigns_parameter(body[0], attribute, names[1]):
        return "plain"
    if loose and names[1] != "self":
        writes = [s for s in body if _assigns_parameter(s, attribute, names[1])]
        if len(writes) == 1 and all(s is writes[0] or _writes_nothing(s) for s in body):
            return "quiet"
    return "other"


def _property_links(node: ast.ClassDef, loose: bool) -> tuple[dict[str, dict], list[tuple[str, list[str], int]]]:
    """Run 20. The properties of this class body that do nothing but return one attribute of self:
    property name -> {"attribute", "setter"}. Beside them, for each attribute that two or more such
    properties return: (attribute, the properties, line of the second), none of which is linked."""
    counts = _scope_bindings(node.body)
    defs: dict[str, list[ast.stmt]] = {}
    for stmt in node.body:
        if isinstance(stmt, (*_FUNC, ast.ClassDef)):
            defs.setdefault(stmt.name, []).append(stmt)
    found: dict[str, dict] = {}
    for name, group in defs.items():
        attribute = _plain_getter(group[0])
        if attribute is None or attribute == name or attribute in defs or len(group) > 2 or counts.get(name) != len(group):
            continue
        kind = _setter_kind(group[1], name, attribute, loose) if len(group) == 2 else "none"
        if kind is not None:
            found[name] = {"attribute": attribute, "setter": kind, "line": group[0].lineno}
    clashes = []
    for attribute in sorted({link["attribute"] for link in found.values()}):
        props = [name for name, link in found.items() if link["attribute"] == attribute]
        if len(props) > 1:
            clashes.append((attribute, props, found[props[1]]["line"]))
            for name in props:
                del found[name]
    return found, clashes


def _setattr_on_self(call: ast.AST, field: str, names: frozenset = frozenset()) -> bool:
    """setattr(self, "field", ...), or setattr(self, <a name that cannot be read>, ...).
    names: every name of the field, when it has more than one (Run 20)."""
    if not (isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id == "setattr" and call.args
            and isinstance(call.args[0], ast.Name) and call.args[0].id == "self"):
        return False
    named = call.args[1].value if len(call.args) > 1 and isinstance(call.args[1], ast.Constant) else None
    return named is None or named == field or named in names


def _writers(methods: dict[str, ast.FunctionDef], field: str, setattr_too: bool = False, names: frozenset | None = None) -> set[str]:
    """setattr_too (Run 18, off under the "enum" switch): a method whose only write is a setattr on
    self also counts, so that this write is listed under "unknown" and not passed over.
    names: every name of the field, when it has more than one (Run 20)."""
    names = names or frozenset({field})
    direct = {name for name, func in methods.items() if any(_self_attr(t) in names for t, _, _ in _stores(func))}
    if setattr_too:
        direct |= {name for name, func in methods.items() if any(_setattr_on_self(c, field, names) for c in ast.walk(func))}
    calls = {name: {c.func.attr for c in ast.walk(func) if isinstance(c, ast.Call) and _self_attr(c.func) in methods}
             for name, func in methods.items()}
    writers = set(direct)
    changed = True
    while changed:
        changed = False
        for name, callees in calls.items():
            if name not in writers and callees & writers:
                writers.add(name)
                changed = True
    return writers


def _value_mode(values: str | None) -> str:
    chosen = values if values is not None else (os.environ.get("SPECTRACER_STATE_VALUES") or "named")
    if chosen not in _VALUE_MODES:
        raise ValueError(f"state values must be one of {_VALUE_MODES}, not {chosen!r}")
    return chosen


def _property_mode(properties: str | None) -> str:
    chosen = properties if properties is not None else (os.environ.get("SPECTRACER_STATE_PROPERTIES") or "loose")
    if chosen not in _PROPERTY_MODES:
        raise ValueError(f"state properties must be one of {_PROPERTY_MODES}, not {chosen!r}")
    return chosen


def _net_mode(safety_net: str | None) -> str:
    chosen = safety_net if safety_net is not None else (os.environ.get("SPECTRACER_STATE_SAFETY_NET") or "on")
    if chosen not in _NET_MODES:
        raise ValueError(f"state safety net must be one of {_NET_MODES}, not {chosen!r}")
    return chosen


def _doubt_mode(label_doubt: str | None) -> str:
    chosen = label_doubt if label_doubt is not None else (os.environ.get("SPECTRACER_STATE_LABEL_DOUBT") or "narrow")
    if chosen not in ("narrow", "any"):
        raise ValueError(f"label_doubt must be 'narrow' or 'any', not {chosen!r}")
    return chosen


def _is_super_call(call: ast.Call) -> bool:
    inner = call.func.value if isinstance(call.func, ast.Attribute) else None
    return isinstance(inner, ast.Call) and isinstance(inner.func, ast.Name) and inner.func.id == "super"


def _own_writes(methods: dict[str, ast.FunctionDef], field: str, names: frozenset, guarded: frozenset, state_of, states: list[str]) -> dict:
    """Run 30 (see the module notes): method -> {"states": the states its code may leave the field in, "any": True
    when its code may leave it in a state that cannot be read off the statements}. A method's code is its own body
    and the bodies of the methods of the class it reaches by calls on self."""
    direct: dict[str, tuple[set, bool]] = {}
    calls: dict[str, set[str]] = {}
    for name, func in methods.items():
        found, anything = set(), False
        for target, value, _ in _stores(func):
            attr = _self_attr(target)
            if attr in names:
                state = state_of(value) if value is not None and attr not in guarded else None
                if state is None:
                    anything = True
                else:
                    found.add(state)
        calls[name] = set()
        for sub in ast.walk(func):
            if not isinstance(sub, ast.Call):
                continue
            called = _self_attr(sub.func)
            if called in methods:
                calls[name].add(called)
            elif called is not None or _is_super_call(sub) or _setattr_on_self(sub, field, names):
                anything = True             # code that is not read here, or a write whose target or value is not read
        direct[name] = (found, anything)
    out = {}
    for name in methods:
        reached, todo = [], [name]
        while todo:
            current = todo.pop()
            if current not in reached:
                reached.append(current)
                todo += sorted(calls[current])
        found = set().union(*[direct[r][0] for r in reached])
        out[name] = {"states": [s for s in states if s in found], "any": any(direct[r][1] for r in reached)}
    return out


def _bound_times(tree: ast.AST, name: str) -> int:
    """Run 30. How many places in a whole file bind the name, in any scope: assignments, deletions, parameters,
    imports, defs, classes, handlers, patterns, and global or nonlocal statements."""
    count = 0
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
            count += node.id == name
        elif isinstance(node, ast.arg):
            count += node.arg == name
        elif isinstance(node, (*_FUNC, ast.ClassDef)):
            count += node.name == name
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            count += sum((alias.asname or alias.name.split(".")[0]) == name or alias.name == "*" for alias in node.names)
        elif isinstance(node, (ast.ExceptHandler, ast.MatchAs, ast.MatchStar)):
            count += node.name == name
        elif isinstance(node, ast.MatchMapping):
            count += node.rest == name
        elif isinstance(node, (ast.Global, ast.Nonlocal)):
            count += name in node.names
    return count


def _sure(state: str) -> str:
    """The name of a state, without the mark of doubt (Run 25)."""
    return state[:-len(_DOUBT)] if state.endswith(_DOUBT) else state


def _doubted(states) -> frozenset:
    return frozenset(_sure(s) + _DOUBT for s in states)


def _tidy(states) -> frozenset:
    """A state held both ways is held for sure."""
    return frozenset(s for s in states if not (s.endswith(_DOUBT) and _sure(s) in states))


def _fixed_parameters(func: ast.AST, call: ast.Call) -> frozenset:
    """Run 25. The parameters of a method whose value one call "self.m(...)" fixes in the source text:
    a parameter the call does not pass (the default applies) or passes as a literal (None, True,
    False, a number, a string). A parameter given any other expression is not fixed: its value is
    worked out at run time. None are fixed when the call uses * or **, which hide what is passed."""
    if any(isinstance(a, ast.Starred) for a in call.args) or any(k.arg is None for k in call.keywords):
        return frozenset()
    args = func.args
    static = any(isinstance(d, ast.Name) and d.id == "staticmethod" for d in func.decorator_list)
    positional = (args.posonlyargs + args.args)[0 if static else 1:]
    given: dict[str, ast.expr] = {p.arg: value for p, value in zip(positional, call.args)}
    given.update({k.arg: k.value for k in call.keywords})
    literal = lambda e: isinstance(e, ast.Constant) or (isinstance(e, ast.UnaryOp) and isinstance(e.operand, ast.Constant))
    return frozenset(p.arg for p in positional + args.kwonlyargs if p.arg not in given or literal(given[p.arg]))


def _enum_mode(enums: str | None) -> str:
    chosen = enums if enums is not None else (os.environ.get("SPECTRACER_STATE_ENUMS") or "full")
    if chosen not in _ENUM_MODES:
        raise ValueError(f"state enums must be one of {_ENUM_MODES}, not {chosen!r}")
    return chosen


def _literal(expr: ast.expr | None) -> tuple[str, object] | None:
    """("str", text) or ("int", number) for a string or integer literal. True and False are not integers here."""
    if isinstance(expr, ast.UnaryOp) and isinstance(expr.op, ast.USub) and isinstance(expr.operand, ast.Constant) \
            and type(expr.operand.value) is int:
        return "int", -expr.operand.value
    if isinstance(expr, ast.Constant) and type(expr.value) in (str, int):
        return ("str" if type(expr.value) is str else "int"), expr.value
    return None


def _static_length(value: ast.expr, range_ok: bool) -> int | None:
    """How many items unpacking this expression gives, when that can be read off the code."""
    if isinstance(value, (ast.Tuple, ast.List)):
        return None if any(isinstance(e, ast.Starred) for e in value.elts) else len(value.elts)
    if isinstance(value, ast.Constant) and type(value.value) in (str, bytes):
        return len(value.value)
    if range_ok and isinstance(value, ast.Call) and isinstance(value.func, ast.Name) and value.func.id == "range" \
            and not value.keywords and 1 <= len(value.args) <= 3:
        args = [_literal(a) for a in value.args]
        if all(a and a[0] == "int" for a in args) and (len(args) < 3 or args[2][1] != 0):
            return len(range(*[a[1] for a in args]))
    return None


def _unpacked(target: ast.Tuple | ast.List, value: ast.expr, range_ok: bool) -> tuple[list[str], bool]:
    """The names bound by "A, B, *C = value" in source order, and whether the statement can be read:
    plain names only, at most one of them starred, and a value whose length is known and fits."""
    flat = [e.value if isinstance(e, ast.Starred) else e for e in target.elts]
    stars = sum(isinstance(e, ast.Starred) for e in target.elts)
    if not all(isinstance(e, ast.Name) for e in flat):
        stored = [n for n in ast.walk(target) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)]
        return [n.id for n in sorted(stored, key=lambda n: (n.lineno, n.col_offset))], False
    length = _static_length(value, range_ok)
    fits = length is not None and (length == len(flat) if not stars else stars == 1 and length >= len(flat) - 1)
    return [e.id for e in flat], fits


def _cls_names(func: ast.AST) -> set[int]:
    """ids of the Name nodes "cls" in a method that stand for the class of self: the method's first
    parameter is cls, or it binds cls exactly once, as cls = type(self) or cls = self.__class__."""
    args = func.args.posonlyargs + func.args.args
    first = args[0].arg if args else None
    bound = _scope_bindings(func.body).get("cls", 0)
    others = {a.arg for a in args[1:] + func.args.kwonlyargs} | {a.arg for a in (func.args.vararg, func.args.kwarg) if a}
    ok = first == "cls" and bound == 0
    if first == "self" and bound == 1 and "cls" not in others:
        for sub in ast.walk(func):
            if isinstance(sub, ast.Assign) and len(sub.targets) == 1 and isinstance(sub.targets[0], ast.Name) \
                    and sub.targets[0].id == "cls" and _is_type_of_self(sub.value):
                ok = True
    if not ok:
        return set()
    out: set[int] = set()
    todo: list[ast.AST] = list(func.body)
    while todo:                                           # not into nested functions and classes: cls may mean something else there
        sub = todo.pop()
        if isinstance(sub, (*_FUNC, ast.Lambda, ast.ClassDef)):
            continue
        if isinstance(sub, ast.Name) and sub.id == "cls":
            out.add(id(sub))
        todo += list(ast.iter_child_nodes(sub))
    return out


def _is_type_of_self(expr: ast.AST) -> bool:
    """type(self) or self.__class__"""
    if isinstance(expr, ast.Attribute):
        return expr.attr == "__class__" and isinstance(expr.value, ast.Name) and expr.value.id == "self"
    return isinstance(expr, ast.Call) and isinstance(expr.func, ast.Name) and expr.func.id == "type" and not expr.keywords \
        and len(expr.args) == 1 and isinstance(expr.args[0], ast.Name) and expr.args[0].id == "self"


def _scope_bindings(body: list[ast.stmt]) -> dict[str, int]:
    """How many times each name is bound in one scope (a module, class body or function body),
    not counting what happens inside the functions and classes defined there."""
    counts: dict[str, int] = {}

    def add(name: str) -> None:
        counts[name] = counts.get(name, 0) + 1

    todo: list[ast.AST] = list(body)
    while todo:
        node = todo.pop()
        if isinstance(node, (*_FUNC, ast.ClassDef)):
            add(node.name)
            continue
        if isinstance(node, ast.Lambda):
            continue
        if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
            add(node.id)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in node.names:
                add(alias.asname or alias.name.split(".")[0])
        elif isinstance(node, ast.ExceptHandler) and node.name:
            add(node.name)
        elif isinstance(node, (ast.MatchAs, ast.MatchStar)) and node.name:
            add(node.name)
        elif isinstance(node, ast.MatchMapping) and node.rest:
            add(node.rest)
        todo += list(ast.iter_child_nodes(node))
    return counts


def _name_bindings(body: list[ast.stmt]):
    """(name, value) for each direct statement "NAME = value", "NAME: T = value" or "A, B = x, y"."""
    for stmt in body:
        if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1:
            target, value = stmt.targets[0], stmt.value
            if isinstance(target, ast.Name):
                yield target.id, value
            elif isinstance(target, ast.Tuple) and isinstance(value, ast.Tuple) and len(target.elts) == len(value.elts) \
                    and all(isinstance(t, ast.Name) for t in target.elts):
                for t, v in zip(target.elts, value.elts):
                    yield t.id, v
        elif isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name) and stmt.value is not None:
            yield stmt.target.id, stmt.value


def _shadowed(node: ast.AST) -> set[int]:
    """ids of the Name nodes under node that refer to a local of a function, not to a module-level name."""
    out: set[int] = set()
    for func in ast.walk(node):
        if not isinstance(func, (*_FUNC, ast.Lambda)):
            continue
        args = func.args
        local = {a.arg for a in args.posonlyargs + args.args + args.kwonlyargs} | {a.arg for a in (args.vararg, args.kwarg) if a}
        if not isinstance(func, ast.Lambda):
            local |= set(_scope_bindings(func.body))
        for sub in ast.walk(func):
            if isinstance(sub, ast.Name) and sub.id in local:
                out.add(id(sub))
    return out


def _head_name(expr: ast.expr) -> ast.expr:
    while isinstance(expr, ast.Attribute):
        expr = expr.value
    return expr


def _value_key(expr: ast.expr | None, keys: dict[str, tuple], fresh: list[int]) -> tuple:
    """Run 27. A key for the value a member of an Enum is given in the Enum's body: two members with equal
    keys have equal values, so the later one is an alias of the earlier. A value that cannot be read off
    the code gets a key of its own."""
    def number(e: ast.expr) -> int | None:
        if isinstance(e, ast.Constant) and type(e.value) is int:
            return e.value
        if isinstance(e, ast.Name) and e.id in keys and keys[e.id][0] == "c" and type(keys[e.id][1]) is int:
            return keys[e.id][1]
        if isinstance(e, ast.UnaryOp) and isinstance(e.op, ast.USub) and number(e.operand) is not None:
            return -number(e.operand)
        if isinstance(e, ast.BinOp) and isinstance(e.op, (ast.LShift, ast.BitOr, ast.BitAnd, ast.Add, ast.Sub, ast.Mult)):
            left, right = number(e.left), number(e.right)
            if left is None or right is None or abs(left) > 2 ** 64 or abs(right) > 2 ** 64 or (isinstance(e.op, ast.LShift) and not 0 <= right <= 128):
                return None
            return {ast.LShift: lambda: left << right, ast.BitOr: lambda: left | right, ast.BitAnd: lambda: left & right,
                    ast.Add: lambda: left + right, ast.Sub: lambda: left - right, ast.Mult: lambda: left * right}[type(e.op)]()
        return None

    if isinstance(expr, ast.Name) and expr.id in keys:
        return keys[expr.id]
    if isinstance(expr, ast.Constant) and type(expr.value) in (int, float, str, bytes, bool, type(None)):
        return "c", expr.value
    if isinstance(expr, (ast.UnaryOp, ast.BinOp)) and number(expr) is not None:
        return "c", number(expr)
    if isinstance(expr, ast.UnaryOp) and isinstance(expr.op, ast.USub) and isinstance(expr.operand, ast.Constant) and type(expr.operand.value) is float:
        return "c", -expr.operand.value
    if isinstance(expr, ast.Tuple) and not any(isinstance(e, ast.Starred) for e in expr.elts):
        parts = [_value_key(e, keys, fresh) for e in expr.elts]
        if all(p[0] != "u" for p in parts):
            return "t", tuple(parts)
    fresh[0] += 1
    return "u", fresh[0]


def _enum_aliases(node: ast.ClassDef, names: list[str], range_ok: bool) -> list[tuple[str, str, ast.stmt]]:
    """Run 27. (alias, the earlier member it is another name for, the statement that binds the alias) for each
    of the given member names of an Enum's body whose value is the value of an earlier one."""
    keys: dict[str, tuple] = {}
    first: dict[tuple, str] = {}
    fresh = [0]
    out = []

    def bind(name: str, key: tuple, stmt: ast.stmt) -> None:
        keys[name] = key
        if name not in names:
            return
        if key in first and first[key] != name:
            out.append((name, first[key], stmt))
        else:
            first.setdefault(key, name)

    for stmt in node.body:
        if not isinstance(stmt, ast.Assign):
            continue
        whole = _value_key(stmt.value, keys, fresh)
        for target in stmt.targets:
            if isinstance(target, ast.Name):
                bind(target.id, whole, stmt)
            elif isinstance(target, (ast.Tuple, ast.List)):
                flat = target.elts
                value, parts = stmt.value, None
                if all(isinstance(e, ast.Name) for e in flat):
                    if isinstance(value, (ast.Tuple, ast.List)) and len(value.elts) == len(flat) and not any(isinstance(e, ast.Starred) for e in value.elts):
                        parts = [_value_key(e, keys, fresh) for e in value.elts]
                    elif isinstance(value, ast.Constant) and type(value.value) in (str, bytes) and len(value.value) == len(flat):
                        parts = [("c", item) for item in (value.value if type(value.value) is str else list(value.value))]
                    elif _static_length(value, range_ok) == len(flat) and isinstance(value, ast.Call):
                        parts = [("c", item) for item in range(*[_literal(a)[1] for a in value.args])]
                for position, e in enumerate(n for n in ast.walk(target) if isinstance(n, ast.Name)):
                    if parts is not None:
                        bind(e.id, parts[position], stmt)
                    else:
                        fresh[0] += 1
                        bind(e.id, ("u", fresh[0]), stmt)
    return out


def _related(cid: str, receiver: dict, lines: dict[str, list[str]]) -> bool:
    """Run 27. Whether an object that mypy types as one of the receiver's classes can be an object of class cid:
    the class itself, a descendant, an ancestor, or a class with a common descendant in the package.
    lines: class -> the class and all its ancestors, by mypy. True when cid is not among them (not known)."""
    if cid not in lines or cid in receiver["above"]:
        return True
    if any(r in lines[cid] for r in receiver["classes"]):
        return True
    return any(cid in line and any(r in line for r in receiver["classes"]) for line in lines.values())


def state_machines(root: str | Path, values: str | None = None, enums: str | None = None,
                   properties: str | None = None, safety_net: str | None = None, types: str | None = None,
                   label_doubt: str | None = None) -> list[dict]:
    """values: "enum" for Enum members only (the behaviour before Run 18), "named" to accept
    constants, string literals and aliases of Enum members as well. None: read
    SPECTRACER_STATE_VALUES, and use "named" when it is not set.
    enums: "plain" to read Enums as in Run 18, "full" to read members bound by one-line unpacking
    and members reached through the object or class (self.Status.X) as well. None: read
    SPECTRACER_STATE_ENUMS, and use "full" when it is not set. Ignored when values is "enum".
    properties: "off" to read a property and the attribute it returns as two names, as before
    Run 20; "strict" to read them as one state field; "loose" to do so and also accept a setter
    that holds statements that write nothing (see the module notes). None: read
    SPECTRACER_STATE_PROPERTIES, and use "loose" when it is not set. Ignored when values is "enum".
    safety_net: "on" to list, and not give as plain facts, the state changes that rest on logic the
    analysis does not follow (an odd setter, a __setattr__ override, a path an argument can switch
    off; Run 25, see the module notes); "off" for the reading before Run 25. None: read
    SPECTRACER_STATE_SAFETY_NET, and use "on" when it is not set. Ignored when values is "enum".
    types: "on" to read the state side by the Run 27 route (the guarded reader, classes under an if or try,
    aliases of Enum members, getattr with a constant name, and mypy's types for the receiver of an outside
    write; see the module notes), where the pinned mypy can be used; "off" for the reading before Run 27.
    None: read SPECTRACER_STATE_TYPES, and use "on" when it is not set. Ignored when values is "enum".
    label_doubt: "narrow" to say, where it can be read, which state an outside write or a subclass write leaves
    the field in, and which states each method's own code may write (Run 30, see the module notes); "any" for
    the reading before Run 30. None: read SPECTRACER_STATE_LABEL_DOUBT, and use "narrow" when it is not set.
    Ignored when values is "enum" or the safety net is off."""
    wide = _value_mode(values) == "named"
    typed = wide and _types_on(types)
    net_on = _net_mode(safety_net) == "on" and wide
    narrow = _doubt_mode(label_doubt) == "narrow" and net_on
    full_enums = _enum_mode(enums) == "full" and wide
    property_mode = _property_mode(properties) if wide else "off"
    facts, files, skipped = _load(root, typed)
    class_ids = {c["id"] for c in facts["classes"]}
    enum_ids = {e["from"] for e in facts["inherits"] if e["to"].split(".")[-1] in _ENUM_BASES}
    if typed:                                    # Run 27: a class whose name is bound more than once where it is written is not looked up by name
        shaky = set().union(*[f["shaky"] for f in files]) if files else set()
        class_ids = {c for c in class_ids if not any(c == bad or c.startswith(bad + ".") for bad in shaky)}
        enum_ids = {e for e in enum_ids if e in class_ids}
    alias_of: dict[str, dict[str, str]] = {}     # Run 27: enum id -> alias -> the member it is another name for
    enum_nodes: dict[str, tuple] = {}
    members: dict[str, list[str]] = {}
    doubtful: dict[str, list[str]] = {}          # enum id -> names bound in its body by a statement that cannot be read ("full" only)
    doubt_at: dict[str, list[dict]] = {}         # enum id -> the "unknown" entry for each such statement
    for f, cid, node in _classes(files):
        if cid in enum_ids and not full_enums:
            members[cid] = [t.id for stmt in node.body if isinstance(stmt, ast.Assign) for t in stmt.targets
                            if isinstance(t, ast.Name) and not t.id.startswith("_")]
        elif cid in enum_ids:
            range_ok = "range" not in _scope_bindings(f["tree"].body) and "range" not in _scope_bindings(node.body)
            members[cid] = []
            for stmt in node.body:
                for t in stmt.targets if isinstance(stmt, ast.Assign) else []:
                    if isinstance(t, ast.Name):
                        if not t.id.startswith("_"):
                            members[cid].append(t.id)
                    elif isinstance(t, (ast.Tuple, ast.List)):
                        names, readable = _unpacked(t, stmt.value, range_ok)
                        names = [n for n in names if not n.startswith("_")]
                        if readable:
                            members[cid] += names
                        elif names:
                            doubtful.setdefault(cid, []).extend(names)
                            doubt_at.setdefault(cid, []).append({"kind": "enum-member", "method": None, "text": ast.unparse(stmt)[:100],
                                                                 "file": f["rel"], "line": stmt.lineno})
            enum_nodes[cid] = (f, node, range_ok)
    parents: dict[str, list[str]] = {}
    for e in facts["inherits"]:
        if e["internal"]:
            parents.setdefault(e["from"], []).append(e["to"])
    if typed:                                    # Run 27: two names for one member of an Enum
        class_nodes = {other_id: other for _, other_id, other in _classes(files)}
        outside_bases = {e["from"] for e in facts["inherits"] if not e["internal"] and e["to"].split(".")[-1] not in _ENUM_BASES}
        outside_bases |= {u["from"] for u in facts["unknown"] if u["kind"] == "inherits"}
        for cid, (f, node, range_ok) in enum_nodes.items():
            found_aliases = _enum_aliases(node, members[cid], range_ok)
            if not found_aliases:
                continue
            line, todo, sure = [], [cid], True
            while todo:
                current = todo.pop()
                if current not in line:
                    line.append(current)
                    todo += parents.get(current, [])
            for current in line:
                body = class_nodes[current].body if current in class_nodes else None
                if body is None or current in outside_bases or any(k.arg == "metaclass" or k.arg is None for k in class_nodes[current].keywords) \
                        or any(isinstance(s, (*_FUNC, ast.ClassDef)) and s.name in ("__new__", "_generate_next_value_") for s in ast.walk(class_nodes[current])) \
                        or any(isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store) and n.id in ("__new__", "_generate_next_value_")
                               for n in ast.walk(class_nodes[current])):
                    sure = False
            for alias, canonical, stmt in found_aliases:
                if alias in members[cid]:
                    members[cid].remove(alias)
                if sure:
                    alias_of.setdefault(cid, {})[alias] = canonical
                else:                            # equal values may not make an alias here: said, not guessed
                    doubtful.setdefault(cid, []).append(alias)
                    entry = {"kind": "enum-member", "method": None, "text": ast.unparse(stmt)[:100], "file": f["rel"], "line": stmt.lineno}
                    if entry not in doubt_at.setdefault(cid, []):
                        doubt_at[cid].append(entry)

    def descends(cid: str, ancestor: str) -> bool:
        todo, seen = list(parents.get(cid, [])), set()
        while todo:
            current = todo.pop()
            if current == ancestor:
                return True
            if current not in seen:
                seen.add(current)
                todo += parents.get(current, [])
        return False

    all_imports = {g["module"]: g["imports"] for g in files}

    def enum_member(expr: ast.expr | None, f, table: dict[str, list[str]] | None = None) -> tuple[str, str] | None:
        """(enum class id, member name) when expr is written as Enum.MEMBER. table: where the member
        names are looked up (the members, unless asked for the names that could not be read)."""
        table = members if table is None else table
        name = _dotted(expr) if expr is not None else None
        if not name or "." not in name:
            return None
        owner, _, member = name.rpartition(".")
        head, _, rest = owner.partition(".")
        candidates = [f"{f['module']}.{owner}"]
        if head in f["imports"]:
            candidates.append(_follow(f["imports"][head] + (f".{rest}" if rest else ""), members, all_imports))
        for candidate in candidates:
            if candidate in members and table is members and member in alias_of.get(candidate, ()):
                return candidate, alias_of[candidate][member]       # Run 27: another name for that member
            if candidate in members and member in table.get(candidate, ()):
                return candidate, member
        return None

    def ancestors(cid: str) -> list[str]:
        out, todo = [], list(parents.get(cid, []))
        while todo:
            current = todo.pop(0)
            if current not in out:
                out.append(current)
                todo += parents.get(current, [])
        return out

    # Named values other than "Enum.MEMBER". All three tables stay empty when the switch says "enum".
    consts: dict[str, tuple] = {}                         # "pkg.mod.NAME" -> ("val", (kind, value)) or ("enum", enum id, member)
    class_consts: dict[str, dict[str, tuple]] = {}        # class id -> NAME -> (kind, value)
    class_bound: dict[str, dict[str, int]] = {}           # class id -> names bound in the class body
    class_enums: dict[str, dict[str, str]] = {}           # class id -> name bound in the class body -> enum id ("full" only)

    def class_enum(owner_id: str, name: str, own_only: bool = False) -> str | None:
        """The Enum that owner.name is: from the class itself, else the nearest ancestor that binds the name."""
        for candidate in [owner_id] + ([] if own_only else ancestors(owner_id)):
            if name in class_enums.get(candidate, {}):
                return class_enums[candidate][name]
            if name in class_bound.get(candidate, {}):
                return None                               # bound there in a way that cannot be read
        return None

    def reached_member(expr: ast.expr | None, f, cid: str | None, in_class_body: bool, shadowed, cls_ok,
                       table: dict[str, list[str]]) -> tuple[str, str] | None:
        """(enum class id, member name) when expr is self.Status.X, cls.Status.X, type(self).Status.X,
        Owner.Status.X or, in a class body, Status.X with Status bound in that body."""
        if not isinstance(expr, ast.Attribute):
            return None
        owner, enum_id = expr.value, None
        if isinstance(owner, ast.Name):
            if in_class_body and cid and owner.id in class_bound.get(cid, {}):
                enum_id = class_enum(cid, owner.id, True)
        elif isinstance(owner, ast.Attribute):
            base = owner.value
            if (isinstance(base, ast.Name) and (base.id == "self" or id(base) in cls_ok)) or _is_type_of_self(base):
                enum_id = class_enum(cid, owner.attr) if cid and not in_class_body else None
            else:
                dotted = _dotted(base)
                head = dotted.partition(".")[0] if dotted else None
                if dotted and id(_head_name(base)) not in shadowed and not (in_class_body and cid and head in class_bound.get(cid, {})):
                    fulls = [f"{f['module']}.{dotted}"]
                    if head in f["imports"]:
                        fulls.append(f["imports"][head] + dotted[len(head):])
                    for full_name in fulls:
                        owner_id = _follow(full_name, class_ids, all_imports)
                        if owner_id in class_ids:
                            enum_id = class_enum(owner_id, owner.attr) if owner_id not in enum_ids else None
                            break
        if enum_id and table is members and expr.attr in alias_of.get(enum_id, ()):
            return enum_id, alias_of[enum_id][expr.attr]            # Run 27: another name for that member
        return (enum_id, expr.attr) if enum_id and expr.attr in table.get(enum_id, ()) else None

    def find_member(expr: ast.expr | None, f, cid: str | None = None, in_class_body: bool = False, shadowed=frozenset(),
                    cls_ok=frozenset(), table: dict[str, list[str]] | None = None) -> tuple[str, str] | None:
        """enum_member, and under "full" the members reached through the object or the class as well."""
        if not full_enums:
            return enum_member(expr, f)
        table = members if table is None else table
        if in_class_body and cid and isinstance(expr, ast.Attribute) and isinstance(expr.value, ast.Name) \
                and expr.value.id in class_bound.get(cid, {}):
            return reached_member(expr, f, cid, True, shadowed, cls_ok, table)      # a class body sees its own names first
        return enum_member(expr, f, table) or reached_member(expr, f, cid, in_class_body, shadowed, cls_ok, table)

    if wide:
        stored_attrs = {sub.attr for g in files for sub in ast.walk(g["tree"])
                        if isinstance(sub, ast.Attribute) and isinstance(sub.ctx, (ast.Store, ast.Del))}
        for g in files:
            for sub in ast.walk(g["tree"]):               # setattr(x, "NAME", ...) rebinds NAME as well
                if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Name) and sub.func.id in ("setattr", "delattr") \
                        and len(sub.args) > 1 and isinstance(sub.args[1], ast.Constant) and isinstance(sub.args[1].value, str):
                    stored_attrs.add(sub.args[1].value)
        if full_enums:
            for g, cid, node in _classes(files):
                class_bound[cid] = _scope_bindings(node.body)
            for g, cid, node in _classes(files):
                own = class_enums.setdefault(cid, {})
                for stmt in node.body:                    # an Enum class defined in the class body
                    if isinstance(stmt, ast.ClassDef) and f"{cid}.{stmt.name}" in members \
                            and class_bound[cid].get(stmt.name) == 1 and stmt.name not in stored_attrs:
                        own[stmt.name] = f"{cid}.{stmt.name}"
                for name, value in _name_bindings(node.body):         # Status = SomeEnum
                    dotted = _dotted(value)
                    if not dotted or class_bound[cid].get(name) != 1 or name in stored_attrs:
                        continue
                    head, _, rest = dotted.partition(".")
                    if head in class_bound[cid] and head != name:
                        if not rest and head in own:      # a second name for an Enum of this class body
                            own[name] = own[head]
                        continue
                    candidates = [f"{g['module']}.{dotted}"]
                    if head in g["imports"]:
                        candidates.append(_follow(g["imports"][head] + (f".{rest}" if rest else ""), members, all_imports))
                    for candidate in candidates:
                        if candidate in members:
                            own[name] = candidate
                            break
            for cid, bound in class_bound.items():        # a subclass that rebinds Status makes self.Status unreadable
                for ancestor in ancestors(cid):
                    for name in bound:
                        class_enums.get(ancestor, {}).pop(name, None)
        for g in files:
            counts = _scope_bindings(g["tree"].body)
            rebound = {n for sub in ast.walk(g["tree"]) if isinstance(sub, ast.Global) for n in sub.names}
            for name, value in _name_bindings(g["tree"].body):
                if counts.get(name) != 1 or name in rebound or name in stored_attrs:
                    continue                              # not bound exactly once: its value cannot be read off the code
                literal, alias = _literal(value), find_member(value, g)
                if literal and name.isupper():
                    consts[f"{g['module']}.{name}"] = ("val", literal)
                elif alias:
                    consts[f"{g['module']}.{name}"] = ("enum", *alias)
        for g, cid, node in _classes(files):
            class_bound[cid] = _scope_bindings(node.body)
            if cid in enum_ids:
                continue
            for name, value in _name_bindings(node.body):
                literal = _literal(value)
                if literal and name.isupper() and class_bound[cid].get(name) == 1 and name not in stored_attrs:
                    class_consts.setdefault(cid, {})[name] = literal
        for cid, bound in class_bound.items():            # a subclass that rebinds NAME makes self.NAME unreadable
            for ancestor in ancestors(cid):
                for name in bound:
                    class_consts.get(ancestor, {}).pop(name, None)

    machines = []
    unresolved_bases = {u["from"] for u in facts["unknown"] if u["kind"] == "inherits"}
    asked: list[dict] = []

    def receivers() -> dict:
        """Run 27. mypy's types for the receivers of attribute writes, read once and only when some write needs
        them. Empty when mypy could not analyse the package: every write is then counted as before."""
        if not asked:
            try:
                asked.append(mypy_facts.receivers(root))
            except (mypy_facts.MypyUnavailable, RuntimeError):
                asked.append({"writes": {}, "doubted": [], "lines": {}})
        return asked[0]

    where = {other_id: (g, other) for g, other_id, other in _classes(files)} if net_on else {}      # Run 25
    bound_in: dict[tuple[str, str], int] = {}    # Run 30: (module, name) -> how many places in that file bind the name
    module_bound: dict[str, dict[str, int]] = {}
    for f, cid, node in _classes(files):
        if cid in enum_ids:
            continue

        def member_of(expr: ast.expr | None, f=f) -> tuple[str, str] | None:
            return enum_member(expr, f)

        shadowed = _shadowed(node) if wide else set()
        cls_ok = {i for func in _methods(node).values() for i in _cls_names(func)} if full_enums else set()

        def class_const(owner_id: str, name: str) -> tuple | None:
            for candidate in [owner_id] + ancestors(owner_id):
                if name in class_consts.get(candidate, {}):
                    return "val", class_consts[candidate][name], f"{candidate}.{name}"
            return None

        def named_value(expr: ast.expr | None, in_class_body: bool = False, f=f, cid=cid, shadowed=shadowed, cls_ok=cls_ok) -> tuple | None:
            """("enum", enum id, member) or ("val", (kind, value), constant id or None) for a value the
            switch lets through; None for anything else. With the switch at "enum" this is member_of."""
            hit = find_member(expr, f, cid, in_class_body, shadowed, cls_ok) if full_enums else member_of(expr)
            if hit:
                return ("enum", *hit)
            if not wide or expr is None:
                return None
            literal = _literal(expr)
            if literal:
                return ("val", literal, None) if literal[0] == "str" else None     # a bare integer is not a named value
            name = _dotted(expr)
            if not name:
                return None
            owner, _, last = name.rpartition(".")
            if owner == "self":
                return class_const(cid, last)
            if id(_head_name(expr)) in shadowed:          # a parameter or local variable of the same name
                return None
            if not owner and in_class_body:               # a class body sees its own names before the module's
                if last in class_consts.get(cid, {}):
                    return "val", class_consts[cid][last], f"{cid}.{last}"
                if last in class_bound.get(cid, {}):
                    return None
            head = name.partition(".")[0]
            fulls = [f"{f['module']}.{name}"]
            if head in f["imports"]:
                fulls.append(f["imports"][head] + name[len(head):])
            for full in fulls:
                found = _follow(full, consts, all_imports)
                if found in consts:
                    return (*consts[found], found) if consts[found][0] == "val" else consts[found]
                if "." in full:
                    owner_id = _follow(full.rpartition(".")[0], class_ids, all_imports)
                    hit = class_const(owner_id, last) if owner_id in class_ids else None
                    if hit:
                        return hit
            return None

        methods = _methods(node)
        # Run 20: properties that only return one attribute. links: property -> {"attribute", "setter"}.
        links: dict[str, dict] = {}
        clashes: list[tuple[str, list[str], int]] = []
        if property_mode != "off" and "property" not in class_bound.get(cid, {}) and "property" not in _scope_bindings(f["tree"].body):
            links, clashes = _property_links(node, property_mode == "loose")
        if links:                                # a subclass that binds the property's name again: not linked
            for _, other_id, other in _classes(files):
                if descends(other_id, cid):
                    for prop in [p for p in links if p in class_bound.get(other_id, {})]:
                        del links[prop]
        behind = {link["attribute"]: prop for prop, link in links.items()}     # attribute -> its property

        def oddly_bound(g, other_id: str, other: ast.ClassDef, name: str) -> int | None:
            """Run 25. The line where the body of a class binds name to something that may be a descriptor,
            so that a write "self.name = v" may not simply store v: a def or a class of that name (a
            property the Run 20 rules did not link), or an assignment whose value holds a call or a lambda
            (property(get, set), any descriptor object). None when the class does not bind the name so,
            or makes it a property that only stores."""
            count = class_bound.get(other_id, {}).get(name, 0)
            if not count:
                return None
            defs = [s for s in other.body if isinstance(s, (*_FUNC, ast.ClassDef)) and s.name == name]
            if len(defs) == 2 and count == 2:
                if g["module"] not in module_bound:
                    module_bound[g["module"]] = _scope_bindings(g["tree"].body)
                attribute = _plain_getter(defs[0])
                if attribute is not None and attribute != name and attribute not in class_bound[other_id] \
                        and "property" not in class_bound[other_id] and "property" not in module_bound[g["module"]] \
                        and _setter_kind(defs[1], name, attribute, property_mode != "strict") in ("plain", "quiet"):
                    return None
            if defs:
                return defs[0].lineno
            todo: list[ast.AST] = list(other.body)
            lines = []
            while todo:                          # assignments anywhere in the class body, not inside its functions and classes
                stmt = todo.pop()
                if isinstance(stmt, (*_FUNC, ast.ClassDef, ast.Lambda)):
                    continue
                todo += list(ast.iter_child_nodes(stmt))
                if isinstance(stmt, (ast.Assign, ast.AnnAssign, ast.AugAssign, ast.NamedExpr)) and stmt.value is not None:
                    targets = stmt.targets if isinstance(stmt, ast.Assign) else [stmt.target]
                    if any(isinstance(n, ast.Name) and n.id == name for target in targets for n in ast.walk(target)) \
                            and any(isinstance(n, (ast.Call, ast.Lambda)) for n in ast.walk(stmt.value)) \
                            and not named_value(stmt.value, True, g, other_id, frozenset(), frozenset()):
                        lines.append(stmt.lineno)
            return min(lines) if lines else None

        def unread(names) -> dict[str, tuple[str, str]] | None:
            """Run 25. None with the safety net off. Else, for each name of a field that a write
            "self.name = value" may not simply store: name -> (kind of the unknown entry, the reason)."""
            if not net_on:
                return None
            chain = [cid] + ancestors(cid)
            for other_id in chain:
                if other_id in where and "__setattr__" in class_bound.get(other_id, {}):
                    g, other = where[other_id]
                    line = next((s.lineno for s in other.body if isinstance(s, _FUNC) and s.name == "__setattr__"), other.lineno)
                    why = (f"{other_id} defines __setattr__ ({g['rel']}:{line}): every write to a field of the object "
                           f"passes through it, and the tool does not read what it does with the value")
                    return {name: ("setattr-override", why) for name in names}
            out: dict[str, tuple[str, str]] = {}
            for name in sorted(names):
                for other_id in chain:
                    if other_id not in where or (other_id == cid and name in links):
                        continue                 # a linked property: read by the Run 20 rules
                    g, other = where[other_id]
                    line = oddly_bound(g, other_id, other, name)
                    if line is not None:
                        out[name] = ("setter-not-read", f"{name} is bound in the body of {other_id} ({g['rel']}:{line}) by a def or by a call: "
                                                        f"a write to it may pass through a setter the tool does not read")
                        break
            return out
        spelt: dict[str, set[str]] = {}          # linked property -> the names its state values are written under
        by_field: dict[str, set[str]] = {}
        by_value: dict[str, list[tuple]] = {}    # field -> (kind, value, method or None) for each write of a named value that is not an Enum member
        for name, func in methods.items():       # this class's own methods, not those of a class defined inside it
            for target, value, _ in _stores(func):
                attr = _self_attr(target)
                hit = named_value(value)
                written = attr
                if attr in behind or attr in links:       # both names stand for one field, kept under the property's name
                    attr = behind.get(attr, attr)
                    if hit:
                        spelt.setdefault(attr, set()).add(written)
                if attr and hit and hit[0] == "enum":
                    by_field.setdefault(attr, set()).add(hit[1])
                elif attr and hit:
                    by_value.setdefault(attr, []).append((*hit[1], name))
                elif attr and doubtful:                   # a member whose definition could not be read: the field is still that Enum's
                    doubt = find_member(value, f, cid, False, shadowed, cls_ok, doubtful)
                    if doubt:
                        by_field.setdefault(attr, set()).add(doubt[0])
                        if attr in links:
                            spelt.setdefault(attr, set()).add(written)
        defaults = {}
        for stmt in node.body:
            target = stmt.targets[0] if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 else getattr(stmt, "target", None) if isinstance(stmt, ast.AnnAssign) else None
            hit = named_value(getattr(stmt, "value", None), True) if isinstance(target, ast.Name) else None
            key = behind.get(target.id, target.id) if hit else None      # a default of the attribute behind a property
            if hit and key != target.id:
                spelt.setdefault(key, set()).add(target.id)
            if hit and hit[0] == "enum":
                defaults[key] = hit[1:]
                by_field.setdefault(key, set()).add(hit[1])
            elif hit:
                defaults[key] = hit
                by_value.setdefault(key, []).append((*hit[1], None))

        def linked(field: str) -> tuple:
            """For a field behind a property: the name to list it under, its names, the property names
            a write through which is unknown, and the methods to analyse. Any other field: itself."""
            link = links.get(field)
            if not link:
                return field, None, frozenset(), methods
            attribute = link["attribute"]
            shown = _Field(attribute, field) if spelt.get(field) == {attribute} else _Field(field, attribute)
            direct = link["setter"] in ("plain", "quiet")
            own = {n: fn for n, fn in methods.items() if n != field} if direct else methods    # such a setter is no entry point
            return shown, frozenset({field, attribute}), frozenset() if direct else frozenset({field}), own

        found: list[tuple[str, dict]] = []
        for field, enums in by_field.items():
            if len(enums) != 1:
                continue            # mixed enums in one field: not treated as a state field
            enum_id = next(iter(enums))
            shown, names, guarded, own_methods = linked(field)

            def state_of(expr: ast.expr | None, enum_id=enum_id) -> str | None:
                hit = named_value(expr)
                return hit[2] if hit and hit[0] == "enum" and hit[1] == enum_id else None

            default = defaults.get(field)        # a default that is not a member of this Enum counts as no default
            found.append((shown, _analyse(f, cid, node, own_methods, shown, enum_id, members[enum_id], state_of,
                                          default[1] if default and default[0] == enum_id else None, wide, names, guarded,
                                          unread(names or {field}))))
            if narrow:                           # Run 30: the states each method's own code may write
                found[-1][1]["own_writes"] = _own_writes(own_methods, shown, names or frozenset({field}), guarded, state_of, members[enum_id])
            if enum_id in alias_of:              # Run 27: the names that are a second name for one of the states
                found[-1][1]["aliases"] = dict(alias_of[enum_id])
            if enum_id in doubt_at:              # members that could not be read: said, not guessed
                listed = found[-1][1]["unknown"]
                listed += [dict(entry) for entry in doubt_at[enum_id]]
                found[-1][1]["unread_members"] = list(doubtful[enum_id])
                if not members[enum_id]:         # with no state at all the analysis has nothing to walk: list the writes here
                    for name, func in methods.items():
                        for target, _, stmt in _stores(func):
                            entry = {"kind": "write", "method": name, "text": ast.unparse(stmt)[:100], "file": f["rel"], "line": stmt.lineno}
                            if _self_attr(target) in (names or {field}) and entry not in listed:
                                listed.append(entry)
        for field, writes in by_value.items():
            if field in by_field:
                continue            # an Enum field: any other value written to it is listed there under "unknown"
            if len({w[0] for w in writes}) != 1 or len({w[:2] for w in writes}) < 2 or all(w[2] in (None, "__init__") for w in writes):
                continue            # strings mixed with integers, a single value, or nothing written after construction
            shown, names, guarded, own_methods = linked(field)
            found.append((shown, _value_machine(f, cid, node, own_methods, shown, writes[0][0], named_value, defaults.get(field),
                                                names, guarded, unread(names or {field}))))

        for field, machine in found:
            if isinstance(field, _Field):
                prop = field.other if field.other in links else str(field)
                machine["property"] = {"property": prop, "attribute": links[prop]["attribute"], "setter": links[prop]["setter"]}
            for attribute, props, line in clashes:        # two properties on one attribute: said, not merged
                if field == attribute or field in props:
                    machine["unknown"].append({"kind": "property-not-linked", "method": None, "file": f["rel"], "line": line,
                                               "text": f"properties {', '.join(props)} all return self.{attribute}"})

        for field, machine in sorted(found, key=lambda pair: str(pair[0])):
            names = {field, field.other} if isinstance(field, _Field) else {field}
            readable = frozenset()               # Run 30: the names a write to which simply stores the value, as far as the tool reads
            if narrow and "own_writes" in machine and not unread(names) and not any(u["kind"] == "property-not-linked" for u in machine["unknown"]) \
                    and not any(n in class_bound.get(other_id, {}) for _, other_id, _ in _classes(files) if descends(other_id, cid) for n in names) \
                    and not any(n in _scope_bindings(other.body) for g in files for _, other in g["local"] for n in names):
                prop = machine.get("property")
                readable = frozenset(names) - (frozenset() if prop is None or prop["setter"] in ("plain", "quiet") else frozenset({prop["property"]}))

            def written(entry: dict, g, target: ast.Attribute, value: ast.expr | None, stmt: ast.stmt, machine=machine, readable=readable) -> dict:
                """Run 30. The entry, with the state the write leaves the field in where that can be read (the module notes)."""
                dotted = _dotted(value) if value is not None and isinstance(stmt, ast.Assign) and target.attr in readable else None
                hit = enum_member(value, g) if dotted else None
                if dotted and not hit and "." not in dotted:      # a module-level name for a member: OPEN = State.OPEN
                    for full in [f"{g['module']}.{dotted}"] + ([g["imports"][dotted]] if dotted in g["imports"] else []):
                        const = _follow(full, consts, all_imports)
                        if consts.get(const, ("",))[0] == "enum":
                            hit = consts[const][1:]
                            break
                if hit and hit[0] == machine["enum"] and hit[1] in machine["states"]:
                    counted = bound_in.setdefault((g["module"], dotted.partition(".")[0]), _bound_times(g["tree"], dotted.partition(".")[0]))
                    if counted == 1:
                        entry["writes"] = hit[1]
                return entry

            # writes to this field name from outside the class, or from a subclass
            for g, other_id, other in _classes(files):
                if other_id != cid and not descends(other_id, cid):
                    continue
                if other_id == cid:
                    continue
                for target, value, stmt in _stores(other):
                    if _self_attr(target) in names:
                        machine["unknown"].append(written({"kind": "subclass-write", "method": None, "text": ast.unparse(stmt), "file": g["rel"], "line": stmt.lineno},
                                                          g, target, value, stmt))
            for g in files if typed else []:     # Run 27: a class written inside a function that is, or may be, a subclass
                for other_id, other in g["local"]:
                    if descends(other_id, cid) or other_id in unresolved_bases:
                        for target, _, stmt in _stores(other):
                            entry = {"kind": "subclass-write", "method": None, "text": ast.unparse(stmt), "file": g["rel"], "line": stmt.lineno}
                            if _self_attr(target) in names and entry not in machine["unknown"]:
                                machine["unknown"].append(entry)
            for g in files:
                for target, value, stmt in _stores(g["tree"]):
                    if target.attr in names and _self_attr(target) is None:
                        entry = written({"kind": "outside-write", "method": None, "text": ast.unparse(stmt), "file": g["rel"], "line": stmt.lineno},
                                        g, target, value, stmt)
                        if typed:                # Run 27: what mypy says the receiver is
                            receiver = receivers()["writes"].get(f"{g['rel']}:{target.lineno}:{target.col_offset}:{target.attr}")
                            involved = set(receiver["classes"]) | {cid} if receiver else set()
                            if receiver and not involved & set(receivers()["doubted"]):
                                if not _related(cid, receiver, receivers()["lines"]):
                                    machine.setdefault("set_aside", []).append({**entry, "receiver": receiver["classes"], "read_by": "mypy (unproved)"})
                                    continue
                                entry["receiver"] = receiver["classes"]
                        machine["unknown"].append(entry)
            for gone in skipped:                 # Run 27: a file nobody read may write the field
                machine["unknown"].append({"kind": "unreadable-file", "method": None, "file": gone["file"], "line": gone["line"],
                                           "text": f"{gone['file']} could not be read ({gone['reason']}); it may write this field"})
            machine["unknown"].sort(key=lambda u: (u["file"], u["line"], u["kind"]))
            machines.append(machine)
    return machines


class _Ctx:
    def __init__(self, method: str, record: bool, stack: tuple[str, ...] = ()) -> None:
        self.method, self.record, self.stack = method, record, stack
        self.returns: set[str] = set()
        self.raised: set[str] = set()
        self.loop: set[str] = set()
        self.params: frozenset = frozenset()     # Run 25: the parameters whose value the call being followed fixes
        self.depth = 0                           # Run 25: how many tests of such names enclose the statement being read


def _exits(stmts: list[ast.stmt]) -> bool:
    return bool(stmts) and isinstance(stmts[-1], (ast.Raise, ast.Return, ast.Continue, ast.Break))


def _value_machine(f, cid, node, methods, field, kind, named_value, default, all_names=None, guarded=frozenset(), net=None) -> dict:
    """The state machine of a field that holds strings or integer constants, not Enum members.
    Its states: every such value the class writes to the field or tests it against, in source order.
    all_names, guarded: the "names" and "guarded" of _analyse (Run 20)."""
    every = all_names or frozenset({field})
    seen: dict[tuple, dict] = {}                 # (kind, value) -> how the code spells it
    tested = False

    def add(expr: ast.expr | None, hit: tuple | None = None) -> bool:
        hit = hit or named_value(expr)
        if not hit or hit[0] != "val" or hit[1][0] != kind:
            return False
        entry = seen.setdefault(hit[1], {"value": hit[1][1], "constants": [], "literal": False})
        if hit[2] is None:
            entry["literal"] = True
        elif hit[2] not in entry["constants"]:
            entry["constants"].append(hit[2])
        return True

    if default:
        add(None, default)
    for func in methods.values():
        places = []
        for target, value, stmt in _stores(func):
            if _self_attr(target) in every and value is not None:
                places.append((stmt.lineno, stmt.col_offset, [value], False))
        for sub in ast.walk(func):
            if isinstance(sub, ast.Compare) and len(sub.ops) == 1:
                left, op, right = sub.left, sub.ops[0], sub.comparators[0]
                if _self_attr(right) in every and isinstance(op, (ast.Is, ast.IsNot, ast.Eq, ast.NotEq)):
                    left, right = right, left
                if _self_attr(left) in every:
                    if isinstance(op, (ast.Is, ast.IsNot, ast.Eq, ast.NotEq)):
                        places.append((sub.lineno, sub.col_offset, [right], True))
                    elif isinstance(op, (ast.In, ast.NotIn)) and isinstance(right, (ast.Tuple, ast.List, ast.Set)):
                        places.append((sub.lineno, sub.col_offset, list(right.elts), True))
        for _, _, exprs, is_test in sorted(places, key=lambda p: p[:2]):
            for expr in exprs:
                if add(expr) and is_test:
                    tested = True

    names: dict[tuple, str] = {}
    taken = {START, _UNSET, ""}
    for key, entry in seen.items():
        tries = [entry["constants"][0].rpartition(".")[2], entry["constants"][0]] if entry["constants"] else [key[1], repr(key[1])]
        name = next((t for t in tries if t not in taken), None)
        count = 1
        while name is None:
            count += 1
            name = f"{tries[-1]}#{count}" if f"{tries[-1]}#{count}" not in taken else None
        taken.add(name)
        names[key] = name

    def state_of(expr: ast.expr | None) -> str | None:
        hit = named_value(expr)
        return names.get(hit[1]) if hit and hit[0] == "val" else None

    label = "string values" if kind == "str" else "integer constants"
    machine = _analyse(f, cid, node, methods, field, label, list(names.values()), state_of,
                       names[default[1]] if default else None, True, every if len(every) > 1 else None, guarded, net)
    machine["values"] = {"kind": kind, "tested_in_class": tested,
                         "names": {names[key]: entry for key, entry in seen.items()},
                         "not_plain_words": [n for n in names.values() if not _PLAIN.match(n)]}
    return machine


def _analyse(f, cid, node, methods, field, enum_id, states, state_of, default, wide=False, names=None, guarded=frozenset(),
             net=None) -> dict:
    """names (Run 20): every name of the field, when a property and the attribute behind it are one
    field; None for a field with one name. guarded: those of the names a write to which is not a
    plain write (a property with no setter, or with a setter that is more than one assignment).
    net (Run 25): None with the safety net off; else the names of the field a write to which may not
    simply store the value, each with (kind of unknown entry, reason). See the module notes."""
    ALL = frozenset(states)
    rel = f["rel"]
    transitions: dict[tuple[str, str, str], int] = {}
    unknown: list[dict] = []
    every = names or frozenset({field})
    writers = _writers(methods, field, wide, names)
    net_on = net is not None
    odd = net or {}
    solid: set[tuple[str, str, str]] = set()                 # Run 25: transitions recorded at least once with no doubt
    doubtful: dict[tuple[str, str, str], tuple] = {}         # Run 25: transition -> (the write, the reason), first doubtful recording
    why: list = [None]                                       # Run 25: the latest reason for doubt met: (kind, text, line)
    events = [0]                                             # Run 25: counts the doubtful things met so far

    def note(kind: str, method: str | None, stmt: ast.AST, because: str | None = None) -> None:
        entry = {"kind": kind, "method": method, "text": ast.unparse(stmt)[:100], "file": rel, "line": stmt.lineno}
        if because is not None:
            entry["because"] = because
        if entry not in unknown:
            unknown.append(entry)

    def switch(expr: ast.AST | None, ctx: _Ctx) -> str | None:
        """Run 25. The first name in expr that is a parameter fixed by the call being followed, if any."""
        if not ctx.params or expr is None:
            return None
        return next((n.id for n in ast.walk(expr) if isinstance(n, ast.Name) and n.id in ctx.params), None)

    def enter(name: str, test: ast.AST, ctx: _Ctx) -> None:
        ctx.depth += 1
        events[0] += 1
        why[0] = ("argument-switched", f"reached while following the call self.{ctx.stack[-1]}(...), on a path chosen by a test of its "
                                       f"parameter {name!r} ({ast.unparse(test)[:60]!r}, {rel}:{test.lineno}); the call fixes that "
                                       f"parameter (not passed, or passed as a literal) and the tool does not work out the test, so it "
                                       f"cannot say which way the path goes", test.lineno)

    def any_state(cur: frozenset, ctx: _Ctx) -> frozenset:
        """The states after a write that could not be read."""
        if net_on and (ctx.depth or (cur and all(s.endswith(_DOUBT) for s in cur))):
            return _doubted(ALL)
        return ALL

    def switched(outs: list, ctx: _Ctx) -> frozenset | None:
        """Run 25. The states after a statement whose branches an argument chooses between: a state is
        held for sure only when every branch ends with it held for sure; when a branch does not come
        back at all (it returns, raises, or cannot be entered), nothing after it is sure."""
        kept = [o for o in outs if o is not None]
        if not kept:
            return None
        union = _tidy(frozenset().union(*kept))
        if len(kept) < len(outs):
            result = _doubted(union)
        else:
            result = frozenset(s if not s.endswith(_DOUBT) and all(s in o for o in kept) else _sure(s) + _DOUBT for s in union)
        if any(s.endswith(_DOUBT) for s in result):
            events[0] += 1
        return result

    def cond(test: ast.expr, cur: frozenset) -> tuple[frozenset, frozenset]:
        if isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not):
            t, fl = cond(test.operand, cur)
            return fl, t
        if isinstance(test, ast.BoolOp):
            if isinstance(test.op, ast.And):
                true, false = cur, frozenset()
                for value in test.values:
                    t, fl = cond(value, true)
                    true, false = t, false | fl
                return true, false
            true, false = frozenset(), cur
            for value in test.values:
                t, fl = cond(value, false)
                true, false = true | t, fl
            return true, false
        if isinstance(test, ast.Compare) and len(test.ops) == 1:
            left, op, right = test.left, test.ops[0], test.comparators[0]
            if _self_attr(right) in every and isinstance(op, (ast.Is, ast.IsNot, ast.Eq, ast.NotEq)):
                left, right = right, left
            if _self_attr(left) in every:
                chosen = None
                if isinstance(op, (ast.Is, ast.IsNot, ast.Eq, ast.NotEq)) and state_of(right):
                    chosen = {state_of(right)}
                elif isinstance(op, (ast.In, ast.NotIn)) and isinstance(right, (ast.Tuple, ast.List, ast.Set)):
                    named = [state_of(e) for e in right.elts]
                    chosen = set(named) if all(named) else None
                if chosen is not None:
                    inside = frozenset(s for s in cur if _sure(s) in chosen)       # _sure changes nothing with the safety net off
                    outside = cur - inside
                    return (outside, inside) if isinstance(op, (ast.IsNot, ast.NotEq, ast.NotIn)) else (inside, outside)
        return cur, cur

    def join(*outs: frozenset | None) -> frozenset | None:
        kept = [o for o in outs if o is not None]
        return _tidy(frozenset().union(*kept)) if kept else None

    def inline(name: str, cur: frozenset, ctx: _Ctx, at: ast.AST) -> frozenset | None:
        if name in ctx.stack or len(ctx.stack) > 8:
            note("recursion", ctx.method, at)
            return any_state(cur, ctx)
        sub = _Ctx(ctx.method, ctx.record, ctx.stack + (name,))
        if net_on:
            sub.params, sub.depth = (_fixed_parameters(methods[name], at) if isinstance(at, ast.Call) else frozenset()), ctx.depth
        out = run(methods[name].body, cur, sub)
        ctx.raised |= sub.raised
        result = _tidy((out or frozenset()) | sub.returns)
        return frozenset(result) if result else None

    def after_calls(node: ast.AST | None, cur: frozenset, ctx: _Ctx) -> frozenset | None:
        if node is None:
            return cur
        calls = [sub for sub in ast.walk(node) if isinstance(sub, ast.Call) and _self_attr(sub.func) in writers]
        # Run 25: a call that an "and", "or", conditional expression or comprehension may skip, in an expression that reads an argument
        name = switch(node, ctx) if calls and any(isinstance(sub, (ast.BoolOp, ast.IfExp, ast.comprehension)) for sub in ast.walk(node)) else None
        if name:
            enter(name, node, ctx)
        for sub in calls:
            cur = inline(sub.func.attr, cur, ctx, sub)
            if cur is None:
                break
        if name:
            ctx.depth -= 1
            cur = _doubted(cur) if cur else cur
        return cur

    def targets_in(stmts: list[ast.stmt]) -> frozenset:
        found = set()
        for stmt in stmts:
            for target, value, _ in _stores(stmt):
                if _self_attr(target) in every:
                    if state_of(value) is None or _self_attr(target) in guarded or _self_attr(target) in odd:
                        return ALL
                    found.add(state_of(value))
            for sub in ast.walk(stmt):
                if isinstance(sub, ast.Call) and _self_attr(sub.func) in writers:
                    return ALL
        return frozenset(found)

    def simple(stmt: ast.stmt, cur: frozenset, ctx: _Ctx) -> frozenset | None:
        cur = after_calls(stmt, cur, ctx)
        if cur is None:
            return None
        for sub in ast.walk(stmt):
            if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Name) and sub.func.id == "setattr" and sub.args \
                    and isinstance(sub.args[0], ast.Name) and sub.args[0].id == "self":
                named = sub.args[1].value if len(sub.args) > 1 and isinstance(sub.args[1], ast.Constant) else None
                if named is None or named in every:
                    note("setattr", ctx.method, stmt)
                    cur = any_state(cur, ctx)
        for target, value, _ in _stores(stmt):
            if _self_attr(target) not in every:
                continue
            new = state_of(value)
            if _self_attr(target) in guarded:     # through a property whose setter is not one plain assignment, or is missing
                note("property-write", ctx.method, stmt)
                cur = any_state(cur, ctx)
            elif _self_attr(target) in odd:       # Run 25: through a setter or a __setattr__ that is not read
                kind, because = odd[_self_attr(target)]
                note(kind, ctx.method, stmt, because)
                if not ctx.record:                # while reading __init__: what the field holds after it is not known
                    cur = _doubted({_UNSET}) if any_state(cur, ctx) != ALL else frozenset({_UNSET})
                else:
                    cur = any_state(cur, ctx)
            elif new is None:
                note("write", ctx.method, stmt)
                cur = any_state(cur, ctx)
            else:
                risky = net_on and ctx.depth > 0
                if ctx.record:
                    for old in sorted(cur):
                        key = (_sure(old), new, ctx.method)
                        transitions.setdefault(key, stmt.lineno)
                        if risky or old.endswith(_DOUBT):
                            doubtful.setdefault(key, (stmt, why[0]))
                        else:
                            solid.add(key)
                if risky or (net_on and cur and all(old.endswith(_DOUBT) for old in cur)):
                    events[0] += 1
                    cur = _doubted({new})
                else:
                    cur = frozenset({new})
        return cur

    def run(stmts: list[ast.stmt], cur: frozenset | None, ctx: _Ctx) -> frozenset | None:
        for stmt in stmts:
            if not cur:
                return None
            if isinstance(stmt, (*_FUNC, ast.ClassDef)):
                if any(_self_attr(t) in every for t, _, _ in _stores(stmt)):
                    note("nested-write", ctx.method, stmt)
                    cur = any_state(cur, ctx)
            elif isinstance(stmt, ast.If):
                cur = after_calls(stmt.test, cur, ctx)
                if cur is None:
                    return None
                true, false = cond(stmt.test, cur)
                name = switch(stmt.test, ctx)
                if name:                          # Run 25: an argument chooses the branch
                    enter(name, stmt.test, ctx)
                    outs = [run(stmt.body, true, ctx), run(stmt.orelse, false, ctx) if stmt.orelse else (false or None)]
                    ctx.depth -= 1
                    cur = switched(outs, ctx)
                else:
                    cur = join(run(stmt.body, true, ctx), run(stmt.orelse, false, ctx) if stmt.orelse else (false or None))
            elif isinstance(stmt, _LOOPS):
                head = getattr(stmt, "test", None) or getattr(stmt, "iter", None)
                entry = after_calls(head, cur, ctx)
                if entry is None:
                    return None
                name, before = switch(head, ctx), events[0]
                if name:                          # Run 25: an argument decides whether, or how often, the body runs
                    enter(name, head, ctx)
                saved, ctx.loop = ctx.loop, set()
                while True:
                    out = run(stmt.body, entry, ctx)
                    grown = _tidy(entry | (out or frozenset()) | ctx.loop)
                    if grown == entry:
                        break
                    entry = frozenset(grown)
                ctx.loop = saved
                if name:
                    ctx.depth -= 1
                cur = join(entry, run(stmt.orelse, entry, ctx) if stmt.orelse else None)
                if name and cur and events[0] != before + 1:      # something doubtful happened in the body
                    cur = _doubted(cur)
            elif isinstance(stmt, (ast.Try, getattr(ast, "TryStar", ast.Try))):
                saved, ctx.raised = ctx.raised, set()
                before = events[0]
                body_out = run(stmt.body, cur, ctx)
                written = targets_in(stmt.body)
                if net_on and (ctx.depth or events[0] != before):      # Run 25: a write in the body may be one in doubt
                    written = _doubted(written)
                middle = _tidy(frozenset(cur | written | ctx.raised))
                outs = [run(stmt.orelse, body_out, ctx) if stmt.orelse else body_out]
                outs += [run(handler.body, middle, ctx) for handler in stmt.handlers]
                ctx.raised |= saved
                cur = join(*outs)
                if stmt.finalbody:
                    done = run(stmt.finalbody, cur if cur else middle, ctx)
                    cur = done if cur else None
            elif isinstance(stmt, (ast.With, ast.AsyncWith)):
                cur = run(stmt.body, cur, ctx)
            elif isinstance(stmt, ast.Match):
                name = switch(stmt.subject, ctx) or next((n for n in (switch(case.guard, ctx) for case in stmt.cases) if n), None)
                if name:                          # Run 25: an argument chooses the case
                    enter(name, stmt.subject, ctx)
                    outs = [cur] + [run(case.body, cur, ctx) for case in stmt.cases]
                    ctx.depth -= 1
                    cur = switched(outs, ctx)
                else:
                    cur = join(cur, *[run(case.body, cur, ctx) for case in stmt.cases])
            elif isinstance(stmt, ast.Return):
                cur = after_calls(stmt.value, cur, ctx)
                ctx.returns |= (_doubted(cur) if ctx.depth else cur) if cur else set()
                return None
            elif isinstance(stmt, ast.Raise):
                ctx.raised |= _doubted(cur) if ctx.depth else cur
                return None
            elif isinstance(stmt, (ast.Break, ast.Continue)):
                ctx.loop |= _doubted(cur) if ctx.depth else cur
                return None
            else:
                cur = simple(stmt, cur, ctx)
        return cur or None

    called_inside = {c.func.attr for func in methods.values() for c in ast.walk(func) if isinstance(c, ast.Call) and _self_attr(c.func)}
    for name, func in methods.items():
        helper = name.startswith("_") and not name.startswith("__") and name in called_inside
        if name == "__init__" or helper or name not in writers:
            continue
        run(func.body, ALL, _Ctx(name, True))

    start = frozenset({default}) if default else frozenset({_UNSET})
    if "__init__" in methods:
        ctx = _Ctx("__init__", False)
        why[0] = None
        out = run(methods["__init__"].body, start, ctx)
        start = _tidy(frozenset((out or frozenset()) | ctx.returns))
    in_doubt = [_sure(s) for s in start if s.endswith(_DOUBT) and _sure(s) != _UNSET]      # Run 25; always empty with the safety net off
    start = frozenset(_sure(s) for s in start)
    initial = sorted(start - {_UNSET}, key=states.index)
    if _UNSET in start or not start:
        unknown.append({"kind": "initial", "method": "__init__" if "__init__" in methods else None,
                        "text": f"{field} may not be set when the object is created", "file": rel, "line": node.lineno})

    machine = {
        "class": cid, "field": field, "enum": enum_id, "file": rel, "line": node.lineno,
        "states": list(states), "initial": initial,
        "transitions": [{"from": a, "to": b, "method": m, "file": rel, "line": line}
                        for (a, b, m), line in sorted(transitions.items(), key=lambda kv: (states.index(kv[0][0]), states.index(kv[0][1]), kv[0][2]))],
        "unknown": unknown,
    }
    if not net_on:
        return machine
    # Run 25. The transitions (and initial states) every recording of which was in doubt: still listed above, and listed
    # again here, so that the check does not give them as facts. Each has an unknown entry that says why.
    unvouched = []
    for s in sorted(in_doubt, key=states.index):
        kind, because, line = why[0]
        unvouched.append({"from": START, "to": s, "method": "__init__", "file": rel, "line": line, "kind": kind})
        entry = {"kind": kind, "method": "__init__", "text": f"{field} may or may not start as {s}", "file": rel, "line": line, "because": because}
        if entry not in unknown:
            unknown.append(entry)
    for (a, b, m), (stmt, reason) in sorted(doubtful.items(), key=lambda kv: (states.index(kv[0][0]), states.index(kv[0][1]), kv[0][2])):
        if (a, b, m) in solid:
            continue
        because = reason[1]
        unvouched.append({"from": a, "to": b, "method": m, "file": rel, "line": transitions[(a, b, m)], "kind": "argument-switched"})
        note("argument-switched", m, stmt, because)
    if unvouched:
        machine["unvouched"] = unvouched
    return machine


def slice_field(root: str | Path, class_name: str, field: str, types: str | None = None) -> dict:
    """The lines of a class that can affect one field: each write, the tests that
    decide whether it is reached, and the local assignments those depend on."""
    _, files, _ = _load(root, _types_on(types))
    matches = [(f, cid, node) for f, cid, node in _classes(files) if cid == class_name or cid.split(".")[-1] == class_name]
    if len(matches) != 1:
        raise LookupError(f"{len(matches)} classes match {class_name!r}")
    f, cid, node = matches[0]
    methods = _methods(node)
    writers = _writers(methods, field)
    keep: set[int] = {node.lineno}
    other_fields: set[str] = set()
    used: list[str] = []

    def header(stmt: ast.stmt) -> range:
        first = stmt.body[0].lineno if getattr(stmt, "body", None) else stmt.end_lineno + 1
        return range(stmt.lineno, max(stmt.lineno + 1, first))

    def is_seed(stmt: ast.stmt) -> bool:
        if any(_self_attr(t) == field for t, _, _ in _stores(stmt)):
            return True
        return any(isinstance(c, ast.Call) and _self_attr(c.func) in writers for c in ast.walk(stmt))

    def names_in(expr: ast.AST | None) -> set[str]:
        if expr is None:
            return set()
        for sub in ast.walk(expr):
            attr = _self_attr(sub)
            if attr and attr != field and isinstance(sub.ctx, ast.Load) and attr not in methods:
                other_fields.add(attr)
        return {n.id for n in ast.walk(expr) if isinstance(n, ast.Name) and n.id != "self"}

    def visit(stmts: list[ast.stmt], wanted: set[str]) -> bool:
        """Mark the lines of this block that matter; True if the block holds a write."""
        found = False
        for index, stmt in enumerate(stmts):
            compound = hasattr(stmt, "body") and not isinstance(stmt, (*_FUNC, ast.ClassDef))
            if compound:
                inner = visit(stmt.body, wanted)
                for part in ("orelse", "finalbody"):
                    block = getattr(stmt, part, [])
                    if block and visit(block, wanted):
                        inner = True
                        if not (len(block) == 1 and isinstance(block[0], ast.If) and part == "orelse"):
                            keep.add(block[0].lineno - 1)          # the "else:" or "finally:" line
                for handler in getattr(stmt, "handlers", []):
                    if visit(handler.body, wanted):
                        inner = True
                        keep.update(range(handler.lineno, handler.body[0].lineno))
                hit = inner
            else:
                hit = is_seed(stmt)
                if hit:
                    keep.update(range(stmt.lineno, stmt.end_lineno + 1))
                    wanted |= names_in(stmt)
            if not hit:
                continue
            found = True
            if compound:
                keep.update(header(stmt))
                wanted |= names_in(getattr(stmt, "test", None)) | names_in(getattr(stmt, "iter", None))
            for earlier in stmts[:index]:          # guards: an earlier test that can leave the method
                if isinstance(earlier, ast.If) and (_exits(earlier.body) or _exits(earlier.orelse)):
                    keep.update(header(earlier))
                    wanted |= names_in(earlier.test)
                    for block in (earlier.body, earlier.orelse):
                        if _exits(block):
                            keep.update(range(block[-1].lineno, block[-1].end_lineno + 1))
        return found

    included = []
    for name, func in methods.items():
        if name not in writers:
            continue
        wanted: set[str] = set()
        if not visit(func.body, wanted):
            continue
        included.append(name)
        keep.update(range(func.lineno, func.body[0].lineno))
        changed = True
        while changed:                               # local assignments the kept tests and values depend on
            changed = False
            for stmt in ast.walk(func):
                if isinstance(stmt, (ast.Assign, ast.AnnAssign, ast.AugAssign)) and stmt.lineno not in keep:
                    targets = stmt.targets if isinstance(stmt, ast.Assign) else [stmt.target]
                    if any(isinstance(t, ast.Name) and t.id in wanted for t in targets):
                        keep.update(range(stmt.lineno, stmt.end_lineno + 1))
                        wanted |= names_in(stmt)
                        changed = True
        used.append(name)

    lines = sorted(n for n in keep if node.lineno <= n <= node.end_lineno and f["lines"][n - 1].strip()
                   and not f["lines"][n - 1].strip().startswith(('"""', "'''")))
    text, previous = [], None
    for n in lines:
        if previous is not None and n != previous + 1:
            text.append("      ...")
        text.append(f"{n:>4}  {f['lines'][n - 1]}")
        previous = n
    return {"class": cid, "field": field, "file": f["rel"], "lines": lines, "methods": included,
            "also_depends_on_fields": sorted(other_fields), "text": "\n".join(text)}
