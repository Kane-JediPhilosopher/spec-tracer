# Spec Tracer: reference

The full detail behind the [README](../README.md): every diagram form, command and switch. This text was the README until 2026-12-30 and is kept word for word, except that the table of switches stayed in the README; paths are relative to the repository root.

## What it checks today

| Diagram | Mermaid form | PlantUML form | Compared with |
|---|---|---|---|
| Classes | `classDiagram` | classes with `<|--` and `..>` arrows | classes, inheritance, and which class names which |
| Modules | `flowchart` whose arrows mean "imports" | not supported | modules and their imports |
| States of one field | `stateDiagram-v2` titled `Class.field` | `[*]`, `-->` and `title Class.field` | the transitions the methods can make on an Enum-valued field |

A text with a line that starts with `@startuml` is read as PlantUML (since Run 16); anything else is read as Mermaid, exactly as before. A PlantUML diagram gets the result of its Mermaid equivalent, plus the notation and a count, by kind, of what was read but carries no checked claim (notes, colours, members and so on); the report shows both, and line numbers are lines of the PlantUML text. What the PlantUML subset accepts and refuses is described at the top of `src/spectracer/plantuml.py`. `SPECTRACER_NOTATIONS=mermaid` (or `check(..., notations="mermaid")`) goes back to Mermaid only.

Rule for all three: everything drawn must exist in the code; between drawn elements, every link in the code must be drawn; what the diagram leaves out is ignored but counted in a coverage figure. With `SPECTRACER_COMPLETE=on` (the default inside the harness) what the diagram leaves out is an error instead.

## Running it

    uv venv .venv && uv pip install --python .venv/bin/python lark==1.3.1
    uv pip install --python .venv/bin/python --no-binary mypy "mypy==2.5.0"    # for class diagrams; see "Class links" below
    (cd lean && lake build)                      # needs Lean 4 (elan); version pinned in lean/lean-toolchain
    python3 scripts/fetch_external.py            # optional: third-party packages for the real-repo tests
    PYTHONPATH=src .venv/bin/python -m spectracer.report <diagram.mmd or diagram.puml> <package-dir> -o report.md
    PYTHONPATH=src .venv/bin/python -m unittest discover -s tests          # every test, one after another (about 23 minutes)
    .venv/bin/python scripts/partest.py                                    # the same tests, test files side by side (about 6 minutes); --workers 0 picks the number from free memory
    .venv/bin/python scripts/parcapture.py OUTDIR                          # every fixture and real-project check into OUTDIR, side by side (about 1 minute); for before/after comparisons

Spec Tracer's own diagrams, checked by itself, are in `docs/diagrams/`.

### Class links: read by mypy (the default), or by Spec Tracer's own extractor

For class diagrams, the links between classes are read by mypy. This has been the default since 2026-12-23 (Run 15); before that the default was Spec Tracer's own extractor, which is still there behind a switch. Module imports, call sites and state machines are always read by Spec Tracer's own code, so module and state diagrams do not need mypy. The verdict always comes from the Lean checker.

To install mypy (exactly this version, and its pure-Python build):

    uv pip install --python .venv/bin/python --no-binary mypy "mypy==2.5.0"

To switch back to the extractor, which needs no mypy:

    SPECTRACER_FACTS=ast PYTHONPATH=src .venv/bin/python -m spectracer.report <diagram.mmd> <package-dir>

In Python: `check(text, package_dir, facts="ast")`. Other switches:

    SPECTRACER_CROSS_CHECK=1 ...        # also list the links only one of the two sources has (needs mypy)
    SPECTRACER_RECORD=legacy ...        # write results as before Run 15 (see below)

In Python: `check(text, package_dir, cross_check=True, record="legacy")`.

If mypy is needed and is missing, is another version, or is the compiled build, a class-diagram check stops with an error that gives both ways out (the install command above, and the switch); it never falls back to the extractor by itself. Without mypy the tests that need it are skipped and say so, and the same tests run with the extractor.

Every class-diagram result names its source under `facts_source` (`{"tool": "mypy", ...}` or `{"tool": "spectracer.extract"}`), and the report has a line for it. Before Run 15 a result made with the extractor had no such key. With `SPECTRACER_FACTS=ast` a result is the same as before Run 15 in every other key; with `SPECTRACER_RECORD=legacy` as well, the key is left out for the extractor and the result and its report are byte for byte what they were (together with `SPECTRACER_CANNOT_CONFIRM=coarse`, since Run 17; see below). The analysed code is not imported or run, no cache is written, and no mypy configuration is read (not from the analysed project, not from the current directory, not from `MYPYPATH`). mypy analyses for the Python version and platform it runs on, and the result records both. Each check takes a few seconds longer.

### "Cannot confirm" for uses arrows (finer since Run 17)

A drawn arrow with no matching fact is either an error ("not found") or, when the link could be hiding behind something the tool could not resolve, "cannot confirm" (unverified, not an error). Until Run 17 any doubt in a class made every false "uses" arrow from it "cannot confirm". Now, for "uses" arrows of class diagrams, an arrow from A to B is "cannot confirm" only if something unresolved in A could hide a link to B:

- a name that could not be resolved could hide a link to any class;
- a call of an unknown object (`f()` where `f` is a parameter, or a call of an untyped attribute such as `self.factory()`) could hide a link to any class, since any class could be the thing constructed;
- a call `x.m()` on a value of unknown type could hide a link to B only if B, an ancestor of B or a descendant of B defines a member named `m`.

Everything else is "not found". The Lean checker still decides each arrow, but from lists that Python works out (`src/spectracer/hiding.py`), and that part is not proved; the report says so beside each reason, and the result records the rule under `cannot_confirm_rule` and each arrow's reasons under `cannot_confirm_why`. Members that a class gets from a base outside the package are not known to the rule. To go back to the old rule exactly:

    SPECTRACER_CANNOT_CONFIRM=coarse ...        # in Python: check(..., cannot_confirm="coarse")

Inheritance arrows, module diagrams and state diagrams use the old rule as before.

### Other switches

Every change of behaviour since the first version sits behind a switch, with the old behaviour kept and tested. Each is an environment variable and an argument of the function named; the module's own notes give the exact rule.

The table of switches is kept in the README, under [Settings](../README.md#settings).

## Other commands

    PYTHONPATH=src .venv/bin/python -m spectracer.preflight <package-dir>
    PYTHONPATH=src .venv/bin/python -m spectracer.generate <package-dir> [classes|modules|states|Class.field]
    PYTHONPATH=src .venv/bin/python -m spectracer_harness <package-dir> <classes|modules|Class.field> --drawer "<command>"
    PYTHONPATH=src .venv/bin/python demo/app.py          # then open http://localhost:8765

- **Pre-flight** lists, before any check, the places in a package where the answers will be weak (a class defined inside a function, attributes set by name, and so on). It changes no result.
- **Generate** writes a class, module or state diagram straight from the facts the tool reads, with no LLM. Such a diagram agrees with the check by construction, so it shows what the tool sees in the code, not that the tool is right.
- **The harness** (`src/spectracer_harness`, a separate package the core never imports) runs the loop the project is built around: an LLM draws a diagram, the core checks it, the findings go back, at most five times. The drawer is any command that reads a prompt on standard input and prints its reply, so no provider is built in. With the default `--context inline` the prompt holds the package's source, which therefore goes wherever that command sends it; `--print-prompt` shows the prompt and calls nothing. A diagram cannot pass by deleting what it got wrong: something that exists in the code and was drawn in an earlier round must stay drawn. The written diagram says in its first comment whether it conformed.
- **The demo page** shows generating, checking and what is handed to the Lean checker. It listens on this machine only. Its drawing library is fetched to `.external/demo`, not kept in the repository; without it the page still works and shows the diagram as text.
- **The run-time recorder** (`spectracer.recorder`, used from Python) lists the changes of one state field seen while your own code ran. It says "seen in a run" or "not seen" and nothing more; none of it goes to the check.

Not checked yet: sequence, activity, component, communication and use-case diagrams.
