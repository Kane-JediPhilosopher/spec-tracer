# Spec Tracer report: spectracer.modules.mmd

**Verdict:** the diagram **conforms** to the code (decided by the Lean checker). 0 drawn arrows could not be confirmed.

**Drawn arrows:** 54 confirmed, 0 not found, 0 could not be confirmed (unverified).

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
    extract --> reader
    behaviour --> reader
    behaviour --> mypy_facts
    modules --> reader
    hiding --> reader
    mypy_facts --> reader
    summary --> reader
    check --> reader
    generate --> behaviour
    generate --> extract
    generate --> modules
    generate --> mypy_facts
    factgraph["spectracer.graph"]
    factgraph --> extract
    factgraph --> modules
    factgraph --> behaviour
    factgraph --> hiding
    factgraph --> mypy_facts
    factgraph --> reader
    rules
    check --> rules
    factgraph --> rules
    factgraph --> check
    wrapper["spectracer.graphcheck"]
    wrapper --> check
    wrapper --> factgraph
    wrapper --> reader
    wrapper --> mypy_facts
    report --> wrapper
    callfacts
    callfacts --> mypy_facts
    callfacts --> reader
    callfacts --> extract
    factgraph --> callfacts
    sequence --> mermaid
~~~

## Coverage

21 of 21 modules drawn.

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

- 21 modules, 10799 lines, 39 classes, 405 functions
- 31 of 39 classes have at least one link to another class in the package
- 84% of parameters carry a type annotation (annotations are one of the two sources of "uses" links)
- 41% of call sites could be resolved to a target (1859 could not)
- 4 names in annotations or base classes could not be resolved
- 0 state fields found

## Coupling

Values only; no thresholds are applied.

- Propagation cost: 0.22
- Dependency cycles: none

| Module | In | Out | Instability |
|---|---|---|---|
| spectracer | 0 | 0 | n/a |
| spectracer.behaviour | 5 | 3 | 0.375 |
| spectracer.callfacts | 1 | 3 | 0.75 |
| spectracer.check | 3 | 9 | 0.75 |
| spectracer.extract | 10 | 1 | 0.091 |
| spectracer.generate | 0 | 4 | 1.0 |
| spectracer.graph | 1 | 9 | 0.9 |
| spectracer.graphcheck | 1 | 4 | 0.8 |
| spectracer.hiding | 2 | 2 | 0.5 |
| spectracer.mermaid | 5 | 0 | 0.0 |
| spectracer.metrics | 1 | 2 | 0.667 |
| spectracer.modules | 5 | 2 | 0.286 |
| spectracer.mypy_facts | 6 | 2 | 0.25 |
| spectracer.plantuml | 1 | 1 | 0.5 |
| spectracer.preflight | 0 | 0 | n/a |
| spectracer.reader | 10 | 0 | 0.0 |
| spectracer.recorder | 0 | 1 | 1.0 |
| spectracer.report | 0 | 6 | 1.0 |
| spectracer.rules | 2 | 0 | 0.0 |
| spectracer.sequence | 0 | 1 | 1.0 |
| spectracer.summary | 1 | 4 | 0.8 |
