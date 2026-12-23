# Run Log — Spec Tracer

Every experiment, in order. Append-only: corrections are new dated lines, never edits to old entries or numbers.

Each run is one dated section with:
- **Change under test** (and the baseline it is compared with)
- **Bar** (acceptance criteria, written before the results)
- **Settings** (model, data split, machine, versions)
- **Results** (table)
- **Verdict** against the bar
- **Notes**

---

## 2026-12-23 — Run 19: Enums as real code writes them (one-line member definitions; reached through the object)

**Change under test:** one change, in `behaviour.py` only, on top of Run 18. The Enum reader also understands members defined by unpacking on one line (`A, B, C = range(3)`, `A, B = 1, 2`), and state writes and guards that reach the Enum through the object or class (`self.Status.X`, `cls.Status.X`, `Owner.Status.X`, where `Status` is an Enum nested in or bound on the class or an ancestor). Baseline: main folder after Run 18.

**Bar (written 2026-12-23, before the work):**
- Reversible: a switch restores the Run 18 behaviour exactly (saved outputs byte-identical on all fixtures and the eight packages); existing tests pass untouched.
- Fixture with one class per form; states, initial state and transitions equal hand-written expectations; a matching diagram conforms and one with a false transition fails.
- No over-reach, each tested: unpacking in a class that is not an Enum creates no states; `self.X.Y` where `X` is not an Enum is an unknown write, not a state; an Enum member bound by an expression the reader cannot evaluate is listed as unknown, not guessed.
- Real code. Expected before running, from Run 18's side scan: websockets `Protocol.state` and the legacy protocol's `state`, and rq `RQScheduler._status` and `WorkerPool.status`, are found. Reported: fields found before and after on the same eight packages (not httpcore or apscheduler).
- First state diagram on real code: for websockets `Protocol.state`, a state diagram is drawn from reading the code and saved before the tool is run on that field; one check; every finding read against the code and classed as true or checker error; unknown writes counted. No change to the code after seeing it.
- `check.py` and Lean are not edited.

**Settings:** as Run 18.

**Results (2026-12-23; built by a background agent on top of Run 18; Claude applied the patch to the main folder):**
- Change: `behaviour.py` only (+230 / −9), a fixture package, 11 diagrams, 20 tests, and the websockets first-draft diagram. Switch: `SPECTRACER_STATE_ENUMS=plain` restores Run 18 exactly (19 saved outputs byte-identical).
- Fixture: 11 classes, one per form; extraction matched the hand lists on the first run; matching diagrams conform, false ones fail. Over-reach tests pass.
- Real code, fields found before then after: rq 2 then 4 (adds `RQScheduler._status`, `WorkerPool.status`); websockets 0 then 4 (`Protocol.state`, the legacy protocol's `state`, and the client and server protocols). All four fields the bar expected were found. The other six packages: 0 and 0.
- First state diagram on real code (websockets `Protocol.state`, drawn before the tool ran on it, checked once): does not conform. 4 transitions confirmed, all correct. 3 cannot confirm, all true in the code (set from a constructor parameter or in subclasses). 9 findings in total: 4 true (those 3, and 1 real omission the diagram missed: a closed connection can be "closed" again) and 5 checker errors.
- The 5 checker errors: 3 false omissions because the guard tests `self._state`, the attribute behind the `state` property, which the tool does not connect to `state`; 2 method labels reported as wrong although the transition is made in a subclass, which the tool had itself listed as unknown.
- Needs a change outside this run's files (not made): a drawn state that is an unread Enum member is reported as an error, not cannot confirm; labels are not made uncertain by unknown writes.
- Not examined: `RQScheduler._status` gives 22 transitions for 3 states with 10 unknowns, which looks coarse.
- Incident: Claude rebuilt the Lean program in the main folder while this job's tests were using it; one test run failed for that reason and passed on re-run. The websockets check ran with the earlier build.
- Bar: met on every item. On real code the state check now reaches real state machines but is not yet reliable on them (5 checker errors in 9 findings).

---

## 2026-12-23 — Run 18: state check widened to named value sets

**Change under test:** one change, in `behaviour.py` only. A state field may hold, besides Enum members: string literals, module-level or class-level constants (upper-case names bound to a literal), and module-level aliases of Enum members. Baseline: commit after Wave 1, Enum only.

**Bar (written 2026-12-23, before the work):**
- Reversible: a switch (`SPECTRACER_STATE_VALUES=enum`, and a function argument) restores Enum-only behaviour exactly; with it set, every existing result is unchanged. Existing tests pass untouched.
- Fixture with one class per form: string literals; integer constants; string constants; aliases of Enum members; guards written with `is`, `==`, `!=`, `in (...)` and `not in (...)`. For each, the extracted states, initial state and transitions equal a hand-written expectation, and a matching state diagram conforms while one with a false transition fails.
- No false state fields: an attribute that is also assigned a value outside a closed set (a parameter, a call result, an arbitrary expression) is either not treated as a state field or has that write listed under unknown; it is never silently narrowed. A fixture tests it.
- Unknown writes are never dropped (same kinds as today).
- Real code, report only, no tuning afterwards: state fields found before and after on the five development repos and on rq, websockets and minigrid from the survey folder (not httpcore or apscheduler, which are reserved as held out). Up to 10 newly found fields are read and classed as real lifecycle state or not.
- `check.py` and Lean are not edited. If the state check cannot use the new values without a change there, that is reported, not done.

**Settings:** Python 3.12.3, lark 1.3.1, Lean 4.37.1, WSL2 Linux file system; own worktree.

**Results (2026-12-23; built by a background agent; Claude applied the patch to the main folder and re-ran the suite in both modes):**
- Change: `behaviour.py` only (+342 / −33 lines), plus a fixture package, 6 diagrams and 19 tests. `check.py` and Lean untouched; no edit there was needed.
- Reversible: with the switch set to Enum-only, 17 saved outputs (8 real packages, 9 fixture packages) are byte-identical to before. Claude's runs: 246 tests pass by default and 246 pass with `SPECTRACER_STATE_VALUES=enum`.
- Fixture: six classes, one per form (string literals; class-level and module-level integer constants; string constants from another module; Enum aliases; mixed guards). Extraction matched the hand-written expectations on the first run; each matching diagram conforms and each with a removed transition fails.
- No false state fields, tested: a boolean flag, a None-or-value attribute, an attribute set only in `__init__`, mixed strings and integers, and bare integers are not taken. Out-of-set writes stay under unknown.
- **Real code: 0 new state fields on the eight packages.** Before and after: only rq, 2 Enum fields, unchanged.
- Why, from a side scan by the agent (no tuning done): websockets holds real state in exactly the targeted form (aliases of Enum members), but its Enum defines its members by tuple unpacking (`A, B, C, D = range(4)`), which the existing Enum reader does not read; a scratch copy with one member per line is read correctly. rq has two more real state fields written as `self.Status.X`, not handled. State set through a property or from a parameter is not handled either.
- A gap found in passing and closed in the new mode only: a method whose only write was `setattr(self, "field", ...)` was skipped silently before.
- The rules for taking a non-Enum field (at least two values, one written outside `__init__`) are the agent's choice and no real field exercised them.
- Bar: met on every item. The run's own purpose, reaching more real code, was not achieved on this sample.

---

## 2026-12-23 — Run 17: "cannot confirm" for uses arrows only when the doubt could hide that link

**Change under test:** one change. Today any unresolved call or name in a class makes every false "uses" arrow from it unverified (Run 10: all 9 removed uses links passed as cannot confirm). New rule: a drawn uses arrow A to B with no fact is cannot confirm only if something unresolved in A could hide a reference to B: an unresolved name; a call of an unknown object (it could be any class); or a call `x.m()` on an unknown value where B, an ancestor of B or a descendant of B defines `m`. Otherwise it is not found. Baseline: commit after Run 16.

**Bar (written 2026-12-23, before the work):**
- Reversible: a switch restores the old, coarse rule exactly; each result records which rule was used.
- The split is still decided in Lean. The Lean input, `Conforms` and `check_clean_iff` are updated to the finer relation, no `sorry`, only the standard three axioms; the state-diagram theorems still compile. Which pairs "could hide" is computed in Python and is unproved; the report says so where it lists the reason.
- Run 10's 9 removed uses links, under both fact sources: counts of not found and cannot confirm, with the reason for each that stays cannot confirm. None is confirmed. No target, but if fewer than 5 of 9 become not found the cause is explained.
- No new false errors: on the saved diagrams of the five repos, under both fact sources, every arrow that was cannot confirm before and is not found after is read against the code. Each one that is a real link is a checker error and is listed; the count is the main result.
- A fixture has one test per reason kind in each direction (could hide; could not).
- Existing tests: any that change are listed with the reason; none deleted.

**Settings:** as Run 18.

**Results (2026-12-23; background agent; Claude applied the cumulative patch, rebuilt Lean and re-ran the suite):**
- New `src/spectracer/hiding.py` (160 lines) works out which links each doubt could hide; switch `SPECTRACER_CANNOT_CONFIRM=coarse` restores the old rule (byte-identical on 85 saved cases when combined with the legacy record switch from Run 15). Each class result records the rule used.
- Lean: `Uncertain` gains the list of hideable pairs; `Conforms` and `check_clean_iff` updated; new lemmas including one that the fine rule never turns an error into a pass (`hallucinatedUses_finer`). Builds with no `sorry`; every theorem depends on at most the standard three axioms (Claude re-ran the axiom listing). The pairs themselves are computed by unproved Python and the report says so.
- Run 10's 9 removed uses links, same under both sources: 5 now not found, 4 stay cannot confirm (each has a call of an unknown object, which could be any class), 0 confirmed. Nothing else moved in the 28 seeded cases.
- No new false errors: across the saved class diagrams under both sources, 2 arrows moved from cannot confirm to not found (pyparsing first draft, extractor source). Both read against the code: neither is a real link (they were the drawer's over-drawing noted in Run 9). Checker errors introduced: 0.
- Four existing tests held only under the coarse rule and are now pinned to it, with the fine outcome asserted in new tests; listed in the agent's report. So "existing tests untouched" is not met for those four; none deleted.
- Known gaps, not tuned: members inherited from a base outside the package are unknown to the rule, so a call on such a member can give not found; under mypy, any mypy error in a class still counts as "could hide anything".
- Bar: met, except the four pinned tests noted above.

---

## 2026-12-23 — Run 16: PlantUML accepted by the check and the report command

**Change under test:** one change. `check` and `python -m spectracer.report` accept PlantUML text (recognised by `@startuml`), using the Run 14 parser. Baseline: commit after Run 15.

**Bar (written 2026-12-23, before the work):**
- A PlantUML diagram gives the same result as its Mermaid equivalent for every fixture pair from Run 14, plus two keys: the notation, and the counts of ignored constructs by kind. The report shows both. Line numbers in findings and errors are PlantUML lines.
- Mermaid input gives byte-identical results to before.
- pyparsing's published `.puml` run through the report command unchanged gives Run 14's counts.
- Existing tests pass untouched.

**Settings:** as Run 18.

**Results (2026-12-23; background agent):**
- `check` and the report command accept PlantUML (recognised by `@startuml`); the result and report show the notation and the ignored counts by kind; line numbers are PlantUML lines. Switch `SPECTRACER_NOTATIONS=mermaid` turns it off.
- Each fixture pair gives the same result as its Mermaid equivalent. Mermaid input unchanged.
- pyparsing's `.puml` through the report command: with the extractor, Run 14's numbers exactly (52 confirmed, 8 arrows and 2 classes not found, 3 cannot confirm, 71 omissions). With mypy: 55 confirmed, 8 and 2 not found, 0 cannot confirm, 111 omissions.
- Limit: a PlantUML label containing `%%` is still refused.
- Bar: met. (No existing test changed in this run; those changed by Run 15 stay changed.)

---

## 2026-12-23 — Run 15: mypy becomes the default source of class links

**Change under test:** one change (the user's decision, 2026-12-23). For class diagrams the default fact source is mypy; `facts="ast"` or `SPECTRACER_FACTS=ast` restores our extractor. Baseline: commit after Wave 1 (default: our extractor).

**Bar (written 2026-12-23, before the work):**
- Reversible: with the switch set to `ast`, every result is byte-identical to the baseline.
- No silent fall-back: if mypy 2.5.0 (pure-Python build) is not installed, a class-diagram check stops with an error that gives both ways out (the install command; the switch). Module and state diagrams do not need mypy and work without it.
- Every result now names its fact source.
- Tests: tests that are about our extractor's own behaviour are pinned to `ast` explicitly; each such pin is listed with the reason. Tests that state a verdict keep their assertions; any assertion that has to change because mypy sees more is listed with the old and new value and the reason. None deleted. The suite passes with mypy installed; without mypy, the tests that need it are skipped and say so.
- Spec Tracer's own diagrams in `docs/diagrams` still conform under the new default (dogfood test).
- README says how to install mypy and how to switch back.

**Settings:** as Run 18, mypy 2.5.0 pure-Python build.

**Results (2026-12-23; background agent):**
- Default source for class diagrams is mypy; `facts="ast"` or `SPECTRACER_FACTS=ast` restores the extractor. Without mypy a class-diagram check stops with an error naming both ways out; module and state diagrams are unaffected.
- Byte-identity under `ast`: met only with a second switch. The bar asked both for byte-identical results and for every result to name its source; these conflict, so `SPECTRACER_RECORD=legacy` was added. With `ast` plus legacy, all 85 saved cases are identical to the baseline; with `ast` alone the only difference is the added source key and one report line.
- Pins to the extractor, each listed with its reason: the scoping, re-export and nesting tests (they test the extractor itself), the pyparsing PlantUML numbers from Run 14, and the extractor side of the cross-check.
- Assertions changed because mypy lists more unknowns: three (one reason text; the unknown lists for itsdangerous, 0 to 2 entries, and tinydb, 1 to 20). Old values are kept and still tested under the extractor. One import line added to seven test files so they skip with a message when mypy is absent. Nothing deleted.
- Spec Tracer's own diagrams conform under the new default.
- Bar: met, with the byte-identity item qualified as above.

---

## 2026-12-23 — Run 14: PlantUML parser (class and state diagrams)

**Change under test:** one addition. A new file `src/spectracer/plantuml.py` reads a PlantUML subset and produces the same diagram objects as the Mermaid parser. Nothing existing is edited, so removing the file undoes it. Baseline: commit 510f3e1, Mermaid only.

**Bar (written 2026-12-23, before the work):**
- Subset: class diagrams (class, abstract class and interface declarations with or without a body, `as` aliases, quoted names, inheritance and dependency arrows in both directions, packages and namespaces flattened) and state diagrams (`[*]`, transitions with labels, a `title Class.field` naming the subject).
- Nothing is skipped silently. Lines that carry no claim (notes, skinparam, hide, layout hints, members inside a class body) are ignored and counted in the result; arrows the tool cannot check (composition, aggregation, plain association) and anything else outside the subset are refused with the line number, as the Mermaid parser does.
- Equivalence: every existing Mermaid fixture diagram for classes and states, rewritten in PlantUML, gives an equal diagram object and an identical check result.
- Real file: pyparsing's own published `.puml` is parsed directly. Reported: what was ignored, what was refused, and every difference in classes and arrows from the hand transcription used in Run 9, each explained. If the file cannot be parsed without edits, the edits needed are listed and that counts as a miss.
- `mermaid.py`, `check.py` and all existing tests are untouched; the existing 160 tests pass. Wiring the parser into `check` and the report command is a later step, after Run 13.

**Settings:** Python 3.12.3, lark 1.3.1, Lean 4.37.1, WSL2 Linux file system; starting point commit 510f3e1; built in its own git worktree.

**Results (2026-12-23; built by a background agent; Claude applied its patch to the main folder and re-ran the suite):**
- New: `src/spectracer/plantuml.py` (535 lines), 4 PlantUML fixtures, `tests/test_plantuml.py` (33 tests). 193 tests pass (the 160 existing, untouched, plus 33). `mermaid.py`, `check.py` and existing tests unchanged. One line added to Spec Tracer's own module diagram so the self-check stays true.
- Nothing skipped silently, per the agent's tests: 21 ignored-and-counted cases, 55 refusal cases plus 9 wrapper cases, each with the right line number.
- Equivalence: 4 hand-written PlantUML fixtures, plus mechanical rewrites of the 3 Mermaid fixture files, 29 inline test diagrams, Spec Tracer's own class diagram and the 7 real-repo class diagrams. Each gives an equal diagram object and an identical check result.
- pyparsing's published `.puml`: parsed unchanged, nothing refused. Ignored and counted: 153 members, 7 colours, 3 groups, 3 hidden arrows, 2 hide lines, and 5 single items. 66 classes and the same 63 inheritance arrows as the hand transcription. Differences from Run 9's transcription: 6 classes fewer (written inside another class's braces, which PlantUML reads as member text; the transcription had guessed they were classes) and 1 more (`globals`, which the transcription dropped).
- Check on it: 52 confirmed, 8 arrows not found, 3 cannot confirm (all identical to Run 9); 2 classes not found (Run 9: 1; the extra is `globals`); 71 omissions (Run 9: 84; the 13 fewer all involve the six classes no longer drawn).
- Judgement calls by the agent, for the user to accept or reverse: (1) `-->` between classes is read as "uses", as the Mermaid parser reads it; one constant (`ASSOCIATION_AS_USES`) switches it to refused. (2) A class with a blank name is ignored and counted, not refused; without this the real file would not parse unchanged. (3) Packages and namespaces do not change a class's name.
- Limits: the ignored counts are available from the parser but not yet in the check result (needs the wiring deferred by the bar); in a state diagram that starts before line 5, label line numbers in a check result shift; constructs were checked against PlantUML's documentation, PlantUML itself was not run; module diagrams are not covered.
- Bar: met on every item, subject to judgement call (2).
- 2026-12-23, after the user's decision: `-->` between classes now follows the UML reading (a directed association) and is refused by default, since an association is not yet a checkable claim; `ASSOCIATION_AS_USES = True` restores the earlier reading. Five tests in `tests/test_plantuml.py` (new in this run) were adjusted by Claude to the new default; 33 pass. pyparsing's file is unaffected (it has no such arrow outside hidden layout arrows). The Mermaid parser still reads its `-->` as "uses": a known inconsistency, not changed.

---

## 2026-12-23 — Run 13: mypy as a source of class links, behind a switch

**Change under test:** one change. Class links (inherits, uses) can be taken from mypy, pinned to one version, in place of our extractor. Chosen by a switch (`facts="mypy"` or `SPECTRACER_FACTS=mypy`); the default stays our extractor in this run, and making mypy the default is the user's decision after these results. Module imports and state machines stay with our code. Baseline: commit 510f3e1 with our extractor; and Run 12's prototype numbers for mypy.

**Bar (written 2026-12-23, before the work):**
- Reversible: with the switch off, every result is identical to the baseline and the 160 existing tests pass unchanged. mypy is an optional install; asking for it when it is absent gives a clear error, never a silent fall-back. Each result records which source was used.
- The analysed code is never imported or run, and no cache or other file is written into the analysed folder.
- Unknowns are never dropped: blocks mypy skips as unreachable, bases or names it types as unknown, and files it cannot analyse are listed under "unknown" and count towards "cannot confirm". A fixture tests each.
- Run 10's seeded changes, with the switch on: of the 9 added links with static evidence at least 8 are reported; the control claims no link; none of the 14 removed links stays confirmed. Per case outcome reported.
- The existing class-diagram tests are also run with the switch on. Every test whose result differs is listed with the reason, classed as mypy right, extractor right, or difference of definition. None is deleted or changed.
- The 6 saved class diagrams of the five real repos, with the switch on: counts of confirmed, not found, cannot confirm and omissions beside the baseline's; up to 20 changed findings per diagram read against the code and classed.
- Cross-check: when asked, the result lists links that only one of the two sources has.
- Lean is not changed. Time and peak memory per repo are reported.
- Not in this run: a fresh held-out repo (planned for a later run with the tool frozen).

**Settings:** as Run 14, plus the pinned mypy version, recorded with the results.

**Results (2026-12-23; built by a background agent in its own worktree; Claude applied the patch to the main folder beside Run 14's and re-ran the suite; findings judged by the agent):**
- mypy 2.5.0, pure-Python build (`uv pip install --no-binary mypy "mypy==2.5.0"`), declared as an optional extra. The compiled build cannot be used and is refused with a clear error, as is any other version.
- New: `src/spectracer/mypy_facts.py` (647 lines), a fixture, 34 tests. About 50 lines touched in `check.py` and 15 in `report.py`. Lean, `extract.py`, `modules.py` untouched.
- Claude's runs in the main folder with both patches: 227 tests pass with mypy installed (84 s); 227 pass with 27 skipped without it (31 s).
- Reversible: with the switch off, 28 checks compared as JSON and as rendered reports are byte-identical to the baseline; the 160 existing tests pass unchanged. Missing mypy gives an error, no fall-back. A result names its source only when mypy was used (writing it always would have broken byte-identity).
- Analysed code not run, nothing written, no config picked up: tested with planted config files and a lure package.
- Unknowns: each kind in the bar has a test and gives cannot confirm, never not found.
- Seeded changes (27): added links with static evidence reported, extractor 6 of 9, mypy 8 of 9 (still silent: through a helper function). No-evidence cases: 2 flagged, 1 silent (`getattr` by name), same for both. Control: no link. Removed links: 5 inheritance not found, 9 uses cannot confirm, 0 stay confirmed, same for both.
- Existing tests with the switch on: 4 of 160 differ. 3 are differences in the wording or length of the unknown list with the same verdict. 1 is a case where mypy alone would have confirmed a false arrow (a class name read before a local assignment of the same name); the adapter catches it and gives cannot confirm, where the extractor gives not found. Classed extractor right.
- Seven saved class diagrams, confirmed / not found / cannot confirm / omissions, extractor then mypy: itsdangerous, its first draft, cachetools and tinydb identical. tenacity 87/1/6/35 then 94/0/0/39. pyparsing first draft 158/2/26/46 then 181/1/4/90. pyparsing published 52/8/3/84 then 55/8/0/124.
- Changed findings read: tenacity 11 of 11, pyparsing first draft 20 of 67, pyparsing published 20 of 43; mypy right in all 51 (star imports, quoted names in subscripts, aliases, sibling nested classes). The extractor has no link that mypy lacks on any repo.
- Cost: 4 to 8 s and 80 to 116 MB per repo, against under 1 s and 36 MB. The unknown list grows a lot under mypy (pyparsing 5 to 143 entries), mostly calls on untyped values.
- Fragile: relies on mypy internals and, in three places, on the text of mypy's error messages; results depend on the Python version mypy runs under; only 3.12 on Linux exercised.
- Bar: met on every item. Not done, as the bar says: a fresh held-out repo.

---

## 2026-12-23 — Run 12: bake-off, existing analysers against the current extractor

**Change under test:** none to the tool. Compares fact-gathering by two or three existing analysers with Spec Tracer's extractor as it stands after Run 11. Baseline: the extractor's own results on the same inputs.

**Bar (written 2026-12-23, before the candidates are chosen or anything is run):**
- A short survey first: candidates listed with licence, how they are installed, whether they work without running the target code, and whether they expose what they could not resolve. Two or three are chosen for the trial, with the reason for each choice and each rejection.
- Each candidate gets a small adapter that produces the same facts as the extractor (classes, inherits, uses). Adapters and installs live under `.external/bakeoff/`, in their own environment; nothing under `src/` or `lean/` changes during this run. Target code is never executed.
- Test 1: the Run 10 seeded changes, recreated from the recorded plan (12 added links, 1 control, 14 removed links). Per candidate and for the extractor: added links seen / flagged as unresolved / silent; control (false link or not); removed links (gone from the facts or still present).
- Test 2: the class facts for pyparsing and tenacity. Per candidate: facts both have, facts only the extractor has, facts only the candidate has. Up to 20 disagreements per repo per candidate are read against the code and classed as extractor wrong, candidate wrong, or a difference of definition.
- Also reported: whether unresolved names can be listed, time per repo, size of the adapter in lines, any crash.
- No target and no winner declared by the agent. The choice (replace the layer, keep ours, or second opinion) is the user's.

**Settings:** as Run 8, plus the candidates' versions, recorded with the results.

**Results (2026-12-23; background agent; extractor as after Run 11, unchanged during this run per sha256; judgments are the agent's):**
- Survey: Jedi, astroid, LibCST, Griffe, mypy, pyright, pytype, scip-python compared from current docs and registries. Chosen: mypy 2.5.0 (pure-Python build), Jedi 0.20.2, scip-python 0.6.8 (on Node 18, already on the machine). Rejected: astroid (same kind of engine as Jedi, LGPL; it does expose "uninferable", untested here), LibCST (per-file only), Griffe (bodies not analysed per its docs), pyright (no fact export), pytype (archived).
- All four agree exactly on unchanged itsdangerous (18 classes, 14 inherits, 16 uses).
- Test 1, added links with static evidence (9), present / flagged / absent: extractor 6/0/3; mypy 8/0/1; Jedi 6/2/1; scip-python 7/0/2. Added links with no static evidence (3), flagged / absent: extractor 2/1; mypy 2/1; Jedi 1/2; scip-python 0/3. Control: no false link from any. Removed links (14): gone for all four.
- Counting note: Run 10 recorded two of these cases as silent for the extractor; here they count as flagged because a new unresolved call appears on the class. Same tool behaviour, different counting.
- Test 2, facts only the candidate has (uses), tenacity / pyparsing: mypy 11 / 62; Jedi 0 / 61; scip-python 1 / 10. Facts only the extractor has: mypy 0 / 2; Jedi 40 / 1; scip-python 9 inherits / 28 inherits plus 1 use.
- Judged disagreements: against mypy, extractor wrong in 29 of 31 read, the other 2 a difference of definition (causes: star imports, type aliases, quoted names in subscripts and casts, sibling nested classes). Against Jedi: on tenacity Jedi wrong in 20 of 20 (it returns nothing for quoted annotations); on pyparsing extractor wrong in 19 of 20. Against scip-python: it drops inheritance links for classes referred to before their definition (20 of 30 read were its errors).
- Flakiness: Jedi lost an unrelated link in 4 of 28 runs and had it on re-run; cause not established. scip-python dropped unrelated inheritance links in 2 seeded cases, reproducibly.
- Unresolved names: mypy can list them; Jedi only as empty results; scip-python not at all.
- Time on pyparsing: extractor 1 s; mypy 8 s; scip-python 26 s; Jedi 281 s. Peak memory: 34 MB; 125 MB; 446 MB; 278 MB.
- Adapters: 79 to 188 lines each plus 83 shared lines of our own logic (class list, which class body a position is in). mypy's documented API is text only; the adapter uses internals that mypy says may change, and the compiled build could not be used that way.
- Incidents: uv and npm installs failed with caches on the Windows drive, so packages were unpacked by hand after checksum checks; Jedi wrote a cache outside the repo on its first runs (deleted; Claude confirmed it is gone); call-site resolution was not compared.
- No winner declared. Bar met on every item.

---

## 2026-12-23 — Run 11: local names no longer mistaken for classes

**Change under test:** one change. The extractor (and the call resolution in `modules.py` if it has the same fault) uses Python's own scope analysis (standard library `symtable`) so that a name bound locally in a function is not read as a class or module of the same name. Baseline: commit f0ff4f0 plus Run 10's findings (control claimed a false link; a shadowed arrow stayed confirmed).

**Bar (written 2026-12-23, before the change):**
- Run 10's two failing cases, recreated on a copy of itsdangerous: the control claims no link and the diagram conforms; the shadowed arrow is no longer confirmed (not found or cannot confirm).
- New fixture, each case tested: a local assignment, a parameter, a loop variable, a `with ... as` name, an `except ... as` name, a comprehension variable, a name bound in a nested function, and an import inside a function, each sharing a name with a class: no link is claimed. A name declared `global` in a function and a name only read (never bound) in a function still count as the class. A name bound locally only after a use in the same function is still local (Python's rule) and claims no link.
- Lean is not changed.
- All existing tests pass unchanged; any test that has to change is listed with the reason, none deleted.
- The checks on the five real repos' saved diagrams are re-run; any change in the counts of confirmed, not found, cannot confirm or omissions against Runs 8 and 9 is listed and explained case by case.

**Settings:** as Run 8; starting point commit f0ff4f0.

**Results (2026-12-23; built by a background agent; Claude re-ran the full suite afterwards):**
- Change: `extract.py` and `modules.py` now use `symtable` to know which names are local in each function. Lean and `check.py` unchanged.
- Run 10's control: no link claimed, diagram conforms (before: a false omission). Run 10's shadowed arrow: now cannot confirm (before: confirmed). The hard-rule breach found in Run 10 is closed for this cause.
- New fixture and 26 tests cover every case in the bar. 160 tests pass (Claude's run: 68 s); no existing test changed or deleted. Per the agent, 31 of the new tests and subtests fail on the old code.
- Five real repos, 11 saved diagrams: results byte-identical before and after; raw facts identical. No differences to explain.
- Two choices slightly beyond the narrowest fix: a local name used in an annotation is listed as unknown; an import made inside a function no longer renames things for the whole module.
- Noticed, not fixed: names bound in a class body; sibling nested classes; local names that match a builtin; function-level imports merged across functions; `behaviour.py` has no scoping; only Python 3.12 was exercised.
- Bar: met on every item.

---

## 2026-12-23 — Survey: how real Python code holds object state (not a test of the tool; no bar)

**Method:** background agent; 17 projects chosen by the agent (12 new, permissive licences, plus the five already used), 1,142 classes; a throwaway script (`.external/survey/scan.py`, not committed) finds attributes of `self` that look like state and sorts them by how they are written. Strict rule: assigned in a method other than `__init__` and read in a condition.

**Results (2026-12-23):**
- 239 state-like attributes under the strict rule, in 102 classes (8.9% of classes).
- Shares: switched between None and a value 55.6%; boolean flags 25.1%; other (presence, state objects) 10.0%; string values 4.6%; Enum members 3.8% (9 attributes, in 4 of 17 projects); integer constants 0.8%.
- Enum, constants and strings together ("one attribute, named set of values"): 22 of 239, 9.2%.
- Of the Enum cases only one project assigns `self.x = Enum.MEMBER` directly in the form the state check expects; others test through a getter, assign from a parameter, or use aliases and a property.
- By-eye check of 25 detections: 14 clearly lifecycle state, 4 borderline, 7 not.
- Missed by the script: state read through a getter or stored outside the object, state as a bound method, state objects (state pattern), generator position, state kept in another object or a dict.
- Reliability: ordering sound, percentages rough (chosen sample; one class contributes 29 detections; mirrored sync/async code shifts shares by a few points). "Enum is a small minority" held under every variant tried.

---

## 2026-12-23 — Run 10: seeded changes to code, to measure the two silent errors

**Change under test:** none (the tool as it stands after Run 8). Measures what Runs 3 to 7 could not: links the tool fails to report, and false arrows it lets pass. Baseline: none.

**Bar (written 2026-12-23, before any of it is run):**
- Start from a development repo whose diagram conforms (itsdangerous, corrected diagram). Work on a copy of the code; the fetched original is not changed.
- Added links: at least 8 changes to the code, each adding a real dependency between two drawn classes in a different way (for example: a new annotation, a constructor call, a call on an untyped parameter, an import under another name, a string-based lookup, a link through a helper function). Each change is written down before the tool is run on it. Expected result per change: the missing link is reported, or, where the code gives no static evidence, the class shows up under "unknown" or "cannot confirm". A change that passes with no trace is a silent miss.
- Removed links: at least 6 changes, each removing the code behind one drawn arrow so the arrow becomes false. Expected: the arrow is reported "not found" or "cannot confirm". An arrow still reported as confirmed is a false claim passing.
- Reported: per change, the outcome; totals of caught, surfaced as unknown or cannot confirm, and silent. No target is set. Any silent result is recorded as a failure with its cause, and nothing in `src/` or `lean/` is changed before the results are recorded.

**Settings:** as Run 8.

**Results (2026-12-23; background agent, tool at commit f0ff4f0 unchanged; plan with expected outcomes written before the runs, except one removal added after the first batch):**
- Baseline: itsdangerous diagram conforms, 30 arrows confirmed.
- Added links, 12: reported 6 (parameter annotation, quoted return annotation, constructor call, raise, class attribute default, import under another name). Silent 6, each a failure: call on an un-annotated parameter; `globals()[...]`; `getattr(module, "...")`; use through a module-level helper function; quoted name inside `Callable[[...]]`; module-level type alias. Surfaced as unknown or uncertain: 0. The bar expected the no-static-evidence cases to surface; none did.
- Control (a local variable with a class's name): a false link was claimed, and the diagram failed. Failure. Cause: the extractor has no local scopes.
- Removed links, 14: not found 5 (all inheritance and generic-base cases); cannot confirm 8 (all uses cases; the diagram still conformed each time); still confirmed 1. That one is a false claim passing as checked, the first observed: after `SignatureExpired = BadTimeSignature` inside a method, the arrow to `SignatureExpired` stays confirmed. Same cause as the control. This breaks the hard rule (no false claim labelled checked).
- No removed "uses" arrow was reported as an error, because every class that starts a "uses" arrow in this diagram has at least one unresolved call. In most cases the stated reason (for example a call on a bytes value) could not in fact hide the removed link.
- Summary against the bar: 6 silent misses, 1 false link claimed, 1 false arrow confirmed. All recorded as failures; nothing changed in `src/` or `lean/`.

---

## 2026-12-23 — Run 9: two more held-out repos, tool unchanged after Run 8

**Change under test:** none. Baseline: Run 6 (tinydb: module diagram clean; class diagram 1 true finding, 2 checker errors).

**Bar (written 2026-12-23, before the repos are chosen):**
- Two small Python repos (about 1,000 to 10,000 lines of package code), permissive licence, each pinned to a commit and its licence recorded before use. One of them should publish its own class or state diagram if such a repo can be found; that diagram is then transcribed to Mermaid by hand and the transcription is noted as a caveat.
- For each repo a class diagram and a module diagram are saved before the tool is run on that repo. The drawer is a separate agent that did not write the checker's original code; it may read the package freely.
- One run per diagram. Every "not found" and every reported omission is read against the code and classed as true or a checker error. "Cannot confirm" results are counted and a sample is read.
- Reported per diagram: drawn links, confirmed, not found (true / checker error), cannot confirm, omissions (true / checker error), and checker errors as a share of drawn links.
- No change to `src/` or `lean/` between the end of Run 8 and the recording of these results. No target is set; zero checker errors on class diagrams would be a first.

**Settings:** as Run 8.

**Results (2026-12-23; one run per diagram by a background agent, tool at commit f0ff4f0, `src/` and `lean/` unchanged per git status; findings judged by that agent, not re-read by Claude):**
- Repos: pyparsing 3.0.9 (commit 01969ff3, MIT, 11 modules, 10,451 lines, 104 classes; ships its own class diagram in `docs/`, PlantUML) and tenacity 9.2.1 (commit 4410996d, Apache-2.0, 12 modules, 2,442 lines, 56 classes; no diagram).
- Module diagrams: pyparsing 29 of 29 arrows confirmed, tenacity 32 of 32; no findings, 0 checker errors.
- pyparsing, published diagram (hand transcription, 71 classes, 63 inheritance arrows): 52 confirmed; 8 arrows and 1 class not found, all true (the published diagram names `_PositionToken`, the code has `PositionToken`; one arrow skips an intermediate class); 3 cannot confirm (all real links); 84 omissions (80 are uses, which the published diagram does not draw at all), 82 true, 2 checker errors. Checker errors 2 of 63 drawn arrows.
- pyparsing, first draft (105 classes, 186 arrows): 158 confirmed; 2 arrows and 1 class not found, all 3 checker errors (a class defined inside a function is not extracted; a re-export through `from .core import *` is not followed); 26 cannot confirm (24 real links, 2 over-drawn by the drawer); 46 omissions, 40 true, 6 checker errors (code of a nested class counted for its outer class; arguable). Checker errors 8 of 186.
- tenacity, first draft (56 classes, 94 arrows): 87 confirmed; 1 not found, a checker error (a quoted name inside a subscripted annotation is not read); 6 cannot confirm, all real links whose stated reason is where they hide; 35 omissions, all true (31 are strategy classes naming `RetryCallState`, drawn only on the bases). Checker errors 1 of 94.
- Zero checker errors on a class diagram was not reached. Shares: 2/63, 8/186, 1/94 (Run 6: 2 of 15).
- Seen in passing: `from .exceptions import *` is not followed, so at least 31 real links in pyparsing went unreported (silent misses).
- Caveats: the drawer read the checker's code before drawing, so it is not independent in the sense the bar intended; for pyparsing it used a text scan to help choose what to draw; the transcription made 8 kinds of guess (listed in the file header); the fetch script failed on its final rename for pyparsing and the folder was renamed by hand; omissions where a subclass names its ancestor in an annotation were classed true (21), though the tool treats the same link as optional when it is a body reference.

---

## 2026-12-23 — Run 8: three outcomes for a drawn arrow

**Change under test:** one change. A drawn arrow that has no matching fact is no longer always an error. Outcomes: confirmed (a matching fact exists); not found (no fact, and the element it starts from was read completely); cannot confirm (no fact, but the element it starts from has names or calls the extractor could not resolve, so the link could be hiding there). "Cannot confirm" is listed and labelled unverified, and does not by itself make the diagram fail. Baseline: commit 905f2f6, where every such arrow is an error.

**Bar (written 2026-12-23, before the change):**
- New fixture: an arrow with no fact from a fully read class is "not found" and the diagram does not conform; an arrow with no fact from a class that has an unresolved name or call is "cannot confirm", is listed apart from errors, and the diagram can still conform; an arrow with a fact is confirmed. An invented class is still "not found". Omissions behave as before.
- The split is decided in Lean, not in Python: the Lean definition of conformance and the theorem that the checker matches it are updated, with no `sorry`, depending only on Lean's standard axioms. The state-diagram theorem still holds, with whatever extra condition it now needs stated plainly.
- The report shows the three outcomes and labels "cannot confirm" arrows unverified. No arrow that lacks a matching fact is ever shown as checked.
- Cost, measured and reported, no target: of the false arrows planted in the existing tests (fixtures and the three real repos), how many are still "not found" and how many move to "cannot confirm", by kind of arrow (inheritance, uses, import, transition). None may become "confirmed".
- Every existing test that has to change is listed with the reason. No test is deleted to make the suite pass.

**Settings:** Python 3.12.3, lark 1.3.1, Lean 4.37.1, WSL2; starting point commit 905f2f6.

**Results (2026-12-23; partial. The background job was cut off when the user restarted the machine; what follows is what Claude verified afterwards on the files it left):**
- Lean builds with no `sorry` and no added axiom. `Conforms` now takes the list of uncertain start elements, and `check_clean_iff` still holds for it. All theorems depend only on propext, Classical.choice and Quot.sound (`lean/Axioms.lean` prints this).
- State-diagram theorems still compile, with an extra condition stated: "every run in the diagram is a run in the code" (and so `same_runs`) now holds only when no transition was left as cannot confirm. These two theorems used no axioms before and now use the standard three.
- 134 tests pass (about 150 s); 39 are new (`tests/test_outcomes.py`, fixture `tests/fixtures/outcomes/`). Claude has run them but not yet read each one against the bar.
- Existing tests changed, 3, none deleted: (1) cachetools, a planted false "uses" arrow from FIFOCache is now cannot confirm, not an error; (2) tinydb, "TinyDB inherits Table", the one true finding of Run 6, is now cannot confirm and that diagram now conforms; (3) re-export fixture, a false inheritance arrow from a class with an unresolved base is now cannot confirm (a new assertion keeps the error case for a fully read class).
- **Not done:** the cost table the bar asks for (planted false arrows by kind: still not found / moved to cannot confirm). The script for it was half written. Two moves are already known from the changed tests above, one of them a true finding. No case of a false arrow shown as confirmed was seen in the tests.
- Runs 9 and 10 were not started. The survey of how code holds state was cut off after downloading projects; no numbers yet.

**Results, continued (2026-12-23; cost table, run by Claude with the script the cut-off job left in `.external/_cost.py`; tool at commit f0ff4f0):**
- 26 false arrows and labels from the existing tests (25 planted, plus the one true finding drawn in the tinydb first draft). Still not found: 23. Moved to cannot confirm: 3. Shown as confirmed: 0.
- By kind (not found / cannot confirm): inheritance 7 / 2; uses 6 / 1; import 2 / 0; transition 5 / 0; method label 3 / 0.
- The 3 that moved: re-export fixture, inheritance from a class whose base is an unresolved variable; cachetools, uses from FIFOCache, which has 3 unresolved calls; tinydb, "TinyDB inherits Table" (true finding of Run 6), base is the unresolved variable TableBase.
- Note: the rule is coarse. FIFOCache's unresolved calls (two default-argument functions and a dict method) could not in fact hide a link to `_Link`, yet they make every false "uses" arrow from FIFOCache unverified.
- The 39 new tests cover each bar item by name (class, module and state arrows; the split made in Lean; the report). Claude read the list and ran them; it did not audit each assertion.
- Bar: met on every item, with the cost above. Which arrows count as "planted in the existing tests" was chosen by the cut-off job, not checked independently.

---

## 2026-12-22 — Run 7: follow re-exports; list dynamic bases under "unknown"

**Change under test:** one change, the two faults Run 6 found in name resolution. (1) A name imported from a package whose `__init__` itself imports it from elsewhere is followed to where it is defined. (2) A base class that is a module-level variable, not a class, is listed under "unknown". Baseline: Run 6.

**Bar (written 2026-12-22, before the change):**
- A new purpose-written fixture: a class reached through a package `__init__` re-export is resolved for inheritance, for "uses" by annotation and by reference, and for calls; a base set from a function call appears under "unknown".
- tinydb's unchanged first-draft class diagram then gives exactly one finding, the true one (`TinyDB` inherits `Table`), and "unknown" names `TableBase`. Its module diagram still passes.
- All 88 existing tests pass unedited.
- tinydb is marked development data from this run on.

**Settings:** as Run 6.

**Results (2026-12-22; 95 tests in total, all passing, about 50 s; 7 new):**

| Bar item | Outcome | Met? |
|---|---|---|
| Fixture: re-export resolved; dynamic base unknown | Inheritance, "uses" by annotation and by reference, and three calls all resolve through the package `__init__`; the base set from a function call is listed under "unknown" | Yes |
| tinydb first draft, unchanged | Exactly one finding, the true one (`TinyDB` inherits `Table`); "unknown" names `TableBase`; module diagram still passes, 10 of 10 | Yes |
| 88 existing tests unedited | All pass | Yes |

**Verdict:** bar met on every item, first run.

**Notes:**
- tinydb is development data from here on. No held-out repo remains; the next untuned measurement needs a fourth.
- Faults found on real code so far, all in name resolution by the extractor, none in the Lean comparison: generic bases, uses outside annotations, classes inside classes, a subclass naming its ancestor, re-exports, dynamic bases dropped silently.

---

## 2026-12-22 — Run 6: first held-out repo (tinydb), structure checks, tool unchanged

**Change under test:** none. The tool as it stands at commit b1c981e plus the three fixes of 2026-12-22 (full names, nested-class methods and state, fetch script). Baseline: Run 5's untuned run on cachetools (class diagram 17 checker errors of 17 findings; module diagram correct).

**Bar (written 2026-12-22, before the repo is fetched or read):**
- Repo: tinydb, a tagged release, MIT expected; licence confirmed and commit pinned before use. Marked "held out": run once, no change to `src/` or `lean/` before the results are recorded.
- The extractor finishes without error.
- Claude draws one class diagram and one module diagram from class lines, import lines and lines that name a class, before running the check.
- Each finding is read against its cited line and classed as true (the diagram was wrong) or a checker error. Reported: findings, true findings, checker errors, and checker errors as a share of drawn links (M-3).
- No target is set: this is the first measurement on a repo the tool was not adjusted for. Zero checker errors on both diagrams would be the first clean untuned run; any checker error is recorded as a failure of the tool, with its cause.

**Settings:** as Run 5; lark 1.3.1. Repo: tinydb v4.8.2, github.com/msiemens/tinydb, commit 10644a0e07ad180c5b756aba272ee6b0dbd12df8, MIT; 10 modules, 2,170 lines, 14 classes.

**Results (2026-12-22; one run; no change to `src/` or `lean/` between the bar and this entry):**

| Diagram (first draft) | Drawn | Findings | Judged by hand |
|---|---|---|---|
| Classes | 14 classes, 5 inheritance links, 10 "uses" links | 3, all "in the diagram, not in the code" | **1 true, 2 checker errors.** True: `TinyDB` inheriting `Table`. The base is `with_typehint(Table)`, which returns `object` when the program runs and `Table` only for type checkers, so Claude's arrow was wrong for running code. Checker errors: `TinyDB` uses `JSONStorage`, and `Middleware` uses `Storage`. Both classes are imported through the package's `__init__` (`from . import JSONStorage`, `from tinydb import Storage`), and the extractor does not follow that re-export |
| Modules | 10 modules, 13 imports | 0 | Correct: the 13 imports match the import lines read by eye; 10 of 10 modules drawn |

- Checker errors as a share of drawn links (M-3): classes 2 of 15 (13%); modules 0 of 13.
- The extractor finished without error.
- A second fault, which did not change a verdict: the dynamic base `TableBase` was dropped silently. It should have been listed under "unknown" (the result's "unknown" list was empty). The true finding above was therefore right partly by luck.
- Not measured: missed links. No omission was reported for the class diagram, and nobody has read the whole package to confirm none exists.
- Useful by-product: the coupling metrics report an import cycle between `tinydb` and `tinydb.database` (confirmed: `__init__` imports `database`, and `database` has `from . import JSONStorage`).
- Checkability summary: 64% of parameters annotated, 49% of call sites resolved, no state fields.

**Verdict:** first clean untuned run for module diagrams (second in a row with no findings to judge wrong). Class diagrams: not clean, 2 checker errors from one cause, down from 17 on cachetools and 5 on itsdangerous. One real mistake in Claude's drawing was caught.

**Notes:**
- Claude knew how the tool treats a subclass naming its parent when choosing whether to draw `Query ..> QueryInstance`; that choice may have been biased toward what the tool accepts.
- One drawer, one judge, as before.
- If the two faults are fixed against this repo, tinydb stops being held out and becomes development data.

---

## 2026-12-22 — Run 5: second real repo, checked with no changes to the tool

**Change under test:** none. The structure check as it stands after Run 3 and Run 4, on a repo it has never been run on. Baseline: Run 3's first run on itsdangerous (5 findings, all checker errors).

**Bar (written 2026-12-22, before the repo is fetched):**
- Repo: cachetools, a tagged release, licence recorded and commit pinned before use.
- The extractor finishes without error.
- Claude draws a class diagram and a module diagram from reading class lines, imports and signatures, before running the check.
- The check is run once, with no change to any Spec Tracer code. Every finding is read against the cited line and classed as a true finding (the diagram was wrong) or a checker error. Both counts are recorded as they come. The checker-error count is the result; no target is set, since this is the first measurement that is not tuned.
- Nothing in `src/` or `lean/` is edited until the results are recorded.

**Settings:** as Run 4. Repo: cachetools 5.5.2, github.com/tkem/cachetools, tag commit c403f9f4185e58090b904c1915345b9ba46d5a08, MIT; 4 modules, 1,073 lines.

**Results (2026-12-22; one run, no Spec Tracer code changed before this was written):**

| Diagram (first draft) | Findings | Judged by hand |
|---|---|---|
| Classes: 13 classes named, 9 inheritance links, 4 "uses" links | 17: 3 classes and 3 "uses" links reported as not in the code; 11 "uses" links reported as missing | **0 true, 17 checker errors**, from two causes. (1) Classes defined inside another class (`_Timer`, `_Link`, `_Item`) are not extracted, so the 3 classes and their 3 links were wrongly called invented. (2) All 11 "missing" links are a subclass naming its own ancestor, as in `Cache.__init__(self, ...)`; the inheritance arrow already shows that dependency |
| Modules: 4 modules, 4 imports | 0 | Correct: the 4 imports were confirmed by reading the import lines; 4 of 4 modules drawn |

- The extractor finished without error. Coverage was reported as "12 of 12 classes", which is wrong: there are 15 with the nested ones.
- Checkability summary: 0% of parameters annotated, 51% of call sites resolved, no state fields.

**Verdict:** on a second real repo with no tuning, the class check gave 17 false alarms out of 17 findings; the module check was right. The class-diagram check is not yet reliable on code it has not been adjusted for. Two real repos, two rounds of extractor faults (four distinct causes so far).

**Notes:**
- The second cause comes from Claude's own Run 3 change (counting references in the body as "uses").
- One drawer, one judge. Claude drew the diagram and judged the findings.
- 2026-12-22, after the results above were recorded: both causes fixed. Classes inside classes are now extracted (named Outer.Inner); a reference from a class to its own ancestor is marked redundant and counts only if the diagram draws it; in `Outer.Inner` the leading `Outer` is no longer read as a use of Outer. The unchanged first-draft class diagram then conforms, 15 of 15 classes. 9 tests added (82 in total, all passing). cachetools is development data from here on; the next untuned measurement needs a third repo.

---

## 2026-12-22 — Run 4: behaviour stage, first version (effect summary, slicing, state-diagram check)

**Change under test:** (a) effect summary per method; (b) detection of state fields and extraction of the transitions the code allows, by following guards; (c) slicing around a state field; (d) a Mermaid state-diagram subset and its check, verdict from Lean; (e) a Lean theorem relating a conforming diagram to the runs the extracted transitions allow. Baseline: none for behaviour.

**Bar (written 2026-12-22, before any of this code exists):**
- (a) On the shop fixture's `Order`, the fields each method reads and writes equal a list written by hand in the test.
- (b) `Order.status` is found as a state field with its enum's members as states and its initial state; the extracted transitions, each with the method that makes it, equal a list written by hand from reading the guards. On a new purpose-written fixture: conditions joined by and/or/not, membership tests and if/elif chains give the hand-listed transitions; a write whose value cannot be read off the code, and a write from outside the class, are both reported under "unknown" and never passed silently.
- (c) The slice for `Order.status` lists exactly the hand-listed lines: each writer's guard and write, and nothing unrelated.
- (d) A correct state diagram passes with no findings. Planted errors are all caught: a transition the code does not allow, an invented state, a real transition labelled with the wrong method, a wrong initial state. A transition removed between two drawn states is reported as an omission with file, line and method. A state left out entirely is not reported, and lowers coverage. Unsupported syntax is rejected with a line number.
- (e) The theorem compiles with no `sorry` and depends only on Lean's standard axioms. The verdict in (d) is computed by the Lean program.

**Settings:** as Run 3.

**Results (2026-12-22; 73 tests in total, all passing, about 60 to 95 s; 21 of them new for this run):**

| Bar item | Outcome | Met? |
|---|---|---|
| (a) Effect summary | `Order`: reads and writes of all four methods equal the hand list. A call `self.m()` is not counted as a field read; `self.items.append()` is listed as a call on a field | Yes |
| (b) State fields and transitions | `Order.status`: 4 states, initial NEW, 5 transitions with methods, equal to the hand list. `Ticket.phase` (new fixture; or, and, not, not in, if/elif/else, private helper): 9 of 9, no extras. `Door.lock`: the unreadable write and the outside write are both under "unknown" | Yes |
| (c) Slice | `Order.status`: exactly the 15 hand-listed lines | Yes |
| (d) State-diagram check | Two correct diagrams pass with no findings. Planted errors caught: disallowed transition (2 cases), invented state, wrong method label, wrong initial state: 5 of 5. Removed transition and removed initial arrow reported as omissions, the first with file, line and method. A state left out is not reported; coverage shows 3 of 4. Unsupported syntax rejected with a line number | Yes |
| (e) Lean | `same_runs` compiles, no `sorry`, depends on no axioms. Verdicts come from the Lean program | Yes |

**Verdict:** bar met on every item. All code behaved as the hand lists said on the first run; nothing was adjusted after seeing results.

**Notes:**
- Finding worth a reviewer's eye, from the fixture: `Order.cancel` refuses only SHIPPED, so the code allows cancelling an order that is already cancelled. The check reports CANCELLED → CANCELLED as an omission if the diagram leaves it out.
- What the theorem says: if a state diagram conforms and draws every state the extracted transitions touch, the diagram and the extracted transitions allow exactly the same runs. It is about the extracted transitions, not the Python code itself; the extraction is unproved Python.
- The state check reuses the Run 2 checker: states stand in for classes, transitions for "uses", the start marker is one more state, and a one-word label is sent as a link from the transition to the method.
- Fixtures only, written by the same author as the analysis. No real repo has been checked for behaviour. The analysis over-approximates: it can list a transition that never happens (a test it does not understand narrows nothing), which would show up as a false omission.
- Not handled: nested states, state held in more than one field, state kept in strings or booleans instead of an Enum, aliases of self.
- The self-check failed once during this run, correctly: adding `behaviour.py` left the module diagram one module short (8 of 9), and `tests/test_self.py` flagged it until the diagram was redrawn.

---

## 2026-12-22 — Run 3: lark parser, module facts, coupling metrics, report, first real repo, self-check

**Change under test:** (a) parser rebuilt on lark; (b) module, import, function and call facts; (c) coupling metrics; (d) Markdown report with coverage and a checkability summary; (e) the structure check run on a real repo not written by Claude; (f) Spec Tracer's own diagrams checked by its own checker. Baseline: Run 2.

**Bar (written 2026-12-22, before any of this code exists):**
- (a) All 20 Run 2 tests pass without being edited. Unsupported input is still rejected with a line number.
- (b) On the shop fixture, the import edges between modules equal a list written by hand from reading the files. Calls that cannot be resolved are counted, not dropped.
- (c) On a small hand-made graph, incoming and outgoing counts, instability, cycles and propagation cost equal values worked out by hand in the test.
- (d) The report for a diagram with planted errors shows the diagram, every finding with file and line, the unknowns, the unchecked labels, a label for the check ("statically checked"), and coverage as "N of M classes drawn".
- (e) Real repo (itsdangerous 2.2.0, BSD-3-Clause, pinned commit): the extractor finishes without error. Claude draws a class diagram from reading the code, before running the check. Every finding is then examined by hand and classed as a true finding or a checker error. This is a baseline measurement, so no target is set for the first-draft findings; the number of checker errors is the figure of interest (M-3). Planted errors on the corrected diagram (at least 4 hallucinations and 2 omissions) must all be caught.
- (f) A module diagram and a class diagram of `src/spectracer`, drawn by Claude, are checked by the tool itself; findings on the first draft are recorded as they come, then fixed.

**Settings:** Python 3.12.3, lark from PyPI, Lean 4.37.1, WSL2.

**Results (2026-12-22; lark 1.3.1 in a project `.venv` made with uv; 52 tests, all passing, about 30 to 55 s):**

| Bar item | Outcome | Met? |
|---|---|---|
| (a) 20 Run 2 tests pass unedited | 18 of 20 passed unedited. Two were edited: one asserted that any `flowchart` is rejected, which module diagrams now deliberately accept (changed to `sequenceDiagram`); one listed the exact "uses" links of the fixture and gained Order → Status after "uses" was widened (see e). Unsupported input is still rejected with a line number | **No**, as written |
| (b) Import edges equal the hand list; unresolved calls counted | 5 of 5 edges, no extras. Calls from `OrderService.checkout` resolve to the three expected methods. Unresolved call sites are listed and counted | Yes |
| (c) Metrics equal hand-worked values | Equal on the 4-node graph (in, out, instability, cycle, propagation cost 0.5) and on a chain | Yes |
| (d) Report contents | Diagram, findings with file and line, unknowns, unchecked labels, "statically checked" label and "6 of 8 classes drawn" all present. First version printed "classe" for "class"; fixed | Yes |
| (e) Real repo | Extractor finished without error on itsdangerous (8 modules, 1,199 lines, 18 classes). See the table below | Baseline taken |
| (f) Self-check | Module diagram (8 modules, 12 imports) and class diagram (4 classes) of `src/spectracer` conformed on the first draft, no findings | Yes |

Real repo, first draft (18 classes, 14 inheritance links, 6 "uses" links drawn by Claude before running the check):

| Stage | Findings | Judged by hand |
|---|---|---|
| First run, extractor as in Run 2 | 5 reported as "in the diagram, not in the code" | **All 5 were checker errors, 0 true.** 4 inheritance links through a generic base (`Serializer[str]`) were not understood; 1 "uses" link made by assigning a class as a default value was invisible because only annotations were read. False alarms: 5 of 20 drawn links (25%) |
| After fixing the extractor | 0 hallucinations, 10 omissions | **All 10 true**: links Claude's draft had missed (8 raise or catch an exception class, 1 constructs a class, 1 casts to one). Each cited line was read and confirmed |
| Corrected diagram | 0 findings, 18 of 18 classes drawn, 0 unknowns | |
| Planted errors on the corrected diagram | 6 hallucinations and 4 omissions | 10 of 10 caught, each naming the exact element |

**Verdict:** bar met on (b), (c), (d), (f) and on the planted errors in (e). Bar missed on (a) as written. The headline for (e): on its first real code the Run 2 checker gave 5 false alarms out of 5 findings, so the 0% false-alarm result of Run 2 did not carry over to real code until the extractor was fixed.

**Notes:**
- Changes made by Claude because of (e), not decided by the user: generic bases are read as inheritance from the class before the brackets; "uses" now also includes references to a class in the body (construct, default value, raise, catch), recorded per link as `via: annotation` or `via: reference`; module-level names that are not classes (type variables, functions) no longer appear under "unknown".
- The fixes were made after seeing these failures on this repo, so the clean result on itsdangerous is not independent evidence. A second real repo, checked without further changes, is needed for that.
- Still one author for diagram, checker and tests. The first-draft diagram is kept as drawn in `tests/fixtures/real/itsdangerous.first-draft.mmd`.
- Checkability figures: itsdangerous 75% of call sites resolved, 100% of parameters annotated; `src/spectracer` 34% of call sites resolved (mostly calls on values whose type is not declared), 0 of 4 classes linked. Spec Tracer's own code is the function-style case its class diagrams explain least; the module diagram carries it.
- Coupling, modules: itsdangerous propagation cost 0.484, no cycles; `src/spectracer` 0.344, no cycles.
- pip is not installed on this machine, so lark could not be installed the usual way; uv was present and was used to make `.venv`. Tests now run with `PYTHONPATH=src .venv/bin/python -m unittest discover -s tests`.
- git clone onto the Windows drive failed, so itsdangerous was fetched as the 2.2.0 release archive into `.external/` (not tracked). The tests that need it are skipped when it is absent.

---

## 2026-12-21 — Run 2: first end-to-end structure check on the shop fixture

**Change under test:** first version of the whole structure path (extractor → Mermaid class-diagram parser → Lean checker → verdict). Baseline: none earlier; Archify's Run 1 outcomes on the same kinds of planted error are the outside reference.

**Bar (written 2026-12-21, before the checker exists; fixture targets set by the user the same day):**
- A hand-written correct diagram of the fixture passes with no findings (M-3 = 0%).
- Every planted false element is reported as a hallucination (M-1 = 100%): invented class, false inheritance arrow, false "uses" arrow, real arrow drawn in the wrong direction.
- Every true link removed between classes the diagram still names is reported as an omission (M-2 = 100%).
- A class left out entirely is not reported (open outside), and its links are not reported either.
- Unresolved names touching a drawn class are surfaced as "unknown", not silently passed.
- The verdict is computed by the Lean program, not by Python.

**Settings:** Python 3.12.3, Lean toolchain as installed below, WSL2; fixture `tests/fixtures/shop` (8 classes).

**Results (2026-12-21; Lean 4.37.1; one fixture; 20 tests, all passing, about 14 s):**

| Bar item | Cases | Outcome |
|---|---|---|
| Correct diagram passes (M-3) | 1 diagram, 5 classes, 4 links | No findings: 0 false alarms |
| Planted hallucinations caught (M-1) | invented class; false inheritance; false "uses"; real "uses" drawn backwards; inheritance drawn backwards | 5 of 5 reported, each naming the exact element |
| Planted omissions caught (M-2) | removed "uses" link; removed inheritance link (both ends still drawn) | 2 of 2 reported, with file and line |
| Class left out entirely | AuditLog and its link removed | Not reported, as intended |
| Unknowns surfaced | drawn class with an unresolvable annotation | Listed under "unknown"; none listed when the class is not drawn |
| Verdict computed by Lean | all of the above | Yes; Python only prepares facts and calls the Lean program |

- Lean proof: `check_clean_iff` (the check reports nothing exactly when the diagram conforms, both directions) compiles with no `sorry`; it depends only on Lean's three standard axioms.
- Strict parser: unsupported arrows, class member blocks and non-class diagrams are rejected with a line number.

**Verdict against the bar:** met on every item.

**Notes:** Small numbers on a single fixture, and Claude wrote the fixture, the correct diagram, the checker and the tests, so a shared misunderstanding would not show up here. What the Lean proof covers is the comparison of two fact lists; it does not cover the extractor, the Mermaid parser, or the binding of diagram names to code classes, which are unproved Python. "Uses" links come from type annotations only. External base classes (such as ABC, Enum) are ignored. Labels on arrows are reported as unchecked. The Mermaid parser is hand-written with regular expressions, not a grammar library as the accepted stack said; no third-party Python packages were installed.

## 2026-12-21 — Run 1: Archify hands-on test (investigation, not an acceptance run)

**Change under test:** none of ours. Archify at commit 35b2230 (cloned 2026-12-21) is run on a small purpose-written Python fixture. Baseline: a correct diagram of the fixture that passes Archify's own validation.

**Questions and bar (written 2026-12-21, before any result; first skim of its help text and SKILL.md showed it has class, lifecycle and code-analysis/drift commands, so earlier notes from the blog post understate it):**
- Q-a Invented box: a node citing a file that does not exist must fail validation. "Yes" = non-zero exit naming that node.
- Q-b Wrong evidence: a node citing a real file but lines unrelated to it. "Checked" = fails; "not checked" = passes.
- Q-c False arrow: an arrow between two real nodes with no such dependency in code. "Checked" = any Archify command fails or flags it without a model involved.
- Q-d Omission: a real class/module left out of the diagram. "Detected" = any command reports it.
- Q-e False state transition in a lifecycle diagram. "Checked" = fails or is flagged.
- Q-f Determinism: are the checks above done by local code (readable in its source), with no model call?
- Q-g Drift: can an existing diagram be re-checked against changed code from the command line?

**Settings:** Node v18.19.1, WSL2, Archify zero-dependency CLI run from the clone in the session scratchpad; fixture created in the scratchpad.

**Results (2026-12-21; one run per case, two tiny fixtures: one package with four files, and the same code split into four packages):**

| Q | Planted error | Command | Outcome |
|---|---|---|---|
| Q-a | Class citing a file that does not exist | finalize (class) | Fails: repository-evidence/file-missing |
| Q-a | Class citing a line past the end of a real file | finalize (class) | Fails: repository-evidence/line-out-of-range |
| Q-b | Invented class citing real but unrelated lines | finalize; build from draft | Passes |
| Q-b | Real class citing another class's lines | finalize | Passes |
| Q-b | Invented class with no evidence at all | finalize | Passes |
| Q-b | Invented method on a real class | finalize | Passes |
| Q-c | False dependency arrow between real classes, cited | finalize; build | Passes |
| Q-c | False inheritance arrow | finalize (uncited); build (cited) | Passes |
| Q-c | False arrow between components | code-analysis check --ir (py) | Not flagged; exit 0 |
| Q-c | Real arrow between components left out | code-analysis check --ir (py) | Listed under undeclaredEdges with file:line; exit 0, verdict "none-found" |
| Q-d | Real class left out | finalize | Passes, not reported |
| Q-d | Real component left out | code-analysis check --ir (py) | Listed under unmappedModules; exit 0 |
| Q-e | False state transition (SHIPPED to NEW), cited | finalize (lifecycle) | Passes |

- Q-f: yes. All of the above ran as local Node code with no model involved.
- Q-g: a `code-analysis drift` command exists (base and head commits against one diagram). Not run; its docs say the first version covers JS/TS imports.
- Also seen: `draft class` extracts Python classes, methods and inheritance deterministically (all six classes and the one inheritance link found; "uses" dependencies not extracted).

**Verdict against the bar:** Q-a yes. Q-b not checked. Q-c not checked for class diagrams; at component level omitted arrows are reported but false arrows are not. Q-d not detected for classes; reported (without failing) for components. Q-e not checked. Q-f yes. Q-g exists, untested.

**Notes:** Not tested: the compact-graph route's check that backtick-quoted symbols appear in cited lines, the drift command, larger repos. Component check needs one package per component; with all files in one package it found zero edges. Browser gate skipped (no Chrome), unrelated to evidence. Archify's own docs state a passing build "cannot prove execution or completeness".


