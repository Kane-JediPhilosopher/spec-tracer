# REMINDERS — Spec Tracer

## Focus next session (newest first)
- 2026-12-23 (user logged off, continuing 2026-12-24): Wave 2 committed, one commit per run. Spec sheet review: items 1 to 4 answered (see `docs/SPEC_SHEET_TEMPLATE.md`); one point still open there (check unapproved items and label them). Next, for the user to choose: state fixes found in Run 19 (property-backed fields; labels and unread members made uncertain; subclass writes); Wave 3 (harness and skill, sequence diagrams, association checks); the mypy blind-spot plan (eight items, drafted in the plan sidebar, summarised in the Run 13 results and PLAN). The user needs to run `git push`.
- 2026-12-23: Wave 2 done (Runs 15 to 19), applied to the main folder, uncommitted; patches are in `.external/patches` (cumulative ones for 15, 16, 17, 19; plain for 18), so one commit per run can be made. For the user: (1) commit; (2) the spec sheet review, item 1 (format: TOML, YAML or Markdown) is open, items 2 to 4 not yet given; (3) next state fixes: property-backed fields (`_state` behind `state`), labels and unread members made uncertain in the check, subclass writes; (4) Wave 3: harness, sequence diagrams, association checks; (5) the mypy blind-spot plan in the plan sidebar. The full suite now takes 5 to 9 minutes. Agent worktrees under `.claude/worktrees` can be removed after the commits.
- 2026-12-23: Wave 1 done (Runs 13, 14), uncommitted in the main folder. For the user: (1) commit them as two commits; (2) accept or reverse the three PlantUML judgement calls; (3) whether mypy becomes the default source; (4) go-ahead for Wave 2 (tighten "cannot confirm" for uses; widen the state check; spec sheet template). Still to wire: PlantUML into the check and report commands. Two agent worktrees under .claude/worktrees can be removed once the commits are made.
- 2026-12-23: the working copy is now `~/projects/spec-tracer` (WSL Linux file system). A parallel work plan (four waves, two jobs at a time, everything reversible) was drafted and is waiting for the user's go-ahead; nothing started. Runs 9 to 12 are still uncommitted.
- 2026-12-23: Runs 11 and 12 done, uncommitted. For the user to decide: (1) what to do with the bake-off result (Claude's provisional suggestion: keep our extractor as the source, add mypy as an optional second opinion, and fix star imports, aliases and quoted names in ours); (2) tighten the "cannot confirm" rule for uses; (3) whether to widen the state check; (4) commit.
- 2026-12-23: state survey done (Run Log). For the user to decide: whether and how to widen the state check beyond Enum fields (Claude's provisional suggestion: named value sets first, then single flags and None-or-value as two-state machines).
- 2026-12-23: Runs 9 and 10 done. Open, for the user: (1) fix name shadowing (a false arrow was confirmed; hard-rule breach); (2) the "cannot confirm" rule for uses is too coarse: all 8 removed uses arrows passed as unverified; (3) star imports, helper functions, type aliases and quoted names in subscripts are not read. pyparsing and tenacity are development data from now on. State survey still to run.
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
