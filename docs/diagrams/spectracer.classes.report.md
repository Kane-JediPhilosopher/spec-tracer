# Spec Tracer report: spectracer.classes.mmd

**Verdict:** the diagram **conforms** to the code (decided by the Lean checker).

**Label: statically checked.** Each drawn element was compared with facts read from the code by a deterministic extractor. Nothing here is proved about how the code runs. Arrow labels are not checked.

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
~~~

## Coverage

7 of 7 classes drawn.

## In the diagram, not in the code

None.

## In the code, not in the diagram

Only links between drawn elements are listed.

None.

## Unknown

Names on drawn elements that the extractor could not resolve. A link may be hiding here.

None.

## Unchecked labels

None.

## How much of this package is checkable

- 9 modules, 1747 lines, 7 classes, 44 functions
- 0 of 7 classes have at least one link to another class in the package
- 92% of parameters carry a type annotation (annotations are one of the two sources of "uses" links)
- 35% of call sites could be resolved to a target (326 could not)
- 0 names in annotations or base classes could not be resolved
- 0 state fields found

## Coupling

Values only; no thresholds are applied.

- Propagation cost: 0.143
- Dependency cycles: none

| Class | In | Out | Instability |
|---|---|---|---|
| spectracer.behaviour._Ctx | 0 | 0 | n/a |
| spectracer.check.AmbiguousName | 0 | 0 | n/a |
| spectracer.check.SubjectNotFound | 0 | 0 | n/a |
| spectracer.mermaid.ClassDiagram | 0 | 0 | n/a |
| spectracer.mermaid.DiagramError | 0 | 0 | n/a |
| spectracer.mermaid.ModuleDiagram | 0 | 0 | n/a |
| spectracer.mermaid.StateDiagram | 0 | 0 | n/a |
