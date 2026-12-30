"""A drawer for the harness: sends the prompt to a model behind an OpenAI-style chat endpoint (NVIDIA NIM).

    PYTHONPATH=src .venv/bin/python -m spectracer_harness <package-dir> <kind> --drawer ".venv/bin/python scripts/nim_drawer.py"

Reads the prompt on standard input and prints the model's reply, which is what the harness asks of a drawer. The
prompt goes to the service named in the settings, and nothing else does: no file name, no path, no detail of this
machine. The model has no tools, so it cannot read files: use it with the harness's default --context inline.

Settings, from the environment or from a `.env` file in the project folder (never committed; values may end in a
Windows line ending, which is taken off):

    NEMOTRON_API_KEY     the key (required)
    NEMOTRON_BASE_URL    for example https://integrate.api.nvidia.com/v1 (required)
    NEMOTRON_MODEL       default nvidia/nemotron-3-nano-omni-30b-a3b-reasoning
    NEMOTRON_MAX_TOKENS  default 1048576, the most the service accepts: no limit of ours on the reply or on the
                         model's reasoning (asked by the user, 2026-12-30; it was 16000 at first)
    NEMOTRON_STREAM      default on: the reply is taken piece by piece as it is produced, so that a long silence
                         does not make the service close the connection; off asks for it in one piece, as at first
    NEMOTRON_TIMEOUT     seconds without a single piece before giving up; default 1800

No setting here limits the model's reasoning. The harness's own --timeout still bounds one whole reply.
"""
from __future__ import annotations

import http.client
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODEL = "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning"


def settings() -> dict[str, str]:
    found: dict[str, str] = {}
    env_file = ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                name, value = line.split("=", 1)
                found[name.strip()] = value.strip().strip('"').strip("'")
    for name in ("NEMOTRON_API_KEY", "NEMOTRON_BASE_URL", "NEMOTRON_MODEL", "NEMOTRON_MAX_TOKENS"):
        if os.environ.get(name):
            found[name] = os.environ[name].strip()
    return found


def gather(reply) -> dict:
    """The pieces of a streamed reply put together, in the shape of a reply sent in one piece."""
    parts: list[str] = []
    finish = None
    for raw in reply:
        line = raw.decode("utf-8", "replace").strip()
        if not line.startswith("data:"):
            continue
        payload = line[5:].strip()
        if payload == "[DONE]":
            break
        try:
            piece = json.loads(payload)
        except ValueError:
            continue
        for choice in piece.get("choices") or []:
            parts.append((choice.get("delta") or {}).get("content") or "")
            finish = choice.get("finish_reason") or finish
    return {"choices": [{"message": {"content": "".join(parts)}, "finish_reason": finish}]}


def main() -> int:
    have = settings()
    missing = [n for n in ("NEMOTRON_API_KEY", "NEMOTRON_BASE_URL") if not have.get(n)]
    if missing:
        print(f"error: {', '.join(missing)} not set (environment or .env)", file=sys.stderr)
        return 2
    stream = os.environ.get("NEMOTRON_STREAM", "on") != "off"
    body = {"model": have.get("NEMOTRON_MODEL", MODEL),
            "messages": [{"role": "user", "content": sys.stdin.read()}],
            "max_tokens": int(have.get("NEMOTRON_MAX_TOKENS", "1048576")),
            "temperature": 0,
            "stream": stream}
    request = urllib.request.Request(have["NEMOTRON_BASE_URL"].rstrip("/") + "/chat/completions",
                                     data=json.dumps(body).encode("utf-8"),
                                     headers={"Authorization": "Bearer " + have["NEMOTRON_API_KEY"],
                                              "Content-Type": "application/json",
                                              "Accept": "text/event-stream" if stream else "application/json",
                                              "User-Agent": "spectracer-harness-drawer"})
    try:
        with urllib.request.urlopen(request, timeout=float(os.environ.get("NEMOTRON_TIMEOUT", "1800"))) as reply:
            if stream:
                data = gather(reply)
            else:
                data = json.loads(reply.read().decode("utf-8"))
    except urllib.error.HTTPError as error:                     # the service's own words, never the key
        print(f"error: the service answered {error.code}: {error.read().decode('utf-8', 'replace')[:500]}", file=sys.stderr)
        return 1
    except (urllib.error.URLError, TimeoutError, http.client.HTTPException, OSError) as error:    # the service went away
        print(f"error: no reply from the service: {error}", file=sys.stderr)
        return 1
    choice = (data.get("choices") or [{}])[0]
    text = (choice.get("message") or {}).get("content") or ""
    if not text.strip():
        print(f"error: the reply holds no text (finish reason: {choice.get('finish_reason')})", file=sys.stderr)
        return 1
    sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
