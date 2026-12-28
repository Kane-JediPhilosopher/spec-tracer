"""Render a check result as a Markdown report for a person to review. The diagram may be Mermaid or
PlantUML (see spectracer.check); for PlantUML the report names the notation and counts what was ignored.

A drawn arrow is shown in one of three ways: confirmed (counted, a matching fact exists),
not found (an error, under "In the diagram, not in the code"), or could not be confirmed
(under its own heading, labelled unverified). An arrow with no matching fact is never
presented as checked."""
from __future__ import annotations

import sys
from pathlib import Path

from .behaviour import slice_field
from .check import AmbiguousName, MypyUnavailable, SubjectNotFound, check
from .mermaid import DiagramError
from .metrics import package_metrics
from .summary import checkability

_WORDS = {"inherits": "inherits from", "uses": "uses", "imports": "imports", "transitions": "-->", "labels": "is made by"}
_THINGS = {"class": "classes", "module": "modules", "state": "states"}
_ONE = {"classes": "class", "modules": "module", "states": "state"}


def _edge(kind: str, edge: list[str]) -> str:
    return f"{edge[0]} {_WORDS[kind]} {edge[1]}"


def render(result: dict, diagram_text: str, title: str, package_dir: str | Path | None = None) -> str:
    things = _THINGS[result["kind"]]
    lines = [f"# Spec Tracer report: {title}", ""]
    verdict = "conforms" if result["conforms"] else "does not conform"
    counts = result["outcomes"]
    unconfirmed = counts["cannot_confirm"]
    arrows = lambda n: f"{n} drawn arrow{'' if n == 1 else 's'}"
    label = ("**Label: statically checked.** Each drawn element was compared with facts read from the code by a "
             "deterministic extractor. Nothing here is proved about how the code runs. Arrow labels are not checked.")
    if result["kind"] == "state":
        label = ("**Label: statically checked.** Each drawn state and transition was compared with the transitions a "
                 "deterministic analysis found the methods can make. That analysis may allow a transition that never "
                 "happens; it is not a proof about how the code runs. Free-text labels are not checked.")
    if unconfirmed:
        label += (f" This label does not cover the arrows listed under \"Could not be confirmed\" ({unconfirmed} here): "
                  "no matching fact was found for them, and they are unverified.")
    lines += [
        f"**Verdict:** the diagram **{verdict}** to the code (decided by the Lean checker). "
        f"{arrows(unconfirmed)} could not be confirmed{' and ' + ('is' if unconfirmed == 1 else 'are') + ' unverified' if unconfirmed else ''}.",
        "",
        f"**Drawn arrows:** {counts['confirmed']} confirmed, {counts['not_found']} not found, "
        f"{unconfirmed} could not be confirmed (unverified).",
        "",
        label,
        "",
    ]
    if result.get("facts_source", {}).get("tool") == "spectracer.extract":
        lines += ["**Class links read by:** Spec Tracer's own extractor (the `ast` source). Call sites are read by "
                  "Spec Tracer's own code too.", ""]
    elif "facts_source" in result:
        src = result["facts_source"]
        lines += [f"**Class links read by:** {src['tool']} {src['version']} ({src['build']} build; analysed as Python "
                  f"{src['python_version']} on {src['platform']}). Call sites are read by Spec Tracer's own code.", ""]
    if result.get("notation") == "plantuml":
        ignored = ", ".join(f"{count} {kind}" for kind, count in result["ignored"].items()) or "nothing"
        lines += [f"**Notation:** PlantUML; line numbers in this report are lines of the PlantUML text. "
                  f"Read in the diagram but not checked, by kind: {ignored}.", ""]
    if result.get("skipped_files"):         # Run 27: files left out because Python could not read them
        gone = result["skipped_files"]
        lines += [f"**Files not read ({len(gone)}):** Python could not read {'this file' if len(gone) == 1 else 'these files'} of the package, so "
                  "nothing written there is in the facts below. A class, module, link or state change that lives there "
                  "will be reported as missing or left unconfirmed; that says nothing about the code.", ""]
        lines += [f"- {g['file']}, line {g['line']}: {g['reason']}" for g in gone] + [""]
    if result["kind"] == "state":
        s = result["subject"]
        lines += [f"**Subject:** field `{s['field']}` of `{s['class']}`, whose values come from `{s['enum']}`.", ""]
        if result.get("state_aliases"):     # Run 27
            lines += ["**Second names:** " + "; ".join(f"`{drawn}` is another name for the state `{state}`" for drawn, state in result["state_aliases"].items())
                      + ". The diagram was read with the states' first names.", ""]
        aside = result.get("state_types", {}).get("outside_writes_set_aside", [])
        if aside:                           # Run 27
            lines += [f"**Writes set aside ({len(aside)}):** these write a field of the same name on another object. mypy types that object "
                      "as a class that cannot be this one, so they are not counted here. This is mypy's reading and is not proved.", ""]
            lines += [f"- `{a['text']}` ({a['file']}:{a['line']}): the object is {', '.join(a['receiver'])}" for a in aside] + [""]
    lines += ["## Diagram", "", "~~~plantuml" if result.get("notation") == "plantuml" else "~~~mermaid", diagram_text.strip(), "~~~", ""]

    cov = result["coverage"]
    lines += ["## Coverage", "", f"{cov['drawn']} of {cov['total']} {things} drawn."]
    if cov["not_drawn"]:
        lines += ["", "Not drawn, so not checked:"] + [f"- {name}" for name in cov["not_drawn"]]
    lines.append("")

    lines += ["## In the diagram, not in the code", ""]
    wrong = [f"- {_ONE[kind] if kind in _ONE else 'link'}: {item if isinstance(item, str) else _edge(kind, item)}"
             for kind, items in result["hallucinations"].items() for item in items]
    lines += wrong or ["None."]
    lines.append("")

    lines += ["## Could not be confirmed (unverified)", "",
              "No matching fact was found for these arrows, but the element each one starts from has something the "
              "extractor could not resolve, so the link could be hiding there. They are not counted as errors and "
              "they are not checked.", ""]
    fine = {tuple(w["edge"]): w["because"] for w in result.get("cannot_confirm_why", {}).get("uses", [])}
    if result.get("cannot_confirm_rule") == "fine":
        lines += ["For a \"uses\" arrow the rule is finer: the arrow is listed here only when something unresolved in the class it "
                  "starts from could hide that very link. A name that could not be resolved, or a call of an unknown object, could "
                  "hide a link to any class. A call `x.m()` on a value of unknown type could hide a link to a class only if that "
                  "class, an ancestor of it or a descendant of it defines a member named `m`. Which links a doubt could hide is "
                  "worked out by Python code that is not proved; the Lean checker takes that list as given. The reason in square "
                  "brackets after each arrow below comes from that code.", ""]
    unsure = []
    for kind, items in result["cannot_confirm"].items():
        for item in items:
            why = result["cannot_confirm_because"][kind].get(item[0], [])
            note = ""
            if kind == "uses" and tuple(item) in fine:        # the finer rule: the doubts that could hide this very link
                why = [r["doubt"] for r in fine[tuple(item)]]
                note = f" [could hide {fine[tuple(item)][0]['could_hide']}: {fine[tuple(item)][0]['why']}; worked out by unproved Python]" if why else ""
            more = f", and {len(why) - 1} more" if len(why) > 1 else ""
            unsure.append(f"- link: {_edge(kind, item)} — unverified" + (f"; it could be hiding at: {why[0]}{more}" if why else "") + note)
    lines += unsure or ["None."]
    lines.append("")

    lines += ["## In the code, not in the diagram", "", "Only links between drawn elements are listed."] if result["omissions"] else []
    missing = [f"- {_edge(kind, item['edge'])}{' by ' + ', '.join(item['by']) if 'by' in item else ''} ({item['at']})"
               for kind, items in result["omissions"].items() for item in items]
    lines += [""] + (missing or ["None."]) + [""]

    lines += ["## Unknown", "", "Names on drawn elements that the extractor could not resolve. A link may be hiding here."]
    lines += [""] + ([f"- {u['from']}: {u['kind']} {u['text']!r} ({u['file']}:{u['line']})" for u in result["unknown"]] or ["None."]) + [""]
    if result["kind"] == "state" and result["unknown"]:
        lines += ["Because of the items above, the list of transitions the code allows may be incomplete.", ""]

    if "cross_check" in result:
        lines += ["## Cross-check of the two sources of class links", "",
                  "Links between classes of the package that only one source has. Not part of the verdict.", ""]
        for side, name in (("only_extractor", "Spec Tracer's extractor"), ("only_mypy", "mypy")):
            found = [f"- {_edge(kind, item['edge'])} ({item['at']})" for kind in ("inherits", "uses") for item in result["cross_check"][side][kind]]
            found += [f"- class: {name_}" for name_ in result["cross_check"][side]["classes"]]
            lines += [f"Only {name} has:", ""] + (found or ["None."]) + [""]
    lines += ["## Unchecked labels", ""]
    lines += [f"- {l['from']} to {l['to']}: \"{l['label']}\" (diagram line {l['line']}) — unverified" for l in result["unchecked_labels"]] or ["None."]
    lines.append("")

    if result["kind"] == "state":
        lines += ["## Transitions the code allows", "", "| From | To | Method | Where |", "|---|---|---|---|"]
        lines += [f"| {t['from']} | {t['to']} | {t['method']} | {t['file']}:{t['line']} |" for t in result["code_transitions"]]
        lines.append("")
        if package_dir is not None:
            cut = slice_field(package_dir, result["subject"]["class"], result["subject"]["field"])
            lines += ["## Code that can affect this field", "",
                      f"From `{cut['file']}`. Only the writes, the tests that guard them and what those depend on are shown.", "",
                      "~~~text", cut["text"], "~~~", ""]
            if cut["also_depends_on_fields"]:
                lines += [f"The guards also read: {', '.join(cut['also_depends_on_fields'])}.", ""]
        return "\n".join(lines)
    if package_dir is not None:
        s = checkability(package_dir)
        pct = lambda v: "n/a" if v is None else f"{round(v * 100)}%"
        lines += [
            "## How much of this package is checkable", "",
            f"- {s['modules']} modules, {s['lines']} lines, {s['classes']} classes, {s['functions']} functions",
            f"- {s['classes_with_links']} of {s['classes']} classes have at least one link to another class in the package",
            f"- {pct(s['parameters_annotated_share'])} of parameters carry a type annotation (annotations are one of the two sources of \"uses\" links)",
            f"- {pct(s['calls_resolved_share'])} of call sites could be resolved to a target ({s['call_sites']['unresolved']} could not)",
            f"- {s['unresolved_names']} names in annotations or base classes could not be resolved",
            f"- {len(s['state_fields'])} state fields found" + "".join(f"; {m['class'].split('.')[-1]}.{m['field']} ({m['states']} states)" for m in s["state_fields"]),
            "",
        ]
        m = package_metrics(package_dir)[things]
        lines += ["## Coupling", "", "Values only; no thresholds are applied.", "",
                  f"- Propagation cost: {m['propagation_cost']}",
                  f"- Dependency cycles: {'; '.join(', '.join(c) for c in m['cycles']) or 'none'}", "",
                  f"| {_ONE[things].capitalize()} | In | Out | Instability |", "|---|---|---|---|"]
        lines += [f"| {name} | {v['in']} | {v['out']} | {'n/a' if v['instability'] is None else v['instability']} |" for name, v in m["nodes"].items()]
        lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    out = None
    if "-o" in argv:
        i = argv.index("-o")
        out = argv[i + 1]
        argv = argv[:i] + argv[i + 2:]
    if len(argv) != 2:
        print("usage: python -m spectracer.report <diagram.mmd or diagram.puml> <package-directory> [-o report.md]", file=sys.stderr)
        return 2
    try:
        text = Path(argv[0]).read_text(encoding="utf-8")
        result = check(text, argv[1])
    except (DiagramError, AmbiguousName, SubjectNotFound, FileNotFoundError, MypyUnavailable) as error:
        print(f"spectracer: {error}", file=sys.stderr)
        return 2
    report = render(result, text, Path(argv[0]).name, argv[1])
    if out:
        Path(out).write_text(report, encoding="utf-8")
    else:
        print(report)
    return 0 if result["conforms"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
