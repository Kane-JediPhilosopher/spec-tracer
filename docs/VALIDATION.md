# VALIDATION — Spec Tracer

How we judge whether the framework works. **Provisional** marks Claude's proposals; targets are set by the user only.

## Test data

| Source | Licence / terms | Labels | Size | Use |
|---|---|---|---|---|
| None chosen yet | | | | |
| itsdangerous 2.2.0, github.com/pallets/itsdangerous, tag commit 096c8d42545d3b68ea21a4f890fb2b2d8979c0bd (added 2026-12-22, chosen by Claude as a first real repo; not a held-out set) | BSD-3-Clause | Class diagram drawn by Claude, corrected against the check and hand-read lines; not independently verified | 8 modules, 1,199 lines, 18 classes | Development: used to find and fix extractor faults (Run 3), so it cannot count as test evidence. Fetched into `.external/`, not kept in this repository |

**2026-12-21 — User's leaning (not final):** start evals on small/mid-sized projects or repos, preferably ones that already have documentation and UML diagrams.

**2026-12-21 — Claude's proposal (provisional, not accepted):** three kinds of test material. (a) Tiny purpose-written fixtures with exactly known answers, including dynamic-feature cases. (b) Small real repos with human-verified diagrams, then planted false arrows and removed true ones to measure M-1 to M-3. (c) Repos with existing docs/UML as a realism check, each finding judged by hand, since an existing diagram is not known to be correct. Record licence and pin a commit for every repo; keep some repos held out as the frozen test part; include at least one repo the LLMs cannot have seen in training.

**2026-12-21 — User on the proposal above: "All good suggestions."** Read by Claude as acceptance in principle of the three kinds of test material and the selection rules; repo choices and splits are still open.

## Data splits
None defined. Rule carried over from the masterfile handoff: once a test set exists, it is frozen.

## Metric definitions — provisional (Claude, 2026-12-21; none accepted)

| ID | Metric | Definition |
|---|---|---|
| M-1 | Hallucination detection rate | Of false elements deliberately added to a known-correct diagram, the share the framework flags |
| M-2 | Omission detection rate | Of true elements deliberately removed from a known-correct diagram, the share the framework flags |
| M-3 | False alarm rate | Of elements in known-correct diagrams, the share wrongly flagged |
| M-4 | Label mix | Share of claims labelled proved / statically checked / unverified |
| M-5 | Rounds to pass | For a given model, the number of draft-check-edit rounds before a diagram passes, and the share that never pass within a set limit (for comparing LLM cores; added 2026-12-21) |
| M-6 | Cost to pass | Tokens or price spent per passing diagram (added 2026-12-21) |

Headline metric: not chosen (User decides).

**2026-12-21 (User):** M-1 to M-6 adopted. Headline: M-1, with M-3 as its guard. Hard rule above the metrics: no false claim may be labelled proved or statically checked.

## Testing protocol (from the masterfile handoff; User, 2026-12-21)
1. Change one thing at a time.
2. Compare against a baseline under the same conditions.
3. Write the acceptance criteria before the results.
4. Quick or partial runs can point a direction but never decide acceptance.
5. Accept only if the criteria are met; record the outcome.

## Targets
None set. Only the user sets targets.

**Set 2026-12-21 (User, accepting Claude's offer):** on fixtures, M-1 100%, M-2 100% between named elements, M-3 0%. Real-repo targets to be set after a first baseline run.

**Model comparison protocol (User, 2026-12-21):** same fixtures, prompts and harness, only the model changes; three runs per model per task; cap of five rounds; record first-draft errors, rounds to pass, share never passing, cost; include one repo no model has seen; run only after the checkers exist.

## Open questions
- Which metrics to adopt, and which is the headline? (User)
- What test codebases and diagrams to use, and how the "known-correct" diagrams are established? (User)
- Which optional practices from the handoff's section 5 apply here? (User)

## Changelog

| Date | Change to how we build or measure | Decided by |
|---|---|---|
| 2026-12-21 | File created. Testing protocol adopted from the masterfile handoff | User |
| 2026-12-21 | Metrics M-1 to M-6 adopted, headline M-1 guarded by M-3; fixture targets set; model comparison protocol set | User |
| 2026-12-21 | Omission policy accepted: "closed inside, open outside"; results are judged as match / hallucination / omission | User |
| 2026-12-22 | "Uses" widened from annotations only to annotations plus references in the class body; generic bases read as inheritance. Changes what counts as a match, so Run 2 and Run 3 numbers are not strictly comparable on "uses" | Claude (after Run 3 false alarms; not yet confirmed by the user) |
| 2026-12-22 | The widened "uses" rule approved, to be kept reversible. The old rule stays available as `uses="annotations"` | User |
| 2026-12-22 | First real repo added as development data (itsdangerous 2.2.0) | Claude |
| 2026-12-22 | Second real repo added (cachetools 5.5.2, MIT, tag commit c403f9f4185e58090b904c1915345b9ba46d5a08; 4 modules, 1,073 lines, 15 classes). First used untuned (Run 5); becomes development data once the faults it showed are fixed | Claude |
| 2026-12-22 | Handoff practices adopted (all five). Every real repo is marked "development" (the tool may be fixed against it) or "held out" (run once, never tuned on; Claude does not read its code beyond what drawing the diagram needs, and makes no fix before the result is recorded). A final number is claimed only from held-out repos. One change per run from here on; lark and Lean versions pinned. itsdangerous and cachetools are development | User |
| 2026-12-22 | Third real repo added (tinydb v4.8.2, MIT, commit 10644a0e07ad180c5b756aba272ee6b0dbd12df8; 10 modules, 2,170 lines, 14 classes). Held out for Run 6; development data from Run 7, which fixes faults found on it | Claude |
