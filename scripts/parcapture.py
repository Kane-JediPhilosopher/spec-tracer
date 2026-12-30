"""Save check() and the report for every diagram file, several checks at a time, so that two versions or two settings
can be compared byte for byte (diff -rq of two output folders).

usage (from the repo root; switches such as SPECTRACER_CHECK_FACTS come from the environment):
    flock /tmp/spectracer-heavy.lock .venv/bin/python scripts/parcapture.py OUTDIR [--complete on] [--workers N] [--floor MB] [--src DIR]

The checks: every diagram under tests/fixtures (Mermaid, PlantUML) on its fixture package, and the saved real diagrams
under tests/fixtures/real on the survey projects listed in .external/habit_survey/projects.json, each with the two
sources of class links (facts="ast" and the default). Per check: NAME.TAG.json and NAME.TAG.md; and summary.txt.
The files are the same as those of the serial script of Run 34 (.external/run34/capture34.py).
--src: the src folder of the version under test (default: this repo's). A worker starts a check only while FLOOR MB of
memory is available, and is replaced after a few checks so that its memory does not build up.
Third-party code is only read and parsed (and analysed by mypy, as the tool does), never imported or run."""
import argparse, json, multiprocessing, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def available_mb() -> int:
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) // 1024
    return 0


def jobs() -> list[tuple[str, str, str]]:
    fix, ext = ROOT / "tests" / "fixtures", ROOT / ".external"
    projects = {name: info["path"] for name, info in json.loads((ext / "habit_survey" / "projects.json").read_text()).items()
                if name not in ("httpcore", "apscheduler")}
    found = []
    for path in sorted(list(fix.glob("*.mmd")) + list(fix.glob("*.puml")) + list((fix / "plantuml").glob("*"))):
        package = fix / path.name.split(".")[0]
        if path.is_file() and package.is_dir():
            found.append((("plantuml." if path.parent.name == "plantuml" else "") + path.name, str(path), str(package)))
    for path in sorted((fix / "real").glob("*")):
        if path.name.split(".")[0] in projects:
            found.append(("real." + path.name, str(path), projects[path.name.split(".")[0]]))
    return found


def one(task: tuple) -> list[str]:
    name, diagram, package, out, extra, floor = task
    while available_mb() < floor:
        time.sleep(5)
    try:
        from spectracer.graphcheck import check      # the wrapper that builds a graph when the setting asks for one
    except ImportError:                              # a version from before Run 37
        from spectracer.check import check
    from spectracer.report import render
    source, lines = Path(diagram).read_text(encoding="utf-8"), []
    for tag, kw in (("ast", {"facts": "ast"}), ("default", {})):
        try:
            r = check(source, Path(package), **kw, **extra)
            text = json.dumps(r, indent=1, sort_keys=True)
            report = render(r, source, Path(diagram).name, Path(package))
            said = (f'{r["kind"]} conforms={r["conforms"]} outcomes={r["outcomes"]} drawn={r["coverage"]["drawn"]}/{r["coverage"]["total"]} '
                    f'not_drawn={len(r.get("not_drawn", []))}')
        except Exception as error:
            text = report = said = f"ERROR {type(error).__name__}: {error}"
        (Path(out) / f"{name}.{tag}.json").write_text(text + "\n", encoding="utf-8")
        (Path(out) / f"{name}.{tag}.md").write_text(report + "\n", encoding="utf-8")
        lines.append(f"{name}.{tag} | {said}")
    return lines


def main() -> int:
    parser = argparse.ArgumentParser(description="Save every check output, several at a time.")
    parser.add_argument("out")
    parser.add_argument("--complete", choices=("on",), default=None)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--floor", type=int, default=2500)
    parser.add_argument("--src", default=str(ROOT / "src"))
    args = parser.parse_args()
    sys.path.insert(0, str(Path(args.src).resolve()))          # the spawned workers inherit sys.path
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    extra = {"complete": "on"} if args.complete else {}
    began = time.time()
    tasks = [(name, diagram, package, str(out), extra, args.floor) for name, diagram, package in jobs()]
    with multiprocessing.get_context("spawn").Pool(args.workers, maxtasksperchild=6) as pool:
        lines = [line for chunk in pool.map(one, tasks, chunksize=1) for line in chunk]
    (out / "summary.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{len(lines)} checks saved in {time.time() - began:.0f} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
