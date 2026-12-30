# PLAN — Spec Tracer

**Provisional** marks anything Claude proposed or inferred, and any leaning the user has not confirmed. Nothing provisional is a decision.

## Goal
Build a framework/agent that checks whether a Python codebase matches a higher-level representation of it: mainly LLM-drawn UML diagrams, secondarily a given spec list. It uses UML diagrams and Lean so the verdict can rest on proof, and it also produces documentation. (User, 2026-12-21)

## Current design (as built)
Nothing of the framework is built yet. Key numbers: none. Diagram: none.

Update 2026-12-21: first slice of the core built. `src/spectracer/extract.py` extracts classes, inheritance, "uses" links from annotations, and an explicit list of unresolved names from a Python package, using the standard-library parser only. One fixture (`tests/fixtures/shop`, 8 classes) with 6 tests, all passing (`PYTHONPATH=src python3 -m unittest discover -s tests`). Not built: diagram parser, common format, Lean checker, report, harness. (Superseded by the next update.)

Update 2026-12-22, later (Run Log, Runs 4 and 5): behaviour stage, first version. `behaviour.py` gives the effect summary per method, finds Enum-valued state fields, extracts the transitions the methods allow by following guards, and slices a class down to the lines that affect one field. `mermaid.py` reads a state-diagram subset (no nested states); the state check reuses the Lean checker, and `lean/SpecTracer/Behaviour.lean` proves that a conforming, complete state diagram allows exactly the runs the extracted transitions allow. Second real repo (cachetools, untuned): 17 false alarms of 17 on the class diagram, module diagram correct; both causes fixed afterwards (nested classes; a subclass naming its ancestor). 82 tests pass. A README credits Archify. Not built: nested states, sequence diagrams, PlantUML, spec sheet, harness, CI, Archify adapters, a third untuned repo, behaviour on real code.

Update 2026-12-22 (Run Log, Run 3): parser rebuilt on lark and now also reads module diagrams (a Mermaid flowchart whose arrows mean "imports"). New modules: `modules.py` (modules, imports, functions, calls), `metrics.py` (in, out, instability, cycles, propagation cost), `summary.py` (how much is checkable), `report.py` (Markdown report with coverage and coupling). First real repo checked (itsdangerous): 5 false alarms on the first run, all extractor faults, fixed. Spec Tracer's own diagrams live in `docs/diagrams/` and are checked by `tests/test_self.py`. 52 tests pass with `PYTHONPATH=src .venv/bin/python -m unittest discover -s tests`. One-line diagram: `.mmd + package → facts (Python) → verdict (Lean) → Markdown report`. Not built: state diagrams, effect summary, slicing, sequence diagrams, PlantUML, spec sheet, harness, CI.

Update 2026-12-21, later: structure path works end to end for class diagrams (Run Log, Run 2). `extract.py` → `mermaid.py` (strict parser for a class-diagram subset) → `check.py` (binds names, calls Lean) → `lean/` (checker plus a proof that it reports nothing exactly when the diagram conforms). 20 tests pass. Run: `python -m spectracer.check <diagram.mmd> <package>` with `PYTHONPATH=src`. One-line diagram: `.mmd + package → facts (Python) → verdict (Lean) → JSON report`. Lean 4.37.1 installed under ~/.elan without changing PATH. Not built: readable report, state diagrams, PlantUML, spec template, harness, CI. "Uses" links come from type annotations only; calls on untyped values are not seen.

In the repo as of 2026-12-21: the six masterfiles, the `glossary` and `masterfile-review` skills with their hooks, and `GLOSSARY.md` (a 67-entry seed list from the first glossary setup, no longer updated each turn).

## Agreed design (consolidated 2026-12-21)
`LLM draws diagram → strict parser → common format ← extractor ← Python code;  common format → Lean check → labelled report`

**Decided (User, 2026-12-21)**
- Target is Python; the main thing checked against is LLM-drawn UML, a spec list second; UML and Lean are used; the framework also produces documentation, including a separate glossary.
- Build order: structure first, then behaviour.
- Behaviour: the LLM infers it from code and cites the code location behind each arrow; a deterministic tool checks the citations; a human reviews what stays unverified.
- Proof tier: Lean, with Python translated to Lean directly. No Rust route, no Dafny.
- Omission policy: "closed inside, open outside", reported as match / hallucination / omission.
- Both orders of work are covered, design-first and code-first, and each diagram records which was used.
- v2: check tests against approved diagrams.
- Eval material (accepted in principle): tiny purpose-written fixtures, small real repos with hand-verified diagrams plus planted errors, and repos with existing docs/UML as a realism check.

**Leanings (User, not final)**
- Behaviour matters more than structure; structure is the low-hanging fruit.
- Recorded-run checks left to human review (marked tentative).
- Notation: ideally both Mermaid and PlantUML.
- Start evals on small/mid-sized repos, preferably with docs and UML.
- Scale by treating small codebases as components, component-first.
- Compare LLM cores (Claude against smaller models).

**Proposed by Claude, not accepted**
- No LLM output trusted without a check; parsing and extraction deterministic (R-V3).
- Every claim labelled proved / statically checked / unverified (R-V4).
- Strict diagram subset parsed into one common format; Mermaid parser first.
- Project shape: deterministic core (library + command-line tool), thin model-agnostic harness, integrations on top (Q11).
- Design-first variant: specs → UML → human approves → code → check.
- Scaling: file-first for fact extraction, component-first for diagrams, a human-approved component map, two diagram levels.
- Proof tier behind a swappable interface; show the model the proof state every round and let it search Lean's library.
- Define the conformance rules in Lean from the first version (Q9).
- Metrics M-1 to M-6 in VALIDATION.

**Evidence so far**
- Run 1 (2026-12-21): Archify's evidence check confirms only that a cited file and line range exist; it does not check that the cited code supports the claim. It does have a deterministic Python class extractor and a component-level import check.
- Surveys: no existing tool combines LLM-drawn UML, deterministic checks and proof. Lean is currently the hardest target for LLM proving.

## Earlier designs

### Superseded 2026-12-21 by "Agreed design" above (kept as written)
#### Proposed design — provisional (Claude, 2026-12-21; not accepted by the user)
`LLM draws diagram → strict parser → common format ← extractor ← Python code;  common format → Lean check → report`

- The LLM only authors the thing being checked. The diagram parser and the code extractor are deterministic, so no LLM output is trusted without a check.
- Diagrams use a strict subset of a text notation, parsed into one common format that Lean reads.
- Three tiers: (1) structure by static extraction; (2) behaviour; (3) behaviour by proof where the code fits a subset that can be translated to Lean deterministically.
- Tier 2 after the user's 2026-12-21 input: the LLM infers behaviour from code and a human reviews it. Claude's addition: the LLM cites the code location behind every arrow, a deterministic tool checks the citations where state is explicit (a status field or enum), and the human reviews only what stays unverified.
- Every claim in a report is labelled proved, statically checked, or unverified.
- Omission policy "closed inside, open outside": between elements the diagram names, everything must be drawn; elements it does not name are ignored. Report three buckets: match, hallucination (in diagram, not in code), omission (in code, not in diagram).
- Documentation output: checked diagrams, a table linking spec item → diagram element → code location → status, and a generated glossary of the target codebase's terms with code links.
- Define the conformance rules in Lean from the start, even while Lean only certifies the structural check.

**Accepted by the user on 2026-12-21:** direct Python-to-Lean for the proof tier (not the Rust route); structure first, then behaviour using LLM inference with cited code locations checked deterministically (A3); the "closed inside, open outside" omission policy with match / hallucination / omission buckets. The remaining bullets above stay provisional.

## Approaches

| # | Approach | Status | Proposed by | Reason / notes |
|---|---|---|---|---|
| A1 | Structure conformance: extract classes, inheritance and imports statically; compare with the diagram | accepted, built first (User, 2026-12-21) | Claude; user calls structure "low hanging fruit" (2026-12-21) | Decidable; builds the pipeline the other tiers reuse |
| A2 | Behaviour: LLM infers behaviour from code, human reviews | candidate (user leaning, 2026-12-21) | User | Avoids costly end-to-end runs at system scale |
| A3 | Behaviour: LLM cites code locations per arrow; deterministic check of the citations | accepted as the behaviour approach, after structure (User, 2026-12-21) | Claude | Works only where state is explicit; shortens the human review queue |
| A4 | Behaviour: check recorded runs against the state diagram | candidate; user leans toward leaving this to human review (2026-12-21) | Claude | User: end-to-end runs costly at system scale. Claude: could ride on an existing test suite as an optional add-on later |
| A5 | Behaviour by proof: translate Python to Lean deterministically (PastaLean, PySem, Strata) | accepted as the route for the proof tier (User, 2026-12-21); which tool is undecided | Claude | Tools are months old, cover subsets, and are untested by us |
| A6 | LLM replicates the codebase in Rust; verify the Rust | dropped (User, 2026-12-21: chose direct Python-to-Lean) | User ("a greedy solution for now", 2026-12-21) | User: not feasible for large enterprise codebases. Claude recommends against: the proof would be about the LLM's copy |
| A7 | Diagram notation: Mermaid first, PlantUML later | candidate, provisional | Claude | LLMs emit Mermaid by default; both cover class, state and sequence diagrams |

Under test: none. Dropped: A6.

## Open questions

| # | Question | Who decides |
|---|---|---|
| Q1 | Rust detour (A6) or direct Python-to-Lean (A5) for the proof tier? **Answered 2026-12-21: Python-to-Lean.** | User |
| Q2 | Build structure first, then behaviour? **Answered 2026-12-21: yes, with the refined LLM-based behaviour inference (A3).** | User |
| Q3 | Omission policy: accept "closed inside, open outside", or something else? (User said on 2026-12-21 they were unsure how to handle omissions.) **Answered 2026-12-21: accepted Claude's suggestion.** | User |
| Q4 | Notation: Mermaid, PlantUML, or both? Which diagram types first? **2026-12-21: user leans "ideally both"; not final. Diagram types still open.** | User |
| Q5 | Is leaving recorded-run checks to human review a firm decision? Is A3 accepted as part of tier 2? **A3 accepted 2026-12-21; the first half is still open.** **2026-12-21: user marks the first half (recorded-run checks left to human review) as tentative.** **2026-12-22: user decides test-run evidence is optional, never required (R-V20).** | User |
| Q6 | "Separate glossary for the system's documentation capabilities": is Claude's reading right (a generated glossary of the target codebase's terms)? **Answered 2026-12-21: yes.** | User |
| Q7 | Keep `GLOSSARY.md` as a seed list or remove it? **Answered 2026-12-22: "yes" to Claude's question "whether GLOSSARY.md stays", read as: it stays.** | User |
| Q8 | What form does the "spec list" take? | User |
| Q9 | Define the conformance rules in Lean from the first version? | User |
| Q11 | Project shape. Claude's proposal (provisional, 2026-12-21): a deterministic core (library + command-line tool, no LLM), a thin model-agnostic harness for the draft-check-edit loop, and integrations on top (Claude Code skill or MCP server, CI, docs generator). | User |
| Q16 | How far to expand diagram coverage (R-V17)? Claude's suggestion (provisional, 2026-12-21): accept every PlantUML diagram type for parsing over time, but sort them by what can be checked against code. Checkable: class, object, component/package, state, sequence, activity (partly). Not checkable from code: use case, deployment, timing; these would be parsed and always labelled unverified. **Answered 2026-12-22: only types whose claims code can confirm (class, module, state, then sequence, component, object, activity in part), in Mermaid and PlantUML; use case, deployment and timing diagrams are rejected with a message.** | User |
| Q17 | Parser: keep hand-written regular expressions or move to lark? Claude's suggestion (provisional, 2026-12-21): move to lark before adding the second diagram type. **Answered 2026-12-22: "Go with lark."** | User |
| Q18 | Widen beyond Python to C++, Java, JavaScript and others (changes R-S6)? Raised by the user 2026-12-22. Claude's suggestion (provisional): yes as a direction, later. Keep the fact format and Lean checker language-neutral now; finish behaviour on Python first; add TypeScript or Java as the second language; the proof tier stays Python-only. **Answered 2026-12-22: user agrees on all points.** | User |
| Q10 | Which of the handoff's optional practices (section 5) to adopt here? **Answered 2026-12-22: all five, in the form Claude proposed (repos are "development" or "held out"; one change per run; versions pinned).** | User |
| Q12 | Reuse parts of Archify (its Python class extractor, its diagram format as an extra input) or build our own? Raised by Claude 2026-12-21 after Run 1. | User |
| Q13 | Scaling: adopt the component map and two diagram levels? | User |
| Q14 | Which metrics, which headline metric, and what targets? | User |
| Q15 | Run the LLM-core comparison, and with which models? | User |

Still open as of 2026-12-21: Q4, Q5 (recorded runs, tentative), Q6 to Q15. Answered: Q1, Q2, Q3.

Update 2026-12-21, later the same day: Q4, Q6, Q11, Q12, Q13, Q14 and Q15 answered (suggested defaults accepted by the user). Still open: Q5 (tentative), Q7, Q8 (form of the spec list; template design accepted), Q9, Q10.

## Next steps

| Step | Owner | Status |
|---|---|---|
| Answer the remaining open questions (Q4 to Q10) | User | open |
| Hands-on trial of PastaLean, PySem and Strata's Python front-end: is the code released and usable? | Claude | proposed, not started, awaiting go-ahead |
| Hands-on test of Archify on a sample repo: does it check arrows, and is the check deterministic? | Claude | done 2026-12-21; Run Log, Run 1 |
| Choose the diagram subset and the common format | Claude drafts, User decides | proposed, not started |
| Pick small sample Python codebases to test on (record source and licence first) | User / Claude | proposed, not started |
| Install a Lean toolchain (none found on this machine, 2026-12-21) | User / Claude | done 2026-12-21 (User approved): Lean 4.37.1 via elan |
| Write the first fixtures and the structure check for class diagrams | Claude | started 2026-12-21: extractor and first fixture |
| 2026-12-22: lark parser, module facts, coupling metrics, report with coverage, checkability summary, self-check | Claude | done 2026-12-22; Run Log, Run 3 |
| 2026-12-22: effect summary, slicing, state-diagram check with Lean theorem | Claude | done 2026-12-22 on fixtures only; Run Log, Run 4 |
| 2026-12-22: real repos | Claude | two used (itsdangerous, cachetools); both exposed extractor faults, now fixed; both are development data |
| 2026-12-22: three fixes approved by the user: a class can be named in full in a diagram (`class Node["pkg.mod.Outer.Node"]`, or by the end of its dotted name), and a short name that fits several classes is refused with that hint; methods, calls and state fields of classes defined inside classes are now analysed; `scripts/fetch_external.py` fetches the pinned third-party repos (its output was compared with the copies the tests used: identical) | Claude | done 2026-12-22; 88 tests pass; not yet committed |
| 2026-12-22: first commit | Claude, asked by the user | done: b1c981e on main (65 files). The three fixes above came after it |
| 2026-12-22: queue item 1, third real repo (tinydb), held out | Claude | done; Run Log, Run 6: module diagram clean, class diagram 1 true finding and 2 checker errors. Run 7 fixed the cause (re-exports) and a silent drop of dynamic bases; 95 tests pass; not committed |
| 2026-12-23: measure before building more: two more held-out repos, a missed-link measurement on one small repo, a look at how real code holds state | Claude | done 2026-12-23: Run Log, Runs 9 and 10 and the state survey. Followed by Run 11 (shadowing fix) and Run 12 (bake-off) |
| Queue, in order (User asked 2026-12-22 to queue the rest): (1) a third real repo, untuned, class and module diagrams; (2) the state check on real code that has an Enum state field; (3) sequence diagrams checked against the call graph; (4) nested states; (5) PlantUML parser; (6) spec sheet skill with structured claims and fingerprints; (7) the harness (draft, check, repair, capped at 5 rounds) and the Claude Code skill; (8) Archify adapters, after reading its licence; (9) CI output | Claude | queued |
| When the GitHub repo is created: select the MITNC-1.0 licence (asked by the user 2026-12-22). Before applying: confirm the exact licence text and identifier (Claude has not verified "MITNC-1.0" against a licence list), and add the LICENSE file and the `license` field in `pyproject.toml` | User decides, Claude applies | done 2026-12-23 by the user: LICENSE added on GitHub (identifier LicenseRef-MITNC-1.0); Claude must not edit it. The `license` field in `pyproject.toml` is not added |
| Confirm or reverse Claude's change to "uses" (annotations plus references in the body; a reference to the class's own ancestor optional) | User | **approved 2026-12-22, on condition it stays reversible.** Switch added: `check(..., uses="annotations")` or `SPECTRACER_USES=annotations` restores the old rule; each result records which rule was used |

### Draft plan for the next work (Claude, 2026-12-23; **accepted by the user 2026-12-23: "Proceed with the parallel plan."** Wave 1 started)
- Rules: at most two background jobs at once; each job owns named files; one change per run with the bar first; everything reversible (user's instruction: switches with the old behaviour kept, one commit per job, nothing deleted, no pushed history rewritten).
- Step 0: commit and push Runs 9 to 12 (needs the user's word).
- Wave 1: mypy as the source of class links, pinned, behind a switch (Run 13) alongside a PlantUML parser; Claude picks two fresh held-out repos and reads Archify's licence.
- Wave 2: tighten "cannot confirm" for uses (after mypy) alongside widening the state check to text values and constants; Claude drafts the spec sheet template.
- Wave 3: the harness and Claude Code skill alongside sequence diagrams against the call graph.
- Added 2026-12-23 at the user's request: association checks join Wave 3 (a class holds a lasting reference to another, read from field assignments and annotations; then the solid arrow in PlantUML, and possibly Mermaid, becomes checkable instead of refused). Run 19 (Enums as real code writes them) runs beside the rest of Wave 2.
- Wave 4: one held-out run with the tool frozen; nested states and single flags; then Archify adapters and output for build pipelines.

### Wave 1 foreground notes (Claude, 2026-12-23; provisional)
- Archify's licence, read from its repository on 2026-12-23: Apache-2.0. An adapter that only writes Archify's file format includes none of its code, so no licence condition applies to it. Copying or adapting its code would need its licence text and notices kept for those parts and changes stated; whether that sits well beside this repo's own licence is the user's call. Not legal advice.
- Held-out repos proposed for the Wave 4 run: httpcore 1.0.9 (BSD, about 7,100 lines; holds state in an Enum) and apscheduler 3.11.4 (MIT, about 5,700 lines; holds state in integer constants). Spec Tracer has never been run on either and no fix was made against them. Caveat: the state survey's script scanned both, and Claude knows from it how each holds state.

### Risk flagged by the user (2026-12-23): one claim per spec item
- Enforced by the user's decision, and flagged by the user as a possible source of downstream bugs or of having to revise assumptions about verification. Details and a first guard are in `docs/SPEC_SHEET_TEMPLATE.md`, "Known risk". To be measured when the spec sheet skill is built.

### Proposal (2026-12-24, Claude; the idea is the user's; not accepted): a survey of coding habits the tool misreads
- Why: several recent faults came from ordinary habits nobody listed in advance (Enum members on one line, state behind a property, a setter that logs). Finding them one diagram at a time is slow.
- Part 1, a count of habits: a script (syntax only, nothing imported or run) over 20 to 30 well-used projects counts how often each habit on a checklist appears: shapes of property setters; ways of defining Enums; ways state is written; lookups by name (`getattr`, `setattr`, `globals`); class decorators; dataclasses and similar; `__getattr__`; metaclasses; mix-ins; registries; imports inside functions or under a type-checking guard; re-exports.
- Part 2, a count of what the tool itself could not read: the tool's own "unknown" entries on the same projects, tallied by kind. This costs almost nothing and ranks the gaps by how often they bite.
- Part 3, an audit for the habits not on the checklist: a random sample of about 30 classes, each read by hand and compared with what the tool extracted. Only this part can find silent mistakes.
- Output: one ranked table (habit, share of projects, how the tool treats it: read, listed as unknown, or wrong), used to order future fixes.
- Constraints: the projects surveyed can no longer serve as held-out; httpcore and apscheduler stay untouched and two or three more should be set aside first. Light on memory (no mypy for Parts 1 and 3); runs alone, after the mypy job.

### Research note (2026-12-24, Claude; from search summaries, papers not read in full): are the tool's faults caused by bad practice, and could linters warn of them?
- Asked by the user. Short answer given: mostly no. The published work on bad practice ("code smells": reviews by Sobrinho, De Lucia and Maia, IEEE TSE 2021; Sharma and Spinellis, JSS 2018; a tertiary review by Lacerda and others, 2020; for Python, PySmell 2016 and PyExamine 2025) is about size, complexity and coupling, which do not predict our faults. The work that matches is on dynamic features of Python (Holkner and Harland 2009; Akerblom and others, MSR 2014; Yang, Milanova and Hirzel, "Complex Python Features in the Wild", MSR 2022, over 3 million files), which reports such features as ordinary in mature code. Call-graph tools hit the same wall (PyCG, ICSE 2021: high precision, about 70% recall).
- Of the 19 known faults: about a third involve habits that linters already discourage (rebinding with `global`; writing another object's private attribute; `super(Class, self)`; `getattr` with a fixed name; Enum members with duplicate values; code without type hints; syntax newer than the target Python). The more serious ones come from sound, common design (setters that validate; classes made inside functions; classes under a version or platform test; a class kept in an attribute; table-driven state).
- Our own survey points the same way on type hints: projects with thorough hints had few unknown entries (h11 2, simpy 15, websockets 40) and loosely typed ones many (transitions 812, minigrid 647, doit 557).
- Proposal (Claude, provisional, not accepted): a "pre-flight" pass of our own that lists, before any diagram is checked, the places in a codebase where the tool's answers will be weak or at risk, in the plain `file:line: message` form that editors show as warnings. The habit survey's counting script is most of the way there. General linters cannot do this for us, because most of what trips the tool is not bad code.

### Research note (2026-12-24, Claude; asked by the user; from search summaries, nothing installed or tried): libraries within our scope, and a graph for structural facts
- Reading code without running it. astroid (inside pylint): follows values across calls, best effort. beniget: links each use of a name to the places it was set; small, pure Python, released November 2025. LibCST (Meta): scopes and qualified names; its type lookup needs a running Pyre server. Scalpel (Monash): call graph and constant propagation, but last activity seen about two years ago. python-graphs (Google research): control-flow graphs; not an officially supported product. Pyrefly and ty (new, fast type checkers): no documented Python interface for pulling facts out, so not a replacement for mypy here yet. pytype: ends at Python 3.12.
- Watching code while it runs. `sys.monitoring` (built into Python since 3.12, low overhead): could record each real change of a state field while a project's own tests run. MonkeyType: records the types actually passed and proposes type hints. Hypothesis stateful testing: generates sequences of method calls to explore a state machine. CrossHair: uses a solver to look for inputs reaching a condition; finds examples, cannot show there are none.
- What run-time evidence can and cannot give: seeing a change happen shows it can happen; not seeing it shows nothing. It would be a fourth, separately labelled kind of evidence ("seen in a run"), never "proved". It needs the analysed code to be run, so it stays optional (the "optional test runs" accepted on 2026-12-22) and is never used on third-party code under `.external`.
- Graph stores and formats. Joern (code property graph; a separate Java-based system); SCIP, Kythe, Glean (index formats and stores for code navigation; SCIP is an exchange format, not a store); Kuzu (embedded graph database; archived October 2025); NetworkX (pure Python, in memory); SQLite (in the standard library).
- Proposal (Claude, provisional, not accepted): one fact graph inside the tool. Nodes: modules, classes, methods, attributes, states. Edges: contains, inherits, uses, calls, reads, writes, changes state. Every edge records which reader produced it, the file and line, and its standing (read, unknown, seen in a run). Unknowns are edges too. Lean keeps receiving the same simple lists, cut from the graph per diagram, so no proof changes. Expected gains: the link side and the state side can no longer disagree about which classes exist; look-ahead becomes path-following; the pre-flight pass, reports and spec-sheet claims all query one thing. Cost: a refactor of the middle of the tool; to be done beside the current code, behind a switch, with byte-identical results first. Storage: our own small schema in plain Python, saved as JSON or SQLite; no graph database and no RDF-style machinery.
- Proposed order (provisional): safety net for faults 1 and 2; the fact graph with identical results; look-ahead on the graph, with a bake-off of our own version against astroid and beniget; the optional run-time recorder last.

## Surveys and research notes — nothing decided

### Claude's suggested defaults (2026-12-21; provisional, none accepted)
**Accepted in full by the user on 2026-12-21 ("Everything's accepted").** This answers Q4, Q11, Q12, Q13, Q14 and Q15, and settles the spec skill design, GUI and stack.
- Q4: Mermaid first, with the common format designed so PlantUML is a second parser. Order of diagram types: class, then state, then sequence (v2). Own strict parser for the subset.
- Q11: deterministic core (Python package + command-line tool + Lean checker), separate harness package, first integration a Claude Code skill.
- Q12: build our own extractor on Python's `ast`; do not depend on Archify. Use Archify as a comparison baseline in evals; exporting to its format for rendering is a possible v2 item.
- Spec skill (user's idea, R-D3): template with ID, one checkable statement, type, verbatim source quote and location, status. Deterministic checks: schema, unique IDs, each quote found verbatim in the original, every source paragraph covered or marked "not a requirement". Human approves the sheet. Lives in the harness layer; the core only validates the template.
- Scaling defaults: v1 handles one package up to roughly 10k lines; components are top-level packages by folder; LLM-proposed groupings off by default; unresolvable links labelled "unknown", never dropped; diagrams capped at about 15 to 20 elements and split beyond that.
- Metrics defaults: adopt M-1 to M-6; headline M-1 with M-3 as the guard. Hard rule: no false claim may ever be labelled proved or statically checked.
- Targets offered (user sets targets): on fixtures, M-1 100%, M-2 100% between named elements, M-3 0%. For real repos, set targets after a first baseline run.
- Model comparison defaults: same fixtures, prompts and harness, only the model changes; three runs per model per task; cap of five rounds; record first-draft errors, rounds to pass, share never passing, cost; include one repo no model has seen; run only after the checkers exist.
- GUI: none in v1. Markdown reports with Mermaid diagrams plus CI output; a single-file HTML report later if reports are not being read.
- Stack: Python for the core (`ast`, grimp, a grammar library such as lark, pydantic or jsonschema, pytest, hypothesis; mypy or pyright from the behaviour stage), Lean 4 via elan for the checker, Python for the harness. Not Rust + TypeScript: TypeScript only if a VS Code extension or GUI is built, Rust only if extraction proves too slow.

### Survey of Python tooling (Claude, 2026-12-21)
From web-search summaries; the papers were not read in full.

| Area | What exists | Limits |
|---|---|---|
| Python → Lean | PastaLean (deterministic translator, arXiv 2610.34205); PySem (Python 3.13 subset defined in Lean, arXiv 2612.07467); AWS Strata's Python front-end; lp2 | All cover subsets; all very new |
| Python verifiers outside Lean | Nagini, CrossHair, ESBMC-Python | Need typed code; CrossHair and ESBMC find bugs but do not prove their absence |
| Structure extraction | pyreverse (emits PlantUML and Mermaid), py2puml, import-linter (on grimp), PyTestArch, PyCG / Jarvis | One study put PyCG at about 70% of real calls found |
| Behaviour from recorded runs | PyMOP, PyContract, Hypothesis stateful testing, TLA+ trace checking | Covers only the runs observed |
| Driving Lean from Python | LeanInteract, PyPantograph, LeanDojo | Plumbing, not verification |
| Rust route | Aeneas (Rust → Lean), hax 0.4; depyler (Python → Rust) | depyler checks equivalence by testing, not proof |

- Prior art: two searches found nothing combining LLM-drawn UML, code conformance and Lean. Not exhaustive.
- State-machine semantics were found formalized in Isabelle, not in Lean (survey: arXiv 2407.17215).
- Claude's reading (provisional): use `ast` / astroid / grimp and mypy or pyright as components; borrow PySem's "refuse what you don't support" and PastaLean's testing of its own translation; watch the Python-to-Lean tools; do not trust PyCG / Jarvis output; avoid the Rust route.

### Two workflows (discussion, 2026-12-21; nothing decided)
- User's ideas: (W1) existing codebase → LLM draws UML → Spec Tracer checks they agree → report; suits existing codebases. (W2) specs → LLM creates code and UML → Spec Tracer checks they agree; suits new projects.
- Claude's view (provisional): both use the same core check and differ only upstream, so they are two modes of the harness. In W2, code and UML agreeing does not show either matches the specs if one LLM pass wrote both; suggested variant: specs → UML, human approves the UML, code is written to it, then the check means "code follows the approved design". W2 also lets code be written in a checkable style, which eases the proof tier.

### Code-first vs design-first (discussion, 2026-12-21; nothing decided)
- User's observation: in their projects with Claude, code and tests are usually written first and UML is produced afterwards for review. Question: should the framework cover that or enforce design-first?
- Claude's view (provisional): cover both and enforce neither. Record which order was used and word the verdict accordingly: design-first pass = "code follows the approved design"; code-first pass = "this diagram is an accurate picture of the code", with the user's review judging intent. Once a code-first diagram is approved it becomes the baseline for later changes.

**Decided 2026-12-21 (User):** cover both code-first and design-first, and record which order was used. Checking tests against approved diagrams is logged for v2.

### Scaling to large codebases (discussion, 2026-12-21; nothing decided)
- User's thinking: treat small codebases as individual components and parse large codebases component-first, bottom-up; this needs the agent/harness to know what the components are. A file-first approach is methodical but would likely lose context and give convoluted, detached diagrams.
- Claude's view (provisional): valid if each component has a declared boundary (what it exposes and depends on). Use file-first only for deterministic fact extraction (whole-repo, no LLM, so no context is lost), and component-first for drawing diagrams. Two diagram levels: inside a component, and between components; an arrow between components is checked by aggregating the lower-level facts. The component map (file → component) comes from package structure and the import graph, an LLM may propose groupings and names, a human approves it, and a deterministic check confirms every file belongs to exactly one component. Weak spots: behaviour that spans components, and links the import graph cannot see (plugins, event buses, HTTP calls between services).

### Dafny inside Spec Tracer? (discussion, 2026-12-21; nothing decided)
- User's question: incorporate Dafny, or is it unnecessary if the LLM already translates specs into code fairly well?
- Claude's view (provisional): not in v1. Dafny proves programs written in Dafny, so using it means generating Dafny and exporting Python, which conflicts with checking Python directly (R-S6, R-V6) and adds a second proof system to trust and maintain. Its real advantage is that LLMs finish far more proofs in Dafny than in Lean, so keep the proof tier behind a swappable interface and revisit Dafny for small critical functions in design-first projects if the Python-to-Lean trial goes badly. "The LLM translates well" is not a reason to skip checking; it is a reason to keep proof for the critical few functions.

**Decided 2026-12-21 (User):** stick with Lean; no Dafny.

### Why an LLM loop, and when not (discussion, 2026-12-21; nothing decided)
- User's point: loops suit some tasks but are not a general answer if efficiency matters.
- Claude's view (provisional): agreed. The loop is only a capped retry around diagram drafting, entered only when the check fails; extraction, parsing, checking and CI re-checks use no LLM. To cut LLM work further: repair only the flagged elements, stop when a round makes no progress, and for structure let the LLM select from the extracted fact table instead of drawing freehand, which makes hallucinated arrows impossible by construction.

### Other languages (discussion, 2026-12-22; nothing decided)
- User's question: can the scope include C++, Java, JavaScript and so on?
- Claude's view (provisional): the diagram side and the Lean checker work on facts and are already language-neutral; each language needs its own extractor (parsing plus working out what each name refers to). Rough difficulty: Java and TypeScript easiest (static types, mature tooling), plain JavaScript harder (untyped, very dynamic), C++ hardest (templates, macros, needs the build configuration). Behaviour citation checks need a per-language rule for "this line sets the state". The proof tier does not carry over: each language would need its own translation to Lean.

### Integrating Archify? (discussion, 2026-12-22; nothing decided)
- User's wish: integrate Archify, partly to acknowledge their work; unsure whether it is efficient. (R-V13, decided 2026-12-21: own extractor, no dependency on Archify, Archify as eval baseline.)
- Claude's view (provisional): efficiency is not the issue (its local commands ran in one to two seconds on the fixtures in Run 1 and it makes no model calls). The issue is coupling: a second runtime (Node), a fast-moving repo with its own versioned format, and an evidence check weaker than ours. Suggested: no core dependency; credit it in the README and keep it as the eval baseline now; later add optional adapters, first reading Archify's diagram files as an input format so its users can run our check, then exporting checked diagrams to Archify for rendering. Sharing the Run 1 findings with its maintainers is another way to acknowledge the work; that is the user's call. Its licence must be read before any of its code or format is brought in (the blog says MIT; the repo had LICENSE, LICENSE-MIT and NOTICE files that Claude did not read).
- Note: the scratchpad clone of Archify and the Run 1 fixtures were cleared when the session restarted; the results remain in the Run Log.

### Codebases with no docs or specs (discussion, 2026-12-22; nothing decided)
- User's question: how does the design handle them?
- Claude's answer: by the code-first path (extract, draw, check, retry, human approval, baseline, re-check on change); the spec sheet and trace table are simply absent. Two additions proposed by Claude (provisional): the report states coverage (how many of the package's classes appear in some diagram), because "open outside" otherwise lets silence look like completeness; and descriptive documentation can be generated from approved diagrams, labelled as derived from the code and never as requirements.

**Decided 2026-12-22 (User):** both additions accepted (coverage in reports, R-V18; derived descriptive docs, R-D4). Functional spec items with no diagram to live in: user agrees they are a gap.

### Spec-sheet weak points, follow-up (discussion, 2026-12-22; nothing decided)
- User asked whether a semi-structured spec sheet helps with the spec-to-UML weak points, whether functional items should be listed in the v1 specs, and what "changes to the spec" means given static files.
- Claude's view (provisional): it helps if checkable items carry a structured claim as well as a sentence (for example relation/from/to, or entity/from-state/to-state/allowed). The structured claim is then the same kind of fact the checker already compares, so it can be checked against the diagram and directly against the code; "must never" items become checkable too. The judgement that remains is whether the structured claim matches the quoted sentence, reviewed one item at a time. Functional items should be listed in v1 as "functional, not checked in v1" and counted in coverage. Spec changes: every run reads static files, but the files change between runs; each approval should record a fingerprint of what was approved so that anything linked to a changed item is marked "needs re-review".

### Survey: coupling metrics (Claude, 2026-12-22; nothing decided)
From web-search summaries plus general knowledge; sources not read in full.
- Class level, Chidamber-Kemerer suite (1994): CBO (how many other classes a class is coupled to), RFC, LCOM (cohesion), DIT, NOC, WMC. Early studies linked CBO and RFC to fault-proneness; El Emam et al. (2001) found the links vanished once class size was controlled for. LCOM is poorly defined for Python, and tools disagree on the same code.
- Package level, Martin: afferent coupling Ca, efferent coupling Ce, instability I = Ce / (Ca + Ce), abstractness, distance from the main sequence; and dependency cycles. Widely used, thinly validated; averages hide the distribution.
- System level: propagation cost and core/periphery from a dependency matrix with indirect links included (MacCormack, Baldwin, Rusnak); most systems studied had one dominant cyclic core.
- History based: change coupling (files that change together in commits). Evidence on defects is mixed.
- Thresholds: reviews find no thresholds that transfer between projects.
- LLM-written code: a May 2026 preprint reports agent-generated code tends toward high coupling, growing with code volume; a hexagonal-architecture study counts illegal imports as "hallucinated coupling".
- Python tools found: pymetrica (instability from imports, Mermaid output), module_coupling_metrics, lcom, import-linter and Tach (rule enforcement, not metrics), radon and pylint (complexity, cyclic imports). None combines these with diagram checks. Archify's code analysis has cycle, hub and concentration rules.
- **Accepted 2026-12-22 (User): "Let's go with your suggested coupling metrics."**
- Claude's suggestion (provisional): compute a small set from facts we already extract: fan-in and fan-out per class and per module, instability per module, dependency cycles, propagation cost. Report values and change against the approved baseline, with no pass/fail thresholds by default. Skip LCOM; treat change coupling as a later add-on. Needs import facts added to the extractor; class-level counts undercount until calls on untyped values are resolved.

### Starting cases (clarification, 2026-12-22; Claude's summary, nothing decided)
UML is never a required input; when absent it is drawn and then checked. Cases by what the user starts with: (1) code only: LLM draws, check, approve; (2) code + specs: as 1, plus structured spec claims checked against diagram and code; (3) specs only, no code yet: design-first; (4) code + existing UML: check directly, no LLM needed (the user's original idea); (5) code + UML + specs: all links. UML with no code has nothing to check. Supplied diagrams must be in a supported text notation; images need transcribing first.

### Survey: deducing implicit behaviour (Claude, 2026-12-22; nothing decided)
Asked by the user. From web-search summaries plus general knowledge; sources not read in full.
- Specification mining: infer behaviour models from execution traces or source code. Classic algorithm k-tails (Biermann and Feldman); tools Synoptic (state machine from logs via mined ordering rules), Perracotta (API ordering rules). Known weakness: inferred models overgeneralise.
- Likely invariants: Daikon watches test runs and reports properties that always held. Unsound (depends on the tests), limited to fixed templates, noisy.
- Model learning (active automata learning, L*, LearnLib): probe a running system and build its state machine. Found new security flaws in three TLS implementations; also applied to SSH.
- Static state machine recovery from source: ICSOFT 2020 pattern-based mining with traceability to code recovered 74% of expected models on automotive embedded C; earlier symbolic-execution work needs states named by hand; a 2018 paper targets state held in a single variable.
- Implied scenarios (Uchitel, Kramer, Magee, 2001 onward): behaviour that a set of sequence diagrams permits though nobody drew it; found by model checking; each needs a human to accept or reject.
- LLM spec inference: FormalBench (700 Java programs, 8 models) reports faulty loop invariants and wrong postconditions; a 2026 C study finds naive evaluation overestimates and models can be unfaithful; SESpec constrains the LLM with symbolic execution results.
- **Decided 2026-12-22 (User):** "The proposal + check idea works, but keep the test runs optional as we can't run every repo we clone onto the machine." Recorded as R-V20; bears on Q5.
- Claude's reading (provisional): the field's steady lesson is that inferred behaviour is a hypothesis needing a separate check, which is the shape of approach A3 (LLM proposes, cited lines checked). Two ideas worth borrowing later: recorded test runs as a second evidence source (bears on Q5), and listing transitions the code allows that the diagram omits (the behavioural version of the omission check).

### How much can Spec Tracer explain? (discussion, 2026-12-22; Claude's assessment, nothing decided)
- User's question: how well can it explain a system on the structure/behaviour split, especially in the worst case where structure explains little?
- Claude's assessment: well where state is explicit (status field or enum, guarded transitions); poorly where structure is thin and behaviour is implicit (script-style code, state spread over flags and dicts, logic in data, config, callbacks, frameworks, concurrency). In that worst case the honest output is small: few classes, many unknowns, behaviour claims mostly unverified. The labels and coverage figure stop it from overclaiming, but they do not make it explain more. Possible widenings (provisional): module and function level facts (imports, calls) so structure is not class-only; sequence diagrams checked against the call graph; optional test-run evidence; an "explainability" summary per package so the user sees up front how much could be checked.

### Addendum to the implicit-behaviour survey (Claude, 2026-12-22; general knowledge, no new search; nothing decided)
- Why it stays hard: any non-trivial question about what a program does is undecidable in general (Rice's theorem), so every method approximates, either allowing too much (false alarms) or seeing too little (misses).
- Without runs: abstract interpretation; symbolic execution; predicate abstraction with refinement (SLAM, used on Windows drivers); typestate analysis; mining usage rules from the code itself ("bugs as deviant behaviour", Engler et al. 2001); program slicing.
- With runs: likely invariants, model mining from traces, model learning, guided test generation (fuzzing, concolic testing).
- Claude's suggestion (provisional): for Spec Tracer the affordable static pieces are slicing around state fields and the effect summary; the heavier techniques stay out of v1.
- **Decided 2026-12-22 (User): "Add slicing to Spec Tracer."** Recorded as R-V21. The effect summary is still a proposal.

### Functional view of object-oriented behaviour (discussion, 2026-12-22; Claude's view, nothing decided)
- User's question: would functional-programming principles help analyse OO behaviour, and how would that help Spec Tracer?
- Claude's view (provisional, from general knowledge): yes; it is the standard basis for analysing stateful code. Treat each method as a function from (object state, arguments) to (new state, result). Uses: (1) a deterministic effect summary per method (which fields it reads and writes, which methods it calls), giving candidate transitions without an LLM and a firmer citation check; (2) methods that write no state can be set aside for state diagrams, shrinking the review; (3) the same view gives the Lean definition of "the code follows this state diagram"; (4) it is the translation the proof tier needs. Limits: two names for the same object, changes made through other objects, and dynamic features make the summary approximate in Python; uncertain cases go to "unknown".

### Decisions of 2026-12-22, late session (User)
"Go with lark, and I accept all of today's proposals. Execute everything unblocked in parallel, and queue in the subsequent items for execution." Accepted proposals, as Claude listed them the same day:
- Effect summary per method (which fields it reads and writes, what it calls), built before any LLM drawing.
- Structured claims in the spec sheet next to each quote; functional items listed as "functional, not checked in v1" and counted in coverage; a fingerprint of approved text so changed items are marked "needs re-review".
- Module- and function-level facts (imports, calls), not classes only.
- An up-front "how much is checkable" summary per package.
- Sequence diagrams checked against the call graph.
- Reporting transitions the code allows but the diagram omits.
- Archify: credit in the README and eval baseline now; optional adapters (read its diagram files, export for rendering) after state diagrams; its licence read first. Contacting its maintainers is not included; that stays the user's call.
- Build order: report with coverage; second fixture from a real small repo; import and call facts and coupling metrics; lark; state-diagram check starting with the effect summary and slicing.
Also asked (User, 2026-12-22): apply Spec Tracer's own ideas to this project as it goes, and keep intermediate UML diagrams available for the user to review (R-W3).
Not covered by this acceptance, still open: Q16 (extent of diagram coverage), Q7, Q10.

### Q16 safe default, and fixes before continuing (Claude, 2026-12-22; **accepted by the user 2026-12-22: "All approved."**)
- Q16 suggested default: support only the diagram types whose claims code can confirm, in this order: class, module/package, state (all three built), then sequence, component, object, activity (partly). For use case, deployment and timing diagrams: reject with a message saying they describe things code cannot confirm. This replaces Claude's earlier suggestion to parse them and label them unverified; rejecting is safer because nothing can then be mistaken for checked. Both Mermaid and PlantUML for the supported types.
- Fixes Claude suggests before the next items: (1) a way to name a class in full in a diagram, since two classes with the same short name currently stop the check; (2) methods and state fields of classes defined inside classes, which `modules.py` and `behaviour.py` still skip; (3) a script that fetches the pinned third-party repos, so the real-repo tests can be reproduced; (4) a first commit, when the user asks, since all work is untracked. Worth knowing, not urgent: two rules now live in the unproved Python preparation step (optional parent links; method labels on transitions), and the Lean fact names still say classes/inherits/uses although they also carry modules and states.

### Four ways the check can be wrong (Claude, 2026-12-23; correction of an explanation given the same day)
The extractor can err two ways, and each has a visible and a silent result.
- Extractor misses a real fact. Visible: a correct arrow is called invented (13 of the 24 false alarms in Runs 3, 5, 6). Silent: a link a diagram left out is not reported (not measured).
- Extractor holds a fact that is not real, or demands a link it should not. Visible: a link is called missing when it is not (the 11 in Run 5; those facts were real, the rule was too strict). Silent: an invented arrow passes. Not observed; every planted false arrow so far was caught, but those were planted by Claude, not found in the wild. This silent case is the direct breach of the hard rule.
- Claude first told the user that only the first kind has a silent form. That was wrong: both do. The measurement work should cover both silent cases.

### Arrows with no specific code behind them (discussion, 2026-12-23; **decided 2026-12-23 by the user: "Build the three outcomes first, then start the measurement runs."** The author's "conceptual" marker was not asked for and is not being built)
- User's question: what if a diagram has an arrow that does not refer to any specific code (the implicit case)?
- Claude's answer: today such an arrow is reported as "in the diagram, not in the code", the same as a false one. The tool cannot tell "false" from "true, but not visible in the source" (a call on an untyped value, an object passed in at run time, a callback, a purely conceptual relationship).
- Claude's proposal (provisional): three outcomes per drawn arrow instead of two. Confirmed: a matching fact exists. Not found: no fact, and the class it starts from was fully read (no unresolved calls or names). Cannot confirm: no fact, but the starting class has unresolved calls or names where the link could be hiding; labelled unverified, not an error. Also let the author mark an arrow as conceptual, so it is shown as unverified and never checked. No such arrow is ever labelled checked, so the hard rule is untouched.

### Can association, composition and multiplicity be checked? (discussion, 2026-12-23; Claude's view, nothing decided)
- Association: yes, statically, where a field of A is assigned a B whose type is declared or which A constructs. Limited by untyped values.
- Multiplicity: partly. "One", "optional" and "many" can be read from a field's annotation (`B`, `B | None`, `list[B]`); exact counts cannot.
- Composition versus aggregation: only as evidence. "A builds its own B and never hands it out" fits composition; "B is passed in" fits aggregation. The real difference is lifetime at run time, which static reading approximates.
- None of this needs behavioural testing; it is the same field analysis as the effect summary. Optional test runs could add evidence for untyped fields and lifetimes.

### Borrowing from linters, compilers and interpreters (discussion, 2026-12-23; Claude's proposals, provisional, none tested here)
- User's question: can anything be borrowed from linters, compilers or interpreters for the faults found in Runs 9 and 10?
- Name shadowing: Python's standard library module `symtable` exposes the compiler's own scope analysis (which names are local to each function). No new dependency.
- Loose "cannot confirm" for uses: borrow name-based call resolution from call-graph building (class hierarchy analysis): an unresolved call `x.m()` can hide a link to class B only if B, or an ancestor of B, defines `m`; an unresolved bare call can hide anything.
- Quoted names in annotations, type aliases, `import *` (with `__all__`), helper functions: all are standard name-resolution steps in linters and type checkers; each is a small addition to the extractor.
- Calls on untyped values: local type inference as type checkers do (`x = Foo()` then `x.m()`); the rest stays unresolved.
- A full type checker or inference library (pyright, mypy, Jedi, astroid) as a second opinion, not as the source of facts: disagreements get flagged. Adds a large unproved dependency, so kept optional.
- Importing the target code to inspect it (what the interpreter does) gives exact answers but runs the code; stays optional, as the user decided for test runs.

### Build the fact-gathering on an existing analyser? (discussion, 2026-12-23; nothing decided)
- User's question: how much do compilers and linters overlap with Spec Tracer, and should it be built on top of them?
- Claude's view: the overlap is large but confined to one layer, fact-gathering (name resolution, imports, call resolution). All checker errors and silent misses in Runs 3 to 10 came from that layer. No overlap for diagram parsing, the omission policy, the comparison and its Lean proof, the three outcomes, coverage, reports, or state-machine extraction.
- Candidates named from memory, not yet checked: Jedi, astroid, LibCST (scope and qualified-name providers), Griffe, mypy, pyright, and SCIP indexers (one per language, common output format; relevant to Q18, other languages).
- Risks: these tools tend to stay silent where they cannot resolve something, while Spec Tracer must list every unknown; dependency weight; API stability; licences.
- **Accepted by the user 2026-12-23** ("do the shadowing fix, then the survey and bake-off"). Claude's proposal: a bake-off before more extractor work. Run two or three candidates and the current extractor on the Run 9 repos and the Run 10 seeded changes, bar written first, then decide. Do the small shadowing fix regardless.

### mypy as the source of class facts (discussion, 2026-12-23; the user leans this way, not yet confirmed)
- User's assumption (2026-12-23): the analysed codebase is stable; Spec Tracer is mainly a debugging and alignment checker.
- Claude's view: agrees. Under that assumption mypy's extra time and memory do not matter, and missed links matter most, which is where mypy did best in Run 12. The real risk is mypy's internals changing, not the analysed code; pinning the mypy version handles it.
- Claude's proposal (provisional): mypy becomes the source for class links (inherits, uses), version pinned, behind a switch so it is reversible; our extractor stays as fallback and as the cross-check, and stays the source for module imports and state machines. Conditions: everything mypy skips or cannot type is listed as unknown; promoted from the prototype through a run with a bar, the full test suite, and one new held-out repo.

### Dependence on the LLM core (discussion, 2026-12-21; nothing decided)
- User's idea: compare Claude against smaller models (Inkling 2 Mini/Small, or a Nemotron model) as the framework's LLM core. User expects the deterministic part to be robust and diagram quality to depend on the model, since diagrams will need iterative LLM edits.
- Claude's view (provisional): the checker keeps a weak model from producing a wrong "verified"; the model changes cost, number of edit rounds and how much stays unverified. The checker's error list can drive the edit loop and doubles as the yardstick for comparing models. Not covered by the checker: whether a conforming diagram is useful (right level of detail). Proof search in the proof tier is likely the most model-dependent part.

### Survey of prior art (Claude, 2026-12-21; nothing decided)
From web-search summaries; sources not read in full, and several claims are the vendors' own.
- Whole frameworks like ours: none found. Closest: Archify (open-source tool that checks each component of an AI-drawn architecture diagram against "repo evidence"; no proof, structure only); Clover (Stanford, 2023-24: accepts AI-written code only if code, docstring and formal annotations agree, in Dafny).
- Diagram-vs-code checking, pre-LLM research: annotation-based checks of UML state machines against Java (MODELS 2010, 2013); UML Checker for sequence diagrams via recorded runs; reflexion-model case studies (in one, under half of the violations found were fixed four months later). No mainstream commercial tool found for state-machine conformance against hand-written code.
- LLMs drawing diagrams from code: studies report wrong relationships and wrong level of detail as the main faults; LLM extraction of protocol state machines reported above 90% precision (arXiv 2405.00393).
- Mathematical verification in production: AWS Cedar (Lean model, checked against production Rust by random differential testing), Microsoft SymCrypt (Rust verified in Lean through Aeneas), B / Event-B in railways (ClearSy, about 25 years), SCADE in avionics and automotive. All are small, critical components, not whole application codebases.
- AI doing the proving: Vero benchmark (can agents build verified Lean repositories? reported answer: not yet); vericoding benchmark success rates of roughly 82% Dafny, 44% Verus, 27% Lean; Verina: 61% correct code but under 4% of proofs completed; Anthropic and Theorem report AI-written proofs for production code.
- Specs to formal statements: VeriSpecGen (requirements split into atomic items with traceability maps, Lean specs), SpecVerify, Req2Spec (71% of Bosch requirements converted).
- Claude's reading (provisional): the niche is open; structure and cited-evidence checks are well within reach; the proof tier is the risky part, since Lean is currently the hardest target for LLM proving.

### What Dafny and Archify leave uncovered (Claude, 2026-12-21; nothing decided)
Archify facts are from one blog post and third-party listings, not from its repository or a hands-on test.
- Dafny: a separate language. It proves functions written in Dafny against contracts someone writes; it does not check existing Python (its Python output is a compile target), and it has no notion of diagrams, architecture or drift.
- Archify: own JSON format with five diagram types (architecture, workflow, sequence, dataflow, lifecycle); refuses free-form Mermaid. Documented check: each component must exist in the repo. Not documented: checking of arrows, detection of omissions, checking of order or transitions in behaviour diagrams, re-checking for drift or CI, proof, spec links. It does offer before/after diagram diffs.
- Added 2026-12-21 from Archify's README (read by a subagent; SKILL.md and code-analysis docs not read): it is a skill plus local Node scripts inside an existing coding agent, with no model calls of its own; the agent writes the JSON, local code validates and renders, with a stated limit of two correction rounds. No token, cost or time figures are given. Source evidence is "only when requested", and the listed validators cover schema, layout and rendering; the README does not say what the evidence check verifies.
- Hands-on test 2026-12-21 (Run Log, Run 1) replaces the notes above where they differ: Archify is larger than the blog suggested (class and lifecycle diagrams, a deterministic Python class extractor, a code-analysis module with component-level import checks and a drift command). Its evidence check confirms only that a cited file and line range exist; false classes, methods, arrows and state transitions pass. At component level it reports real imports missing from the diagram, but not drawn arrows that have no import.
- Claude's reading (provisional): our structure stage overlaps with Archify on component existence; the distinct ground is relationships, omissions, behaviour, existing Python, proof and design-first. A hands-on test of Archify should come before building the structure stage.

### Notation coverage (Claude, 2026-12-21)
PlantUML's site lists 9 of UML's 14 diagram types; Mermaid has fewer. Class, state and sequence diagrams are in both. Both are drawing notations: conditions on arrows are free text and nothing checks meaning.

Update 2026-12-28: the user accepted the pre-flight pass and the proposed order (safety net for faults 1 and 2; fact graph with identical results; look-ahead with a bake-off; run-time recorder last), and decided that Run 23's links through call results are off by default. Started: Run 24 (default off), Run 25 (safety net), Run 26 (pre-flight); bars in the Run Log. The fact graph and later steps are not started.

Review 2026-12-28 (Claude, at the user's request): which known faults deterministic library code already solves. Provisional; nothing accepted.
- Where the tool reads code: the link side asks mypy (`mypy_facts.py`); the state side (`behaviour.py`, 1,314 lines, the largest module) uses only Python's parser and matches shapes by hand, with no type information; five modules parse files separately and none handles a file that will not parse.
- Probe (one small file, mypy 2.5.0, in the scratchpad, not a run): mypy resolves a class kept in an attribute and then called (fault 7), a class under a module-level `if`/`try` (8), both unusual Enum forms (11), `@x.setter` and `super(Class, self)` (15), and the class of a typed receiver in an outside write (16). mypy answers "Any" for a class returned from an un-annotated function (6), `property(get, set)`, `getattr` even with a constant name, and an untyped receiver.
- Needs no types, only the parser or the compiler's symbol table: classes inside functions (6), a file that will not parse (12), `getattr` with a constant name (9, in part), `global` rebinding (5, in part), the `del` false alarm (13).
- Needs value-following across calls (the planned bake-off with astroid and beniget): fault 2, and reading setter bodies for fault 1.
- Unusual code to flag, not solve: computed names, `__setattr__` overrides, `property(get, set)` with a setter that does not store, untyped receivers.
- Own logic or wording, no library helps: 14 (done by Run 24), 17, 18, 19; 10 is a chosen limit.
- Proposal: Run 27 takes this route. The state side asks mypy what an object or attribute is before falling back to shape matching, and whatever mypy answers "Any" is listed as unknown. One shared, guarded file reader for all modules. Linters such as pylint and ruff report style findings and offer no facts to build on; the useful libraries are the type checker and the compiler's own tables.

Further diagram types (2026-12-28).
Decided by the user:
- Communication, activity and component diagrams are to be checked, after sequence diagrams.
- The UML types that cannot be checked against code (such as use case diagrams) are to be drafted by the LLM and labelled as unconfirmed or similar. Purpose: LLM suggestions for analysing the specs and intent, beside the deterministic checks.
- Timing against the independent test: "keep this off the list, or optional". Claude's reading, to be confirmed by the user: the new diagram types are not part of the independent test, or only as an optional extra.
- Notation: PlantUML for communication and component diagrams; Mermaid flowcharts accepted for activity diagrams.
- Truth for these types rests mostly on planted faults and our own fixtures.
Defaults proposed by Claude (provisional until the user accepts them):
- PlantUML is the notation every supported type must work in; Mermaid is kept wherever it has an equivalent form.
- Communication diagrams come after sequence diagrams and reuse their facts.
- Run-time evidence ("seen in a run") is optional, off by default, shown as its own label, and never changes a verdict.
- Activity diagrams: one method per diagram; only calls and branches are matched, in order; calls are not followed into other methods.
- Free text in a box or on a branch is "cannot confirm"; only names of real methods and attributes are checked. An LLM reading of the text may be shown, labelled as a suggestion.
- Components: a top-level folder of the package is a component by default; an optional TOML file can map modules to components.
- LLM-drafted diagrams of unchecked types: labelled "LLM draft, not checked", kept apart from checked diagrams, never counted in any conformance figure, each with the files or spec items it was drawn from.
- Correction 2026-12-28: the line above on timing misread the user. Their answer was about timing diagrams: those are an optional extra (User). When the new diagram types fall relative to the independent test is still open; Claude's proposal: after it.
- Accepted by the user on 2026-12-28 ("All approved"): all the defaults proposed above for the further diagram types; the new diagram types come after the independent test; look-ahead is to be built on our own version with the Run 28 repair, astroid left out.

### Omission rule: a stricter setting (2026-12-29)
- Reviewed at the user's request after the demo. Three options set out by Claude: keep "closed inside, open outside"; add a stricter setting where everything read in the code must be drawn (option 2); add a looser setting where missing links are warnings (option 3).
- **Chosen by the user on 2026-12-29: option 2, "for now"**, on the understanding that it does not disturb downstream processing. The rule of 2026-12-21 is kept behind the same switch. Bar: Run Log, Run 34. Default value not yet stated by the user.
- Data recorded under Run 33: on the nine saved first drafts option 2 changes one result; option 3 would have passed all nine, including four with missing links.
- Open (Claude, provisional): with the setting on, a large package cannot be drawn in pieces; counting "drawn" across a set of diagrams is a later step.
- Order of work as of 2026-12-29 (the accepted roadmap, with today's additions): Runs 30 and 31 (running); Run 34; fact graph, second half, alone; look-ahead on the graph beside the rest of the harness (a trial with a real LLM, the Claude Code skill, LLM drafts of unchecked types); sequence diagrams; association checks; PlantUML for every checked type; two clean development rounds; the independent test; then communication, activity and component diagrams (timing optional).
- **Default accepted by the user on 2026-12-29:** the stricter setting is off in the core and on in the harness. The user also noted that the check could extend from LLM-drawn diagrams to keeping developer-drawn diagrams in step with their code (R-S9, provisional).

### Sequence diagrams: the rule (accepted by the user, 2026-12-30)
- Participants: classes and modules. A module stands for its own top-level functions; a call to a method of a class is a message to the class, not to its module. Outside parties are accepted and listed as unchecked.
- A message `A ->> B: m()` claims that code of A calls `m` on B. Confirmed: a call in A is tied to `B.m`. Not found: B has no `m`, or every call in A is tied and none is this one. Cannot confirm: A has a call the tool could not tie that could be this one.
- Order: checked for messages sent from the same method in straight-line code. Inside a branch or loop, or across methods: "cannot confirm" for order.
- Calls left out: no starting method named, only counted. Starting method named (`title: Class.method`): with `SPECTRACER_COMPLETE` off, its direct calls to drawn participants must be drawn; on, every direct call of it. Deeper calls are only counted. The report says which rule was used.
- Read and counted as unchecked: return arrows, notes, `alt`, `loop`, `opt` blocks.
- To build: parser (Mermaid, PlantUML), the Lean addition, call facts with receiver types from mypy (about 4 in 10 call sites are tied today). Starts after Run 35; needs a bar first.
