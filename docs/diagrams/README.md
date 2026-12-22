# Diagrams to review

Each `.mmd` file is drawn by Claude and checked by Spec Tracer; each `.report.md` is the tool's own report on it (diagram, coverage, findings, and for state diagrams the code slice).

## Spec Tracer itself

Checked against `src/spectracer`. The test `tests/test_self.py` fails if a diagram stops matching the code or leaves a module out.

| Diagram | Shows | Report |
|---|---|---|
| `spectracer.modules.mmd` | Modules and which imports which | `spectracer.modules.report.md` |
| `spectracer.classes.mmd` | Classes (few: the code is mostly functions) | `spectracer.classes.report.md` |

Spec Tracer has no state fields, so it has no state diagram of its own.

## Examples of the output on other code

| Report | Code | Diagram kind |
|---|---|---|
| `example.order-status.report.md` | `tests/fixtures/shop` | States of `Order.status` |
| `example.ticket-phase.report.md` | `tests/fixtures/flows` | States of `Ticket.phase` |
| `example.itsdangerous.report.md` | itsdangerous 2.2.0 (third party, not kept here) | Classes |

To regenerate a report:

    PYTHONPATH=src .venv/bin/python -m spectracer.report docs/diagrams/spectracer.modules.mmd src/spectracer -o docs/diagrams/spectracer.modules.report.md
