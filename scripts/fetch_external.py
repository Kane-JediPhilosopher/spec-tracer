"""Fetch the third-party packages the real-repo tests run on, at pinned commits.

They are not kept in this repository. Each is downloaded from GitHub as the archive
of one exact commit and unpacked into .external/<name>. Standard library only.

    python3 scripts/fetch_external.py            fetch what is missing
    python3 scripts/fetch_external.py --force    fetch again, replacing what is there
    python3 scripts/fetch_external.py --dest DIR unpack somewhere else
"""
from __future__ import annotations

import io
import shutil
import sys
import tarfile
import urllib.request
from pathlib import Path

# name: (GitHub owner/repo, commit, release it corresponds to, licence, role)
PINNED = {
    "itsdangerous": ("pallets/itsdangerous", "096c8d42545d3b68ea21a4f890fb2b2d8979c0bd", "2.2.0", "BSD-3-Clause", "development"),
    "tinydb": ("msiemens/tinydb", "10644a0e07ad180c5b756aba272ee6b0dbd12df8", "v4.8.2", "MIT", "development; held out for Run 6"),
    "cachetools": ("tkem/cachetools", "c403f9f4185e58090b904c1915345b9ba46d5a08", "v5.5.2", "MIT", "development"),
    "pyparsing": ("pyparsing/pyparsing", "01969ff3dd0e52a7cc104a5f231d4f370bde4a98", "pyparsing_3.0.9", "MIT", "held out (Run 9)"),
    "tenacity": ("jd/tenacity", "4410996dd9a96864a2733ce0778bcaa112b72811", "9.2.1", "Apache-2.0", "held out (Run 9)"),
}


def fetch(name: str, dest: Path, force: bool) -> str:
    repo, commit, release, licence, role = PINNED[name]
    target = dest / name
    if target.exists():
        if not force:
            return f"{name}: already there"
        shutil.rmtree(target)
    url = f"https://github.com/{repo}/archive/{commit}.tar.gz"
    with urllib.request.urlopen(url, timeout=60) as response:
        data = response.read()
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        top = archive.getnames()[0].split("/")[0]
        archive.extractall(dest, filter="data")
    (dest / top).rename(target)
    return f"{name}: fetched {release} ({commit[:12]}, {licence}, {role})"


def main(argv: list[str]) -> int:
    dest = Path(__file__).resolve().parents[1] / ".external"
    if "--dest" in argv:
        dest = Path(argv[argv.index("--dest") + 1])
    dest.mkdir(parents=True, exist_ok=True)
    for name in PINNED:
        print(fetch(name, dest, "--force" in argv))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
