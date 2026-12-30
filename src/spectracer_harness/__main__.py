"""python -m spectracer_harness <package-dir> <classes|modules|Class.field> --drawer "<command>"

The command reads a prompt on standard input and writes its reply on standard output. With the default
--context inline the prompt holds the source of the package: it goes wherever that command sends it.
--print-prompt shows the first prompt and calls nothing.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .loop import ROUNDS, command_drawer, draft_prompt, run


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m spectracer_harness", description=__doc__.split("\n\n")[1])
    parser.add_argument("package_dir")
    parser.add_argument("kind", help="classes, modules, or a state field written Class.field")
    parser.add_argument("--drawer", help="command that reads the prompt on standard input and prints its reply")
    parser.add_argument("--rounds", type=int, default=ROUNDS)
    parser.add_argument("--context", choices=("inline", "path"), default="inline")
    parser.add_argument("--timeout", type=float, default=600, help="seconds allowed for one reply")
    parser.add_argument("--out", help="write the last diagram here")
    parser.add_argument("--json", help="write the whole record of the rounds here")
    parser.add_argument("--allow-partial", action="store_true",
                        help="let a diagram leave things out (the core's default rule); without it everything must be drawn")
    parser.add_argument("--check-facts", choices=("direct", "graph"),
                        help="where the check takes its facts from (default: SPECTRACER_CHECK_FACTS, else direct)")
    parser.add_argument("--no-reuse", action="store_true",
                        help="with --check-facts graph: build the fact graph again for every check, not once for the run")
    parser.add_argument("--print-prompt", action="store_true", help="print the first prompt and stop")
    args = parser.parse_args(argv)
    try:
        if args.print_prompt:
            sys.stdout.write(draft_prompt(args.package_dir, args.kind, args.context))
            return 0
        if not args.drawer:
            parser.error("--drawer is needed (or --print-prompt)")
        out = run(args.package_dir, args.kind, command_drawer(args.drawer, args.timeout), args.rounds, args.context,
                  complete="off" if args.allow_partial else "on", check_facts=args.check_facts,
                  reuse="off" if args.no_reuse else None)
    except ValueError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    for entry in out["history"]:
        counts = entry.get("counts")
        detail = (f"{counts['confirmed']} confirmed, {counts['not_found']} not found, {counts['cannot_confirm']} cannot confirm, "
                  f"{entry['missing']} missing" + (f", {len(entry['not_drawn'])} not drawn" if entry["not_drawn"] else "")
                  + (f", {len(entry['dropped'])} dropped" if entry["dropped"] else "")) if counts else entry["told"]
        print(f"round {entry['round']}: {entry['outcome']} ({detail})")
    if out["stopped"] == "drawer failed":
        print(f"stopped: {out['reason']}")
    print("Verdict (the core's): " + ("conforms" if out["conforms"] else "does not conform") + f", after {out['rounds']} of {out['cap']} rounds.")
    if args.out and out["diagram"]:
        Path(args.out).write_text(out["diagram"], encoding="utf-8")
    if args.json:
        Path(args.json).write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    return 0 if out["conforms"] else (2 if out["stopped"] == "drawer failed" else 1)


if __name__ == "__main__":
    raise SystemExit(main())
