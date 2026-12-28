"""Overhead of the recorder on a fixture loop. Run by hand: python tests/fixtures/recorded/overhead.py

Two loops, each timed without and with the recorder (best of 5):
  writes    Blinker.tick, one write of the state field per pass
  no-write  a function that never writes the field (its events are switched off after the first pass)
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import machines as m                                    # noqa: E402
from spectracer.recorder import record                  # noqa: E402


def quiet(blinker: m.Blinker, times: int) -> int:
    total = 0
    for i in range(times):
        total += blinker.ticks + i
    return total


def best(run, repeats: int = 5) -> float:
    times = []
    for _ in range(repeats):
        started = time.perf_counter()
        run()
        times.append(time.perf_counter() - started)
    return min(times)


def watched(run):
    def inner():
        with record(m.Blinker, "status"):
            run()
    return inner


if __name__ == "__main__":
    n = 200_000
    for name, run in (("writes", lambda: m.blink(m.Blinker(), n)), ("no-write", lambda: quiet(m.Blinker(), n))):
        plain, with_recorder = best(run), best(watched(run))
        print(f"{name}: {n} passes; without the recorder {plain:.4f} s; with it {with_recorder:.4f} s; "
              f"ratio {with_recorder / plain:.1f}; added per pass {(with_recorder - plain) / n * 1e6:.2f} microseconds")
