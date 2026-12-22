---
name: masterfile-review
description: Review project work against the masterfiles (PLAN, REQUIREMENTS, VALIDATION). Use before giving the user commands to run, after edits to key files, when the user pastes results, and when the user makes a decision.
---

# Masterfile review

1. Read `docs/PLAN.md`, `docs/REQUIREMENTS.md` and `docs/VALIDATION.md` **in full**. Skim `CONTEXT.md` and `docs/REMINDERS.md` (the supporting docs) for recent decisions and due items.
2. Check the current work against the VALIDATION protocol:
   - Is only one thing changed?
   - Is there a baseline under the same conditions?
   - Were the criteria written before the results?
   - Is a quick run being used to decide something?
3. List what the files now get wrong or leave out (stale design, missing approach status, unrecorded results, missing changelog rows, requirements the work violates).
4. Without asking, record:
   - results the user pasted (Run Log, plus key results in PLAN)
   - decisions the user already made (CONTEXT log line, PLAN/REQUIREMENTS status, VALIDATION changelog if build or measurement changed)

   Use the date and name who decided. Never edit old log lines or numbers; append.
5. Never record a decision the user didn't make. Inferred items stay **provisional**.
6. Ask only about new direction (new approaches, targets, scope changes, privacy rules).
7. Keep sensitive data out: summary numbers only, no personal data, secrets or raw samples in docs.
