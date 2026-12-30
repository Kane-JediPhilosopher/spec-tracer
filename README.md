# Spec Tracer

**Spec Tracer checks whether a diagram of a Python codebase is true.**

You give it a UML diagram (one you already have, or one an LLM just drew) and the folder of code it describes. It reads the code, compares every box and arrow with what it found, and tells you exactly which parts of the diagram hold, which do not, and which it could not settle.

![A terminal: a module diagram is checked against the code; one drawn arrow is not in the code, and one arrow of the code is missing from the diagram](docs/readme/check.gif)

It was built for work with coding agents. An LLM is good at drawing a plausible picture of a codebase and bad at knowing when the picture is wrong. Spec Tracer is the part that knows: the LLM only ever writes the thing being checked, and never takes part in the checking.

> **Status: early.** It works on real packages, and it is honest about where it does not: `docs/Run Log.md` records every measurement, including the failures.

## Contents

- [How it works](#how-it-works)
- [The three answers](#the-three-answers)
- [What it can check](#what-it-can-check)
- [Getting started](#getting-started)
- [Reading a report](#reading-a-report)
- [Using it with an LLM](#using-it-with-an-llm)
- [Drawing a diagram from the code](#drawing-a-diagram-from-the-code)
- [Other tools in the box](#other-tools-in-the-box)
- [What it does not do](#what-it-does-not-do)
- [Settings](#settings)
- [Tests](#tests)
- [Where to read more](#where-to-read-more)

## How it works

Three parts, each with one job, and no part trusted with another's.

```mermaid
flowchart LR
    code["Your Python code"] --> readers["Readers<br/>(plain Python, no LLM)"]
    readers --> facts["Facts<br/>classes, imports, state changes"]
    diagram["A diagram<br/>(yours, or an LLM's)"] --> parser["Parser"]
    parser --> claims["Claims<br/>every box and arrow drawn"]
    facts --> lean["Lean checker"]
    claims --> lean
    lean --> verdict["Verdict and report"]
```

1. **Readers** go through the source and write down facts: which classes exist, what inherits from what, which module imports which, how a state field changes. They are ordinary deterministic code. The code under analysis is parsed, never imported or run.
2. **The parser** turns the diagram into a list of claims. A diagram in a form it does not know is refused with the line number, never guessed at.
3. **The Lean checker** is a small program written in [Lean](https://lean-lang.org/), a language in which a program's properties can be proved. It takes the facts and the claims and gives the verdict. Its rules come with proofs that Lean itself has checked, with no step left unproved.

What this does and does not buy you: the *comparison* is proved correct. The *reading* of your Python code is careful and well tested, but it is not proved, and the report says so wherever it matters.

## The three answers

Everything you draw gets one of three answers.

| Answer | Meaning | Counts as an error? |
|---|---|---|
| **Confirmed** | The code shows it. | No |
| **Not found** | The code does not show it, and nothing could be hiding it. | Yes |
| **Cannot confirm** | The tool found no match, but something at that place in the code could not be read with certainty, so the link may be hiding there. | No, but it is listed as unverified |

The third answer exists because the tool would rather say "I do not know" than label something false as confirmed. That is the one rule the project does not bend.

There is also a rule about what you leave out. By default a diagram may show part of a codebase: what you do not draw is ignored and counted in a coverage figure. Between the things you *do* draw, though, every link in the code must be drawn. With `SPECTRACER_COMPLETE=on` nothing may be left out at all (this is the default when an LLM is drawing).

## What it can check

| Diagram | It is compared with | Mermaid | PlantUML |
|---|---|---|---|
| **Classes** | the classes, who inherits from whom, and which class uses which | `classDiagram` | yes |
| **Modules** | the modules (files) and which imports which | `flowchart` | not yet |
| **States of one field** | the values one field can take and the moves between them | `stateDiagram-v2` | yes |

A class diagram claims things like these:

```mermaid
classDiagram
    class Animal
    class Dog
    class Kennel
    Animal <|-- Dog
    Kennel ..> Dog
```

```python
class Dog(Animal): ...          # Animal <|-- Dog   (Dog inherits from Animal)

class Kennel:
    def admit(self, dog: Dog): ...   # Kennel ..> Dog   (Kennel uses Dog)
```

A state diagram follows one field of one class. Its title names the field:

```mermaid
---
title: Order.status
---
stateDiagram-v2
    [*] --> NEW
    NEW --> PAID: pay
    PAID --> SHIPPED: ship
```

```python
class Order:
    def __init__(self): self.status = Status.NEW        # [*] --> NEW
    def pay(self):
        if self.status is Status.NEW:
            self.status = Status.PAID                    # NEW --> PAID: pay
```

Sequence diagrams are being built now (the parts that read the diagram text and the calls in the code exist; the check does not yet). Activity, component, communication and use-case diagrams are not checked.

## Getting started

You need Python 3.12 (the version it is developed on), [uv](https://docs.astral.sh/uv/) and Lean 4 (through [elan](https://github.com/leanprover/elan)).

```sh
# 1. A Python environment with the two libraries the tool uses
uv venv .venv && uv pip install --python .venv/bin/python lark==1.3.1
uv pip install --python .venv/bin/python --no-binary mypy "mypy==2.5.0"    # only needed for class diagrams

# 2. Build the Lean checker (the version is pinned in lean/lean-toolchain)
(cd lean && lake build)

# 3. Check the example diagram that the animation above uses
PYTHONPATH=src .venv/bin/python -m spectracer.report docs/readme/shop.modules.mmd tests/fixtures/shop -o report.md
```

Step 3 should tell you that the diagram **does not conform**: it draws `gateway --> models`, which the code does not have, and it leaves out `tricky --> audit`, which the code does have. The full report it writes is kept at [`docs/readme/shop.modules.report.md`](docs/readme/shop.modules.report.md).

For your own project, give it your diagram file (`.mmd` for Mermaid, `.puml` for PlantUML) and the folder of the package:

```sh
PYTHONPATH=src .venv/bin/python -m spectracer.report path/to/diagram.mmd path/to/your_package -o report.md
```

## Reading a report

A report is a Markdown file with the same sections every time.

| Section | What it tells you |
|---|---|
| **Verdict** | Conforms or does not, as decided by the Lean checker, and how many arrows are unverified. |
| **Drawn arrows** | The count of each of the three answers. |
| **Coverage** | How much of the code the diagram shows, for example "6 of 6 modules drawn". |
| **In the diagram, not in the code** | What you drew that is not there. These are the errors. |
| **Could not be confirmed** | Arrows with no match where the code could not be read with certainty, each with the reason. |
| **In the code, not in the diagram** | Links between things you drew that you left out, with file and line. |
| **Unknown** | Names the readers could not resolve. A link may hide here. |
| **How much of this package is checkable** | Plain counts that show how much the answers can be relied on for this codebase. |

## Using it with an LLM

This is the loop the project was built around. An LLM draws a diagram of your code, Spec Tracer checks it, and the findings go back to the LLM so it can correct itself, at most five times.

![A terminal: round 1 does not conform and one finding is sent back; round 2 conforms](docs/readme/harness.gif)

```mermaid
sequenceDiagram
    participant H as Harness
    participant L as LLM (the drawer)
    participant S as Spec Tracer
    H->>L: draw a diagram of this package
    L-->>H: diagram
    H->>S: check it
    S-->>H: findings (what is wrong, what is missing, where)
    H->>L: here are the findings, draw it again
    L-->>H: corrected diagram
    H->>S: check it
    S-->>H: conforms
```

```sh
PYTHONPATH=src .venv/bin/python -m spectracer_harness path/to/your_package classes --drawer "<command>"
```

- **The drawer is any command** that reads a prompt on standard input and prints a reply. No provider is built in. `scripts/nim_drawer.py` is an example that calls a model behind an OpenAI-style web address.
- **Your source code goes where that command sends it.** By default the prompt contains the package's source. `--print-prompt` shows the prompt and calls nothing, so you can look first.
- **A diagram cannot pass by deleting what it got wrong.** Something that exists in the code and was drawn in an earlier round must stay drawn.
- **Nothing may be left out.** In the loop, every class, module or state the tool read must be drawn (`--allow-partial` relaxes this).

## Drawing a diagram from the code

Spec Tracer can also write a diagram itself, straight from the facts it read, with no LLM involved.

![A terminal: the generator prints a module diagram of a small package](docs/readme/generate.gif)

```sh
PYTHONPATH=src .venv/bin/python -m spectracer.generate path/to/your_package [classes|modules|states|Class.field]
```

Such a diagram agrees with the check by construction. It shows what the tool *sees* in your code, which makes it useful documentation and a good starting point, but it is not evidence that the tool is right.

## Other tools in the box

| Command | What it is for |
|---|---|
| `python -m spectracer.preflight <package>` | Lists, before any check, the places in a package where the answers will be weak (a class defined inside a function, attributes set by name, and so on). It changes no result. |
| `python demo/app.py` | A small local web page (http://localhost:8765) that shows generating, checking, and what is handed to the Lean checker. It listens on your machine only. |
| `spectracer.recorder` (from Python) | Lists the changes of one state field seen while your own code ran. It says "seen in a run" or "not seen" and nothing more; none of it goes to the check. |

All commands are run with `PYTHONPATH=src .venv/bin/python`. Spec Tracer's own diagrams, checked by itself, are in `docs/diagrams/`.

## What it does not do

- **It does not run your code.** Everything is read from the source text, so it says nothing about what happens at run time. Reports are labelled "statically checked".
- **It does not prove your code correct.** It shows whether a *diagram* matches the *structure* of the code.
- **It does not guess.** Code it cannot read with certainty (objects built by name, heavy use of `getattr`, and the like) produces "cannot confirm", not a verdict.
- **It checks a subset of each notation.** Anything outside the subset is refused with a line number. Notes, colours and similar decoration in PlantUML are read and counted, and carry no claim.

## Settings

Every change of behaviour since the first version sits behind a switch, with the old behaviour kept and tested. Each switch is an environment variable and also an argument of the function named. You will rarely need them.

<details>
<summary><b>All switches</b> (click to open)</summary>

| Switch | Default | Other value | What it does | Described in |
|---|---|---|---|---|
| `SPECTRACER_USES` | `all` | `annotations` | a class uses another when it names it in an annotation or anywhere in its body; `annotations` counts annotations only | `check.py` |
| `SPECTRACER_SCOPE_CHECK` | `on` | `off` | each name mypy resolves to a class is also put to our own scope analysis; where the two disagree the link is left out and listed as unknown | `mypy_facts.py` |
| `SPECTRACER_CALL_RESULTS` | `off` | `on` | `on` also counts "A uses B" where a call in A returns a B (it roughly doubled the unknown entries, so it is off) | `mypy_facts.py` |
| `SPECTRACER_STATE_VALUES` | `named` | `enum` | a state can be an Enum member, a named constant or a string; `enum` accepts Enum members only | `behaviour.py` |
| `SPECTRACER_STATE_ENUMS` | `full` | `plain` | reads Enum members bound by unpacking and Enums reached through the object or the class | `behaviour.py` |
| `SPECTRACER_STATE_PROPERTIES` | `loose` | `strict`, `off` | a property that only returns one attribute is the same state field as that attribute | `behaviour.py` |
| `SPECTRACER_STATE_CANNOT_CONFIRM` | `all` | `arrows` | drawn states and method labels can be "cannot confirm", not only arrows | `check.py` |
| `SPECTRACER_STATE_SAFETY_NET` | `on` | `off` | a state change the tool cannot vouch for is never "confirmed" | `check.py`, `behaviour.py` |
| `SPECTRACER_STATE_TYPES` | `on` | `off` | one guarded file reader for every module; code that used to be skipped is read or named | `reader.py` |
| `SPECTRACER_STATE_LABEL_DOUBT` | `narrow` | `any` | a write to a state field from outside its class makes uncertain only the method labels it could be behind | `check.py` |
| `SPECTRACER_SCOPE_FIXES`, `SPECTRACER_SUPER_CALLS`, `SPECTRACER_REPORT_WORDING` | `on` | `off` | small fixes of Run 30: fewer false alarms from the scope analysis; `super()` calls resolved; plainer report wording | `mypy_facts.py`, `modules.py`, `report.py` |
| `SPECTRACER_COMPLETE` | `off` | `on` | `on`: every class, module or state the tool read in the code must be drawn, or the diagram does not conform (decided by the Lean checker). The harness turns it on; `--allow-partial` turns it off there | `check.py`, `lean/SpecTracer/Complete.lean` |
| `SPECTRACER_CHECK_FACTS` | `direct` | `graph` | `graph`: the check takes its facts from the fact graph (`graph.py`) and not from the readers directly; results are meant to be the same. Since Run 37 `check.py` does not build the graph itself: call `spectracer.graphcheck.check(...)` (same arguments) or run `python -m spectracer.graphcheck <diagram> <package-dir>`, which build it and then call the checker; `spectracer.check.check` and `python -m spectracer.check` refuse `graph` with no graph handed in and say so. The report command and the harness go through `graphcheck`. `check(..., graph=...)` takes a graph already built (`graphcheck.graph_for` builds one that fits; a graph that does not fit the package and settings is refused with `GraphDoesNotFit`, by `check.check` and by `graphcheck.check` alike). In the harness, `--check-facts graph` keeps one graph for a run and builds it again when a `.py` or `.pyi` file of the package changes | `check.py`, `graphcheck.py`, `spectracer_harness/loop.py` |
| `SPECTRACER_CALL_FACTS` | `off` | `on` | `on`: the fact graph also holds the call facts (Run 38, part A): for every function and method, its call sites in order, each tied to one function or method of the package (a call of a class: to the `__init__` it runs) or listed as not tied with the reason, and whether it sits in straight-line code. Needs the pinned mypy. Nothing reads them yet (they are for the check of sequence diagrams); with `off` every output is what it was. `python -m spectracer.callfacts <package-dir> [Class.method]` prints them | `callfacts.py`, `graph.py` |
| `SPECTRACER_HARNESS_REUSE` | `on` | `off` | in the harness, which takes its facts from the graph by default (since Run 36; `--check-facts direct` gives the old way): `off` (or `--no-reuse`) builds the fact graph again for every check | `spectracer_harness/loop.py` |

</details>

The longer explanations (how class links are read by mypy and how to do without it, the exact rule for "cannot confirm", what each notation accepts) are in [`docs/REFERENCE.md`](docs/REFERENCE.md).

## Tests

```sh
.venv/bin/python scripts/partest.py                 # every test, test files side by side (about 6 minutes); --workers 0 picks the number from free memory
PYTHONPATH=src .venv/bin/python -m unittest discover -s tests          # the same, one after another (about 23 minutes)
.venv/bin/python scripts/parcapture.py OUTDIR       # every fixture and real-project check into OUTDIR (about 1 minute); for before/after comparisons
python3 scripts/fetch_external.py                   # optional: fetches the public third-party packages the real-repo tests use
```

## Where to read more

| File | What is in it |
|---|---|
| [`docs/REFERENCE.md`](docs/REFERENCE.md) | Every diagram form, command and switch in full. |
| [`docs/PLAN.md`](docs/PLAN.md) | The design, and why each choice was made. |
| [`docs/Run Log.md`](docs/Run%20Log.md) | Every measurement, newest first, with the pass conditions written before the results. |
| [`docs/VALIDATION.md`](docs/VALIDATION.md) | How the tool is evaluated. |
| `lean/SpecTracer/` | The checker and its proofs. |

## Related work

[Archify](https://github.com/tt-a1i/archify) is the closest existing tool: it has an agent draw architecture, class and lifecycle diagrams from a repository, validates them locally with no model involved, and renders them well. Spec Tracer shares that shape (an LLM drafts, deterministic code validates) and differs in what the validation establishes: Archify checks that cited files and lines exist, while Spec Tracer compares each drawn element with facts extracted from the code. Archify is used here as the outside reference in evaluations (Run Log, Run 1); none of its code is included.

## Acknowledgement

This is my fifth internship project at DCAP Digital Sdn Bhd, and I'm grateful to the company, especially the AI/DS team, for the time and support to build it in the open.
I'd like to thank Leon Chlon (@leochlon; https://github.com/leochlon) and his colleagues as well because this project was heavily inspired by his use of Lean in chip design and LLM/PINN (physics-informed neural network) formalization. I figured I could extend this to software engineering and system design principles, but this is still a work in progress as of this writing (23 Dec 2026).

No company data exists in this repository: the test fixtures were written for the project, and the third-party code used in evaluations is public and fetched separately, not included.

## Licence

See [LICENSE](LICENSE).
