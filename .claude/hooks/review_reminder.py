#!/usr/bin/env python3
"""Reminds Claude to run the masterfile-review skill: at session start, after edits to key files, and every turn."""
import json, re, sys

# Spec Tracer: no framework code exists yet (2026-12-21). Add its core code paths here once they do.
KEY_FILE_PATTERNS = [r"docs/PLAN\.md$", r"docs/REQUIREMENTS\.md$", r"docs/VALIDATION\.md$"]
RESULT_SIGNS = re.compile(
    r"\b(accuracy|precision|recall|F1|error|latency|results?|violations?|hallucinations?|omissions?"
    r"|false alarms?|counterexamples?|verdict|proved|passed|failed)\b|\d+(\.\d+)?\s*%",
    re.IGNORECASE,
)
REVIEW = "Run the masterfile-review skill (.claude/skills/masterfile-review)."

def emit(event, text):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": event, "additionalContext": text}}))

def main():
    try:
        data = json.load(sys.stdin)
    except Exception:
        return
    event = data.get("hook_event_name", "")
    if event == "SessionStart":
        emit(event, "Session start: run the masterfile-review skill now, read docs/REMINDERS.md and tell the user what's due, "
                    "and skim CONTEXT.md for recent decisions. Check today's date before dating any log entry.")
    elif event == "PostToolUse":
        path = (data.get("tool_input") or {}).get("file_path", "").replace("\\", "/")
        if any(re.search(p, path) for p in KEY_FILE_PATTERNS):
            emit(event, f"Key file edited ({path}). {REVIEW}")
    elif event == "UserPromptSubmit":
        if RESULT_SIGNS.search(data.get("prompt", "")):
            emit(event, f"The message may contain results. {REVIEW} Record results in docs/Run Log.md.")
        else:
            emit(event, f"{REVIEW} Record any decision or result from this turn in the masterfiles.")

if __name__ == "__main__":
    main()
