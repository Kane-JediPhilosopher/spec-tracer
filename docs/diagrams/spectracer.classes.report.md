# Spec Tracer report: spectracer.classes.mmd

**Verdict:** the diagram **conforms** to the code (decided by the Lean checker). 0 drawn arrows could not be confirmed.

**Drawn arrows:** 4 confirmed, 0 not found, 0 could not be confirmed (unverified).

**Label: statically checked.** Each drawn element was compared with facts read from the code by a deterministic extractor. Nothing here is proved about how the code runs. Arrow labels are not checked.

**Class links read by:** mypy 2.5.0 (pure-python build; analysed as Python 3.12 on linux). Call sites are read by Spec Tracer's own code.

## Diagram

~~~mermaid
%% Classes of src/spectracer. Drawn by Claude; checked by Spec Tracer itself.
classDiagram
    class DiagramError
    class ClassDiagram
    class ModuleDiagram
    class StateDiagram
    class AmbiguousName
    class SubjectNotFound
    class _Ctx
    class MypyUnavailable
    class _Mypy
    class _Facts
    class RecorderUnavailable
    class _Unreadable
    class Recording
    class _Recorder
    _Mypy ..> MypyUnavailable
    _Recorder ..> RecorderUnavailable
    _Recorder ..> Recording
    _Recorder ..> _Unreadable
~~~

## Coverage

14 of 19 classes drawn.

Not drawn, so not checked:
- spectracer.behaviour._Field
- spectracer.extract._Scopes
- spectracer.hiding.Split
- spectracer.mypy_facts.Opinion
- spectracer.mypy_facts._FileScopes

## In the diagram, not in the code

None.

## Could not be confirmed (unverified)

No matching fact was found for these arrows, but the element each one starts from has something the extractor could not resolve, so the link could be hiding there. They are not counted as errors and they are not checked.

For a "uses" arrow the rule is finer: the arrow is listed here only when something unresolved in the class it starts from could hide that very link. A name that could not be resolved, or a call of an unknown object, could hide a link to any class. A call `x.m()` on a value of unknown type could hide a link to a class only if that class, an ancestor of it or a descendant of it defines a member named `m`. Which links a doubt could hide is worked out by Python code that is not proved; the Lean checker takes that list as given. The reason in square brackets after each arrow below comes from that code.

None.

## In the code, not in the diagram

Only links between drawn elements are listed.

None.

## Unknown

Names on drawn elements that the extractor could not resolve. A link may be hiding here.

- spectracer.mypy_facts._Mypy: uses 'build' (spectracer/mypy_facts.py:120)
- spectracer.mypy_facts._Mypy: uses 'build' (spectracer/mypy_facts.py:124)
- spectracer.mypy_facts._Mypy: uses 'errors' (spectracer/mypy_facts.py:124)
- spectracer.mypy_facts._Mypy: uses 'import-not-found: Cannot find implementation or library stub for module named "mypy"' (spectracer/mypy_facts.py:112)
- spectracer.mypy_facts._Mypy: uses 'import-not-found: Cannot find implementation or library stub for module named "mypy.version"' (spectracer/mypy_facts.py:112)
- spectracer.mypy_facts._Mypy: uses 'modulefinder' (spectracer/mypy_facts.py:124)
- spectracer.mypy_facts._Mypy: uses 'mypy' (spectracer/mypy_facts.py:116)
- spectracer.mypy_facts._Mypy: uses 'mypy' (spectracer/mypy_facts.py:117)
- spectracer.mypy_facts._Mypy: uses 'mypy' (spectracer/mypy_facts.py:123)
- spectracer.mypy_facts._Mypy: uses 'nodes' (spectracer/mypy_facts.py:124)
- spectracer.mypy_facts._Mypy: uses 'options' (spectracer/mypy_facts.py:125)
- spectracer.mypy_facts._Mypy: uses 'traverser' (spectracer/mypy_facts.py:125)
- spectracer.mypy_facts._Mypy: uses 'types' (spectracer/mypy_facts.py:125)
- spectracer.mypy_facts._Mypy: uses 'typetraverser' (spectracer/mypy_facts.py:125)
- spectracer.recorder._Recorder: uses 'name.startswith' (spectracer/recorder.py:508)
- spectracer.recorder._Recorder: uses 'self._finish (not typed by mypy)' (spectracer/recorder.py:432)
- spectracer.recorder._Recorder: uses 'stores.get' (spectracer/recorder.py:409)

## Unchecked labels

None.

## How much of this package is checkable

- 14 modules, 6320 lines, 19 classes, 188 functions
- 10 of 19 classes have at least one link to another class in the package
- 84% of parameters carry a type annotation (annotations are one of the two sources of "uses" links)
- 35% of call sites could be resolved to a target (1162 could not)
- 0 names in annotations or base classes could not be resolved
- 0 state fields found

## Coupling

Values only; no thresholds are applied.

- Propagation cost: 0.08
- Dependency cycles: none

| Class | In | Out | Instability |
|---|---|---|---|
| spectracer.behaviour._Ctx | 0 | 0 | n/a |
| spectracer.behaviour._Field | 0 | 0 | n/a |
| spectracer.check.AmbiguousName | 0 | 0 | n/a |
| spectracer.check.SubjectNotFound | 0 | 0 | n/a |
| spectracer.extract._Scopes | 1 | 0 | 0.0 |
| spectracer.hiding.Split | 0 | 0 | n/a |
| spectracer.mermaid.ClassDiagram | 0 | 0 | n/a |
| spectracer.mermaid.DiagramError | 0 | 0 | n/a |
| spectracer.mermaid.ModuleDiagram | 0 | 0 | n/a |
| spectracer.mermaid.StateDiagram | 0 | 0 | n/a |
| spectracer.mypy_facts.MypyUnavailable | 1 | 0 | 0.0 |
| spectracer.mypy_facts.Opinion | 1 | 1 | 0.5 |
| spectracer.mypy_facts._Facts | 0 | 1 | 1.0 |
| spectracer.mypy_facts._FileScopes | 1 | 1 | 0.5 |
| spectracer.mypy_facts._Mypy | 0 | 1 | 1.0 |
| spectracer.recorder.RecorderUnavailable | 1 | 0 | 0.0 |
| spectracer.recorder.Recording | 1 | 0 | 0.0 |
| spectracer.recorder._Recorder | 0 | 3 | 1.0 |
| spectracer.recorder._Unreadable | 1 | 0 | 0.0 |
