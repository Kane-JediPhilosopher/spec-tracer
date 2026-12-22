# Spec Tracer report: spectracer.modules.mmd

**Verdict:** the diagram **conforms** to the code (decided by the Lean checker).

**Label: statically checked.** Each drawn element was compared with facts read from the code by a deterministic extractor. Nothing here is proved about how the code runs. Arrow labels are not checked.

## Diagram

~~~mermaid
%% Modules of src/spectracer and which imports which. Drawn by Claude; checked by Spec Tracer itself.
flowchart LR
    spectracer
    check --> extract
    check --> mermaid
    check --> modules
    check --> behaviour
    behaviour --> extract
    modules --> extract
    metrics --> extract
    metrics --> modules
    summary --> extract
    summary --> modules
    summary --> behaviour
    report --> check
    report --> mermaid
    report --> metrics
    report --> summary
    report --> behaviour
~~~

## Coverage

9 of 9 modules drawn.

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

- Propagation cost: 0.333
- Dependency cycles: none

| Module | In | Out | Instability |
|---|---|---|---|
| spectracer | 0 | 0 | n/a |
| spectracer.behaviour | 3 | 1 | 0.25 |
| spectracer.check | 1 | 4 | 0.8 |
| spectracer.extract | 5 | 0 | 0.0 |
| spectracer.mermaid | 2 | 0 | 0.0 |
| spectracer.metrics | 1 | 2 | 0.667 |
| spectracer.modules | 3 | 1 | 0.25 |
| spectracer.report | 0 | 5 | 1.0 |
| spectracer.summary | 1 | 3 | 0.75 |
