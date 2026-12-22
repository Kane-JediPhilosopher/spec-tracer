# Spec Tracer report: shop.order-status.mmd

**Verdict:** the diagram **conforms** to the code (decided by the Lean checker).

**Label: statically checked.** Each drawn state and transition was compared with the transitions a deterministic analysis found the methods can make. That analysis may allow a transition that never happens; it is not a proof about how the code runs. Free-text labels are not checked.

**Subject:** field `status` of `shop.models.Order`, whose values come from `shop.models.Status`.

## Diagram

~~~mermaid
---
title: Order.status
---
stateDiagram-v2
    %% Hand-written from reading the guards in shop/models.py.
    [*] --> NEW
    NEW --> PAID : pay
    PAID --> SHIPPED : ship
    NEW --> CANCELLED : cancel
    PAID --> CANCELLED : cancel
    CANCELLED --> CANCELLED : cancel
~~~

## Coverage

4 of 4 states drawn.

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

## Transitions the code allows

| From | To | Method | Where |
|---|---|---|---|
| NEW | PAID | pay | shop/models.py:20 |
| NEW | CANCELLED | cancel | shop/models.py:30 |
| PAID | SHIPPED | ship | shop/models.py:25 |
| PAID | CANCELLED | cancel | shop/models.py:30 |
| CANCELLED | CANCELLED | cancel | shop/models.py:30 |

## Code that can affect this field

From `shop/models.py`. Only the writes, the tests that guard them and what those depend on are shown.

~~~text
  11  class Order:
  12      def __init__(self, order_id: str, amount: int) -> None:
      ...
  15          self.status = Status.NEW
      ...
  17      def pay(self) -> None:
  18          if self.status is not Status.NEW:
  19              raise ValueError("only a new order can be paid")
  20          self.status = Status.PAID
      ...
  22      def ship(self) -> None:
  23          if self.status is not Status.PAID:
  24              raise ValueError("only a paid order can be shipped")
  25          self.status = Status.SHIPPED
      ...
  27      def cancel(self) -> None:
  28          if self.status is Status.SHIPPED:
  29              raise ValueError("a shipped order cannot be cancelled")
  30          self.status = Status.CANCELLED
~~~
