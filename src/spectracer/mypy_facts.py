"""Class links (inherits, uses) read by mypy, as an alternative to spectracer.extract.

The default source of class links since Run 15 (check(..., facts="ast") or
SPECTRACER_FACTS=ast goes back to the extractor). The result has the shape extract() gives (classes, inherits, uses, unknown)
and the same meaning:
  inherits  class -> each base mypy gave the class
  uses      class -> class it names in an annotation ("annotation") or by value in its
            body ("reference"); a reference to the class's own ancestor is "redundant"
  unknown   every place where mypy did not tell us what a name is; never dropped

mypy's part: binding names (imports, aliases, re-exports, star imports, scopes), base
classes, turning annotations into types (quoted ones included), the type of each call
target. Our part: walking mypy's trees, the rule for what is "inside a class body" (the
extractor's rule), and choosing what to list as unknown.

What is listed as unknown, each with file and line ("why" says which):
  unresolved name        a name in a class body that mypy bound to nothing
  unresolved base        a base that is not a class mypy could use, or a class whose
                         bases mypy treats as Any
  unresolved annotation  an annotation that mypy turned into Any because of an error or
                         of an import it could not follow inside the package
  unresolved import      a name imported from inside the package that mypy could not find
  call on unknown type   a call whose target mypy types as Any, or did not type at all; the entry
                         also says what the call could be hiding ("hide", since Run 17)
  block skipped by mypy  a block mypy marks unreachable (version, platform) and skips
  mypy error             an error about names, attributes, imports or types on a line of
                         the class, also when a "type: ignore" comment silenced it
  used before definition a class name read in a function before the function binds the
                         same name: mypy takes it for the class, Python raises an error
  own mypy options       the file has a "# mypy:" comment, which can hide errors
  local name, not the class / import of another class / name bound more than once /
  name bound again where the class is defined / name not found by the scope analysis /
  file not read by the scope analysis
                         (Run 22) mypy read a name as a class and our own scope analysis does
                         not agree; the link is not counted. Each reason is explained above the class Opinion
  call with untyped result
                         (Run 23) a call of a function or method defined in the package for whose
                         result mypy has no type (no annotations, or declared Any): what it hands
                         back could be any class, and nothing is counted from it
  file / class not analysed by mypy, class in a block mypy skipped
                         a class in a file mypy could not read, a class the syntax tree
                         has and mypy does not, a class written in a skipped block: the
                         class is listed and both kinds of link from it are unknown

The analysed code is never imported or run. mypy is used as a library, pinned to one
version (PINNED), with the cache off and no configuration file read: options are set
here, MYPYPATH is ignored, the current directory and installed packages are not searched.
Only the standard library's stubs that ship with mypy and the files of the analysed
package are read. Third-party imports are therefore not followed; they count as outside
the package, as in the extractor.

Since Run 22 every name from which mypy gives a class link is also put to our own scope analysis
(the class Opinion below, on symtable). Where the two disagree the link is left out and the name is listed as
unknown; neither side is chosen. SPECTRACER_SCOPE_CHECK=off (or mypy_facts(..., scope_check="off"))
restores the facts as they were before Run 22, where only "used before definition" was guarded.
Since Run 30 two false alarms of that guard are gone (SPECTRACER_SCOPE_FIXES, or mypy_facts(..., scope_fixes=...);
"on" is the default, "off" gives the guard of Run 22 exactly):
  - "del Name" at module level is not counted as a binding of Name. It can only take the name away; it never
    makes the name stand for another class. (A "del" inside a function or a class body is counted as before:
    in a function it makes the name a local of that function.)
  - In "self.Name" the guard no longer speaks against "self" for being a local name. mypy did not read "self"
    as a class: it read it as a variable (the first parameter of an annotated method) and took Name from the
    class the method is written in; the scope analysis agrees that the name is a parameter. This holds only
    for the first parameter of a function written directly in a class body (not of a function inside a method,
    whose "self" is whatever it is called with), and only when nothing in the function binds it again: where the function assigns to it, deletes it or
    binds it in any other way, it may stand for another object by then, and the guard speaks as before. A name
    in front that mypy read as a class, a module or an alias is judged as before.

Since Run 23 a class also uses the classes it gets hold of through a call: where code in class A
calls a function or method and mypy's type for the result is, or contains, a class B of the package,
"A uses B" is counted (via "result"; a name in an annotation or in code still comes first, and a
result of the class's own ancestor is "redundant" like a reference to it). The link rests on mypy's
type for that call alone. Where mypy has no type for the result nothing is counted and nothing is
guessed from the body of what was called; the call is listed as unknown when what is called is
defined in the package. Calls of things defined outside it (the standard library, third-party code)
whose result has no type are not listed, only counted in the notes ("untyped_results_not_listed").
mypy's types come from mypy's reading of names, so the guards above also apply here: a call whose
callee starts from a name a guard refused gives no link, and where a guard refused to read a name in
class A as class B, A gets no link to B through a result either. A wrong reading that reaches a call
through another class (stored on an object there, called here) is not followed.
SPECTRACER_CALL_RESULTS=off (or mypy_facts(..., call_results="off")) restores the facts of Run 22.
Since Run 24 "off" is the default (the unknown entries roughly doubled under "on"); SPECTRACER_CALL_RESULTS=on
(or call_results="on") gives the links through call results described above.

Since Run 30 (SPECTRACER_SUPER_CALLS, or mypy_facts(..., super_calls=...); "on" is the default, "off" gives the
facts as before; it only matters under call_results="on"): a call super().m(...) or super(Class, self).m(...)
whose result mypy cannot type is resolved to the method mypy says it calls. Where that is a plain method
defined in the package (a def with no decorator, not a generator, not async) that never hands a value back
(it has no "return" with a value other than None), the call is not listed as "call with untyped result": it
hands back None, as __init__ does. A parent's method that does return an untyped value is still listed (the
value could be an object of any class), and so is a call where the parent is outside the package or where
mypy finds no such method (listed as "call on unknown type", as before). mypy's reading of which method a
super() call reaches is the static one; another class placed between the two by multiple inheritance in a
subclass is not seen.

Since Run 27 (the "types" argument of mypy_facts, or SPECTRACER_STATE_TYPES; "on" is the default, "off" gives
the facts of Run 26 exactly; reader.py describes the switch as a whole):
  - Files are read through the one guarded reader. A file Python cannot read is not given to mypy; it is
    named in the notes under "files_not_read", and the check shows it.
  - Classes written inside functions are listed, under the name Python gives them
    (module.function.<locals>.Name), with the bases mypy gives them and the links found in their bodies. A
    use of such a class by its name, inside the function that defines it, is a link when that function
    binds the name exactly once, by the class statement (our scope analysis is asked, as for every name);
    otherwise it is "local name, not the class" or "name bound more than once", as before.
  - A class with two class statements for the one name (one per branch of an if or try, or twice in one
    function) is listed with both kinds of link unknown ("class defined more than once"): which statement
    holds is decided when the program runs, and mypy reads only the first.
  - "@x.setter", "@x.getter" and "@x.deleter" on a function named x no longer give an "unresolved name"
    entry: mypy leaves that decorator unanalysed, and it names the property defined just above, not a class.
    Under call_results="on", a call of __init__ (super().__init__(...), super(Class, self).__init__(...),
    Base.__init__(self)) is no longer listed as "call with untyped result": it hands back None.
  - A class kept in a variable or an attribute and then called: where mypy's type for what is called is a
    class object (type[B], or B's constructor) and it was not written as the class's own name, "A uses B"
    is counted, via "result" (it rests on mypy's type for that expression alone, like the links of Run 23,
    and the same guards apply). Where mypy's type says nothing about which class (None, plain "type",
    type[Any], "object"), the call is listed as unknown ("call of a stored value of unknown class"; it could
    construct any class). Before, such a call gave neither.
  - getattr with a constant name is read as the attribute: getattr(module, "Name") and getattr(Class, "Name")
    are a link to the class of that name, where mypy finds one there and the guards agree. getattr with a
    computed name is listed as unknown ("lookup by a computed name") when what it is asked of could hold a
    class of the package: a module of the package, a value mypy cannot type, or a class that has a class
    among its members. Asked of a typed object with no such member, or of something outside the package,
    it is not listed, as a plain x.name on it would not be.
  - For the state side (behaviour.py), receivers() gives mypy's type for the object of every attribute
    write "x.name = ...", as the classes it can be, each class's line of ancestors, and the classes about
    which one of the guards above spoke anywhere in the package (in a class body or outside one). Unproved.

This module uses mypy's internal classes (mypy.build, mypy.nodes, mypy.types,
mypy.traverser), which mypy does not promise to keep stable, and needs mypy's
pure-Python build, because the compiled build does not allow its visitors to be extended.
"""
from __future__ import annotations

import ast
import hashlib
import io
import json
import os
import re
import tempfile
from pathlib import Path

from . import reader
from .extract import TWICE_DEFINED, _Scopes, _class_nodes, _follow, _imports, _module_name

PINNED = "2.5.0"
INSTALL = 'uv pip install --python .venv/bin/python --no-binary mypy "mypy==2.5.0"'

# mypy error codes that say a name, attribute, import or type was not understood
_CODES = ("name-defined", "attr-defined", "import-not-found", "import-untyped", "import", "valid-type", "syntax")
_SPECIAL_BASES = {"typing.Generic", "typing.Protocol", "typing_extensions.Protocol", "typing.TypedDict",
                  "typing_extensions.TypedDict", "mypy_extensions.TypedDict", "typing.NamedTuple"}
_NOT_DEFINED = re.compile(r'^Name "([^"]+)" is not defined')
_BEFORE_DEF = re.compile(r'Name "([^"]+)" is used before definition')
_INLINE_CONFIG = re.compile(r"^[ \t]*#[ \t]*mypy:", re.MULTILINE)
_ERROR_LINE = re.compile(r"^(.*?):(\d+): error: (.*?)(?:\s+\[([a-z0-9-]+)\])?\s*$")


class MypyUnavailable(RuntimeError):
    """facts="mypy" was asked for and the pinned pure-Python mypy cannot be used."""


class _Mypy:
    """The parts of mypy used here, imported only when asked for."""

    def __init__(self) -> None:
        try:
            import mypy.version
        except ImportError as error:
            raise MypyUnavailable(f"class links from mypy were asked for, but mypy is not installed. "
                                  f"Install the pinned build with: {INSTALL}") from error
        if mypy.version.__version__ != PINNED:
            raise MypyUnavailable(f"class links from mypy were asked for, but mypy {mypy.version.__version__} is installed "
                                  f"and Spec Tracer is pinned to mypy {PINNED}. Install it with: {INSTALL}")
        from mypy import build, errors, modulefinder, nodes, options, traverser, types, typetraverser
        if not str(build.__file__).endswith(".py"):
            raise MypyUnavailable(f"class links from mypy were asked for, but the installed mypy {PINNED} is the compiled "
                                  f"build, whose visitors cannot be extended. Install the pure-Python build with: {INSTALL}")
        self.version = mypy.version.__version__
        self.build, self.errors, self.modulefinder, self.nodes = build, errors, modulefinder, nodes
        self.options, self.traverser, self.types, self.typetraverser = options, traverser, types, typetraverser


def available() -> bool:
    """True when facts="mypy" can be used in this environment."""
    try:
        _Mypy()
    except MypyUnavailable:
        return False
    return True


def _text(m: _Mypy, e) -> str:
    """An expression as short source-like text, for messages."""
    n = m.nodes
    if isinstance(e, n.NameExpr):
        return e.name
    if isinstance(e, n.MemberExpr):
        return f"{_text(m, e.expr)}.{e.name}"
    if isinstance(e, n.CallExpr):
        return f"{_text(m, e.callee)}(...)"
    if isinstance(e, n.IndexExpr):
        return f"{_text(m, e.base)}[...]"
    if isinstance(e, n.SuperExpr):
        return f"super().{e.name}"
    if isinstance(e, n.StrExpr):
        return repr(e.value[:20])
    return type(e).__name__


def _type_text(m: _Mypy, typ) -> str:
    if isinstance(typ, m.types.UnboundType) and not typ.args:
        return typ.name
    return str(typ).replace("?", "")[:80]


def _class_names(m: _Mypy, typ, outside, found: list[str], bad: list[str], seen: set[int]) -> None:
    """Every class named in a type mypy has analysed, aliases followed. bad: the parts mypy did not
    resolve. A kind of type this function does not know is listed as bad, never skipped."""
    t = m.types
    again = lambda part: _class_names(m, part, outside, found, bad, seen)
    if typ is None:
        return
    if isinstance(typ, t.TypeAliasType):
        for arg in typ.args:
            again(arg)
        if typ.alias is None:
            bad.append("alias mypy left unfinished")
        elif id(typ.alias) not in seen:
            seen.add(id(typ.alias))
            again(typ.alias.target)
    elif isinstance(typ, t.Instance):
        try:
            found.append(typ.type.fullname)
        except AssertionError:                  # a class mypy left unfinished
            bad.append("class mypy left unfinished")
        for arg in typ.args:
            again(arg)
    elif isinstance(typ, t.AnyType):
        origin = typ.source_any if typ.type_of_any == t.TypeOfAny.from_another_any and typ.source_any is not None else typ
        if origin.type_of_any == t.TypeOfAny.from_error:
            bad.append("Any (from an error)")       # a name that is not defined is not marked this way: see _NOT_DEFINED
        elif origin.type_of_any == t.TypeOfAny.from_unimported_type and not outside(origin.missing_import_name):
            bad.append(f"Any (import not followed: {origin.missing_import_name})")
    elif isinstance(typ, (t.NoneType, t.UninhabitedType, t.TypeVarLikeType, t.EllipsisType, t.RawExpressionType)):
        pass                                    # a type variable's bound is not a class the annotation names
    elif isinstance(typ, t.UnpackType):
        again(typ.type)
    elif isinstance(typ, t.CallableType):
        for part in list(typ.arg_types) + [typ.ret_type, typ.type_guard, typ.type_is]:
            again(part)
    elif isinstance(typ, t.Overloaded):
        for part in typ.items:
            again(part)
    elif isinstance(typ, t.Parameters):
        for part in typ.arg_types:
            again(part)
    elif isinstance(typ, t.TupleType):
        found.append(typ.partial_fallback.type.fullname)            # the fallback's class is the NamedTuple class, if it is one
        for part in typ.items:
            again(part)
    elif isinstance(typ, t.TypedDictType):
        found.append(typ.fallback.type.fullname)                    # likewise for a TypedDict class
        for part in typ.items.values():
            again(part)
    elif isinstance(typ, t.LiteralType):
        found.append(typ.fallback.type.fullname)                    # Literal[Colour.RED] names Colour
    elif isinstance(typ, t.UnionType):
        for part in typ.items:
            again(part)
    elif isinstance(typ, t.TypeType):
        again(typ.item)
    elif isinstance(typ, (t.RequiredType, t.ReadOnlyType)):
        again(typ.item)
    elif isinstance(typ, t.UnboundType):
        bad.append(f"{typ.name} (not analysed)")
    else:
        bad.append(f"{type(typ).__name__} (a kind of type not handled here)")


# ---- Run 22: a second opinion, from our own scope analysis, on the names mypy reads as a class ----
#
# mypy binds names. This part asks Python's own scope analysis (symtable, through extract._Scopes)
# what the same name is bound to at the same place. It never adds a link: it can only say that, by its
# reading, the name is not, or not surely, the class mypy took it for. The walk then leaves the link
# out and lists the name as unknown, so that a drawn arrow resting on it cannot be confirmed.
#
# What it says (the "why" of the unknown entry), and when:
#   local name, not the class
#         the name is a variable of an enclosing function there (assigned, a parameter, a loop,
#         "with" or "except" name, deleted, a nested def or class) or a comprehension variable
#   import of another class
#         the name is bound there by one import, and our own following of that import ends at a
#         different class of the package
#   name bound more than once
#         the name is bound more than once in the scope that owns it (module level, a class body, or
#         the imports inside one function): which binding holds is decided when the program runs
#   name bound again where the class is defined
#         the class's own name is bound more than once in the module or class body that defines it
#   name not found by the scope analysis
#         no name is written at the position mypy gave for it
#   file not read by the scope analysis
#         symtable could not build the scopes of the file
# It has no opinion, and mypy's reading stands, where the name is bound exactly once (what an import or
# an assignment leads to is mypy's part) and where it is not bound by name at all (a star import).
#
# Limits:
#   - The order of statements is not followed. A name bound twice is doubted everywhere in its scope,
#     also where it is read before the second binding is made.
#   - An assignment in a function to a name the function declares "global" is not counted as a second
#     binding of the module's name (since Run 11 such a name is read as the class).
#   - Only the place of use and the place of definition are looked at, not the modules a re-export
#     passes through on the way.
#   - In an annotation a name is matched to a class by its last part, so an alias that is bound twice
#     and spelt differently from its class is not caught there.

LOCAL = "local name, not the class"
OTHER = "import of another class"
TWICE = "name bound more than once"
REDEFINED = "name bound again where the class is defined"
NOT_FOUND = "name not found by the scope analysis"
UNREAD = "file not read by the scope analysis"
SCOPE_WHYS = (LOCAL, OTHER, TWICE, REDEFINED, NOT_FOUND, UNREAD)
STORED = "call of a stored value of unknown class"      # Run 27
BY_NAME = "lookup by a computed name"                   # Run 27


def _distinct(found: list[tuple]) -> list[tuple]:
    """Two imports of the same thing are one binding; every other binding counts for itself."""
    out: list[tuple] = []
    for binding in found:
        if binding not in out:
            out.append(binding)
    return out


class _FileScopes:
    """The bindings of one file, by the scope that owns them."""

    def __init__(self, text: str, tree: ast.Module, filename: str, module: str, is_package: bool, fixes: bool = False) -> None:
        self.module, self.is_package = module, is_package
        self.local_ok = False               # Run 27: a function's own class, bound once, is read as that class
        self.scopes = _Scopes(text, tree, filename)
        self.top = self.scopes._chains[id(tree)][0]
        self.names = {(n.lineno, n.col_offset): n for n in ast.walk(tree) if isinstance(n, ast.Name)}
        # scope -> name -> its bindings there: ("class", the scope of the class body), ("import", dotted target),
        # ("def", id) or ("assign", id). Parameters are not listed here; symtable knows them.
        self.bound: dict[int, dict[str, list[tuple]]] = {}
        valueless = {id(n.target) for n in ast.walk(tree) if isinstance(n, ast.AnnAssign) and n.value is None}
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                self._bind(node, node.name, ("class", self.scopes._chains[id(node.body[0])][-1].get_id(), node.lineno))
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                self._bind(node, node.name, ("def", id(node)))
            elif isinstance(node, (ast.Import, ast.ImportFrom)):
                for local, target in self._imported(node):
                    self._bind(node, local, ("import", target))
            elif isinstance(node, ast.Name):
                if isinstance(node.ctx, (ast.Store, ast.Del)) and id(node) not in valueless:      # "x: int" alone binds nothing
                    if fixes and isinstance(node.ctx, ast.Del) and self._owner(self.scopes._chains.get(id(node), (self.top,)), node.id)[0] == "module":
                        continue            # Run 30: "del Name" at module level takes the name away; it binds nothing
                    self._bind(node, node.id, ("assign", id(node)))
            elif isinstance(node, (ast.ExceptHandler, ast.MatchAs, ast.MatchStar)):
                if node.name:
                    self._bind(node, node.name, ("assign", id(node)))
            elif isinstance(node, ast.MatchMapping):
                if node.rest:
                    self._bind(node, node.rest, ("assign", id(node)))

    def _imported(self, node: ast.Import | ast.ImportFrom):
        """(local name, the dotted name it stands for) for each name an import statement binds; as extract._imports."""
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.asname or alias.name.split(".")[0], alias.name if alias.asname else alias.name.split(".")[0]
            return
        base = node.module or ""
        if node.level:
            parts = self.module.split(".")
            keep = len(parts) - node.level + (1 if self.is_package else 0)
            base = ".".join(parts[:keep] + ([base] if base else []))
        for alias in node.names:
            if alias.name != "*":
                yield alias.asname or alias.name, f"{base}.{alias.name}" if base else alias.name

    def _owner(self, chain: tuple, name: str) -> tuple[str, object]:
        """The scope a name written at the end of chain belongs to: ("comprehension", None), ("function", table),
        ("class", table), ("module", table), or ("global", table) for a name the function declares global."""
        for depth in range(len(chain) - 1, 0, -1):
            table = chain[depth]
            if isinstance(table, frozenset):        # a comprehension: the names its "for" clauses bind
                if name in table:
                    return "comprehension", None
                continue
            try:
                symbol = table.lookup(name)
            except KeyError:
                continue                            # not in the table: look further out
            if table.get_type() == "class":         # a class body is not visible from the functions inside it
                if depth == len(chain) - 1 and symbol.is_local():
                    return "class", table
                continue
            if symbol.is_free():
                continue                            # bound in a function further out
            if symbol.is_global():
                return ("global", table) if symbol.is_declared_global() else ("module", chain[0])
            return "function", table
        return "module", chain[0]

    def _bind(self, node: ast.AST, name: str, binding: tuple) -> None:
        kind, table = self._owner(self.scopes._chains.get(id(node), (self.top,)), name)
        if kind not in ("comprehension", "global"):     # see "Limits" for "global"
            self.bound.setdefault(table.get_id(), {}).setdefault(name, []).append(binding)

    def says(self, line: int, column: int, name: str, rest: list[str], fullname: str | None, known, imports, variable: bool = False) -> str | None:
        """What the scopes say about a name mypy read as the class fullname (None: as an alias). rest: the
        attributes written after the name. None when there is nothing to say against mypy's reading.
        variable (Run 30): mypy did not read the name itself as a class; it read it as a variable and reached the
        class through it (self.Name in a method). There is then nothing to say when the name is the first
        parameter of a function written directly in a class body and nothing in that function binds it again; a
        parameter that is assigned to, deleted or otherwise bound again there may stand for another object, and
        so may the parameter of a function written inside a method: both are still spoken against."""
        node = self.names.get((line, column))
        chain = self.scopes._chains.get(id(node), ()) if node is not None and node.id == name else ()
        if not chain:
            return NOT_FOUND
        kind, table = self._owner(chain, name)
        if kind == "comprehension":
            return LOCAL
        if kind == "global":
            table = self.top
        found = _distinct(self.bound.get(table.get_id(), {}).get(name, []))
        if variable and kind == "function" and not found and table.lookup(name).is_parameter():
            depth = next((i for i, scope in enumerate(chain) if not isinstance(scope, frozenset) and scope.get_id() == table.get_id()), 0)
            above = chain[depth - 1] if depth else None
            if above is not None and not isinstance(above, frozenset) and above.get_type() == "class" and tuple(table.get_parameters())[:1] == (name,):
                return None                 # the first parameter of a method written directly in a class body
        if kind == "function" and (not found or any(b[0] != "import" for b in found) or table.lookup(name).is_parameter()):
            if self.local_ok and len(found) == 1 and found[0][0] == "class" and not rest and not table.lookup(name).is_parameter() \
                    and fullname is not None and fullname.rpartition(".")[2] == f"{name}@{found[0][2]}":
                return None                 # Run 27: mypy reads the name as the class this very function defines, once
            return LOCAL
        if len(found) > 1:
            return TWICE
        if found and found[0][0] == "import" and fullname is not None:
            full = _follow(".".join([found[0][1]] + rest), known, imports)
            if full in known and full != fullname:
                return OTHER
        return None

    def rebound(self, name: str) -> bool:
        """True when the name is bound more than once at module level."""
        return len(_distinct(self.bound.get(self.top.get_id(), {}).get(name, []))) > 1

    def defined(self, names: list[str]) -> str | None:
        """names: a class's own name, with the classes it is nested in before it."""
        scope = self.top.get_id()
        for name in names:
            found = self.bound.get(scope, {}).get(name, [])
            classes = [b for b in found if b[0] == "class"]
            if not classes:
                return None                 # not defined by a class statement that is seen here: nothing to say
            if len(found) > 1:
                return REDEFINED
            scope = classes[0][1]
        return None


class Opinion:
    """The scopes of every file of a package. known: the ids of its classes; imports: module -> local name ->
    dotted name (extract._imports), both used only to follow an import to a class."""

    def __init__(self, imports: dict[str, dict[str, str]], local_ok: bool = False, fixes: bool = False) -> None:
        self.local_ok = local_ok
        self.fixes = fixes                  # Run 30: see the module notes
        self.modules: dict[str, _FileScopes | None] = {}
        self.known: set[str] = set()
        self.imports = imports
        self._defined: dict[str, str | None] = {}

    def read(self, module: str, text: str, tree: ast.Module, filename: str, is_package: bool) -> None:
        try:
            self.modules[module] = _FileScopes(text, tree, filename, module, is_package, self.fixes)
            self.modules[module].local_ok = self.local_ok
        except (SyntaxError, RuntimeError, ValueError):     # symtable refuses the file, or a scope is not found
            self.modules[module] = None

    def name(self, module: str, line: int, column: int, name: str, rest: list[str], fullname: str | None, variable: bool = False) -> str | None:
        found = self.modules.get(module)
        return UNREAD if found is None else found.says(line, column, name, rest, fullname, self.known, self.imports, variable)

    def annotation(self, module: str, written: list[str], found: list[str]) -> dict[str, str]:
        """written: the dotted names of an annotation; found: the classes mypy made of it. Returns the classes
        whose name, as written, is bound more than once at module level, each with the reason."""
        scopes = self.modules.get(module)
        out: dict[str, str] = {}
        for dotted in written:
            head, last = dotted.split(".")[0], dotted.split(".")[-1]
            if scopes is None or scopes.rebound(head):
                for fullname in found:
                    if fullname.rpartition(".")[2] == last:
                        out[fullname] = UNREAD if scopes is None else TWICE
        return out

    def definition(self, fullname: str) -> str | None:
        """What the scopes say about the place where the class is defined."""
        if fullname not in self._defined:
            parts, said = fullname.split("."), None
            for cut in range(len(parts) - 1, 0, -1):
                module = ".".join(parts[:cut])
                if module in self.modules:
                    said = UNREAD if self.modules[module] is None else self.modules[module].defined(parts[cut:])
                    break
            self._defined[fullname] = said
        return self._defined[fullname]


class _Facts:
    """What the walk collects for the whole package."""

    def __init__(self, package: str) -> None:
        self.package = package
        self.imports: dict[str, dict[str, str]] = {}      # module -> local name -> the dotted name it was imported as
        self.classes: dict[str, dict] = {}
        self.spans: dict[str, list[tuple[int, int, int, str]]] = {}      # file -> (first line, body start, last line, class)
        self.inherits: dict[tuple[str, str], dict] = {}
        self.uses: dict[tuple[str, str], dict] = {}
        self.unknown: dict[tuple, dict] = {}
        self.skipped_blocks: list[str] = []
        self.before_def: dict[tuple[str, int], set[str] | None] = {}      # (file, line) -> names used before definition; None: any
        self.opinion: Opinion | None = None     # our own scope analysis (Run 22); None: not asked
        self.vetoes: list[tuple] = []           # links mypy gave and the scope analysis spoke against
        self.base_vetoes: dict[tuple[str, str], tuple] = {}
        self.results = False                    # also read links from the types of call results (Run 23)
        self.refused: set[tuple[str, str]] = set()      # (class, class it was not allowed to link to by a name): no result link either
        self.results_not_listed = 0             # calls with an untyped result of things defined outside the package
        self.types = False                      # the Run 27 route
        self.fixes = False                      # Run 30: the two false alarms of the scope check are gone
        self.supers = False                     # Run 30: super().m() is resolved to the parent's method
        self.local_ids: dict[str, str] = {}     # mypy's name for a class written inside a function -> the id it is listed under
        self.twice: set[str] = set()            # classes written twice inside one function
        self.writes: dict[str, dict] = {}       # "file:line:column:name" of an attribute write -> the classes its receiver can be
        self.lines: dict[str, list[str]] = {}   # class -> the class and its ancestors, as mypy orders them
        self.doubted: set[str] = set()          # classes about which a guard spoke somewhere in the package

    def shadowed(self, file: str, line: int, name: str) -> bool:
        names = self.before_def.get((file, line), set())
        return names is None or name in names

    def inside(self, fullname: str) -> bool:
        return fullname == self.package or fullname.startswith(self.package + ".")

    def outside(self, placeholder: str | None) -> bool:
        """mypy names an import it could not follow after the module that made it ("pkg.mod.name").
        True when that module's import statements say the name comes from outside the package."""
        module, _, name = (placeholder or "").rpartition(".")
        target = self.imports.get(module, {}).get(name)
        return target is not None and not self.inside(target)

    def use(self, src: str, dst: str, via: str, file: str, line: int) -> None:
        if src == dst:
            return
        old = self.uses.get((src, dst))
        rank = ("result", "reference", "annotation")        # an annotation wins, as in the extractor; a name comes before a result
        if old is None or rank.index(via) > rank.index(old["via"]):
            self.uses[(src, dst)] = {"from": src, "to": dst, "via": via, "file": file, "line": line}

    def doubt(self, src: str, kind: str, why: str, text: str, file: str, line: int, via: str | None = None,
              hide: dict | None = None) -> None:
        """via "reference": the unknown is in code, not in an annotation, so it cannot hide an annotation.
        hide (Run 17, calls only): what the call could be hiding, {"hide": "object"} or {"hide": "member", "member": m}."""
        entry = {"from": src, "kind": kind, "text": text, "file": file, "line": line, "why": why}
        self.unknown.setdefault((src, kind, why, text, line), dict(dict(entry, via=via) if via else entry, **(hide or {})))


def _walker(m: _Mypy):
    n, t = m.nodes, m.types

    class Written(m.typetraverser.TypeTraverserVisitor):
        """The dotted names of an annotation as it is written, before mypy binds them."""

        def __init__(self) -> None:
            self.found: list[str] = []

        def visit_unbound_type(self, typ) -> None:
            self.found.append(typ.name)
            super().visit_unbound_type(typ)

    class Returns(m.traverser.TraverserVisitor):
        """Run 30. Whether a function's body holds a "return" with a value other than None, a "yield" or an
        "await" (not looking into the functions, lambdas and classes written inside it)."""

        def __init__(self) -> None:
            super().__init__()
            self.value = False

        def visit_return_stmt(self, o) -> None:
            if o.expr is not None and not (isinstance(o.expr, n.NameExpr) and o.expr.name == "None"):
                self.value = True

        def visit_yield_expr(self, o) -> None:
            self.value = True

        def visit_yield_from_expr(self, o) -> None:
            self.value = True

        def visit_await_expr(self, o) -> None:
            self.value = True

        def visit_func_def(self, o) -> None:
            pass

        def visit_lambda_expr(self, o) -> None:
            pass

        def visit_class_def(self, o) -> None:
            pass

        def visit_decorator(self, o) -> None:
            pass

    class Walk(m.traverser.TraverserVisitor):
        """One file. stack: the listed classes whose body the walk is in; a link found there counts
        for each of them (code of a nested class also belongs to the classes around it)."""

        def __init__(self, facts: _Facts, module: str, rel: str, types: dict) -> None:
            super().__init__()
            self.facts, self.module, self.rel, self.types = facts, module, rel, types
            self.stack: list[str] = []
            self.depth = 0                      # how many functions the walk is inside
            self.refused: set[int] = set()      # the expressions mypy read as a class and a guard refused (Run 23 reads them)
            self.path: list[str] = []           # Run 27: the classes and functions the walk is inside, as Python names them
            self.quiet: set[int] = set()        # Run 27: names that are known to name no class (the x of @x.setter)
            self.listed: set[int] = set()       # Run 27: calls already listed as a call on an unknown type

        def link(self, fullname: str, via: str, line: int, text: str | None = None) -> bool:
            """True when the link was counted, False when the scope analysis spoke against it."""
            opinion = self.facts.opinion
            why = opinion.definition(fullname) if opinion is not None and self.stack else None
            if why:
                self.veto(fullname, via, line, why, text or fullname.rpartition(".")[2])
                return False
            for cid in self.stack:
                self.facts.use(cid, fullname, via, self.rel, line)
            return True

        def veto(self, fullname: str, via: str, line: int, why: str, text: str) -> None:
            """(Run 22) A link mypy gave and the scope analysis spoke against: not counted. It becomes an
            unknown entry once the classes are known, if it is a link to a class of the package."""
            self.facts.doubted.add(fullname)
            for cid in self.stack:      # a result is code, not an annotation: listed as "reference"
                self.facts.vetoes.append((cid, fullname, "reference" if via == "result" else via, why, text, self.rel, line))
                self.facts.refused.add((cid, fullname))

        def second(self, o, fullname: str | None) -> str | None:
            """What the scope analysis says against reading the name a dotted expression starts with as mypy did
            (as the class fullname; None: as an alias). None: nothing, or not asked."""
            rest: list[str] = []
            while isinstance(o, n.MemberExpr):
                rest.insert(0, o.name)
                o = o.expr
            if self.facts.opinion is None or not isinstance(o, n.NameExpr):
                return None
            # Run 30: in self.Name mypy too reads "self" as a variable, and reaches the class through the method's first parameter
            variable = self.facts.fixes and bool(rest) and isinstance(o.node, n.Var) and not o.node.is_suppressed_import
            return self.facts.opinion.name(self.module, o.line, o.column, o.name, rest, fullname, variable)

        def doubt(self, why: str, text: str, line: int, via: str | None = "reference", hide: dict | None = None) -> None:
            for cid in self.stack:
                self.facts.doubt(cid, "uses", why, text, self.rel, line, via, hide)

        def named(self, typ, via: str, line: int, text: str, written=None, veto: str | None = None) -> None:
            """written: the annotation before mypy analysed it; veto: said against the name this type was read from."""
            if typ is None or not self.stack:
                if typ is not None and written is not None and self.facts.types and self.facts.opinion is not None:
                    seen: list[str] = []        # Run 27: outside a class body the guard is still asked, for receivers()
                    _class_names(m, typ, self.facts.outside, seen, [], set())
                    names = Written()
                    written.accept(names)
                    self.facts.doubted.update(self.facts.opinion.annotation(self.module, names.found, seen))
                return
            found: list[str] = []
            bad: list[str] = []
            _class_names(m, typ, self.facts.outside, found, bad, set())
            at = typ.line if getattr(typ, "line", -1) > 0 else line
            against: dict[str, str] = {}
            if self.facts.opinion is not None and written is not None and found:
                names = Written()
                written.accept(names)
                against = self.facts.opinion.annotation(self.module, names.found, found)
            for name in found:
                if veto or name in against:
                    self.veto(name, via, at, veto or against[name], text)
                else:
                    self.link(name, via, at, text)
            if bad:
                self.doubt("unresolved annotation" if via == "annotation" else "unresolved name", text, at, via)

        def visit_block(self, block) -> None:
            if block.is_unreachable:            # mypy does not analyse it: nothing inside is known
                self.facts.skipped_blocks.append(f"{self.rel}:{block.line}")
                self.doubt("block skipped by mypy", "unreachable block", block.line, None)
                if self.depth == 0:             # a class written in it exists for some version or platform
                    self.skipped_classes(block, self.stack[-1] if self.stack else self.module)
                return
            super().visit_block(block)

        def skipped_classes(self, block, prefix: str) -> None:
            todo = [(prefix, s) for s in block.body]
            while todo:
                prefix, s = todo.pop(0)
                if isinstance(s, n.ClassDef):
                    cid = f"{prefix}.{s.name}"
                    self.facts.classes.setdefault(cid, {"id": cid, "name": s.name, "file": self.rel, "line": s.line})
                    for kind in ("inherits", "uses"):
                        self.facts.doubt(cid, kind, "class in a block mypy skipped", s.name, self.rel, s.line)
                    todo += [(cid, inner) for inner in s.defs.body]
                elif isinstance(s, n.IfStmt):
                    todo += [(prefix, inner) for b in s.body + ([s.else_body] if s.else_body else []) for inner in b.body]
                elif isinstance(s, (n.TryStmt, n.WithStmt, n.WhileStmt, n.ForStmt)):
                    blocks = [s.body] + list(getattr(s, "handlers", [])) + [getattr(s, "else_body", None), getattr(s, "finally_body", None)]
                    todo += [(prefix, inner) for b in blocks if b is not None for inner in b.body]

        def visit_class_def(self, o) -> None:
            if self.stack:                      # written inside another class's body: part of that body
                for part in list(o.decorators) + list(o.base_type_exprs) + ([o.metaclass] if o.metaclass else []) + list(o.keywords.values()):
                    part.accept(self)
            info = o.info
            listed = self.depth == 0 and not isinstance(info, n.FakeInfo)      # not inside a function: the extractor's rule
            if self.facts.types and self.depth and not isinstance(info, n.FakeInfo):
                listed = True                   # Run 27: inside a function too, under the name Python gives it
            self.path.append(o.name)
            if listed:
                cid = info.fullname
                if self.depth:
                    cid = ".".join([self.module] + self.path)
                    if cid in self.facts.classes:
                        self.facts.twice.add(cid)
                    self.facts.local_ids[info.fullname] = cid
                if self.facts.types and info.mro:
                    self.facts.lines.setdefault(cid, [base.fullname for base in info.mro])
                first = o.defs.body[0] if o.defs.body else None
                starts = [first.line] + [d.line for d in getattr(first, "decorators", [])] if first is not None else [o.line]
                self.facts.classes.setdefault(cid, {"id": cid, "name": o.name, "file": self.rel, "line": o.line})
                self.facts.spans.setdefault(self.rel, []).append((o.line, min(starts), o.end_line or 10 ** 9, cid))
                self.bases(o, cid)
                self.stack.append(cid)
            o.defs.accept(self)
            self.path.pop()
            if listed:
                self.stack.pop()

        def outside_name(self, e) -> str | None:
            """The dotted name of something reached through an import mypy did not follow, when that import
            leaves the package ("railroad.Group" after "import railroad"). None for anything else."""
            attrs: list[str] = []
            while isinstance(e, n.MemberExpr):
                attrs.insert(0, e.name)
                e = e.expr
            node = e.node if isinstance(e, n.NameExpr) else None
            if isinstance(node, n.Var) and node.is_suppressed_import and self.facts.outside(node.fullname):
                module, _, name = node.fullname.rpartition(".")
                return ".".join([self.facts.imports[module][name]] + attrs)
            return None

        def bases(self, o, cid: str) -> None:
            lines: dict[str, int] = {}
            unclear, outside_bases = [], []
            for expr in o.base_type_exprs:
                ref = expr.base if isinstance(expr, n.IndexExpr) else expr      # Parent[str]: the brackets fill in type parameters
                node = ref.node if isinstance(ref, n.RefExpr) else None
                alias = isinstance(node, n.TypeAlias)
                if alias:
                    target = t.get_proper_type(node.target)
                    node = target.type if isinstance(target, t.Instance) else None
                if isinstance(node, n.TypeInfo):
                    lines.setdefault(node.fullname, expr.line)
                    if self.facts.opinion is not None:      # Run 22: the base's name, put to the scope analysis
                        why = self.second(ref, None if alias else node.fullname) or self.facts.opinion.definition(node.fullname)
                        if why:
                            self.facts.base_vetoes.setdefault((cid, node.fullname), (why, _text(m, expr), expr.line))
                elif self.outside_name(ref) is not None:      # imported from outside the package: an outside base
                    target = self.outside_name(ref)
                    outside_bases.append(target)
                    self.facts.inherits.setdefault((cid, target), {"from": cid, "to": target, "file": self.rel, "line": expr.line})
                elif isinstance(ref, n.RefExpr) and ref.fullname in _SPECIAL_BASES:
                    pass
                else:
                    unclear.append(expr)
            for base in o.info.bases:
                name = base.type.fullname
                if name.partition(".")[0] != "builtins":
                    self.facts.inherits.setdefault((cid, name), {"from": cid, "to": name, "file": self.rel, "line": lines.get(name, o.line)})
            for expr in unclear:
                self.facts.doubt(cid, "inherits", "unresolved base", _text(m, expr), self.rel, expr.line)
            if o.info.fallback_to_any and not unclear and not outside_bases:      # Any for another reason, a metaclass for one
                self.facts.doubt(cid, "inherits", "unresolved base", ", ".join(_text(m, e) for e in o.base_type_exprs) or o.name, self.rel, o.line)

        def visit_func(self, o) -> None:
            sig = o.type                        # only what the code annotates: mypy also fills in the type of "self"
            if isinstance(sig, t.CallableType):
                for arg, typ in zip(o.arguments, sig.arg_types):
                    if arg.type_annotation is not None:
                        self.named(typ, "annotation", arg.line if arg.line > 0 else o.line, _type_text(m, arg.type_annotation), arg.type_annotation)
                declared = o.unanalyzed_type.ret_type if isinstance(o.unanalyzed_type, t.CallableType) else None
                self.named(sig.ret_type, "annotation", o.line, _type_text(m, declared) if declared is not None else "return type", declared)
            self.depth += 1
            self.path += [getattr(o, "name", "<lambda>"), "<locals>"]
            super().visit_func(o)
            del self.path[-2:]
            self.depth -= 1

        def visit_decorator(self, o) -> None:
            if self.facts.types:                # Run 27: @x.setter on "def x": mypy leaves the x unanalysed, and it names no class
                for d in o.decorators + getattr(o, "original_decorators", []):
                    if isinstance(d, n.MemberExpr) and d.name in ("setter", "getter", "deleter") and isinstance(d.expr, n.NameExpr) \
                            and d.expr.name == o.func.name and d.expr.node is None:
                        self.quiet.add(id(d.expr))
            super().visit_decorator(o)

        def visit_assignment_stmt(self, o) -> None:
            if o.unanalyzed_type is not None:   # an explicit annotation
                self.named(o.type, "annotation", o.line, _type_text(m, o.unanalyzed_type), o.unanalyzed_type)
            if self.facts.types:
                for lvalue in o.lvalues:
                    self.write(lvalue)
            super().visit_assignment_stmt(o)

        def visit_operator_assignment_stmt(self, o) -> None:
            if self.facts.types:
                self.write(o.lvalue)
            super().visit_operator_assignment_stmt(o)

        def visit_del_stmt(self, o) -> None:
            if self.facts.types:
                self.write(o.expr)
            super().visit_del_stmt(o)

        def write(self, target) -> None:
            """Run 27. For a write "x.name = ...": the classes mypy says x can be, kept for the state side."""
            if isinstance(target, (n.TupleExpr, n.ListExpr)):
                for item in target.items:
                    self.write(item)
            elif isinstance(target, n.StarExpr):
                self.write(target.expr)
            elif isinstance(target, n.MemberExpr):
                infos = self.classes_of(self.types.get(target.expr))
                if infos:
                    above: list[str] = []
                    for info in infos:
                        above += [base.fullname for base in info.mro if base.fullname not in above]
                    self.facts.writes[f"{self.rel}:{target.line}:{target.column}:{target.name}"] = {
                        "classes": [info.fullname for info in infos], "above": above}

        def classes_of(self, typ) -> list | None:
            """Run 27. The classes a value of this type is an object of (or, for a class object, the class), None
            apart. None when mypy does not say: no type, Any, a type variable, a protocol, a callable, or any
            other kind of type; nothing is guessed from those."""
            if typ is None:
                return None
            proper = t.get_proper_type(typ)
            items = [t.get_proper_type(item) for item in proper.items] if isinstance(proper, t.UnionType) else [proper]
            out = []
            for item in items:
                if isinstance(item, t.NoneType):
                    continue
                if isinstance(item, t.TypeType):
                    item = t.get_proper_type(item.item)
                if isinstance(item, t.Instance):
                    info = item.type
                elif isinstance(item, t.CallableType) and item.is_type_obj():
                    info = item.type_object()
                elif isinstance(item, t.TupleType):
                    info = item.partial_fallback.type
                elif isinstance(item, t.TypedDictType):
                    info = item.fallback.type
                else:
                    return None
                if isinstance(info, n.FakeInfo) or info.is_protocol or not info.mro:
                    return None
                if info not in out:
                    out.append(info)
            return out or None

        def visit_cast_expr(self, o) -> None:
            self.named(o.type, "reference", o.line, "cast")
            super().visit_cast_expr(o)

        def visit_assert_type_expr(self, o) -> None:
            self.named(o.type, "reference", o.line, "assert_type")
            super().visit_assert_type_expr(o)

        def visit_type_application(self, o) -> None:
            for typ in o.types:
                self.named(typ, "reference", o.line, _text(m, o.expr))
            super().visit_type_application(o)

        def ref(self, o, text: str) -> bool:
            """True when the expression is the name of a class."""
            node = o.node
            if isinstance(node, n.TypeInfo):
                if self.facts.types and not self.stack and self.facts.opinion is not None:
                    # Run 27: outside a class body no link is counted, but the guards are still asked, for receivers()
                    if self.second(o, node.fullname) or (self.depth and isinstance(o, n.NameExpr) and self.facts.shadowed(self.rel, o.line, o.name)):
                        self.facts.doubted.add(node.fullname)
                if self.depth and isinstance(o, n.NameExpr) and self.facts.shadowed(self.rel, o.line, o.name):
                    self.facts.doubted.add(node.fullname)
                    self.doubt("used before definition", text, o.line)      # a local name at run time, not the class
                    self.refused.add(id(o))
                    self.facts.refused.update((cid, node.fullname) for cid in self.stack)
                    return False
                why = self.second(o, node.fullname) if self.stack else None
                if why:                                     # Run 22: our scope analysis does not read the name as this class
                    self.veto(node.fullname, "reference", o.line, why, text)
                    self.refused.add(id(o))
                    return True
                if not self.link(node.fullname, "reference", o.line, text):
                    self.refused.add(id(o))
                return True
            if isinstance(node, n.TypeAlias):
                self.named(node.target, "reference", o.line, text, veto=self.second(o, None) if self.stack else None)
            elif isinstance(node, n.Var) and node.is_suppressed_import:
                if not self.facts.outside(node.fullname):
                    self.doubt("unresolved import", text, o.line)
            elif node is None and isinstance(o, n.NameExpr):
                self.doubt("unresolved name", text, o.line)
            return False

        def visit_name_expr(self, o) -> None:
            if id(o) in self.quiet:
                return
            self.ref(o, o.name)

        def visit_member_expr(self, o) -> None:
            if not self.ref(o, _text(m, o)):    # in Outer.Inner the "Outer" in front is not a use of Outer
                super().visit_member_expr(o)

        def result(self, o) -> None:
            """(Run 23) What a call hands back, by mypy's type for that call: each class the type names is a link.
            Where mypy has no type for it nothing is counted; the call is listed when what is called is defined
            in the package, and only counted otherwise."""
            typ = self.types.get(o)
            if typ is None:
                return                          # not typed at all: callee() has listed it
            inner = o.callee                    # what is called starts from a name a guard refused: mypy's type for
            while inner is not None:            # the call rests on the same reading of that name, so it is not used
                if id(inner) in self.refused:
                    return
                inner = (inner.expr if isinstance(inner, n.MemberExpr) else inner.callee if isinstance(inner, n.CallExpr)
                         else inner.base if isinstance(inner, n.IndexExpr) else None)
            proper = t.get_proper_type(typ)
            if isinstance(proper, t.AnyType):
                if self.facts.types and isinstance(o.callee, (n.MemberExpr, n.SuperExpr)) and o.callee.name == "__init__":
                    return                      # Run 27: __init__ hands back None, whatever its annotations say
                if self.untyped(o) is None:     # otherwise the call is already listed, as a call on an unknown type
                    if self.facts.supers and isinstance(o.callee, n.SuperExpr) and self.hands_nothing_back(o):
                        return                  # Run 30: resolved to the parent's method, which returns no value
                    if self.own(o, proper):
                        self.doubt("call with untyped result", _text(m, o.callee), o.line, hide={"hide": "result"})
                    else:
                        self.facts.results_not_listed += 1
                return
            found: list[str] = []
            _class_names(m, typ, self.facts.outside, found, [], set())
            for name in found:
                self.link(name, "result", o.line, _text(m, o))

        def hands_nothing_back(self, o) -> bool:
            """Run 30. True when mypy resolves the call to a plain method defined in the package (a def with no
            decorator, not a generator, not async) whose body has no "return" with a value other than None."""
            callee = self.types.get(o.callee)
            callee = t.get_proper_type(callee) if callee is not None else None
            defined = callee.definition if isinstance(callee, t.CallableType) else None
            if not isinstance(defined, n.FuncDef) or defined.info is None or isinstance(defined.info, n.FakeInfo) \
                    or not self.facts.inside(defined.fullname) or defined.is_decorated or defined.is_overload \
                    or defined.is_generator or defined.is_coroutine or defined.is_async_generator or defined.is_awaitable_coroutine \
                    or defined.body is None:
                return False
            look = Returns()
            defined.body.accept(look)
            return not look.value

        def own(self, o, result) -> bool:
            """True when what a call calls is defined in the analysed package, as far as mypy says."""
            callee = self.types.get(o.callee)
            callee = t.get_proper_type(callee) if callee is not None else None
            if isinstance(callee, t.Overloaded):
                callee = callee.items[0]
            defined = callee.definition if isinstance(callee, t.CallableType) else None
            if defined is None and isinstance(o.callee, n.RefExpr) and isinstance(o.callee.node, (n.FuncBase, n.Decorator)):
                defined = o.callee.node
            if defined is not None:
                return self.facts.inside(defined.fullname)
            return result.type_of_any == t.TypeOfAny.unannotated       # no definition known: a function without annotations

        def visit_call_expr(self, o) -> None:
            self.callee(o)
            if self.facts.types and self.stack:
                self.by_name(o)
            o.callee.accept(self)
            if self.facts.results and self.stack and o.analyzed is None:
                self.result(o)                  # after the callee: result() needs to know what was refused in it
            if o.analyzed is not None:          # cast(...), NamedTuple(...), TypeVar(...): mypy analysed them as a whole
                a = o.analyzed
                if isinstance(a, n.NamedTupleExpr) and a.info.tuple_type is not None:
                    self.named(a.info.tuple_type, "reference", o.line, _text(m, o))
                elif isinstance(a, n.TypedDictExpr) and a.info.typeddict_type is not None:
                    self.named(a.info.typeddict_type, "reference", o.line, _text(m, o))
                elif isinstance(a, n.NewTypeExpr):
                    self.named(a.old_type, "reference", o.line, _text(m, o))
                elif isinstance(a, n.TypeVarExpr):
                    for typ in [a.upper_bound, a.default] + list(a.values):
                        self.named(typ, "reference", o.line, _text(m, o))
                a.accept(self)
            else:
                for arg in o.args:
                    arg.accept(self)

        def visit_super_expr(self, o) -> None:
            pass                                # super().name: mypy keeps the "super()" inside unanalysed; it names no class

        def untyped(self, o) -> str | None:
            """Why the target of a call is unknown: mypy types it as Any, or did not type it. None when it is known."""
            typ = self.types.get(o.callee)
            if typ is None and isinstance(o.callee, n.MemberExpr):
                typ = self.types.get(o.callee.expr)        # the object the method is called on
            if typ is None:
                return None if o in self.types else f"{_text(m, o.callee)} (not typed by mypy)"
            typ = t.get_proper_type(typ)
            if not isinstance(typ, t.AnyType):
                return None
            origin = typ.source_any if typ.type_of_any == t.TypeOfAny.from_another_any and typ.source_any is not None else typ
            if origin.type_of_any == t.TypeOfAny.from_unimported_type and self.facts.outside(origin.missing_import_name):
                return None                     # something imported from outside the package
            return _text(m, o.callee)

        def callee(self, o) -> None:
            """A call whose target is unknown may reach any class. In f(...).g(...) with f unknown, only f is listed."""
            if not self.stack:
                return
            before = o.callee.expr if isinstance(o.callee, n.MemberExpr) else None
            if isinstance(before, n.CallExpr) and self.untyped(before) is not None:
                return
            why = self.untyped(o)
            if why is not None:
                self.doubt("call on unknown type", why, o.line, hide=self.hides(o, why))
                self.listed.add(id(o.callee))
            elif self.facts.types:
                self.stored(o)

        def stored(self, o) -> None:
            """Run 27. A call of a variable or an attribute that holds a class. Where mypy's type for what is called
            is a class object, the class is a link (via "result": it rests on that type alone). Where the type
            says nothing about which class (None, plain "type", type[Any], "object") the call is listed as unknown."""
            callee = o.callee
            if not isinstance(callee, (n.NameExpr, n.MemberExpr)) or isinstance(callee.node, (n.TypeInfo, n.FuncBase, n.Decorator, n.TypeAlias, n.MypyFile)):
                return                          # the class's own name, a function, a method: read as before
            typ = self.types.get(callee)
            if typ is None:
                return
            inner = callee                      # as for a result (Run 23): not from a name a guard refused
            while inner is not None:
                if id(inner) in self.refused:
                    return
                inner = inner.expr if isinstance(inner, n.MemberExpr) else None
            proper = t.get_proper_type(typ)
            items = [t.get_proper_type(item) for item in proper.items] if isinstance(proper, t.UnionType) else [proper]
            found, blank, other = [], False, False
            for item in items:
                if isinstance(item, t.NoneType):
                    continue
                if isinstance(item, t.TypeType):
                    inside = t.get_proper_type(item.item)
                    if isinstance(inside, t.Instance):
                        found.append(inside.type.fullname)
                    elif isinstance(inside, t.AnyType):
                        blank = True
                    else:
                        other = True
                elif isinstance(item, t.CallableType) and item.is_type_obj():
                    found.append(item.type_object().fullname)
                elif isinstance(item, t.Instance) and item.type.fullname in ("builtins.type", "builtins.object"):
                    blank = True
                else:
                    other = True                # a function, an object with __call__, Any (listed already): not a stored class
            for name in found:
                self.link(name, "result", o.line, _text(m, o))
            if blank or not (found or other):   # the second: nothing but None
                self.doubt(STORED, _text(m, callee), o.line, hide={"hide": "object"})

        def by_name(self, o) -> None:
            """Run 27. getattr(x, "Name") is read as x.Name: a link when mypy finds a class of that name on the module
            or class x. getattr(x, name) with a computed name is listed as unknown when x could hold a class."""
            callee = o.callee
            if not (isinstance(callee, n.NameExpr) and callee.fullname == "builtins.getattr" and len(o.args) in (2, 3)
                    and all(kind == n.ARG_POS for kind in o.arg_kinds)):
                return
            asked, name = o.args[0], o.args[1]
            module = asked.node if isinstance(asked, n.RefExpr) and isinstance(asked.node, n.MypyFile) else None
            infos = None if module is not None else self.classes_of(self.types.get(asked))
            if isinstance(name, n.StrExpr):
                node = None
                if module is not None:
                    symbol = module.names.get(name.value)
                    node = symbol.node if symbol is not None else None
                else:
                    for info in infos or []:
                        symbol = info.get(name.value)
                        node = symbol.node if symbol is not None and isinstance(symbol.node, n.TypeInfo) else node
                if isinstance(node, n.TypeInfo):
                    text = f"getattr({_text(m, asked)}, {name.value!r})"
                    named_class = isinstance(asked, n.RefExpr) and isinstance(asked.node, n.TypeInfo)
                    why = self.second(asked, asked.node.fullname if named_class else None) if module is not None or named_class else None
                    if why:
                        self.veto(node.fullname, "reference", o.line, why, text)
                    else:
                        self.link(node.fullname, "reference", o.line, text)
                return
            if id(o) in self.listed:
                return                          # its result is called, and that call is listed already
            if module is not None:
                could = self.facts.inside(module.fullname)
            elif infos is None:
                typ = self.types.get(asked)
                proper = t.get_proper_type(typ) if typ is not None else None
                origin = proper
                if isinstance(proper, t.AnyType) and proper.type_of_any == t.TypeOfAny.from_another_any and proper.source_any is not None:
                    origin = proper.source_any
                could = not (isinstance(origin, t.AnyType) and origin.type_of_any == t.TypeOfAny.from_unimported_type
                             and self.facts.outside(origin.missing_import_name))
            else:
                could = any(isinstance(symbol.node, n.TypeInfo) for info in infos for base in info.mro for symbol in base.names.values())
            if could:
                self.doubt(BY_NAME, f"getattr({_text(m, asked)}, ...)", o.line, hide={"hide": "object"})

        def hides(self, o, why: str) -> dict:
            """What a call on an unknown type could be hiding (Run 17; the three kinds are in hiding.py).
            "member": x.m() where mypy gives the value x the type Any, and super().m() where the parent is
            unknown: a method m called on a value of unknown type. "object": every other such call, where
            the thing called is itself unknown: a name typed Any, an attribute typed Any of a value whose
            type is known (self.factory()), the result of another call, a call mypy did not type at all."""
            callee = o.callee
            if why.endswith("(not typed by mypy)"):
                return {"hide": "object"}
            if isinstance(callee, n.SuperExpr):
                return {"hide": "member", "member": callee.name}
            if isinstance(callee, n.MemberExpr):
                typ = self.types.get(callee.expr)
                if typ is None or isinstance(t.get_proper_type(typ), t.AnyType):
                    return {"hide": "member", "member": callee.name}
            return {"hide": "object"}

    return Walk


def _build(m: _Mypy, sources: dict[str, Path]):
    """Run mypy on the given modules. Returns (result, {module: message} for the files it could not read)."""
    options = m.options.Options()
    options.incremental = False                 # no cache is read or written
    options.cache_dir = os.devnull
    options.sqlite_cache = False
    options.config_file = None                  # no configuration file is read; every option is set here
    options.python_executable = None            # installed packages are not searched
    options.mypy_path = []
    options.preserve_asts = True                # keep function bodies after checking
    options.export_types = True                 # keep the type of every expression
    options.check_untyped_defs = True           # look inside functions that have no annotations
    options.show_absolute_path = True
    options.show_error_codes = True
    options.show_column_numbers = False
    options.pretty = False
    options.num_workers = 0
    failed: dict[str, str] = {}
    saved = os.environ.pop("MYPYPATH", None)
    try:
        with tempfile.TemporaryDirectory(prefix="spectracer-mypy-") as empty:
            while True:
                todo = [m.modulefinder.BuildSource(str(path), module) for module, path in sources.items() if module not in failed]
                try:
                    # alt_lib_path: an empty folder; giving one keeps the current directory out of the search path
                    result = m.build.build(todo, options, alt_lib_path=empty, stdout=io.StringIO(), stderr=io.StringIO())
                    return result, failed, options
                except m.errors.CompileError as error:
                    culprit = error.module_with_blocker
                    by_path = {str(path): module for module, path in sources.items()}
                    for line in error.messages:
                        found = _ERROR_LINE.match(line)
                        if culprit is None and found and found.group(1) in by_path:
                            culprit = by_path[found.group(1)]
                    if culprit is None or culprit in failed or culprit not in sources:
                        raise RuntimeError("mypy could not analyse the package: " + "; ".join(error.messages[:5])) from error
                    mine = [l for l in error.messages if l.startswith(str(sources[culprit]) + ":")]
                    failed[culprit] = "; ".join(_ERROR_LINE.match(l).group(3) if _ERROR_LINE.match(l) else l for l in mine[:3]) or "blocking error"
    finally:
        if saved is not None:
            os.environ["MYPYPATH"] = saved


_SEEN: dict[tuple, str] = {}                    # facts already read in this process, by the exact content of the files


def receivers(root: str | Path, scope_check: str | None = None, call_results: str | None = None, scope_fixes: str | None = None) -> dict:
    """Run 27, for the state side. mypy's reading of the object of every attribute write "x.name = ..." of a package:
      "writes"   "file:line:column:name" (the position of x, the attribute's name) -> {"classes": the classes x can
                 be, None apart; "above": those classes and all their ancestors}. A write is listed only when mypy
                 gives plain classes for x; no type, Any, a protocol, a type variable or any other kind of type is
                 not listed, and the reader is to treat such a write as untyped.
      "lines"    class of the package -> the class and all its ancestors, in mypy's order
      "doubted"  the classes about which one of the guards (used before definition, Run 11; our scope analysis,
                 Run 22) spoke against mypy's reading of a name, anywhere in the package
    Unproved: these are mypy's types, read from mypy's own binding of names. It is the same analysis, read once
    and kept, that mypy_facts() returns the class links of; the Run 27 switch is on in it."""
    return json.loads(_analysed(root, scope_check, call_results, "on", scope_fixes)[1])


def mypy_facts(root: str | Path, scope_check: str | None = None, call_results: str | None = None, types: str | None = None,
               scope_fixes: str | None = None, super_calls: str | None = None) -> dict:
    """The facts for a package. Reading the same files again in one process returns the same facts
    without running mypy again; any change to any file's content runs it again.

    scope_check: "on" (the default since Run 22) puts every name from which mypy gives a class link to our
    own scope analysis as well (the class Opinion) and lists a disagreement as unknown; "off" leaves the facts as
    they were before Run 22. The environment variable SPECTRACER_SCOPE_CHECK sets the default.
    call_results: "on" (the default in Run 23 only; since Run 24 the default is "off") also counts "A uses B" where code in A makes a call and mypy's
    type for the result names B, and lists calls of the package's own functions whose result has no type; "off"
    leaves the facts as they were after Run 22. The environment variable SPECTRACER_CALL_RESULTS sets the default.
    types: the switch of Run 27 (see the module notes); "off" leaves the facts as they were after Run 26. The
    environment variable SPECTRACER_STATE_TYPES sets the default, "on".
    scope_fixes (Run 30): "on" (the default): a module-level "del Name" is no binding, and "self.Name" is not judged by
    "self" (see the module notes); "off": the scope check exactly as in Run 22. SPECTRACER_SCOPE_FIXES sets the default.
    super_calls (Run 30): "on" (the default): under call_results="on" a super().m() call that mypy resolves to a method
    of the package which returns no value is not listed; "off": as before. SPECTRACER_SUPER_CALLS sets the default."""
    return json.loads(_analysed(root, scope_check, call_results, types, scope_fixes, super_calls)[0])


def _analysed(root: str | Path, scope_check: str | None, call_results: str | None, types: str | None,
              scope_fixes: str | None = None, super_calls: str | None = None) -> tuple[str, str]:
    """The facts and the receivers of a package, each as JSON text; read once for the same files and switches."""
    scope_check = scope_check or os.environ.get("SPECTRACER_SCOPE_CHECK", "on")
    if scope_check not in ("on", "off"):
        raise ValueError(f"scope_check must be 'on' or 'off', not {scope_check!r}")
    call_results = call_results or os.environ.get("SPECTRACER_CALL_RESULTS", "off")      # off by default since Run 24
    if call_results not in ("on", "off"):
        raise ValueError(f"call_results must be 'on' or 'off', not {call_results!r}")
    types = reader.types_mode(types)
    scope_fixes = reader.switch(scope_fixes, "SPECTRACER_SCOPE_FIXES", "scope_fixes")
    super_calls = reader.switch(super_calls, "SPECTRACER_SUPER_CALLS", "super_calls")
    m = _Mypy()
    root = Path(root).resolve()
    key = (str(root), m.version, scope_check, call_results, types, scope_fixes, super_calls) + tuple((str(p), hashlib.sha256(p.read_bytes()).hexdigest()) for p in sorted(root.rglob("*.py")))
    if key not in _SEEN:
        while len(_SEEN) >= 8:                  # a few packages are kept, the oldest dropped first
            del _SEEN[next(iter(_SEEN))]
        facts, extras = _read(m, root, scope_check == "on", call_results == "on", types == "on", scope_fixes == "on", super_calls == "on")
        _SEEN[key] = (json.dumps(facts), json.dumps(extras))
    return _SEEN[key]


def _read(m: _Mypy, root: Path, scope_check: bool = False, call_results: bool = False, types: bool = False,
          fixes: bool = False, supers: bool = False) -> tuple[dict, dict]:
    facts = _Facts(root.name)
    facts.results = call_results
    facts.types = types
    facts.fixes = fixes
    facts.supers = supers
    if scope_check:
        facts.opinion = Opinion(facts.imports, types, fixes)
    sources: dict[str, Path] = {}
    rels: dict[str, str] = {}
    by_syntax: dict[str, dict] = {}             # the classes the extractor's rule lists, read from the syntax tree
    inline: list[str] = []                      # modules with a "# mypy:" comment
    read, skipped = reader.package_files(root, types)      # Run 27: a file that cannot be read is left out and named
    defined: dict[str, int] = {}                # Run 27: how many class statements give each id
    for path, text, tree in read:
        module = _module_name(root, path)
        sources[module] = path
        rels[module] = path.relative_to(root.parent).as_posix()
        if _INLINE_CONFIG.search(text):
            inline.append(module)
        facts.imports[module] = _imports(tree, module, path.name == "__init__.py")
        if facts.opinion is not None:
            facts.opinion.read(module, text, tree, str(path), path.name == "__init__.py")
        for cid, node in _class_nodes(tree, module, local=types):
            if cid not in by_syntax or not reader.is_local(cid):        # of a class written twice in one function, the first
                by_syntax[cid] = {"id": cid, "name": node.name, "file": rels[module], "line": node.lineno, "module": module}
        for cid, _ in _class_nodes(tree, module, True, True) if types else []:
            defined[cid] = defined.get(cid, 0) + 1
    if facts.opinion is not None:
        facts.opinion.known = set(by_syntax)

    result, failed, options = _build(m, sources)

    # mypy's own errors, by file and line; also those a "type: ignore" comment silenced
    by_rel = {str(path): rels[module] for module, path in sources.items()}
    reported: list[tuple[str, int, str, str]] = []
    for line in result.errors:
        found = _ERROR_LINE.match(line)
        if found and found.group(1) in by_rel:
            reported.append((by_rel[found.group(1)], int(found.group(2)), found.group(4) or "error", found.group(3).strip()))
    for file, lines in result.manager.errors.used_ignored_lines.items():
        for number, codes in lines.items():
            for code in sorted(set(codes)):
                if os.path.abspath(file) in by_rel:
                    reported.append((by_rel[os.path.abspath(file)], number, code, "silenced by a type: ignore comment"))
    for file, number, code, message in reported:
        if code == "used-before-def":
            name = _BEFORE_DEF.search(message)
            if name is None:
                facts.before_def[(file, number)] = None
            elif facts.before_def.get((file, number), set()) is not None:
                facts.before_def.setdefault((file, number), set()).add(name.group(1))

    Walk = _walker(m)
    for module in sorted(sources):
        tree = result.files.get(module) if module not in failed else None
        if tree is None:
            failed.setdefault(module, "mypy gave no tree for this file")
            continue
        try:
            tree.accept(Walk(facts, module, rels[module], result.types))
        except RecursionError:
            failed[module] = "expression nested too deeply to walk"

    # A class the syntax tree has and mypy's facts lack, or one in a file that failed: nothing about it is known.
    for cid, row in by_syntax.items():
        why = failed.get(row["module"])
        if cid not in facts.classes or why:
            facts.classes.setdefault(cid, {k: row[k] for k in ("id", "name", "file", "line")})
            for kind in ("inherits", "uses"):
                facts.doubt(cid, kind, "file not analysed by mypy" if why else "class not analysed by mypy", why or row["name"], row["file"], row["line"])

    # Run 27: mypy names a class written inside a function "Name@line"; it is listed under the name Python gives it.
    ours = lambda fullname: facts.local_ids.get(fullname, fullname)
    facts.twice |= {cid for cid, count in defined.items() if count > 1 and cid in facts.classes}
    for cid in sorted(facts.twice):             # two class statements for one name (one per branch): which holds is decided when the program runs
        for key in [k for k in facts.inherits if k[0] == cid]:
            del facts.inherits[key]
        for key in [k for k in facts.uses if k[0] == cid]:
            del facts.uses[key]
        for kind in ("inherits", "uses"):
            facts.doubt(cid, kind, TWICE_DEFINED, facts.classes[cid]["name"], facts.classes[cid]["file"], facts.classes[cid]["line"])

    # Run 22: what the scope analysis spoke against, where mypy's link was to a class of the package.
    for (cid, base), (why, text, line) in facts.base_vetoes.items():
        facts.doubted.add(base)
        if ours(base) in facts.classes and (cid, base) in facts.inherits:
            del facts.inherits[(cid, base)]
            facts.doubt(cid, "inherits", why, text, facts.classes[cid]["file"], line)
    for cid, target, via, why, text, file, line in facts.vetoes:
        if cid != ours(target) and ours(target) in facts.classes:
            facts.doubt(cid, "uses", why, text, file, line, via, {"hide": "name"})

    # mypy's errors about names and types, on the lines of a class, where the walk listed nothing itself
    already = {(u["from"], u["kind"], u["line"]) for u in facts.unknown.values()}
    for file, number, code, message in reported:
        for first, body, last, cid in facts.spans.get(file, []):
            if code in _CODES and first <= number <= last:
                for kind in (["inherits"] if number < body else ["uses"] if number > first else ["inherits", "uses"]):
                    name = _NOT_DEFINED.match(message)
                    if name:        # in an annotation mypy leaves no other trace of an undefined name
                        facts.doubt(cid, kind, "unresolved name", name.group(1), file, number)
                    elif (cid, kind, number) not in already:
                        facts.doubt(cid, kind, "mypy error", f"{code}: {message}"[:120], file, number)

    # A "# mypy:" comment in a file can switch errors off, and two of the checks above rest on errors.
    for module in inline:
        for first, body, last, cid in facts.spans.get(rels[module], []):
            facts.doubt(cid, "uses", "own mypy options", '"# mypy:" comment in the file; errors may be hidden', rels[module], first)

    classes = facts.classes
    inherits = [dict(e, to=ours(e["to"])) for e in facts.inherits.values()]
    inherits = [dict(e, internal=e["to"] in classes) for e in inherits]
    inherits = [{"from": e["from"], "to": e["to"], "internal": e["internal"], "file": e["file"], "line": e["line"]} for e in inherits]
    uses = [dict(e, to=ours(e["to"])) for e in facts.uses.values()]
    uses = [e for e in uses if e["from"] in classes and e["to"] in classes and e["from"] != e["to"]]
    # Run 23: where a guard refused to read a name in class A as class B, a call result typed B in A may rest on
    # the same reading (mypy types "first = B; first()" from it), so A gets no link to B through a result either.
    refused = {(a, ours(b)) for a, b in facts.refused}
    uses = [e for e in uses if not (e["via"] == "result" and (e["from"], e["to"]) in refused)]

    # As in the extractor: a reference to the class's own ancestor is kept but marked.
    parents: dict[str, set[str]] = {}
    for e in inherits:
        if e["internal"]:
            parents.setdefault(e["from"], set()).add(e["to"])

    def ancestors(cid: str) -> set[str]:
        found, todo = set(), list(parents.get(cid, ()))
        while todo:
            current = todo.pop()
            if current not in found:
                found.add(current)
                todo += parents.get(current, ())
        return found

    for e in uses:
        if e["via"] in ("reference", "result") and e["to"] in ancestors(e["from"]):
            e["redundant"] = True

    # Run 27, for the state side: the receivers of attribute writes, and what is needed to read them.
    if facts.opinion is not None:
        facts.doubted.update(cid for cid in facts.lines if facts.opinion.definition(cid))
    extras = {
        "writes": {where: {"classes": [ours(c) for c in found["classes"]], "above": [ours(c) for c in found["above"]]}
                   for where, found in sorted(facts.writes.items())},
        "lines": {cid: [ours(c) for c in line] for cid, line in sorted(facts.lines.items())},
        "doubted": sorted({ours(c) for c in facts.doubted} | facts.twice),
        "read_by": f"mypy {m.version} (unproved)",
    }
    key = lambda e: (e["from"], e.get("to", e.get("text", "")), e["line"])
    return {
        "root": root.name,
        "classes": sorted(classes.values(), key=lambda c: c["id"]),
        "inherits": sorted(inherits, key=key),
        "uses": sorted(uses, key=key),
        "unknown": sorted(facts.unknown.values(), key=lambda u: (u["from"], u["text"], u["line"], u["kind"], u["why"])),
        "source": {"tool": "mypy", "version": m.version, "build": "pure-python",
                   "python_version": ".".join(str(v) for v in options.python_version), "platform": options.platform,
                   **({"scope_check": "symtable"} if scope_check else {}), **({"call_results": "mypy"} if call_results else {}),
                   **({"stored_classes": "mypy"} if types else {})},
        "notes": {"mypy_errors": len(result.errors), "files_not_analysed": {rels[k]: v for k, v in sorted(failed.items())},
                  "blocks_skipped": sorted(facts.skipped_blocks),
                  **({"untyped_results_not_listed": facts.results_not_listed} if call_results else {}),
                  **({"files_not_read": skipped} if skipped else {})},
    }, extras


def differences(ours: dict, theirs: dict) -> dict:
    """The links between classes of the package that only one of the two sources has.
    ours: the result of extract(); theirs: the result of mypy_facts()."""
    def links(facts: dict, kind: str) -> dict:
        return {(e["from"], e["to"]): f'{e["file"]}:{e["line"]}' for e in facts[kind] if e.get("internal", True)}

    def only(a: dict, b: dict, kind: str) -> list[dict]:
        mine, other = links(a, kind), links(b, kind)
        return [{"edge": list(edge), "at": mine[edge]} for edge in sorted(mine) if edge not in other]

    names = lambda facts: {c["id"] for c in facts["classes"]}
    return {
        "only_extractor": {"classes": sorted(names(ours) - names(theirs)),
                           "inherits": only(ours, theirs, "inherits"), "uses": only(ours, theirs, "uses")},
        "only_mypy": {"classes": sorted(names(theirs) - names(ours)),
                      "inherits": only(theirs, ours, "inherits"), "uses": only(theirs, ours, "uses")},
    }
