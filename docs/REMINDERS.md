# REMINDERS — Spec Tracer

## Focus next session (newest first)
- 2026-12-23: Run 8 built (134 tests pass) but its cost table is not done; Runs 9, 10 and the state survey were cut off by a restart and need re-running, one at a time to limit memory use. Repo published on the user's GitHub account. Do not edit LICENSE.
- 2026-12-23: user agreed to measure first (Option A). Order: two held-out repos; missed-link measurement on one small repo; survey of how real code holds state. Not started yet.
- 2026-12-22 (user logged off, continuing 2026-12-23): second commit made (905f2f6). For the user to decide: Claude's suggestion to measure before building more (two more held-out repos; a missed-link measurement on one small repo; a look at how real code holds state before extending the Enum-only state check), ahead of the harness and spec sheet. Provisional until accepted; otherwise the queue in PLAN stands.
- 2026-12-22: Runs 6 and 7 recorded. Queue item 1 done. Next: the state check on real code with an Enum state field (queue item 2), and a fourth repo as the new held-out one. Work after commit b1c981e is uncommitted.
- 2026-12-22: all open questions answered; fixes done. Next is the queue in PLAN, starting with a third real repo as the first "held out" one (run once, no fixes before recording).
- 2026-12-22: waiting on the user: accept or change the Q16 default; pick from the handoff's optional practices (Q10); go-ahead on the four fixes. Then the queue in PLAN.
- 2026-12-22, end of session work: Runs 3, 4, 5 recorded. Built: lark parser, module diagrams, coupling, report, state diagrams with slicing and a Lean theorem. Honest state: the class check was wrong on first contact with both real repos (5 of 5, then 17 of 17 findings were checker errors) and was fixed each time; it has no untuned clean run yet. For the user: (1) confirm or reverse the "uses" change; (2) review `docs/diagrams/`; (3) Q16, Q7, Q10 still open. Queue is in PLAN, Next steps.
- 2026-12-22: Run 3 done. For the user to confirm: "uses" now includes references in the class body, not only annotations (Claude's change after false alarms on real code). Diagrams to review are in `docs/diagrams/`. Queue: behaviour stage (effect summary, slicing, state diagrams with a Lean definition), a second real repo checked with no further changes, sequence diagrams, PlantUML, spec sheet skill, harness, Archify credit in a README.
- 2026-12-22: user asked about widening to C++, Java, JavaScript (PLAN Q18, undecided). Still due from yesterday: Q16, Q17, then the Markdown report, a second fixture, state diagrams.
- 2026-12-21 (user logged off, continuing 2026-12-22): decide Q16 (how far to expand diagram coverage) and Q17 (lark). Then: Markdown report, a second fixture from a real small repo, state diagrams.
- 2026-12-21: Structure check for class diagrams works (Run 2). Next candidates: a readable Markdown report, a second fixture not written alongside the tests, then state diagrams. Add `~/.elan/bin` to PATH if Lean should be on the command line.
- 2026-12-21: PLAN consolidated ("Agreed design"). To start building the structure check, the user needs to settle Q4 (notation and first diagram types) and Q11 (project shape); Q12 (reuse Archify parts?) is worth deciding at the same time.
- 2026-12-21: Q1 to Q3 are answered. Next: Q4 (notation and first diagram types), then the trial of the Python-to-Lean tools and installing Lean.
- 2026-12-21: Go through the open questions in `docs/PLAN.md`, starting with Q1 (Rust detour or direct Python-to-Lean), Q2 (structure first?) and Q3 (omission policy). (done 2026-12-21: Q1 Python-to-Lean, Q2 yes with A3, Q3 accepted)

## Open checks
- [x] After opening `/hooks` or restarting: confirm the glossary hook serves the end-of-reply wording. On 2026-12-21 it kept serving the first version's wording after the file was changed. (done 2026-12-22: new session serves the end-of-reply wording)
- [x] (done 2026-12-22: all three confirmed in a live session) Confirm the review reminder fires at session start, after edits to the key files, and on each prompt. The script passed its pipe tests on 2026-12-21; firing inside a live session is unconfirmed. (2026-12-22: fired at session start and on the first prompt; firing after edits still unconfirmed)
- [x] Confirm Claude's reading of the "separate glossary" requirement (R-D2a). (done 2026-12-21: confirmed by the user)
- [x] Decide whether `GLOSSARY.md` stays. (done 2026-12-22: it stays)
- [x] Nothing is committed yet. Commit only when the user asks. (done 2026-12-22: first commit b1c981e)
- [x] Work after b1c981e (the three fixes of 2026-12-22) is uncommitted. Commit only when the user asks. (done 2026-12-22: second commit, asked by the user)

## Asked to be reminded

| Asked on | Reminder | Due |
|---|---|---|
| | None yet | |

## Done
- (done 2026-12-21: masterfile system set up from the handoff file: six masterfiles, review skill, reminder hook)
- (done 2026-12-21: Lean installed; first end-to-end structure check, Run Log Run 2)
- (done 2026-12-21: Archify hands-on test, Run Log Run 1)
- (done 2026-12-21: survey of prior art, and a look at why Dafny outscored Lean; notes in `docs/PLAN.md`)
- (done 2026-12-21: survey of Python tooling; notes in `docs/PLAN.md`, nothing decided)
