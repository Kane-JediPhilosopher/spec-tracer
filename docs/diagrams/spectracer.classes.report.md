# Spec Tracer report: spectracer.classes.mmd

**Verdict:** the diagram **conforms** to the code (decided by the Lean checker). 0 drawn arrows could not be confirmed.

**Drawn arrows:** 13 confirmed, 0 not found, 0 could not be confirmed (unverified).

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
    class Graph
    class GraphError
    class AmbiguousDrawnName
    class SubjectNotInGraph
    class CannotWrite
    class GraphDoesNotFit
    GraphError <|-- GraphDoesNotFit
    AmbiguousName <|-- AmbiguousDrawnName
    SubjectNotFound <|-- SubjectNotInGraph
    GraphError <|-- AmbiguousDrawnName
    GraphError <|-- SubjectNotInGraph
    Graph ..> GraphError
    Graph ..> SubjectNotInGraph
    Graph ..> AmbiguousDrawnName
    Graph ..> AmbiguousName
    _Mypy ..> MypyUnavailable
    _Recorder ..> RecorderUnavailable
    _Recorder ..> Recording
    _Recorder ..> _Unreadable
~~~

## Coverage

20 of 39 classes drawn.

Not drawn, so not checked:
- spectracer.behaviour._Field
- spectracer.callfacts._File
- spectracer.callfacts._Reading
- spectracer.callfacts._Reading.__init__.<locals>.Collect
- spectracer.callfacts._Scope
- spectracer.callfacts._Sites
- spectracer.extract._Scopes
- spectracer.hiding.Split
- spectracer.mypy_facts.Opinion
- spectracer.mypy_facts._FileScopes
- spectracer.mypy_facts._walker.<locals>.Returns
- spectracer.mypy_facts._walker.<locals>.Walk
- spectracer.mypy_facts._walker.<locals>.Written
- spectracer.reader._Getattr
- spectracer.rules.GraphNotGiven
- spectracer.sequence.Message
- spectracer.sequence.Participant
- spectracer.sequence.SequenceDiagram
- spectracer.sequence._Builder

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

- spectracer.graph.Graph: uses 'by[...].setdefault' (spectracer/graph.py:292)
- spectracer.graph.Graph: uses 'by[...].setdefault' (spectracer/graph.py:293)
- spectracer.graph.Graph: uses 'by[...].setdefault' (spectracer/graph.py:295)
- spectracer.graph.Graph: uses 'd[...].items' (spectracer/graph.py:272)
- spectracer.graph.Graph: uses 'e[...].get' (spectracer/graph.py:410)
- spectracer.graph.Graph: uses 'e[...].get' (spectracer/graph.py:525)
- spectracer.graph.Graph: uses 'e[...].get' (spectracer/graph.py:526)
- spectracer.graph.Graph: uses 'e[...].get' (spectracer/graph.py:528)
- spectracer.graph.Graph: uses 'e[...].get' (spectracer/graph.py:530)
- spectracer.graph.Graph: uses 'e[...].items' (spectracer/graph.py:546)
- spectracer.graph.Graph: uses 'e[...].startswith' (spectracer/graph.py:396)
- spectracer.graph.Graph: uses 'e[...].startswith' (spectracer/graph.py:398)
- spectracer.graph.Graph: uses 'e[...].startswith' (spectracer/graph.py:443)
- spectracer.graph.Graph: uses 'e[...].startswith' (spectracer/graph.py:464)
- spectracer.graph.Graph: uses 'e[...].startswith' (spectracer/graph.py:465)
- spectracer.graph.Graph: uses 'e[...].startswith' (spectracer/graph.py:466)
- spectracer.graph.Graph: uses 'e[...].startswith' (spectracer/graph.py:468)
- spectracer.graph.Graph: uses 'e[...].startswith' (spectracer/graph.py:498)
- spectracer.graph.Graph: uses 'entry[...].startswith' (spectracer/graph.py:383)
- spectracer.graph.Graph: uses 'field_line[...].startswith' (spectracer/graph.py:514)
- spectracer.graph.Graph: uses 'functions[...][...].append' (spectracer/graph.py:547)
- spectracer.graph.Graph: uses 'index[...].get' (spectracer/graph.py:347)
- spectracer.graph.Graph: uses 'index[...].get' (spectracer/graph.py:349)
- spectracer.graph.Graph: uses 'index[...].get' (spectracer/graph.py:516)
- spectracer.graph.Graph: uses 'index[...].get' (spectracer/graph.py:519)
- spectracer.graph.Graph: uses 'm[...].split' (spectracer/graph.py:588)
- spectracer.graph.Graph: uses 'methods[...][...].append' (spectracer/graph.py:504)
- spectracer.graph.Graph: uses 'out[...].values' (spectracer/graph.py:415)
- spectracer.graph.Graph: uses 'point[...].append' (spectracer/graph.py:216)
- spectracer.graph.Graph: uses 'point[...].endswith' (spectracer/graph.py:313)
- spectracer.graph.Graph: uses 'self._index(...)[...].get' (spectracer/graph.py:300)
- spectracer.graph.Graph: uses 'self._index(...)[...].get' (spectracer/graph.py:497)
- spectracer.graph.Graph: uses 'starts.get' (spectracer/graph.py:320)
- spectracer.mypy_facts._Mypy: uses 'build' (spectracer/mypy_facts.py:176)
- spectracer.mypy_facts._Mypy: uses 'build' (spectracer/mypy_facts.py:180)
- spectracer.mypy_facts._Mypy: uses 'errors' (spectracer/mypy_facts.py:180)
- spectracer.mypy_facts._Mypy: uses 'import-not-found: Cannot find implementation or library stub for module named "mypy"' (spectracer/mypy_facts.py:168)
- spectracer.mypy_facts._Mypy: uses 'import-not-found: Cannot find implementation or library stub for module named "mypy.version"' (spectracer/mypy_facts.py:168)
- spectracer.mypy_facts._Mypy: uses 'modulefinder' (spectracer/mypy_facts.py:180)
- spectracer.mypy_facts._Mypy: uses 'mypy' (spectracer/mypy_facts.py:172)
- spectracer.mypy_facts._Mypy: uses 'mypy' (spectracer/mypy_facts.py:173)
- spectracer.mypy_facts._Mypy: uses 'mypy' (spectracer/mypy_facts.py:179)
- spectracer.mypy_facts._Mypy: uses 'nodes' (spectracer/mypy_facts.py:180)
- spectracer.mypy_facts._Mypy: uses 'options' (spectracer/mypy_facts.py:181)
- spectracer.mypy_facts._Mypy: uses 'traverser' (spectracer/mypy_facts.py:181)
- spectracer.mypy_facts._Mypy: uses 'types' (spectracer/mypy_facts.py:181)
- spectracer.mypy_facts._Mypy: uses 'typetraverser' (spectracer/mypy_facts.py:181)
- spectracer.recorder._Recorder: uses 'name.startswith' (spectracer/recorder.py:508)
- spectracer.recorder._Recorder: uses 'self._finish (not typed by mypy)' (spectracer/recorder.py:432)
- spectracer.recorder._Recorder: uses 'stores.get' (spectracer/recorder.py:409)

## Unchecked labels

None.

## How much of this package is checkable

- 21 modules, 10799 lines, 39 classes, 405 functions
- 31 of 39 classes have at least one link to another class in the package
- 84% of parameters carry a type annotation (annotations are one of the two sources of "uses" links)
- 41% of call sites could be resolved to a target (1859 could not)
- 4 names in annotations or base classes could not be resolved
- 0 state fields found

## Coupling

Values only; no thresholds are applied.

- Propagation cost: 0.054
- Dependency cycles: spectracer.callfacts._File, spectracer.callfacts._Sites

| Class | In | Out | Instability |
|---|---|---|---|
| spectracer.behaviour._Ctx | 0 | 0 | n/a |
| spectracer.behaviour._Field | 0 | 0 | n/a |
| spectracer.callfacts._File | 2 | 2 | 0.5 |
| spectracer.callfacts._Reading | 0 | 4 | 1.0 |
| spectracer.callfacts._Reading.__init__.<locals>.Collect | 1 | 0 | 0.0 |
| spectracer.callfacts._Scope | 3 | 0 | 0.0 |
| spectracer.callfacts._Sites | 1 | 2 | 0.667 |
| spectracer.extract._Scopes | 1 | 0 | 0.0 |
| spectracer.generate.CannotWrite | 0 | 0 | n/a |
| spectracer.graph.Graph | 0 | 4 | 1.0 |
| spectracer.hiding.Split | 0 | 0 | n/a |
| spectracer.mermaid.ClassDiagram | 0 | 0 | n/a |
| spectracer.mermaid.DiagramError | 1 | 0 | 0.0 |
| spectracer.mermaid.ModuleDiagram | 0 | 0 | n/a |
| spectracer.mermaid.StateDiagram | 0 | 0 | n/a |
| spectracer.mypy_facts.MypyUnavailable | 1 | 0 | 0.0 |
| spectracer.mypy_facts.Opinion | 1 | 1 | 0.5 |
| spectracer.mypy_facts._Facts | 1 | 1 | 0.5 |
| spectracer.mypy_facts._FileScopes | 1 | 1 | 0.5 |
| spectracer.mypy_facts._Mypy | 1 | 1 | 0.5 |
| spectracer.mypy_facts._walker.<locals>.Returns | 1 | 0 | 0.0 |
| spectracer.mypy_facts._walker.<locals>.Walk | 0 | 3 | 1.0 |
| spectracer.mypy_facts._walker.<locals>.Written | 1 | 0 | 0.0 |
| spectracer.reader._Getattr | 0 | 0 | n/a |
| spectracer.recorder.RecorderUnavailable | 1 | 0 | 0.0 |
| spectracer.recorder.Recording | 1 | 0 | 0.0 |
| spectracer.recorder._Recorder | 0 | 3 | 1.0 |
| spectracer.recorder._Unreadable | 1 | 0 | 0.0 |
| spectracer.rules.AmbiguousDrawnName | 1 | 2 | 0.667 |
| spectracer.rules.AmbiguousName | 2 | 0 | 0.0 |
| spectracer.rules.GraphDoesNotFit | 0 | 1 | 1.0 |
| spectracer.rules.GraphError | 5 | 0 | 0.0 |
| spectracer.rules.GraphNotGiven | 0 | 1 | 1.0 |
| spectracer.rules.SubjectNotFound | 1 | 0 | 0.0 |
| spectracer.rules.SubjectNotInGraph | 1 | 2 | 0.667 |
| spectracer.sequence.Message | 2 | 0 | 0.0 |
| spectracer.sequence.Participant | 2 | 0 | 0.0 |
| spectracer.sequence.SequenceDiagram | 1 | 2 | 0.667 |
| spectracer.sequence._Builder | 0 | 4 | 1.0 |
