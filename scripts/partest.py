"""Run the test files side by side, one process each, and say what each cost.

usage (from the repo root):
    flock /tmp/spectracer-heavy.lock .venv/bin/python scripts/partest.py [--workers N] [--floor MB] [--split] [--out FILE] [test_x.py ...]

The suite itself is unchanged: each file is run as 'python -m unittest discover -s tests -p FILE', the same command as
for one file alone, so the plain serial command still works and gives the same tests.
- A new process is started only while fewer than N are running and the machine has at least FLOOR MB of memory available.
- The time each file took is saved in .external/partest-times.json; the next run starts the longest ones first.
- --split: a file that took more than --split-over seconds last time is run one test class per process. Measured on
  2026-12-29: slower (404 s against 342 s) and heavier on memory, because each class repeats its file's set-up. Off by default.
- Per file: seconds, peak memory of the process (MB), tests run, outcome. Exit 0 only if everything passed.
"""
import argparse, json, os, re, subprocess, sys, threading, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TIMES = ROOT / ".external" / "partest-times.json"
ENV = dict(os.environ, PYTHONPATH=os.pathsep.join([str(ROOT / "src"), str(ROOT / "tests")]))
LIST = ("import sys, unittest; m = __import__(sys.argv[1]); load = unittest.TestLoader(); "
        "print('load_tests' if hasattr(m, 'load_tests') else ' '.join(sorted(n for n, c in vars(m).items() "
        "if isinstance(c, type) and issubclass(c, unittest.TestCase) and load.getTestCaseNames(c))))")


def available_mb() -> int:
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) // 1024
    return 0


def classes(name: str) -> list[str]:
    """The test classes that discovery would run from the file; none when the file cannot be split safely."""
    done = subprocess.run([sys.executable, "-c", LIST, name[:-3]], cwd=ROOT, env=ENV, capture_output=True, text=True)
    found = done.stdout.split()
    return [] if done.returncode or found == ["load_tests"] or len(found) < 2 else found


def run_one(unit: tuple, rows: list, lock: threading.Lock, progress: Path | None) -> None:
    name, cls = unit
    command = ([sys.executable, "-m", "unittest", f"{name[:-3]}.{cls}"] if cls
               else [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", name])
    start = time.time()
    child = subprocess.Popen(command, cwd=ROOT, env=ENV, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    text = child.stdout.read()
    _, status, usage = os.wait4(child.pid, 0)
    ran = re.search(r"^Ran (\d+) tests? in ([\d.]+)s", text, re.M)
    ok = os.waitstatus_to_exitcode(status) == 0 and re.search(r"^OK", text, re.M) is not None
    row = {"file": name, "unit": name + (":" + cls if cls else ""), "seconds": time.time() - start, "peak_mb": usage.ru_maxrss // 1024,
           "tests": int(ran.group(1)) if ran else 0, "cpu": usage.ru_utime + usage.ru_stime, "ok": ok, "text": text}
    with lock:
        rows.append(row)
        if progress:
            with progress.open("a", encoding="utf-8") as handle:
                handle.write(f"{time.strftime('%H:%M:%S')} {row['unit']} {row['seconds']:.1f} s {row['peak_mb']} MB {'ok' if ok else 'FAILED'}\n")


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the test files side by side.")
    parser.add_argument("files", nargs="*", help="test files to run (default: every tests/test_*.py)")
    parser.add_argument("--workers", type=int, default=6, help="processes side by side; 0 picks from the memory available now (6, 4 or 3)")
    parser.add_argument("--floor", type=int, default=2500, help="MB of memory that must be available before a process is started")
    parser.add_argument("--split", action="store_true", help="run the long files one test class per process")
    parser.add_argument("--split-over", type=float, default=90.0, help="seconds a file took last time, above which --split splits it")
    parser.add_argument("--out", default=None)
    args = parser.parse_args()
    if args.workers == 0:                                   # picked from what is free at this moment
        free = available_mb()
        args.workers = 6 if free > 5500 else 4 if free > 4000 else 3
    names = sorted(args.files or [p.name for p in (ROOT / "tests").glob("test_*.py")])
    known = json.loads(TIMES.read_text(encoding="utf-8")) if TIMES.exists() else {}
    guess = {n: known.get(n, 30.0 + (ROOT / "tests" / n).read_text(encoding="utf-8").count("def test_")) for n in names}
    units = []
    for name in names:
        parts = classes(name) if args.split and known.get(name, 0) > args.split_over else []
        units += [((name, cls), guess[name] / len(parts)) for cls in parts] or [((name, None), guess[name])]
    todo = [unit for unit, _ in sorted(units, key=lambda u: -u[1])]          # the longest first
    progress = Path(args.out + ".progress") if args.out else None
    if progress:
        progress.write_text("", encoding="utf-8")
    rows, lock, threads, low, most = [], threading.Lock(), [], available_mb(), 0
    began = time.time()
    while todo or any(t.is_alive() for t in threads):
        alive = sum(t.is_alive() for t in threads)
        free = available_mb()
        low, most = min(low, free), max(most, alive)
        if todo and alive < args.workers and free >= args.floor:
            thread = threading.Thread(target=run_one, args=(todo.pop(0), rows, lock, progress))
            thread.start()
            threads.append(thread)
            time.sleep(3)                                   # let it take its memory before the next reading
        else:
            time.sleep(1)
    wall = time.time() - began
    per_file: dict[str, float] = {}
    for r in rows:
        per_file[r["file"]] = per_file.get(r["file"], 0.0) + r["seconds"]
    if not args.split and all(r["ok"] for r in rows):       # split times hold the shared set-up more than once: not saved
        TIMES.parent.mkdir(exist_ok=True)
        TIMES.write_text(json.dumps({**known, **{n: round(s, 1) for n, s in per_file.items()}}, indent=1, sort_keys=True), encoding="utf-8")
    rows.sort(key=lambda r: -r["seconds"])
    lines = [f'{r["unit"]:58} {r["seconds"]:7.1f} s  {r["peak_mb"]:5} MB  {r["tests"]:4} tests  {"ok" if r["ok"] else "FAILED"}' for r in rows]
    lines += ["", f'files {len(per_file)}, processes {len(rows)}, tests {sum(r["tests"] for r in rows)}, failed {sum(not r["ok"] for r in rows)}',
              f'wall {wall:.0f} s, sum of process times {sum(r["seconds"] for r in rows):.0f} s, cpu {sum(r["cpu"] for r in rows):.0f} s',
              f'workers asked {args.workers}, most at once {most}, lowest memory available {low} MB (floor {args.floor} MB)']
    for r in rows:
        if not r["ok"]:
            lines += ["", "==== " + r["unit"], r["text"][-4000:]]
    report = "\n".join(lines) + "\n"
    if args.out:
        Path(args.out).write_text(report, encoding="utf-8")
    print(report)
    return 0 if all(r["ok"] for r in rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
