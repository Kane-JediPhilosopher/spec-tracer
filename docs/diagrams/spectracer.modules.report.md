# Spec Tracer report: spectracer.modules.mmd

**Verdict:** the diagram **conforms** to the code (decided by the Lean checker). 0 drawn arrows could not be confirmed.

**Drawn arrows:** 23 confirmed, 0 not found, 0 could not be confirmed (unverified).

**Label: statically checked.** Each drawn element was compared with facts read from the code by a deterministic extractor. Nothing here is proved about how the code runs. Arrow labels are not checked.

## Diagram

~~~mermaid
%% Modules of src/spectracer and which imports which. Drawn by Claude; checked by Spec Tracer itself.
flowchart LR
    spectracer
    preflight
    recorder --> mermaid
    check --> extract
    check --> mermaid
    check --> modules
    check --> behaviour
    check --> mypy_facts
    check --> plantuml
    check --> hiding
    hiding --> extract
    mypy_facts --> extract
    plantuml --> mermaid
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

14 of 14 modules drawn.

## In the diagram, not in the code

None.

## Could not be confirmed (unverified)

No matching fact was found for these arrows, but the element each one starts from has something the extractor could not resolve, so the link could be hiding there. They are not counted as errors and they are not checked.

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

- 14 modules, 6320 lines, 19 classes, 188 functions
- 10 of 19 classes have at least one link to another class in the package
- 84% of parameters carry a type annotation (annotations are one of the two sources of "uses" links)
- 35% of call sites could be resolved to a target (1162 could not)
- 0 names in annotations or base classes could not be resolved
- 0 state fields found

## Coupling

Values only; no thresholds are applied.

- Propagation cost: 0.214
- Dependency cycles: none

| Module | In | Out | Instability |
|---|---|---|---|
| spectracer | 0 | 0 | n/a |
| spectracer.behaviour | 3 | 1 | 0.25 |
| spectracer.check | 1 | 7 | 0.875 |
| spectracer.extract | 7 | 0 | 0.0 |
| spectracer.hiding | 1 | 1 | 0.5 |
| spectracer.mermaid | 4 | 0 | 0.0 |
| spectracer.metrics | 1 | 2 | 0.667 |
| spectracer.modules | 3 | 1 | 0.25 |
| spectracer.mypy_facts | 1 | 1 | 0.5 |
| spectracer.plantuml | 1 | 1 | 0.5 |
| spectracer.preflight | 0 | 0 | n/a |
| spectracer.recorder | 0 | 1 | 1.0 |
| spectracer.report | 0 | 5 | 1.0 |
| spectracer.summary | 1 | 3 | 0.75 |
