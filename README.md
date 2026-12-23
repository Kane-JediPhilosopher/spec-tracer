# Spec Tracer

Checks whether a Python codebase agrees with diagrams of it. A diagram can be one you already have, or one an LLM drew from the code; either way, deterministic code reads the facts from the source and a small Lean program gives the verdict. The LLM only ever writes the thing being checked.

Status: early. See `docs/PLAN.md` for the design and `docs/Run Log.md` for what has been measured, including where it failed.

## What it checks today

| Diagram | Mermaid form | Compared with |
|---|---|---|
| Classes | `classDiagram` | classes, inheritance, and which class names which |
| Modules | `flowchart` whose arrows mean "imports" | modules and their imports |
| States of one field | `stateDiagram-v2` titled `Class.field` | the transitions the methods can make on an Enum-valued field |

Rule for all three: everything drawn must exist in the code; between drawn elements, every link in the code must be drawn; what the diagram leaves out is ignored but counted in a coverage figure.

## Running it

    uv venv .venv && uv pip install --python .venv/bin/python lark==1.3.1
    (cd lean && lake build)                      # needs Lean 4 (elan); version pinned in lean/lean-toolchain
    python3 scripts/fetch_external.py            # optional: third-party packages for the real-repo tests
    PYTHONPATH=src .venv/bin/python -m spectracer.report <diagram.mmd> <package-dir> -o report.md
    PYTHONPATH=src .venv/bin/python -m unittest discover -s tests

Spec Tracer's own diagrams, checked by itself, are in `docs/diagrams/`.

### Class links from mypy (optional, off by default)

For class diagrams, the links between classes can be read by mypy instead of by Spec Tracer's own extractor. Module imports, call sites and state machines are always read by Spec Tracer's own code, and the verdict still comes from the Lean checker.

    uv pip install --python .venv/bin/python --no-binary mypy "mypy==2.5.0"    # exactly this version, pure-Python build
    SPECTRACER_FACTS=mypy PYTHONPATH=src .venv/bin/python -m spectracer.report <diagram.mmd> <package-dir>
    SPECTRACER_CROSS_CHECK=1 ...        # also list the links only one of the two sources has

In Python: `check(text, package_dir, facts="mypy", cross_check=True)`. A result made with mypy says so under `facts_source`; a result without that key was made with the extractor. If mypy is asked for and is missing, is another version, or is the compiled build, the check stops with an error; it never falls back. The analysed code is not imported or run, no cache is written, and no mypy configuration is read (not from the analysed project, not from the current directory, not from `MYPYPATH`). mypy analyses for the Python version and platform it runs on, and the result records both. Each check takes a few seconds longer.

## Related work

[Archify](https://github.com/tt-a1i/archify) is the closest existing tool: it has an agent draw architecture, class and lifecycle diagrams from a repository, validates them locally with no model involved, and renders them well. Spec Tracer shares that shape (an LLM drafts, deterministic code validates) and differs in what the validation establishes: Archify checks that cited files and lines exist, while Spec Tracer compares each drawn element with facts extracted from the code. Archify is used here as the outside reference in evaluations (Run Log, Run 1); none of its code is included.

## Acknowledgement

This is my fifth internship project at DCAP Digital Sdn Bhd, and I'm grateful to the company, especially the AI/DS team, for the time and support to build it in the open.
I'd like to thank Leon Chlon (@leochlon; https://github.com/leochlon) and his colleagues as well because this project was heavily inspired by his use of Lean in chip design and LLM/PINN (physics-informed neural network) formalization. I figured I could extend this to software engineering and system design principles, but this is still a work in progress as of this writing (23 Dec 2026).

No company data exists in this repository: the test fixtures were written for the project, and the third-party code used in evaluations is public and fetched separately, not included.

## Licence

See [LICENSE](LICENSE).
