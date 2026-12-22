# Spec Tracer report: flows.ticket-phase.mmd

**Verdict:** the diagram **conforms** to the code (decided by the Lean checker).

**Label: statically checked.** Each drawn state and transition was compared with the transitions a deterministic analysis found the methods can make. That analysis may allow a transition that never happens; it is not a proof about how the code runs. Free-text labels are not checked.

**Subject:** field `phase` of `flows.ticket.Ticket`, whose values come from `flows.ticket.Phase`.

## Diagram

~~~mermaid
---
title: Ticket.phase
---
stateDiagram-v2
    %% Hand-written from reading flows/ticket.py.
    [*] --> OPEN
    OPEN --> ACTIVE : start
    BLOCKED --> ACTIVE : start
    ACTIVE --> BLOCKED : block
    ACTIVE --> DONE : finish
    BLOCKED --> DONE : finish
    OPEN --> DONE : archive
    DONE --> ARCHIVED : archive
    DONE --> OPEN : reopen
    ARCHIVED --> OPEN : reopen
~~~

## Coverage

5 of 5 states drawn.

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
| OPEN | ACTIVE | start | flows/ticket.py:19 |
| OPEN | DONE | archive | flows/ticket.py:34 |
| ACTIVE | BLOCKED | block | flows/ticket.py:23 |
| ACTIVE | DONE | finish | flows/ticket.py:28 |
| BLOCKED | ACTIVE | start | flows/ticket.py:19 |
| BLOCKED | DONE | finish | flows/ticket.py:28 |
| DONE | OPEN | reopen | flows/ticket.py:44 |
| DONE | ARCHIVED | archive | flows/ticket.py:32 |
| ARCHIVED | OPEN | reopen | flows/ticket.py:44 |

## Code that can affect this field

From `flows/ticket.py`. Only the writes, the tests that guard them and what those depend on are shown.

~~~text
  12  class Ticket:
  13      def __init__(self, urgent: bool) -> None:
      ...
  15          self.phase = Phase.OPEN
      ...
  17      def start(self) -> None:
  18          if self.phase is Phase.OPEN or self.phase is Phase.BLOCKED:
  19              self.phase = Phase.ACTIVE
      ...
  21      def block(self) -> None:
  22          if self.phase == Phase.ACTIVE and not self.urgent:
  23              self.phase = Phase.BLOCKED
      ...
  25      def finish(self) -> None:
  26          if self.phase not in (Phase.ACTIVE, Phase.BLOCKED):
  27              return
  28          self.phase = Phase.DONE
      ...
  30      def archive(self) -> None:
  31          if self.phase is Phase.DONE:
  32              self.phase = Phase.ARCHIVED
  33          elif self.phase is Phase.OPEN:
  34              self.phase = Phase.DONE
      ...
  38      def reopen(self) -> None:
  39          if not (self.phase is Phase.DONE or self.phase is Phase.ARCHIVED):
  40              raise ValueError("only a finished ticket can be reopened")
  41          self._reset()
      ...
  43      def _reset(self) -> None:
  44          self.phase = Phase.OPEN
~~~

The guards also read: urgent.
