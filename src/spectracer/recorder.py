"""Run-time recorder: the changes of one state field that were seen while a program ran.

    from spectracer.recorder import record, compare, render

    with record(Order, "status") as seen:
        run_my_scenario()                    # your own code, run as usual
    for row in seen: ...                     # {"from": "NEW", "to": "PAID", "method": "pay", "count": 1, ...}
    print(render(compare(diagram_text, seen)))

This is a fourth kind of evidence, apart from everything the check does: "seen in a run". A
transition listed here happened at least once in the run that was recorded; one that is absent was
"not seen" in that run, which says nothing about whether the code can do it. Nothing here goes to
Lean, to the check or to the report, and no result of theirs changes.

Standard library only, built on sys.monitoring (Python 3.12 and later). On an older Python the
module imports cleanly, AVAILABLE is False and record() raises RecorderUnavailable, which says so.

How it works
  1. A global "function starts" event (PY_START, and PY_RESUME for generators) fires the first time
     each code object runs. The recorder looks through its bytecode for "STORE_ATTR <field>", the
     instruction behind "something.<field> = value". Code without one is switched off at once
     (sys.monitoring.DISABLE) and costs nothing more. Code already running when recording starts,
     and the methods of the class and of its subclasses, are looked through at the start.
  2. In code that has such a store, an instruction event is kept at exactly two places per store: the
     store itself and the instruction after it. Every other instruction is switched off the first
     time it runs.
  3. At the store, before it runs, the recorder works out which object is written to. It finds
     the target "owner.<field>" in the source by the position Python keeps for the instruction and
     evaluates the owner WITHOUT running any code: a plain name, attributes read straight from the
     instance (dict or slot) or plain class attributes, and indexing of a real list, tuple or dict
     by a constant or a plain name. With no source (code made by exec, as dataclasses do) only a
     plain name is read, from the bytecode. If the owner is an instance of the chosen class (or of
     a subclass), the field's value is read: the value before.
  4. At the instruction after the store the value is read again: the value after. The pair is
     counted under (from, to, method, called_from, written_in). A store that raises does not get
     there: an event is kept as well at each exception handler that covers a store, and a store
     whose frame was left by the exception is closed at the next store or when recording stops.

What is recorded
  from, to     Enum members by member name, as the state check names them; strings as themselves;
               anything else by repr (so an integer constant shows as its number, not as the
               constant's name). A field that had no value before the write has from "[*]", the
               start marker of a state diagram. A class-level default (status = Status.NEW in the
               class body) is not a write, so no "[*]" row is recorded for it, and a first write
               of that same value in __init__ (a dataclass field with a default) is X --> X.
  method       the nearest frame, from the write outwards, whose code is a method of the object's
               class: defined in the class, inherited, or defined in a subclass (functions,
               static and class methods, property accessors, and what functools.wraps wraps).
               None when no such frame is on the stack: the write came from outside the class.
  called_from  when "method" is a private helper (one leading underscore) or a property accessor:
               the nearest method of the class above it on the stack that is neither. The state
               check names a transition after that caller, so both names are kept. Else None.
  written_in   None when the write stands in "method" itself; otherwise the qualified name of the
               function that holds the write ("<module>" for module-level code).
  count        how many times.

A write of the value the field already holds
  The state check reads "self.status = CANCELLED" on a cancelled order as the transition
  CANCELLED --> CANCELLED. The recorder does the same: a store that completed on a plain attribute
  or slot is recorded as X --> X. The one exception is a field that is a property (or another data
  descriptor) of the class: there a setter may quietly keep the old value, and the recorder cannot
  tell that from a write of the same value, so nothing is recorded as a transition and the place is
  listed in Recording.unchanged instead. A store that raised is recorded only if the value did
  change (a setter that stored and then raised).

Limits (each is a way a real change is NOT seen; none makes the recorder list a change that did
not happen, with the one caveat under threads)
  - Writes that are not a "STORE_ATTR <field>" in Python code: setattr(obj, name, value),
    obj.__dict__[name] = value, object.__setattr__, vars(obj).update, del obj.field, and any write
    made from C code. A frozen dataclass sets its fields this way.
  - A property and the attribute behind it are two names here. record(cls, "_state") sees the
    store inside the setter (method: the property's name; called_from: the method that used it);
    record(cls, "state") sees the stores written as "x.state = ...". Neither sees the other.
  - An owner the recorder cannot read without running code (a call, a computed index, a property
    in the chain) is not guessed: the place is listed in Recording.unresolved and no transition is
    recorded for it.
  - Reading the value of a field that is a property runs its getter, twice per write.
  - A write to the class itself (Order.status = X) is not an object's change and is not recorded.
  - Threads: events from all threads are recorded together. If another thread writes the same
    object between a store and the instruction after it, the "to" value read is the later one;
    a store of one thread still inside a setter when another thread stores may be closed early.
  - The value before is read just before the store; a change made unseen (first limit) between two
    seen writes shows up only as the next row's "from".
  - start() calls sys.monitoring.restart_events(), which re-arms switched-off events of every
    monitoring tool in the process (harmless, but other tools get those events once more).
  - Tested on CPython 3.12 only.

After recording stops (also when the recorded code raises) every event is switched off, the
callbacks are removed and the tool id is freed.
"""
from __future__ import annotations

import ast
import dis
import enum
import linecache
import sys
import types
from contextlib import contextmanager

AVAILABLE = hasattr(sys, "monitoring")
SEEN = "seen in a run"
NOT_SEEN = "not seen"
START = "[*]"
_TOOL_NAME = "spectracer.recorder"
_MISSING = object()
_NAME_LOADS = ("LOAD_FAST", "LOAD_FAST_CHECK", "LOAD_FAST_BORROW", "LOAD_NAME", "LOAD_GLOBAL", "LOAD_DEREF")


class RecorderUnavailable(RuntimeError):
    """Recording cannot be done on this Python, or no monitoring tool id is free."""


class _Unreadable(Exception):
    """The owner of a write cannot be read without running code."""


class Recording(list):
    """The transitions seen in one recording: a list of dicts with the keys "from", "to",
    "method", "count", "called_from" and "written_in", in the order first seen. Filled when
    recording stops.

    subject      "Class.field", as a state diagram's title names it
    evidence     "seen in a run": the only thing a row claims
    unresolved   stores to a field of this name whose object could not be read without running
                 code: [{"file", "line", "written_in", "count", "why"}]. Not counted anywhere.
    unchanged    stores through a property that left the value as it was:
                 [{"value", "method", "called_from", "written_in", "count"}]. Not transitions.
    """

    def __init__(self, cls: type, field: str) -> None:
        super().__init__()
        self.subject = f"{cls.__name__}.{field}"
        self.class_name = f"{cls.__module__}.{cls.__qualname__}"
        self.field = field
        self.evidence = SEEN
        self.unresolved: list[dict] = []
        self.unchanged: list[dict] = []


def _name(value: object) -> str:
    if value is _MISSING:
        return START
    if isinstance(value, enum.Enum) and isinstance(getattr(value, "name", None), str):
        return value.name
    if isinstance(value, str):
        return value
    try:
        text = repr(value)
    except Exception:
        text = f"<{type(value).__name__}>"
    return text if len(text) <= 80 else text[:77] + "..."


def _class_entry(owner_type: type, name: str) -> object:
    for klass in owner_type.__mro__:
        entry = klass.__dict__.get(name, _MISSING)
        if entry is not _MISSING:
            return entry
    return _MISSING


def _is_data_descriptor(entry: object) -> bool:
    kind = type(entry)
    return hasattr(kind, "__set__") or hasattr(kind, "__delete__")


def _static_attr(base: object, name: str) -> object:
    """base.name, read without running any code; _Unreadable when that is not possible."""
    if isinstance(base, type):
        raise _Unreadable("an attribute of a class")
    entry = _class_entry(type(base), name)
    if entry is not _MISSING and _is_data_descriptor(entry):
        if isinstance(entry, types.MemberDescriptorType):            # a slot
            try:
                return entry.__get__(base, type(base))
            except AttributeError:
                raise _Unreadable(f"the slot {name} is empty") from None
        raise _Unreadable(f"{name} is a property or another descriptor")
    try:
        own = object.__getattribute__(base, "__dict__")
    except Exception:
        own = None
    if isinstance(own, dict) and name in own:
        return own[name]
    if entry is not _MISSING and not hasattr(type(entry), "__get__"):
        return entry
    raise _Unreadable(f"the attribute {name} cannot be read without running code")


def _lookup(frame: types.FrameType, name: str) -> object:
    for scope in (frame.f_locals, frame.f_globals, frame.f_builtins):
        if name in scope:
            return scope[name]
    raise _Unreadable(f"the name {name} is not bound")


def _evaluate(node: ast.expr, frame: types.FrameType) -> object:
    """The value of a simple owner expression, read without running any code."""
    if isinstance(node, ast.Name):
        return _lookup(frame, node.id)
    if isinstance(node, ast.Attribute):
        return _static_attr(_evaluate(node.value, frame), node.attr)
    if isinstance(node, ast.Subscript):
        base = _evaluate(node.value, frame)
        if type(base) not in (list, tuple, dict):
            raise _Unreadable("indexing of something that is not a plain list, tuple or dict")
        index = node.slice
        if isinstance(index, ast.UnaryOp) and isinstance(index.op, ast.USub) and isinstance(index.operand, ast.Constant):
            key = index.operand.value
            key = -key if type(key) is int else _MISSING
        elif isinstance(index, ast.Constant):
            key = index.value
        elif isinstance(index, ast.Name):
            key = _lookup(frame, index.id)
        else:
            raise _Unreadable("a computed index")
        if type(key) not in (int, str):
            raise _Unreadable("an index that is not a plain int or str")
        try:
            return base[key]
        except (LookupError, TypeError):
            raise _Unreadable("the index is not there") from None
    raise _Unreadable(f"the owner is a {type(node).__name__} expression")


_STORE_NODES: dict[str, dict] = {}        # file name -> {(line, end line, column, end column): owner expression}


def _owners_in(filename: str) -> dict:
    """The owner expression of every attribute store in a source file, by position; {} with no source."""
    found = _STORE_NODES.get(filename)
    if found is None:
        found = {}
        try:
            tree = ast.parse("".join(linecache.getlines(filename)) or "raise SyntaxError")
            for node in ast.walk(tree):
                if isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Store):
                    found[(node.lineno, node.end_lineno, node.col_offset, node.end_col_offset, node.attr)] = node.value
        except (SyntaxError, ValueError, RecursionError):
            found = {}
        _STORE_NODES[filename] = found
    return found


def _stores(code: types.CodeType, field: str) -> tuple[dict, frozenset, frozenset] | None:
    """({offset of each store to the field: how to find its owner}, {the offsets just after},
    {the offsets where control lands when one of the stores raises and the frame handles it}) or None."""
    if field not in code.co_names:
        return None
    instructions = list(dis.get_instructions(code))
    handlers = getattr(dis.Bytecode(code), "exception_entries", None)
    failed: set[int] = set()
    stores: dict[int, tuple] = {}
    after: set[int] = set()
    for i, ins in enumerate(instructions):
        if ins.opname != "STORE_ATTR" or ins.argval != field:
            continue
        owner: tuple = ("none", "the source is not available and the owner is not a plain name")
        where = ins.positions
        node = None
        if where is not None and where.lineno is not None:
            node = _owners_in(code.co_filename).get((where.lineno, where.end_lineno, where.col_offset, where.end_col_offset, field))
        if node is not None:
            owner = ("ast", node)
        elif i and not ins.is_jump_target:
            before = instructions[i - 1]
            value = before.argval
            if isinstance(value, tuple) and before.opname.startswith("LOAD_FAST") and value and isinstance(value[-1], str):
                owner = ("name", value[-1])                          # a paired load (Python 3.13 and later): the last name
            elif before.opname in _NAME_LOADS and isinstance(value, str):
                owner = ("name", value)
        line = where.lineno if where is not None else None
        follows = instructions[i + 1] if i + 1 < len(instructions) else None
        # With no table of handlers, "the store completed" is only trusted where nothing can jump in.
        sure = handlers is not None or (follows is not None and not follows.is_jump_target)
        stores[ins.offset] = (owner, line, sure)
        if follows is not None:
            after.add(follows.offset)
        for entry in handlers or ():
            if entry.start <= ins.offset < entry.end:
                failed.add(entry.target)
    return (stores, frozenset(after), frozenset(failed - after - set(stores))) if stores else None


def _functions(entry: object):
    """(function, is an accessor) for each plain function behind an entry of a class body."""
    if isinstance(entry, property):
        parts = [(f, True) for f in (entry.fget, entry.fset, entry.fdel)]
    elif isinstance(entry, (staticmethod, classmethod)):
        parts = [(entry.__func__, False)]
    else:
        parts = [(entry, False)]
    for func, accessor in parts:
        seen = 0
        while func is not None and seen < 20:
            if isinstance(func, types.FunctionType):
                yield func, accessor
            func = getattr(func, "__wrapped__", None) if not isinstance(func, type) else None
            seen += 1


class _Recorder:
    def __init__(self, cls: type, field: str) -> None:
        self.cls, self.field = cls, field
        self.tool: int | None = None
        self.codes: dict[types.CodeType, tuple | None] = {}
        self.pending: dict[types.FrameType, tuple] = {}
        self.counts: dict[tuple, int] = {}
        self.unresolved: dict[tuple, int] = {}
        self.unchanged: dict[tuple, int] = {}
        self.methods: dict[type, dict] = {}

    # -- starting and stopping ------------------------------------------------------------------

    def start(self) -> None:
        if not AVAILABLE:
            raise RecorderUnavailable("recording is unavailable: this Python has no sys.monitoring (Python 3.12 or later is needed)")
        mon = sys.monitoring
        for tool in (3, 4, 2, 1, 0, 5):
            if mon.get_tool(tool) is None:
                try:
                    mon.use_tool_id(tool, _TOOL_NAME)
                except ValueError:
                    continue
                self.tool = tool
                break
        else:
            raise RecorderUnavailable("recording is unavailable: every sys.monitoring tool id is in use")
        try:
            events = mon.events
            mon.register_callback(self.tool, events.PY_START, self._started)
            mon.register_callback(self.tool, events.PY_RESUME, self._started)
            mon.register_callback(self.tool, events.INSTRUCTION, self._instruction)
            mon.restart_events()
            # The global events first, the local ones after: on CPython 3.12.3, local instruction events set
            # before a tool's global events never fire when another monitoring tool is active as well.
            mon.set_events(self.tool, events.PY_START | events.PY_RESUME)
            for code in list(self._known_code()):
                self._look_at(code)
        except BaseException:
            self.stop()
            raise

    def _known_code(self):
        todo, classes = [self.cls], []
        while todo:
            klass = todo.pop()
            if klass in classes:
                continue
            classes.append(klass)
            try:
                todo += type.__subclasses__(klass)
            except TypeError:
                pass
        for klass in classes:
            for entry in list(klass.__dict__.values()):
                for func, _ in _functions(entry):
                    yield func.__code__
        for frame in sys._current_frames().values():
            while frame is not None:
                yield frame.f_code
                frame = frame.f_back

    def stop(self) -> None:
        tool, self.tool = self.tool, None
        if tool is None:
            return
        mon = sys.monitoring
        steps = [lambda: mon.set_events(tool, 0)]
        steps += [lambda code=code: mon.set_local_events(tool, code, 0) for code, found in self.codes.items() if found]
        steps += [lambda event=event: mon.register_callback(tool, event, None)
                  for event in (mon.events.PY_START, mon.events.PY_RESUME, mon.events.INSTRUCTION)]
        steps.append(lambda: mon.free_tool_id(tool))
        failure = None
        for step in steps:                       # every step is tried, so one failure cannot leave the rest switched on
            try:
                step()
            except Exception as error:           # pragma: no cover
                failure = failure or error
        for frame in list(self.pending):
            self._finish(frame, completed=False)
        if failure is not None:                  # pragma: no cover
            raise failure

    # -- events -----------------------------------------------------------------------------------

    def _look_at(self, code: types.CodeType) -> None:
        if code in self.codes:
            return
        try:
            found = _stores(code, self.field)
        except Exception:                        # bytecode this Python's dis cannot read: left alone
            found = None
        self.codes[code] = found
        if found:
            sys.monitoring.set_local_events(self.tool, code, sys.monitoring.events.INSTRUCTION)

    def _started(self, code: types.CodeType, offset: int):
        if self.tool is not None:
            self._look_at(code)
        return sys.monitoring.DISABLE

    def _instruction(self, code: types.CodeType, offset: int):
        found = self.codes.get(code)
        if not found or self.tool is None:
            return sys.monitoring.DISABLE
        stores, after, failed = found
        store = stores.get(offset)
        if store is None and offset not in after and offset not in failed:
            return sys.monitoring.DISABLE
        frame = sys._getframe(1)
        if self.pending:
            if frame in self.pending:
                self._finish(frame, completed=offset in after and self.pending[frame][5])
            if self.pending and store is not None:
                self._finish_left_behind(frame)
        if store is not None:
            self._begin(frame, code, store)
        return None

    def _finish_left_behind(self, frame: types.FrameType) -> None:
        """A store that raised never reaches the instruction after it. Its frame is then no longer
        on the stack (or is one of another thread, or a suspended generator): close it now, before
        the next store is read."""
        live = set()
        f = frame
        while f is not None:
            live.add(f)
            f = f.f_back
        for other in [p for p in self.pending if p not in live]:
            self._finish(other, completed=False)

    def _begin(self, frame: types.FrameType, code: types.CodeType, store: tuple) -> None:
        (how, what), line, sure = store
        try:
            if how == "ast":
                owner = _evaluate(what, frame)
            elif how == "name":
                owner = _lookup(frame, what)
            else:
                raise _Unreadable(what)
        except _Unreadable as error:
            key = (code.co_filename, line, code.co_qualname, str(error))
            self.unresolved[key] = self.unresolved.get(key, 0) + 1
            return
        except Exception as error:               # never let the recorder break the program it watches
            key = (code.co_filename, line, code.co_qualname, f"reading the owner failed: {type(error).__name__}")
            self.unresolved[key] = self.unresolved.get(key, 0) + 1
            return
        if isinstance(owner, type) or not isinstance(owner, self.cls):
            return
        method, called_from, written_in = self._who(frame, type(owner))
        self.pending[frame] = (owner, self._read(owner), method, called_from, written_in, sure)

    def _finish(self, frame: types.FrameType, completed: bool) -> None:
        owner, before, method, called_from, written_in, _ = self.pending.pop(frame)
        after = self._read(owner)
        if after is _MISSING:                    # nothing is there: the store did not happen
            return
        same = before is after or (_name(before) == _name(after) and type(before) is type(after))
        if same:
            entry = _class_entry(type(owner), self.field)
            if not completed:
                return                           # the store raised and the value is as it was
            if entry is not _MISSING and _is_data_descriptor(entry) and not isinstance(entry, types.MemberDescriptorType):
                key = (_name(after), method, called_from, written_in)
                self.unchanged[key] = self.unchanged.get(key, 0) + 1
                return
        key = (_name(before), _name(after), method, called_from, written_in)
        self.counts[key] = self.counts.get(key, 0) + 1

    def _read(self, owner: object) -> object:
        try:
            return _static_attr(owner, self.field)
        except _Unreadable:
            pass
        entry = _class_entry(type(owner), self.field)
        if entry is _MISSING or isinstance(entry, types.MemberDescriptorType):
            return _MISSING
        try:
            return getattr(owner, self.field)    # a property: its getter runs
        except Exception:
            return _MISSING

    def _methods_of(self, owner_type: type) -> dict:
        table = self.methods.get(owner_type)
        if table is None:
            table = {}
            for klass in owner_type.__mro__:
                if klass is object:
                    continue
                for name, entry in list(klass.__dict__.items()):
                    for func, accessor in _functions(entry):
                        table.setdefault(func.__code__, (name, accessor))
            self.methods[owner_type] = table
        return table

    def _who(self, frame: types.FrameType, owner_type: type) -> tuple:
        table = self._methods_of(owner_type)
        method = called_from = None
        written_in = None
        f, first = frame, True
        while f is not None:
            hit = table.get(f.f_code)
            if hit is not None:
                name, accessor = hit
                helper = accessor or (name.startswith("_") and not name.startswith("__"))
                if method is None:
                    method = name
                    if first is False:
                        written_in = frame.f_code.co_qualname
                    if not helper:
                        break
                elif not helper:
                    called_from = name
                    break
            first = False
            f = f.f_back
        if method is None:
            written_in = frame.f_code.co_qualname
        return method, called_from, written_in

    def result(self, into: Recording) -> None:
        into[:] = [{"from": a, "to": b, "method": m, "count": n, "called_from": c, "written_in": w}
                   for (a, b, m, c, w), n in self.counts.items()]
        into.unresolved[:] = [{"file": f, "line": line, "written_in": w, "count": n, "why": why}
                              for (f, line, w, why), n in self.unresolved.items()]
        into.unchanged[:] = [{"value": v, "method": m, "called_from": c, "written_in": w, "count": n}
                             for (v, m, c, w), n in self.unchanged.items()]


@contextmanager
def record(cls: type, field: str):
    """Record the changes of cls.field (on instances of cls and of its subclasses) made while the
    "with" block runs. Gives a Recording, filled when the block ends, also when it ends by an
    exception (which is passed on). Raises RecorderUnavailable where sys.monitoring is missing."""
    if not isinstance(cls, type) or not isinstance(field, str) or not field.isidentifier():
        raise TypeError("record(cls, field) takes a class and the name of one of its fields")
    seen = Recording(cls, field)
    recorder = _Recorder(cls, field)
    recorder.start()
    try:
        yield seen
    finally:
        try:
            recorder.stop()
        finally:
            recorder.result(seen)


def compare(diagram_text: str, seen: list) -> dict:
    """One state diagram (the Mermaid form the check accepts) beside what a recording saw. A listing
    only: three groups of arrows, each row carrying its evidence, "seen in a run" or "not seen".

    {"subject":        the diagram's title,
     "recorded":       the recording's "Class.field", when seen is a Recording,
     "drawn_seen":     [{"from", "to", "drawn_methods", "seen_methods", "drawn_method_seen", "count", "evidence"}],
     "drawn_not_seen": [{"from", "to", "drawn_methods", "evidence"}],
     "seen_not_drawn": [{"from", "to", "seen_methods", "count", "evidence"}],
     "not_compared":   arrows into the end marker, which no run can show,
     "notes":          [str]}

    A start arrow "[*] --> X" is matched by a first write of X to an object whose field had no value.
    An arrow is matched on its two states; the method label is shown beside the methods seen
    ("method" and "called_from" of the rows), and drawn_method_seen says whether every drawn label is
    among them (None when the arrow has no one-word label)."""
    from spectracer.mermaid import StateDiagram, parse

    diagram = parse(diagram_text)
    if not isinstance(diagram, StateDiagram):
        raise ValueError("compare() takes a state diagram (stateDiagram-v2)")
    by_pair: dict[tuple, dict] = {}
    for row in seen:
        entry = by_pair.setdefault((row["from"], row["to"]), {"methods": [], "count": 0})
        entry["count"] += row["count"]
        for name in (row.get("method"), row.get("called_from")):
            shown = name if name is not None else "(outside the class)"
            if (name is not None or row.get("method") is None) and shown not in entry["methods"]:
                entry["methods"].append(shown)
    labels: dict[tuple, list] = {}
    for label in diagram.method_labels:
        names = labels.setdefault((label["from"], label["to"]), [])
        if label["label"] not in names:
            names.append(label["label"])
    drawn = [(START, state) for state in diagram.initial] + list(diagram.transitions)
    out: dict = {"subject": diagram.subject, "recorded": getattr(seen, "subject", None),
                 "drawn_seen": [], "drawn_not_seen": [], "seen_not_drawn": [], "not_compared": [], "notes": []}
    for pair in drawn:
        wanted = labels.get(pair, [])
        if pair in by_pair:
            hit = by_pair[pair]
            out["drawn_seen"].append({"from": pair[0], "to": pair[1], "drawn_methods": wanted, "seen_methods": list(hit["methods"]),
                                      "drawn_method_seen": all(w in hit["methods"] for w in wanted) if wanted else None,
                                      "count": hit["count"], "evidence": SEEN})
        else:
            out["drawn_not_seen"].append({"from": pair[0], "to": pair[1], "drawn_methods": wanted, "evidence": NOT_SEEN})
    for pair, hit in by_pair.items():
        if pair not in drawn:
            out["seen_not_drawn"].append({"from": pair[0], "to": pair[1], "seen_methods": list(hit["methods"]),
                                          "count": hit["count"], "evidence": SEEN})
    for label in diagram.unchecked_labels:
        if label["to"] == START:
            out["not_compared"].append({"from": label["from"], "to": START, "why": "an end state is not a write of the field"})
    if out["subject"] and out["recorded"]:
        drawn_class, _, drawn_field = out["subject"].rpartition(".")
        seen_class, _, seen_field = out["recorded"].rpartition(".")
        if drawn_field != seen_field or drawn_class.rpartition(".")[2] != seen_class:
            out["notes"].append(f"the diagram is titled {out['subject']}; the recording is of {out['recorded']}")
    for kind in ("unresolved", "unchanged"):
        rows = getattr(seen, kind, None)
        if rows:
            total = sum(row["count"] for row in rows)
            what = ("to an object the recorder could not read; they are in no group" if kind == "unresolved"
                    else "through a property left the value as it was; they are in no group")
            out["notes"].append(f"{total} store(s) {what}")
    return out


def _arrow(row: dict) -> str:
    return f"{row['from']} --> {row['to']}"


def render(comparison: dict) -> str:
    """The comparison as plain text."""
    title = comparison["subject"] or comparison["recorded"] or "state diagram"
    lines = [f"{title}: the diagram beside one recorded run", ""]
    groups = (("drawn_seen", "Drawn, and seen in a run"), ("drawn_not_seen", "Drawn, and not seen in this run"),
              ("seen_not_drawn", "Seen in a run, and not drawn"))
    for key, heading in groups:
        rows = comparison[key]
        lines.append(f"{heading} ({len(rows)})")
        for row in rows:
            text = f"  {_arrow(row)}: {row['evidence']}"
            if row.get("count"):
                text += f", {row['count']} time(s), in {', '.join(row['seen_methods'])}"
            if row.get("drawn_methods"):
                text += f"; drawn with {', '.join(row['drawn_methods'])}"
                if row.get("drawn_method_seen") is False:
                    text += " (that method was not seen making it)"
            lines.append(text)
        lines.append("")
    for row in comparison["not_compared"]:
        lines.append(f"Not compared: {_arrow(row)} ({row['why']})")
    for note in comparison["notes"]:
        lines.append(f"Note: {note}")
    lines.append('"seen in a run" means it happened at least once in the recorded run. "not seen" means only that '
                 "this run did not do it. Neither is a verdict of the check.")
    return "\n".join(lines) + "\n"


def describe(seen: list) -> str:
    """The rows of a recording as plain text."""
    lines = [f"{getattr(seen, 'subject', 'recording')}: {len(seen)} transition(s) {SEEN}"]
    for row in seen:
        where = row["method"] if row["method"] is not None else "(outside the class)"
        if row.get("called_from"):
            where += f", called from {row['called_from']}"
        if row.get("written_in"):
            where += f", written in {row['written_in']}"
        lines.append(f"  {_arrow(row)}: {SEEN}, {row['count']} time(s), in {where}")
    for row in getattr(seen, "unresolved", []):
        lines.append(f"  not counted: {row['count']} store(s) at {row['file']}:{row['line']} to an object the recorder could not read ({row['why']})")
    for row in getattr(seen, "unchanged", []):
        lines.append(f"  not counted: {row['count']} store(s) through a property that left the value at {row['value']}")
    return "\n".join(lines) + "\n"
