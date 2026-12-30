# Spec Tracer report: shop.modules.mmd

**Verdict:** the diagram **does not conform** to the code (decided by the Lean checker). 0 drawn arrows could not be confirmed.

**Drawn arrows:** 4 confirmed, 1 not found, 0 could not be confirmed (unverified).

**Label: statically checked.** Each drawn element was compared with facts read from the code by a deterministic extractor. Nothing here is proved about how the code runs. Arrow labels are not checked.

## Diagram

~~~mermaid
flowchart LR
    shop
    audit
    gateway
    models
    service
    tricky
    service --> audit
    service --> gateway
    service --> models
    gateway --> models
    tricky --> models
~~~

## Coverage

6 of 6 modules drawn.

## In the diagram, not in the code

- link: shop.gateway imports shop.models

## Could not be confirmed (unverified)

No matching fact was found for these arrows, but the element each one starts from has something the extractor could not resolve, so the link could be hiding there. They are not counted as errors and they are not checked.

None.

## In the code, not in the diagram

Only links between drawn elements are listed.

- shop.tricky imports shop.audit (shop/tricky.py:3)

## Unknown

Names on drawn elements that the extractor could not resolve. A link may be hiding here.

None.

## Unchecked labels

None.

## How much of this package is checkable

- 6 modules, 82 lines, 8 classes, 12 functions
- 7 of 8 classes have at least one link to another class in the package
- 100% of parameters carry a type annotation (annotations are one of the two sources of "uses" links)
- 80% of call sites could be resolved to a target (1 could not)
- 2 names in annotations or base classes could not be resolved
- 1 state fields found; Order.status (4 states)

## Coupling

Values only; no thresholds are applied.

- Propagation cost: 0.306
- Dependency cycles: none

| Module | In | Out | Instability |
|---|---|---|---|
| shop | 0 | 0 | n/a |
| shop.audit | 2 | 0 | 0.0 |
| shop.gateway | 1 | 0 | 0.0 |
| shop.models | 2 | 0 | 0.0 |
| shop.service | 0 | 3 | 1.0 |
| shop.tricky | 0 | 2 | 1.0 |
