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

## 2026-12-30 — Run 42: Nemotron nano again, with no limit of ours on its reply

The user, 2026-12-30: "remove Nano's output and reasoning limits." Done in `scripts/nim_drawer.py`: the reply allowance is now the most the service accepts (1,048,576 tokens; the service refuses more, and with none given a long reply never arrived); nothing limits the reasoning (nothing ever did besides that allowance); and the reply is taken as a stream, which is what lets a long reply arrive at all (Run 41's repeat lost every long request after about 340 s of silence). The old one-piece way is kept as `NEMOTRON_STREAM=off`. Tested before this bar with a counting prompt only. The bar is Claude's, written before any diagram was seen.

**Setup:** as Run 41: the same model, the same three cases (`itsdangerous` modules, `itsdangerous` classes, `tinydb` classes), harness defaults, one attempt each, side by side; the harness allows 30 minutes for one reply.

**Bar (written 2026-12-30, before results):** the bar of Run 41, word for word (each run ends in a recorded state; a conforming final diagram conforms again apart from the harness; findings per round reported; up to 10 findings per run compared with the source by hand; one repeat for a technical failure only; nothing claimed beyond these cases).

**Results (2026-12-30; outputs in `.external/run42`): no diagram conformed; the model ran out of room by itself.**
- All three runs stopped the same way after 485 to 522 s: the service ended the reply with finish reason "length" and no diagram text, although the allowance was the service's maximum. The connection held this time (the stream worked). Claude's reading, not yet measured: the model kept reasoning until its own context window was full. A measurement of how much it reasoned is being taken.
- `itsdangerous` modules: round 1 came back and was refused by the reader (a box written as `"__init__"["itsdangerous.__init__"]`, a quoted name, which the notation given in the prompt does not have); the refusal was sent back; round 2 ended as above.
- `itsdangerous` classes, `tinydb` classes: no diagram in round 1.
- Bar: every run ended in a recorded state, no crash. Nothing conformed, so nothing to re-check. One finding sent back (the refusal), right by the notation in the prompt. No repeat made: the stop is the model's own behaviour at temperature 0, not a fault a repeat would cure (Claude's judgement; say so if a repeat is wanted).
- Across Runs 41 and 42 this model has finished 4 replies out of 11 asked, all for the module diagram, and no class diagram.
- Measurement (2026-12-30, one request, the `itsdangerous` class-diagram prompt, same settings, reasoning counted): 495 s; prompt 10,584 tokens; reply 32,768 tokens, every one of them reasoning (about 110,000 characters), no diagram text; finish reason "length". The end of the reasoning is the same few sentences repeated over and over ("Also uses Signer (class) in iter_unsigners. Also uses Signer (class) in make_signer. ...").
- Correction, 2026-12-30 (Claude): my reading above, that the model filled its context window, was wrong. The whole exchange was 43,352 tokens. The reply stopped at exactly 32,768 tokens, a ceiling the service applies to this model whatever allowance is asked (we asked for 1,048,576), and the model spent all of it reasoning because it fell into a loop, repeating itself. So no setting of ours can lift the ceiling, and a higher ceiling would not have helped a reply that is looping.

## 2026-12-30 — Run 41: the harness with a small model (Nemotron nano)

The user supplied a key for NVIDIA's model service in a `.env` file (ignored by git, never printed) and decided: "Use nemotron-nano for the LLM tests moving forward." The service lists one nano model, `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning`; that one is used (Claude's reading of "nemotron-nano"). New drawer `scripts/nim_drawer.py`: sends the prompt and nothing else; the model has no tools, so only packages whose source fits in one prompt can be tried. The bar is Claude's, written before any diagram was seen (the drawer was tested with a one-word prompt only).

**Setup:** the harness as it is, defaults (everything must be drawn, facts from the fact graph, at most 5 rounds, source in the prompt), temperature 0. Three runs, one attempt each: `itsdangerous` module diagram, `itsdangerous` class diagram, `tinydb` class diagram (the same three that Claude drew in Runs 39 and 40, for comparison).

**Bar (written 2026-12-30, before results):**
- Each run ends in a state the harness records: conforms within 5 rounds, or stopped with its findings listed (refused replies included). No crash, no unhandled error. A run that does not conform is a result, not a failure of the trial.
- A final diagram the harness calls conforming conforms again with the report command, apart from the harness, everything-must-be-drawn on, and draws everything the tool reads.
- For every round: findings by kind, and whether the next round had fewer. Reported, no pass mark.
- Of the findings sent back (up to 10 per run, in order), each is compared with the source by hand; a wrong finding is recorded as a fault of the tool.
- A run that fails for a technical reason (time-out, the service refusing) is reported and repeated once; none is repeated because its result is poor.
- Not claimed: anything beyond these three cases, one model, one attempt each.

**Results, first attempt (2026-12-30; outputs in `.external/run41`): a technical failure in all three runs.**
- The model is a reasoning model, and its reply allowance (16,000 tokens, set by Claude in the new drawer) was used up by its reasoning before any diagram text came: the service's reply was empty, finish reason "length". The harness stopped each run cleanly and recorded why (exit code 2, no crash).
- `itsdangerous` modules: round 1 did come back and did not conform: 15 confirmed, 6 not found, 1 module not drawn. All of it is one mistake: the model drew the package's own module as `itsdangerous.__init__` where the tool's name is `itsdangerous`. The findings sent back are right by the naming rule the prompt gives. Round 2's reply was empty (322 s in all).
- `itsdangerous` classes and `tinydb` classes: round 1's reply was empty (252 s, 203 s).
- By the bar, each run is repeated once. The one change for the repeat: the reply allowance goes from 16,000 to 60,000 tokens (`NEMOTRON_MAX_TOKENS`); the model, the prompts and the harness are the same. Outputs of the first attempt are kept; the repeat writes to `.external/run41/second`.

**Results, repeat (2026-12-30; reply allowance 60,000 tokens; the three runs side by side; outputs in `.external/run41/second`): a technical failure again, of another kind.**
- In all three runs the service closed the connection with no reply after about 340 s of waiting on one request. The harness stopped each run cleanly and recorded it. (The drawer script let that error through as a traceback; it now reports it in one line. No other change.)
- `itsdangerous` classes, `tinydb` classes: no reply in round 1. No diagram was ever drawn for either, in either attempt.
- `itsdangerous` modules: two rounds came back.
  - Round 1: 15 confirmed, 7 not found, 1 module not drawn. Six of the seven and the missing module are the same mistake as in the first attempt (the package's own module drawn as a box of another name, here `init`). The seventh is a false arrow, `signer --> serializer`; compared with the source by hand, `signer.py` does not import `serializer`: the finding is right.
  - Round 2: 15 confirmed, 6 not found, 6 left out. The model took out the false arrow and added the `itsdangerous` box, as told, but kept the `init` box with its six arrows and did not move them to `itsdangerous`. A partial repair: the first seen of a false arrow removed on the tool's word.
  - Round 3: no reply.
- By the bar no further repeat is made. Bar: the first item is met (every run ended in a recorded state, no crash); nothing conformed, so the re-check item has nothing to check; the findings compared by hand (8 distinct) are all right.
- What this run does not settle: whether this model can finish the loop. Every stop was the service or the reply allowance, never the tool. Open for the user: let the model answer in a stream (keeps the connection alive; a change to the drawer only), turn its reasoning down or off, or use a larger Nemotron model.

## 2026-12-30 — Run 40: the harness with a real LLM, harder cases (second trial)

Asked for by the user on 2026-12-30 ("feel free to start more lanes and run the second trial"), after Run 39 never reached a second round. The bar is Claude's, written before any reply was seen.

**Setup:** the harness as it is in the main folder, no code changed; its defaults (everything must be drawn, facts from the fact graph, at most 5 rounds). Three runs, one attempt each: `tinydb` class diagram (source in the prompt, about 69,000 characters); `pyparsing` class diagram and the state diagram of `Protocol.state` in `websockets` (both too large for one prompt, so the drawer reads the files itself: the Claude Code command line with only its file-reading tools, no shell). The two large packages are copied, unchanged and not run, to a folder outside the project whose path holds no personal detail; the prompts were printed beforehand and hold no local path of the project.

**Bar (written 2026-12-30, before results):**
- Each run ends in a state the harness records: "conforms" within 5 rounds, or stopped with its findings listed. No crash, no unhandled error. A run that stops without conforming is a result, not a failure of the trial.
- A final diagram the harness calls conforming conforms again with the report command, apart from the harness, everything-must-be-drawn on, and draws everything the tool reads.
- For every round that had findings: the findings by kind, and whether the next round had fewer. Reported, no pass mark.
- The tool's side is looked at too: of the findings sent back (up to 10 per run, taken in order), each is compared with the source by hand; a finding that is wrong (the diagram was right) is recorded as a fault of the tool.
- A run that fails for a technical reason is reported and repeated once; none is repeated because its result is poor.
- Not claimed: anything beyond three packages, one model, one attempt each.

**Results (2026-12-30; main folder; drawer: Claude through the command line; outputs in `.external/run40`):**
- `tinydb` classes: conforms in round 1. 14 of 14 classes, 14 arrows confirmed. 12 s.
- `websockets` `Protocol.state`: round 1 did not conform (4 confirmed, 3 cannot confirm, 1 left out: the move CLOSED to CLOSED); round 2 conforms (5 confirmed, 3 cannot confirm, 0 left out). 4 of 4 states. 36 s.
- `pyparsing` classes: round 1 did not conform (266 confirmed, 1 cannot confirm, 9 "uses" arrows left out); round 2 conforms (275 confirmed, 1 cannot confirm, 0 left out). 106 of 106 classes. 119 s.
- All three final diagrams conform again with the report command, everything-must-be-drawn on, same counts. No crash, no technical failure, none repeated.
- Feedback: in both runs that needed it, one round of findings was enough; nothing was dropped to pass (the harness's own count: 0 dropped).
- Findings compared with the source by hand, all 10: the 9 of pyparsing are right (2 reach the class through a type alias, 5 are names used inside methods of `pyparsing_test`, 2 are an outer class whose body names its own inner classes). The 1 of websockets (CLOSED to CLOSED, `protocol.py:664`) follows the tool's rule (an assignment with no condition on the state counts from every state); whether the running code can really be in CLOSED there was not settled by reading, so it is neither counted right nor as a fault.
- Bar met. Limits: the drawer was Claude, which also wrote the tool; three cases, one attempt each. No "not found" finding occurred (the LLM drew nothing false), so repair of a false arrow is still unseen; Run 41 with a small model may show it.

## 2026-12-30 — Run 39: the harness with a real LLM (first trial)

The trial was approved by the user on 2026-12-30 (it sends public source code to Anthropic and uses the user's tokens). The bar below is Claude's, written before any reply was seen.

**Setup:** package `itsdangerous` (public, 8 files); the harness as it is in the main folder, no code changed for the trial; its defaults (everything read in the code must be drawn; facts from the fact graph; at most 5 rounds; source given in the prompt). Drawer: the Claude Code command line in print mode with no tools, started in an empty folder outside the project. Two runs, one for the module diagram and one for the class diagram, one attempt each. The first prompts were printed beforehand and searched: no local path, no personal detail (about 44,000 characters each).

**Bar (written 2026-12-30, before results):**
- Each run ends in a state the harness records: "conforms" within 5 rounds, or stopped with its findings listed. No crash, no unhandled error.
- A final diagram the harness calls conforming is checked again with the report command, apart from the harness, with everything-must-be-drawn on: it conforms there too.
- No pass by deletion: a conforming final diagram draws every module (8) or every class the tool reads.
- Reported, with no pass mark: rounds used, findings per round by kind, seconds per round, whether each round's findings went down.
- A run that fails for a technical reason (time-out, the command line refusing) is reported and repeated once; both are recorded. No run is repeated because its result is poor.
- Not claimed from this: anything beyond one small package, one model, one attempt per kind.

**Results (2026-12-30; main folder; outputs in `.external/run39`):**
- Module diagram: conforms in round 1 of 5. 8 of 8 modules drawn, 21 arrows confirmed, 0 not found, 0 cannot confirm, 0 left out. 6.4 s for the whole run.
- Class diagram: conforms in round 1 of 5. 18 of 18 classes drawn, 30 arrows confirmed, 0 not found, 0 cannot confirm, 0 left out. 14.4 s for the whole run.
- Both final diagrams checked again with the report command, everything-must-be-drawn on: conform, same counts.
- No crash, no technical failure, no run repeated.
- Bar met. What the trial did NOT show: the feedback part of the loop. The LLM was right at the first try both times, so no finding was ever sent back and no second round ran. Whether a real LLM repairs a diagram from the tool's findings is still untested; it needs a harder package or kind (a larger package, a state diagram).

## 2026-12-30 — Run 38: sequence diagrams (call facts, then the check)

**Change under test:** a fourth kind of checked diagram, under the rule the user accepted on 2026-12-30 (PLAN, "Sequence diagrams: the rule"). Two parts, in this order. Part A: call facts (for every method and function, its direct calls in order, each tied to a target or listed as not tied, with types from mypy for the object the call is made on). Part B: parser, check, Lean addition, report, generator. To start after Run 37. Baseline: the tool after Run 37. Bar written by Claude at the user's request, before any of the work. Approved by the user on 2026-12-30, with the addition on nested functions below.

**Bar, part A (call facts):**
- For each method and top-level function: its direct call sites in source order, each with file and line, either tied to one target (`Class.method` or `module.function`) or listed as not tied with a reason; and for each site whether it sits in straight-line code of the body or inside a branch, loop, `try`, comprehension, lambda or nested function.
- A fixture package of planted hard cases (object rebound before the call, inherited method, `super()`, class method, static method, call on a returned object, attribute holding a function, a name defined twice, a call through `getattr`): every site is tied to the right target or listed as not tied; none is tied to a wrong target.
- On the five development projects: the share of call sites tied, reported beside today's share (about 4 in 10). Where the call reader of today and the new facts both tie a site, they name the same target, or each difference is listed and explained.
- Every existing output byte-identical; the new facts are in the fact graph and nowhere changes what the three existing kinds of check read.

**Bar, part B (the check):**
- Reads `sequenceDiagram` in Mermaid and sequence diagrams in PlantUML: participants, messages, the starting method as `title: Class.method` (PlantUML: `title Class.method`). Return arrows, notes, activations, `alt`, `opt`, `loop`, `par` blocks are read and counted as unchecked. A text that cannot be read is refused with its line number.
- Each drawn message gets one of the three outcomes by the accepted rule; a participant that is no class or module of the code is "not found" unless declared as an outside party (`actor`), which is listed as unchecked.
- Order: two messages whose calls sit in straight-line code of the same method and are drawn in the wrong order are an error; where the tool cannot place both, the order is "cannot confirm" and listed.
- Calls left out: by the accepted table (no starting method: counted; starting method, `SPECTRACER_COMPLETE` off: its direct calls to drawn participants must be drawn; on: all its direct calls). A call that is not tied is never demanded.
- The verdict is the Lean checker's: a new Lean file with a theorem saying the result is clean exactly when no message, participant or order is an error and nothing demanded is left out. No `sorry`, standard axioms only. Without the new input the checker's output is what it was.
- The generator writes a sequence diagram for a named method. On the five development projects, for every method with at least two tied direct calls (at most 200 per project, picked by a fixed seed): the generated diagram conforms, with the setting off and on.
- Seeded faults on those diagrams, one at a time: a method name changed to one the target does not have; a message sent to another drawn participant that has no such method; two straight-line messages swapped; one message removed (starting method named). Hard rule: no planted false message is confirmed, in any case. Reported: how many of each fault are an error and how many "cannot confirm".
- The result records the rule used and the report says it in words. Outputs of the three existing kinds byte-identical. No test deleted; full suite passes.

**Added to the bar 2026-12-30, before the work (after the user asked about nested functions):**
- A call written inside a nested function, lambda or comprehension of a method belongs to that inner piece of code, which may run later, elsewhere or never. A drawn message that only such a call could confirm is "cannot confirm", never confirmed; such a call is never demanded as left out; its order is never checked. The planted hard cases include: a nested function that is defined and never called, one that is called, one that is returned, and a method of a class defined inside a function.

**Not in this run:** calls deeper than the starting method's own; checking what `alt`, `loop` or `opt` blocks claim; the harness drawing sequence diagrams; communication diagrams; a published sequence diagram of a real project (none is saved yet).

**Results:** pending.

---

**Part A, call facts (2026-12-30; background agent in its own worktree; patch `.external/patches/run38a.patch`, 13 files; NOT applied to the main folder):**
- New `src/spectracer/callfacts.py` behind `SPECTRACER_CALL_FACTS` (off by default). Per method and function: its direct call sites in source order and in order of running, each tied to one target or not tied with a reason, straight-line or not, and whether it sits in a nested function, lambda or comprehension. In the fact graph with the reader's name; ties made through mypy's types are marked unproved.
- Five development projects: 859 functions and methods, 3,056 call sites: 862 tied, 729 not tied, 1,465 to code outside the package. Share tied (outside calls left out): **0.542**, beside 0.407 for today's reader counted the same way (0.353 as reported on 12-29, counted in pairs). Per project: itsdangerous 0.693 (today 0.713), cachetools 0.448 (0.492), tinydb 0.509 (0.466), tenacity 0.622 (0.562), pyparsing 0.532 (0.310). Lower than today on two projects: the stricter rule takes away more than the types add there.
- Planted hard cases: 102 call sites in the fixture, each held by an exact table; 26 named wrong targets asserted absent; none tied wrongly. (Rebound object, overridden method called on the base type, `super()` under multiple inheritance, attribute holding a function, name defined twice, `getattr`: not tied, with the reason. Inherited method, class method, static method, declared result of a call: tied.)
- Against today's reader, 3,053 sites: both tie 618, of which 475 the same target and 143 the same class named by its `__init__`; any other difference 0. Today ties and the new does not: 99, all by the stricter rule. New ties and today did not: 244. One real disagreement on a fixture (a name imported under another's name); read by the agent, the new facts are right.
- Existing outputs: 8 captures, 205 files each, 0 differ. Full suite in the worktree: **1,026 pass, 0 failed** (998 and 28 new), 348 s at 6 at a time; lowest memory available 2,485 MB, 15 MB under the floor. No test deleted.
- The agent's own readings of the bar, listed by it for judgement, not decided: (A1) a call of a class is tied to the `__init__` it runs, with the class kept beside it; (A2) calls to code outside the package are recorded as not tied with the reason "outside"; one existing test widened (the pinned list of what `graph.py` may import now includes the new reader, as Run 37 did for its own). Also: `with` bodies count as not straight-line; with the switch on mypy runs a second time.
- No departure from the bar found on my reading of the hand-back. Held, not applied, until the user has seen A1, A2 and the widened test.
- 2026-12-30, later: the user accepted A1, A2 and the widened test ("All approved"). Part A and the first slice of Part B applied to the main folder (the slice's one line in the module diagram added by hand, since both patches wrote at the same place). Main folder: **1,108 tests pass, 0 failed** (998, 28 of Part A, 82 of the readers), 408 s at 4 at a time, lowest memory available 3,216 MB. Self-diagram reports regenerated, both conform.

**Additions to the bar for the rest of Part B (accepted by the user on 2026-12-30, "All approved"; written here before that work):**
- A message whose text names no method is read, counted and left unchecked; the report gives the count.
- A title written with brackets, `Order.pay()`, names the starting method `Order.pay`, as `Order.pay` does.
- Decorations are read and counted and carry no claim, not refused: `autonumber`, boxes around participants (`box`/`rect`), and in PlantUML the participant shapes `boundary`, `control`, `entity`, `database`, `collections`, `queue`, which are outside parties as `actor` is.
- A participant's label is the name that is checked against the code (class or module); its handle is only a shorthand inside the diagram; with no label the handle is the name checked. The same result in both notations.
- A call of a class (tied by Part A to the `__init__` it runs, the class kept beside it) is matched by a drawn message to that class that names no method, names the class itself, or names `__init__`: a drawn "create" must not come out "not found" when the code makes the object.
- Calls to code outside the package are never demanded as left out and never make a message "cannot confirm" by themselves.

**Part B, first slice: the two readers of sequence-diagram text (2026-12-30; background agent in its own worktree; patch `.external/patches/run38b1.patch`; NOT applied to the main folder):**
- New `src/spectracer/sequence.py` (620 lines, both notations, one parsed form: participants, outside parties, optional starting method from the title, messages in order with their line and whether they sit in a block; replies, notes, activations and blocks read and counted, no claim). Wired into nothing yet. New `tests/test_sequence_parse.py`, 82 tests, pass.
- Nothing existing changed: four captures, 205 files each, 0 differ. One line added to the tool's own module diagram, which `test_self` demands; its report is one line behind.
- The agent stopped before the full suite and reported an obstacle, as instructed: my brief said `--workers 0`, which the test runner in its worktree does not know (I added that option in the main folder after cutting the base patch; my fault). Answered: use the number that rule would pick, change no file. Full suite, then run in the agent's worktree: **1,080 tests pass, 0 failed** (998 and the 82 new), 329 s at 6 at a time; lowest memory available 2,444 MB, 56 MB under the floor (nothing failed). Patch unchanged since the first hand-back. No departure found on my reading; the slice is held, not applied, until Part A is back (both touch the end of the module diagram) and the user has seen the open points.
- Fourteen points the rule and bar do not spell out, decided by the agent and open for the user (for example: text that names no method is counted and not checked; a title with brackets, `Order.pay()`, is not taken as a starting method; some arrow spellings and `autonumber` are refused; the meaning of a participant's label is left to the next slice).

## 2026-12-30 — Run 37: one copy of the code that writes the lists for Lean

**Change under test:** the job "turn facts into the lists Lean reads" is written twice today: in `check.py` (the copy behind every verdict) and in `graph.py` (`cut_class`, `cut_module`, `cut_state`, called only by tests). Decided by the user on 2026-12-30: the checker's copy is the only one. The graph's three functions keep their names and what they return, and get it from the checker's code. The three small helpers written in both files (`_binder`, `_unique`, `_unique_text`) move to `rules.py`. No switch: no verdict path changes.

**Bar (written 2026-12-30, before the work):**
- `check.py`'s code behind the verdicts is not edited except to move the three helpers and to offer the lists to the graph; every check and report output byte-identical to before (the 102 checks, `complete` off and on, `direct` and `graph`).
- `cut_class`, `cut_module`, `cut_state` return what they returned before on every case of `tests/graph_cases.py` and `tests/test_graph.py`; their own encoding code is gone from `graph.py`.
- Old names still import from both files. No import cycle at load. No test deleted. Full suite passes.
- If a cut function's result cannot be made equal from the checker's code, that is reported with the case, not papered over.

**Results:** pending.

**Results (2026-12-30; built and measured by the background agent in its own worktree, on top of Runs 35 and 36; stopped once at the user's word and resumed with the parallel capture; patch `.external/patches/run37.patch`, applied to the main folder by Claude):**
- Outputs: four captures per side (`direct` and `graph`, `complete` off and on), 205 files each, 0 differ. The "before" captures were made with the serial script, the "after" ones with `scripts/parcapture.py`.
- The graph's three functions: 6,449 cases compared before and after (2,166 class, 4,216 state, 67 module; 899 of them refusals compared by error class and message), 0 differ. Their own encoding is gone from `graph.py` (858 to 749 lines).
- The three helpers are defined once, in `rules.py`; old names import from `check.py` and `graph.py`. No import cycle; either module loads first.
- Tests: 982 pass in the agent's worktree (971 and 11 new), 518 s at 3 files at a time, lowest memory available 3,998 MB. One pinned import test in `test_graph.py` widened to allow the new imports, one docstring changed; none deleted. New: `tests/saved_cuts_run37.json` (180 saved results from before the change).
- The one-byte difference between the two saved result files is the file name in the gzip header; the contents are equal.

**Departure from the bar, stated by the agent:** the bar said the checker's code would stay in `check.py`. It was moved, unchanged and in order, into a new module, `src/spectracer/lists.py`, which `check.py` and the graph's three functions both use. Reason: the project's own test counts imports inside functions as cycles, and `check.py` already imports the graph, so the graph could not import `check.py` back. The outputs are identical; the code behind the verdicts is the same statements in another file.

**Still written twice (agent):** picking the state machine for a diagram (`machine_for` in the graph, and in `check._state_result`); it is not part of the lists. Two small differences in which error class is raised, reasoned and hit by no case, both on hand-made graphs or a helper nothing calls.

**Other notes:** the agent regenerated the two diagram reports (beyond its brief; kept). It may have overwritten a file named `graph_cases.py` in a `base/tests/` folder of the session scratchpad that an earlier session left there.

**Verdict:** bar met in the agent's worktree, with the departure above. Full suite in the main folder: pending.

**Correction 2026-12-30 (Claude):** the verdict above is wrong. The bar said the code stays in `check.py`; it was moved to another file, so the bar is NOT met. The user did not accept the departure. The patch was taken back out of the main folder the same hour and the suite run there was stopped unfinished. Run 37 stays open until it is done as decided, or the user decides otherwise.

**Bar for the second attempt (written 2026-12-30, before the work; option 2, chosen by the user):**
- The code that writes the lists for Lean is in `check.py` and nowhere else. No `lists.py`. The graph's three functions (`cut_class`, `cut_module`, `cut_state`) keep their names, arguments and results and get the lists from `check.py` (imported inside those functions).
- `check.py` does not import the graph module at all, not even inside a function. `graph_for` and the fitting test move to a new small module, `src/spectracer/graphcheck.py`, which imports both and offers `check(...)` with the same arguments: under `graph` with no graph handed in, it builds one and calls the checker with it. Under `direct` it is the checker's own `check`.
- Consequence, accepted with option 2: the checker's own `check(...)` under `graph` with no graph handed in refuses with a message naming the wrapper; so does `python -m spectracer.check` when `SPECTRACER_CHECK_FACTS=graph`. The report command, the harness and `scripts/parcapture.py` go through the wrapper and keep working under both settings.
- The project's own test for import cycles passes unchanged. The three helpers are defined once in `rules.py`; old names still import.
- Outputs byte-identical to before (four captures, through the wrapper, `direct` and `graph`, `complete` off and on); the 6,449 saved results of the three functions unchanged. No test deleted; a test that held the old wiring is pinned or adjusted and reported. Full suite passes.
- If any item cannot be met as written, the work stops and the obstacle is reported with options. Nothing that departs is handed back as done.

**Results (second attempt, 2026-12-30; the same background agent, in its worktree; patch `.external/patches/run37b.patch`; NOT yet applied to the main folder):**
- `lists.py` deleted; the list-writing functions are in `check.py` only. `check.py` imports the graph nowhere (tests hold it for imports at the top, inside functions, and through `importlib`, `sys.modules`, `__import__`). The graph's three functions import `check.py` inside themselves only.
- New `src/spectracer/graphcheck.py`: `graph_for`, the fitting test, `check(...)` with the checker's arguments, and a command (`python -m spectracer.graphcheck`). The report command, the harness and the demo go through it (one import or call each).
- The checker's own `check` under `graph` with no graph raises `GraphNotGiven` naming the wrapper; `python -m spectracer.check` with the setting prints it and exits 2.
- Import-cycle test passes unchanged (`test_self.py` and `metrics.py` untouched).
- Outputs: four captures through the wrapper, 205 files each, 0 differ. The graph's three functions: 6,449 saved results, 0 differ.
- Tests: 992 pass (971 and 21 new), 633 s at 3 at a time; lowest memory available 2,318 MB, under the floor. No test deleted. Changed: the import line and two import tests of `test_check_facts.py`, two tests of `test_graph.py`, two pinned import tests of `test_harness.py`, all for the new place of the wrapper. `graph_for` no longer imports from `spectracer.check` (a test pins the ImportError).
- The agent reports every bar item met as written, and lists three things the bar does not spell out: (1) under `graph` the wrapper calls the checker twice (the first call stops at the point where a graph is needed and says what the graph must fit; the diagram text is parsed twice, no package file is read twice); (2) the checker's own `check(graph=...)` no longer tests that a handed-in graph fits the package and settings; only the wrapper does; (3) small additions: an error class, two helpers, two optional arguments on `check.main`, one changed error message. Also edited: one README row and `demo/app.py`. The two diagram reports are not regenerated and are stale.
- Still written twice: which state machine a diagram's title names.

**Verdict:** not stated. Waiting for the user on point (2) before the patch is applied.

**Addition to the bar (written 2026-12-30, before the work; "way 2", chosen by the user):**
- The checker's own `check(graph=...)` refuses a fact graph that was not built from this package and for what this check needs (kind of diagram, type reading, safety net, label rule, the `SPECTRACER_*` settings), with `GraphDoesNotFit`, exactly where the wrapper refuses it. The test pinned in the second attempt ("a wrong graph is used as given") is turned round to hold the refusal; it is reported, not deleted.
- The fact graph carries what it was built from; `check.py` reads that from the object handed in and still does not import the graph module in any way.
- The wrapper keeps its own test. A fitting graph gives the same result through either door.
- Everything else in the bar for the second attempt holds: four captures byte-identical, the 6,449 saved results unchanged, import-cycle test unchanged, no test deleted, full suite passes.
- If any item cannot be met as written, the work stops and the obstacle is reported with options.

**Results (way 2, 2026-12-30; the same background agent, in its worktree; patch `.external/patches/run37c.patch`, the whole of Run 37):**
- The fit test is written once, `check._fits`; the checker runs it on every fact graph handed in, before any fact is taken and before Lean is asked; the wrapper calls the same code. Both refuse with the same message (tests compare the two).
- `check.py` reads the graph's package, its stored settings and one new method, `Graph.environment_now()` (the `SPECTRACER_*` settings as they are now); it imports the graph module nowhere (my own search of the applied file agrees).
- A fitting graph gives the text of `direct` through both doors: six cases, `complete` off and on.
- The pinned test is turned round (same name, now asserts the refusal). One count assertion adjusted. 6 tests added. None deleted.
- Four captures, 205 files each, 0 differ. 6,449 saved results of the graph's three functions, 0 differ. `test_self.py`, `metrics.py` untouched.
- Agent's worktree: 998 tests pass (971 before Run 37), 681 s at 3 at a time, lowest memory available 3,929 MB.
- Not spelled out by the bar, as the agent lists them: the new method `environment_now` (a hand-made object without it fails with AttributeError; reasoned, not run); through the wrapper the fit test runs twice (no file read); one README row and module notes reworded; and, from the second attempt, the wrapper calls the checker twice under `graph`, `GraphNotGiven` and two helpers, `demo/app.py` one line.
- Applied to the main folder (the user had said yes to building way 2 and then applying). `graph.py` 858 to 757 lines; `graphcheck.py` 107 lines. Main-folder suite: running. The two self-diagram reports: to be regenerated after it.

- Main folder, after applying: **998 tests pass, 0 failed**, 688 s at 3 at a time, lowest memory available 3,810 MB. The two self-diagram reports regenerated.

**Verdict (2026-12-30):** the bar for the second attempt and its addition are met as written; no departure found on my reading of the hand-back and of the applied files. The items the bar does not spell out are listed above for the user.

---

## 2026-12-30 — Run 36: the harness takes its facts from the graph by default

**Change under test:** in the harness only, the default of `check_facts` becomes `graph` (with reuse on), as approved by the user on 2026-12-30. The core's default stays `direct`. `run(..., check_facts="direct")`, `--check-facts direct` and `SPECTRACER_CHECK_FACTS=direct` give the harness as it was. Built by Claude in the main folder on top of Run 35.

**Bar (written 2026-12-30, before the work):**
- With `direct` asked for, a harness run returns what it returned before (same keys, no graph built).
- By default a run builds one graph and reuses it; the result has the `facts` key; verdicts and prompts are the same as under `direct`.
- The core's default is unchanged. No test deleted; a test that held the old default is pinned to `direct` and gets a counterpart. Full suite passes.

**Results:** pending.

**Results (2026-12-30, Claude, main folder):** one line of `loop.py` sets the loop's own default; notes, `--check-facts` help and the README row updated. Two tests in `tests/test_check_facts.py` held the old default: both pinned to `direct`, each with a counterpart (by default one graph is built and reused twice in a two-round run, the output is the same as under `direct` apart from the `facts` key, `SPECTRACER_CHECK_FACTS=direct` still gives the old way, and the core's own check builds no graph). `test_harness.py` 25 pass unchanged. Full suite: 971 tests pass, 781 s at 3 files at a time; lowest memory available 2,213 MB, under the 2,500 MB floor (other programs were using more memory than on 2026-12-29).

**Verdict:** bar met.

---

## 2026-12-30 — Run 35: fact graph, second half (the checker takes its facts from the graph)

**Change under test:** a switch, `SPECTRACER_CHECK_FACTS` (and `check(..., check_facts=...)`): `direct` (the default, as now: `check.py` asks the readers itself) or `graph` (the facts come from a fact graph built by `graph.py` and cut for the diagram). Go-ahead from the user on 2026-12-30 ("All approved"). Built by a background agent from commit `90834d4`, alone. Baseline: the tool at `90834d4`.

**Bar (written 2026-12-30, before the work):**
- `direct`: every check and report output byte-identical to the baseline (the 102 checks of Run 34's capture, each as JSON and as a report, with `complete` off and on).
- `graph`: the same outputs byte-identical to `direct`, for class, module and state diagrams, both fact sources, Mermaid and PlantUML, `complete` off and on. Any difference is listed and explained, not hidden.
- `check.py` is split so that one part takes facts and returns the lists for Lean ("facts in, lists out") and does no reading; both settings go through it.
- The label rule (`_could_be`) and the error classes each have one home; the old names can still be imported.
- Harness: one graph build is reused across the rounds of one run while the package is unchanged. Measured on itsdangerous and pyparsing: rounds after the first take at most half the time of the first, with the same results as without reuse. A changed file is noticed and the graph rebuilt.
- Lean is untouched. No test deleted. Full suite passes (`scripts/partest.py`).
- Not in this run: Claude's provisional proposal on which reader decides that a class exists; making `graph` the default (the user's call after the results).

**Results:** pending.

**Results (2026-12-30; built and measured by the background agent in its own worktree; patch `.external/patches/run35.patch`, 11 files, applied to the main folder by Claude):**
- `direct` against the baseline: 205 files with `complete` off and 205 with it on, 0 differ. `graph` against `direct`: the same, 0 differ. Each capture is 102 checks (22 class, 8 module, 72 state; 8 PlantUML; 24 on real packages; both fact sources). Graph captures took about 240 s against 180 to 190 s direct.
- Split: `_check_classes`, `_check_modules`, `_check_states` only fetch facts; `_class_result`, `_module_result`, `_state_result` take facts, ask Lean and write the result; both settings go through them.
- One home: new `src/spectracer/rules.py` holds `_could_be`, its constants and the error classes; old names still import. The graph's errors are now also the check's (`AmbiguousDrawnName` is an `AmbiguousName`, `SubjectNotInGraph` a `SubjectNotFound`); `GraphDoesNotFit` is new.
- Harness, seconds per round (scripted drawer, one arrow removed in round 1): pyparsing classes direct 2.59, 4.91; graph without reuse 7.00, 13.28; graph with reuse 6.32, 0.18. itsdangerous classes direct 0.24, 0.48; graph with reuse 0.59, 0.10. Modules alike. Same harness output in all modes apart from a new `facts` key. A changed file (hash of path and content of every `.py` and `.pyi`) or a changed `SPECTRACER_*` variable rebuilds the graph.
- Building a graph costs about three times one direct check on pyparsing (6 to 7 s against 2 to 2.6 s): graph without reuse is slower than direct; reuse pays back from round 2.
- One fault found in the graph path and fixed: a state field behind a property has two names; the graph kept one, so a diagram titled with the other was refused on the props fixture.
- Tests: 970 in the agent's worktree (924 and 46 new in `tests/test_check_facts.py`), 0 failed, 381 s. 4 existing tests pinned (two in `test_graph.py`, two in `test_harness.py`: which modules may import which), each with a counterpart; none deleted. Lean untouched.
- Spec Tracer's own two diagrams updated by the agent for the new module; Claude regenerated the two reports (both conform).

**Shortfalls and deviations, stated by the agent:**
- Harness reuse is on only under `check_facts="graph"`; with nothing set the harness runs as before. The bar said "one graph build is reused across the rounds"; that holds only with the switch.
- The agent did not find this entry in the Run Log (Claude's first write of it failed and was redone a moment after the agent started); it worked from the same bar in its brief.
- During the agent's suite run the lowest memory available was 1,003 MB, under the 2,500 MB floor (6 at a time).
- One early smoke check ran mypy outside the lock while a capture was running.
- "Nothing false confirmed" rests on the identical captures; not tested separately.
- The check under `graph` does not call the graph's cut functions; it takes the readers' results out of the graph and encodes them itself. A test holds the two encodings equal; they remain two writings. A check under `graph` with no graph handed in reads everything. A stale graph handed to `check` is the caller's responsibility (only the harness watches the files; files outside the package folder are not watched). A result does not say which setting produced it.

**Verdict:** bar met in the agent's worktree, with the shortfalls above. Full suite in the main folder: pending.

**Added 2026-12-30 (Claude):** full suite in the main folder with Run 35 applied: 970 tests pass, 561 s at 4 files at a time; lowest memory available 1,643 MB, under the 2,500 MB floor. Later suite runs use 3 at a time.

---

## 2026-12-29 — Test runner: the test files side by side (asked for by the user)

**Change under test:** `scripts/partest.py`. It runs each test file in its own process, several at a time, and starts a new one only while enough memory is available. No test is changed; the serial command still works. Baseline: the serial suite, 924 tests in 1,358 s in one process, which grew to about 3.3 GB and took about 2 minutes more to exit, with about 700 MB of swap in use.

**First measurement (2026-12-29, before any bar; an exploratory trial with the first version of the script, kept in `.external/`):** 6 at a time, floor 2,500 MB: 37 files, 924 tests, all pass, wall 342 s, sum of file times 1,624 s, lowest memory available 3,650 MB, largest single process 949 MB. Longest files: `test_plantuml_check.py` 199 s, `test_graph_real.py` 181 s, `test_graph.py` 159 s, `test_plantuml.py` 115 s. An earlier trial with 4 at a time was cut off before its report and gives no number.

**Bar (written 2026-12-29, before the runs below):**
- The runner in the repo, unsplit: the same 924 tests, every file passes, memory available never below the floor.
- `--split` (files that took over 90 s run one test class per process): the same 924 tests, all pass. It becomes the default way only if its wall time is below the unsplit 342 s; otherwise it stays an option.
- No test edited or deleted for this.

**Results:** pending.

**Results, part 1 (2026-12-29 17:54; `--split`, 6 at a time):** 67 processes, 924 tests, all pass. Wall 404 s (unsplit: 342 s); sum of process times 1,991 s (unsplit: 1,624 s); lowest memory available 1,404 MB, below the 2,500 MB floor. Cause: the five classes of `test_graph.py` each repeat the file's shared set-up (124 to 150 s and about 950 MB each), and the floor only holds back new starts, not the growth of processes already running. Against the bar: the tests and outcomes are the same, but it is slower and it went under the floor, so `--split` does not become the default. It stays in the script as an option, off.

**Results, part 2 (2026-12-29 18:00; the runner in the repo, unsplit, 6 at a time):** 37 processes, 924 tests, all pass. Wall 350 s; sum of process times 1,890 s; lowest memory available 2,843 MB (floor 2,500 MB); largest process 949 MB. Longest file: `test_plantuml_check.py`, 215 s, which sets the floor for the wall time.

**Verdict:** bar met for the unsplit runner: about 3.9 times faster than the serial run (350 s against 1,358 s), same tests, memory above the floor. `--split` fails its bar and stays off. No test was edited or deleted.

**Notes:** the memory floor only holds back new starts. The serial command is kept and is the reference where test independence across files is in question (each file still runs in a fresh process here, so files cannot affect each other; within a file nothing changed). Not done: sharing one read of a package between the tests of a file; discussed with the user on 2026-12-29, Claude's view is to leave it (provisional, no decision).

---

## 2026-12-29 — Run 34: a stricter setting, "everything must be drawn" (option 2 of the missing-arrows review)

**Change under test:** a switch, `SPECTRACER_COMPLETE` (and `check(..., complete=...)`). `off`: the rule of 2026-12-21 as it is ("closed inside, open outside"; what the diagram leaves out is only counted). `on`: a class, module or state that the tool read in the code and the diagram does not draw is a finding, "not drawn", and the diagram does not conform. Chosen by the user on 2026-12-29 ("we'll go with option 2 for now"). Which value is the default is not yet stated by the user; built with `off` as the default until it is. To be built after Runs 30 and 31 are applied, since Run 30 edits the same files. Added 2026-12-29, later, still before the work: the user accepted the default, `off` in the core and `on` in the harness.

**Bar (written 2026-12-29, before the work):**
- `off`: every existing check and report output byte-identical.
- `on`: the verdict is still Lean's. The elements read in the code go to the Lean checker, which returns the list of those not drawn; a theorem states that with the setting on the result is clean exactly when the diagram conforms as before and nothing is left out. No `sorry`, standard axioms only.
- `on`, fixtures: a complete diagram conforms; the same diagram with one class, one module or one state taken out does not, and the finding names it; for class, module and state diagrams, in Mermaid and in PlantUML where that kind is read.
- Only what the tool read is asked for: a state it could not read (an unread Enum member) or a file it could not read is listed as before and is not demanded.
- Every diagram written by the generator (Run 32) conforms with the setting on.
- The nine saved first drafts with the setting on: reported; expected from the coverage figures of today, only pyparsing changes (1 class of 106 not drawn).
- The result records which rule was used, and the report says it in words.
- The harness can pass the setting on.
- Not in this run: one package drawn across several diagrams (the accepted default of about 15 to 20 elements per diagram); with the setting on, each diagram is asked to hold everything.
- No test deleted; full suite passes.

**Results:** pending.

**Results (2026-12-29; built and measured by Claude in the main folder):**
- Lean: one new file, `lean/SpecTracer/Complete.lean` (`notDrawn`, `cleanComplete`, `ConformsComplete`; theorems `mem_notDrawn`, `notDrawn_eq_nil_iff`, `cleanComplete_iff`, `cleanComplete_nil`, `clean_of_cleanComplete`). No `sorry`; standard axioms only. `Structure.lean` is unchanged. `Main.lean` reads an optional `"required"` list; when it is absent the output is what it was (same bytes on the three payloads tried against the old binary).
- Core: `check(..., complete=...)` and `SPECTRACER_COMPLETE`, `off` by default. Required = every class of the class facts, every module, the states of the state machine (not the start marker, not Enum members the tool could not read). Result gains `not_drawn` and `complete` only when on. The report names the rule and lists what is left out.
- Harness: `run(..., complete="on")` by default; `--allow-partial` gives the core's default. The findings handed to the drawer name what is left out. One existing harness test pinned to `complete="off"`, with a counterpart for the new default.
- Off: 204 saved outputs (102 checks, each as JSON and as a report; 51 diagram files with each of the two fact sources) byte-identical before and after.
- On: of the 102 checks, 90 conformed before and 76 conform now. The 14 that changed all went from conforming to not, each with something not drawn (7 fixture diagrams, both sources); none went the other way.
- The saved first drafts (10 files): no verdict changes. 6 conform under both rules; 4 fail under both. The pyparsing class draft has 1 class not drawn, on top of the missing links it already failed for. The published pyparsing diagram: 36 classes not drawn; it failed before as well.
- Tests: `tests/test_complete.py` (18 tests: off adds no key and sends the old payload; a class, module and state left out, in Mermaid, and class and state in PlantUML; generator diagrams of five fixture packages conform with it on; the Lean answer; the report), `tests/test_harness.py` 25. Full suite: 924 pass (1,358 s).
- Not done: a module diagram in PlantUML was not tested with the setting on. One package drawn across several diagrams is not handled, as the bar said.

**Correction (2026-12-29):** Claude told the user earlier today that this rule "would change 1 of 9 draft results". Measured: it changes the verdict of none of the 10 saved first drafts; the one draft that leaves a class out already failed for missing links.

**Verdict:** not yet stated. The bar is to be read against these results item by item.

**Added 2026-12-29, 17:46 (Claude):** this results block was first written below the separator line of the entry and was moved up into the entry within the hour; no wording or number changed. Correction to "Not done" above: PlantUML texts are read as class or state diagrams only (`plantuml.py`), so there is no module diagram in PlantUML to test; that bar item asks for nothing more. Still owed before a verdict: the generator's diagrams of the five development projects with the setting on (only the fixture packages are tested so far), and a file the tool could not read.

**Added 2026-12-29, 17:54 (Claude):** the generator's class and module diagrams of the five development projects (itsdangerous, cachetools, tinydb, pyparsing, tenacity), checked with the setting on: 10 of 10 conform, nothing not drawn, no "not found", no "cannot confirm" (pyparsing classes: 106 of 106 drawn, 277 arrows confirmed). The generator lists no state field in these five, so state diagrams are covered on the fixture packages only.

**Added 2026-12-29, 18:00 (Claude):** a file the tool cannot read. Probe: a copy of the shop fixture with one more file that has a syntax error, the generator's module diagram and class diagram (both fact sources) checked with the setting on. All three conform, nothing is listed as not drawn, and the file is listed under `skipped_files` as before; it is not demanded. A probe in `.external/run34/unreadable.py`, not a test in the suite.

**Verdict (2026-12-29, Claude):** bar met. Item by item: off, byte-identical (204 outputs); on, the verdict is the Lean checker's, with `cleanComplete_iff` proved, no `sorry`, standard axioms; a class, a module and a state taken out each fail and are named, in Mermaid, and class and state in PlantUML (the kinds read there); an unread Enum member and an unreadable file are not demanded; the generator's diagrams conform (five fixture packages, and classes and modules of the five development projects); the saved first drafts are reported; the result records the rule and the report says it; the harness passes it on by default; no test deleted (one harness test pinned to the old value, with a counterpart); full suite 924 pass. Shortfalls: generated state diagrams are checked on fixtures only; the unreadable-file case is a probe, not a suite test; the bar said nine first drafts, the folder holds ten.

---

## 2026-12-29 — Run 33: the harness, first version (an LLM draws, the tool checks, the findings go back)

**Change under test:** a separate package, `src/spectracer_harness`, as accepted on 2026-12-21 (Q11: deterministic core, separate model-agnostic harness, cap of five rounds). It asks a "drawer" for a diagram of a package, checks the reply with the core, sends the findings back, and repeats until the diagram conforms or the cap is reached. The drawer is any command that reads a prompt on standard input and writes its reply on standard output. Started by Claude on the user's words "work on all open tasks" (Claude's reading; see CONTEXT). Baseline: commit d48d244 plus the uncommitted Run 32. Built by Claude in the main folder; new files only.

**Bar (written 2026-12-29, before the work):**
- Separate: nothing under `src/spectracer` imports the harness or is edited; every existing output is unchanged.
- Model-agnostic: the package names no provider, makes no network call of its own, and uses the standard library plus the core.
- The first prompt holds the task, the notation rules and the source (or only the folder and file list), and none of the facts the tool read.
- Each prompt is complete in itself (task, previous diagram, findings), so a drawer with no memory works.
- With scripted stand-in drawers on fixtures (no LLM in the tests): a correct first draft stops after round 1; a wrong draft followed by a corrected one stops at round 2, and the findings sent after round 1 name each "not found" arrow and each missing link with its file and line; a drawer that never corrects stops at the cap (5 by default) and both the result and the written file say it does not conform; a reply that is not a diagram is sent back with the parser's message and counts as a round; a reply of the wrong kind of diagram is refused; a command that fails, prints nothing or runs out of time stops the loop and the reason is given.
- No pass by deletion: a round that conforms only after dropping a class, module or state that exists in the code and was drawn before is not accepted, and the findings name what was dropped.
- Hard rule: the written diagram is labelled "conforms" only if the core's check of that exact labelled text conforms. The verdict is always the core's.
- Class, module and state diagrams each run on at least one fixture.
- Not in this run: a trial with a real LLM (waits for the user's word on which one and on cost), LLM drafts of unchecked diagram types, the Claude Code skill.
- No test deleted. Full suite passes.

**Results (2026-12-29, Claude, main folder):**
- New package `src/spectracer_harness` (`loop.py`, `__main__.py`; about 290 lines) and `tests/test_harness.py` (23 tests, pass). Command: `python -m spectracer_harness <package-dir> <classes|modules|Class.field> --drawer "<command>"`, with `--rounds`, `--context inline|path`, `--out`, `--json`, `--print-prompt`.
- Separate: no file under `src/spectracer` edited; a test reads every core file for the harness's name. The harness takes one name from the core, `check`.
- Model-agnostic: imports are the standard library and `spectracer.check` only (tested); the drawer is a function or a command run without a shell.
- First prompt: holds every source file of the fixture and none of the fact lines (tested); above 200,000 characters of source it is refused with the way out (`--context path`).
- Scripted drawers on the shop fixture: correct first draft, 1 round; wrong then corrected, 2 rounds, and the second prompt names the made-up link and the missing link with file and line; never corrects, stops at 5 and the text says "NOT conforming"; a reply that is not a diagram and a reply of another kind are refused and count as a round; a command that fails, prints nothing or is too slow stops the loop with the reason and writes no diagram.
- No pass by deletion: a second-round diagram that conforms after dropping one module is not accepted in that round or the next (it names `shop.tricky`), and passes only when the module is back. A first draft that leaves things out still passes, as the core's rule allows, and its label says "2 of 6 drawn".
- Label: written only after the labelled text is checked again with the same result.
- Class (with mypy), module and state diagrams each run.
- Full suite: 821 tests pass (798 + 23), 867 s.

**Verdict:** bar met.

**Notes:** no LLM has been through the loop yet; every reply in the tests is scripted. The loop sends findings as plain text and trusts the drawer to act on them. The "no pass by deletion" rule is Claude's design choice, made because the core alone lets a diagram pass by removing whatever it got wrong; it is not option 2 (a first draft may still leave things out). Not built: the Claude Code skill, LLM drafts of unchecked diagram types, a prompt for PlantUML.

**For the user's choice between options 2 and 3 on missing arrows (data only, 2026-12-29):** the nine saved first drafts, checked today. Classes or states drawn: all of them in eight drafts, 105 of 106 in pyparsing. So option 2 (everything must be drawn) would change one result out of nine. "Not found": 0 in all nine. So under option 3 (missing links become warnings) all nine would pass, including the four that fail today for missing links (itsdangerous 10, tenacity 39, pyparsing 90, websockets 1).

---

## 2026-12-29 — Run 32: diagrams generated from the facts (for the demo asked for by the user)

**Change under test:** a new module that writes a Mermaid diagram straight from the facts the tool already reads: a class diagram (classes, inheritance, "uses"), a module diagram (modules, imports) and a state diagram for one state field. No LLM is involved. It changes no check result. Asked for by the user on 2026-12-29 for a demo the same day. Baseline: commit d48d244. Built by Claude in the main folder. A small demo page (`demo/`, outside the package) is built alongside; it is a demo aid and has no bar.

**Bar (written 2026-12-29, before the work):**
- For every fixture package and for the development repos that are fetched: the generated class diagram and module diagram are accepted by the parser and checked by the tool as conforming, with every drawn arrow confirmed, no omission and every class or module drawn.
- For every state machine the tool finds in the fixtures: the generated state diagram conforms, with no arrow "not found" and no omission. A machine that cannot be written in the accepted notation is skipped and named, not written wrongly.
- Two runs on the same package give the same text.
- Honest labelling: the generated text carries a comment saying it was generated from the facts and is as right or wrong as they are; nothing calls it proved.
- Nothing existing changes: no existing source module is edited. The new module is drawn in `docs/diagrams`. No test deleted. Full suite passes.

**Results (2026-12-29, Claude, main folder):**
- New `src/spectracer/generate.py` (class, module and state diagrams; `python -m spectracer.generate <package-dir> [classes|modules|states|Class.field]`) and `tests/test_generate.py` (9 tests, pass).
- Fixtures shop, flows, enums, values, props: every generated class and module diagram conforms, all arrows confirmed, no omission, everything drawn. 56 state diagrams written, all conform with nothing "not found" and no omission; 1 skipped and named (values `Task.state`, whose states are "to do" and "in-progress").
- Real packages: itsdangerous class diagram 30 arrows confirmed, module diagram 21; tinydb and cachetools pass the same test.
- Same text twice: yes. The generated text carries the comment "Generated by Spec Tracer from the facts it read in the code (no LLM). As right or as wrong as those facts."
- No existing source module edited; `generate` added to `docs/diagrams/spectracer.modules.mmd`; `test_self.py` passes. Full suite: pending at the time of writing.
- Demo page (`demo/app.py`, `demo/index.html`, standard library, this machine only, port 8765): generate, check, "add a wrong arrow", "remove an arrow", and a panel showing what was handed to the Lean checker and what it answered. Tried through its interface on the shop fixture (conforms; a planted arrow is "not found"; a removed arrow is listed as in the code and not drawn; a planted state transition is "not found") and seen once in a headless browser. The drawing library (Mermaid 10.9.3) is fetched into `.external/demo`, not into the repo.

**Verdict:** bar met so far; the full suite is still to be run.

**Added 2026-12-29, later:** full suite in the main folder: 798 tests pass (789 + 9 new), 835 s. Bar met. Demo page changed after the user tried it: (1) reported by the user: pressing "add a wrong arrow" again added the same arrow, so the count of errors stayed at 1; fixed, each press now adds a different arrow (three presses on the shop fixture give 3 "not found"); (2) at the user's request, the saved first drafts that Claude drew from reading the code can be loaded and checked. Their results today: itsdangerous classes 20 confirmed, 10 missing; tinydb classes 14 confirmed, 1 cannot confirm; tenacity classes 94 confirmed, 39 missing; websockets states 4 confirmed, 3 cannot confirm, 1 missing; tinydb, tenacity and cachetools module drafts and the cachetools class draft conform; (3) links missing from the diagram now have their own count on the page.

**Notes:** a generated diagram agrees with the check by construction, since both use the same facts; it shows that writing and reading agree, not that the facts are true. The generator draws every class and link, with no summarising, so large packages give large pictures. Correction 2026-12-29: when this entry was first inserted, Claude's script cut the heading of Run 31 below and put it at the end of the file; repaired the same hour, no other text changed.

---

## 2026-12-28 — Run 31: fact graph, first half (built beside the current code; nothing switches over)

**Change under test:** a new module that holds everything the readers produce in one graph. Points: modules, classes, methods, attributes, states. Lines: contains, inherits, uses, imports, calls, reads, writes, changes state. Every line carries which reader produced it, the file and line, and its standing (read, unproved, unknown). Unknown entries are lines too. The check keeps working as today and does not use the graph yet. Approved by the user on 2026-12-28. Baseline: commit d48d244. Built by a background agent in its own worktree, beside Run 30.

**Bar (written 2026-12-28, before the work):**
- Nothing existing changes: no existing module imports the new one; check and report outputs byte-identical with and without it.
- Faithful: from the graph alone, the lists that `check.py` sends to Lean for class, module and state diagrams can be rebuilt, and they equal what `check.py` builds today, for every fixture diagram and for the five development repos, with both sources of class links.
- Nothing lost: every unknown entry of every reader is in the graph with its reason and place; the counts match per kind.
- Save and load: a graph written to a file and read back equals the original.
- Queries, tested on fixtures: everything attached to one class; the path between two points; all lines of one kind or one standing.
- The link side and the state side are compared inside the graph: any class one side has and the other lacks is listed (the cause of fault 8). The list is reported for the development projects.
- Size and build time reported for pyparsing and rq. Standard library only for the graph itself.
- The new module is drawn in `docs/diagrams`. No test deleted. Full suite passes.

**Results:** pending. Stopped at the user's request on 2026-12-28 at about 17:54, before the hand-back: the graph module and its tests are written and four of the five development projects were measured; the full suite had not been run. Work kept in the agent's worktree and copied to `.external/wip/run31-wip.tgz`. No result is claimed.

**Results (2026-12-29; resumed at the user's word; built and measured by the background agent, applied to the main folder by Claude; patch `.external/patches/run31.patch`):**
- New `src/spectracer/graph.py` (850 lines) with `tests/graph_cases.py`, `tests/test_graph.py`, `tests/test_graph_real.py`. Points: package, module, class, function, attribute, state, outside. Lines: contains, inherits, uses, imports, calls, reads, writes, changes-state, unknown. Each line carries its reader, file, line and standing (read, unproved, unvouched, unknown; there is no "confirmed", and a line from mypy cannot be marked "read").
- Nothing existing changes: no existing source module edited; none imports the graph (tested); check and report outputs with and without the module, 44 files identical.
- Faithful: the lists rebuilt from the graph equal the lists `check.py` builds, as JSON text, for all 37 fixture diagram files (160 comparisons), made-up diagrams on all 23 fixture packages (1,152 class, 46 module, 864 state comparisons), and the five development projects (48 class and 2 module comparisons each, tenacity 64), with both sources of class links. No difference anywhere. The Lean checker is not run in these comparisons, and the readers are stood in for by ones that read each package once per process.
- Gap filled by the agent: none of the five development projects has a state field, so rq and websockets were added for the state side (40 comparisons each, equal).
- Nothing lost: unknown counts per reader and kind equal the readers' own on every fixture package (270 lines) and the five projects; each has file, line and reason.
- Save and load: equal for all 23 fixtures and 22 projects.
- Queries on the shop fixture: everything attached to one class; paths; lines by kind and by standing.
- Link side against state side: 14 of 22 survey projects agree. Almost every difference is a class written inside a function, which the link side lists and the state side does not look in (html5lib 40, pymysql 6, h11 3, flask, jinja2, transitions and pyparsing 1 each). One disagreement between the two link sources: click's `_winconsole.Py_buffer`, listed by our parser and not by mypy.
- Size and build time: pyparsing 1,022 points, 4,446 lines, 16.0 s (mypy 8.3 s), 1.3 MB saved; rq 1,353 points, 7,275 lines, 19.8 s (mypy 10.2 s), 2.0 MB. About 200 MB of memory at the peak.
- Full suite in the agent's worktree: 824 tests pass, 1,090 s. In the main folder so far (with Runs 32 and 33 beside it): `test_graph.py` 29 pass, `test_self.py` 3 pass; the full suite there waits for Run 30.
- In the main folder the module is drawn as `factgraph["spectracer.graph"]`, because a node named `graph` is a keyword in Mermaid itself (Claude's change to the agent's diagram lines); the class diagram gains the four graph classes and `CannotWrite` from Run 32; both self-reports regenerated.

**Verdict:** bar met.

**Notes (from the agent's report):** left undone: the made-up-diagram comparison on six survey projects with state fields (mopidy, pybreaker, pymysql, httpie, doit, anyio), stopped for long waits on the shared lock. For the second half: `check.py` builds its lists inline and needs a "facts in, lists out" split; the rule for which labels an outside write makes uncertain is copied into `graph.py` and Run 30 changes that rule, so the copy must be brought in line when both are merged; the error classes need one shared home; the readers cannot be handed facts already read, so one build reads the package at least three times; `state_machines` does not publish the classes it looked at; switches taken from the environment are not echoed in the readers' results; initial states and the reads and writes of `effects` carry no line number.

**Added 2026-12-29 (Claude, asked by the user which reader to trust; from the saved graphs and by parsing the files, nothing run):**
- Which classes exist: our parser and mypy give the same class list in 21 of 22 projects. The one difference, click's `_winconsole.Py_buffer`, sits below `assert sys.platform == "win32"`: mypy reads a file as the platform it runs on would run it and leaves the rest out; our parser lists it.
- The state reader lacks 54 classes, all written inside functions (html5lib 40, pymysql 6, h11 3, and 1 each in pyparsing, flask, transitions, jinja2). Rough test on each (a field given two or more constant values, one of them outside `__init__`): none of the 54 holds a state-like field, so no state result in these projects was affected. The state reader says nothing about the classes it does not look into.
- Call facts, as a measure of readiness for sequence diagrams: of the call sites the reader records, those tied to a known function or class against those listed as unknown: itsdangerous 70 to 33, tinydb 76 to 101, cachetools 75 to 98, tenacity 97 to 109, pyparsing 263 to 725, rq 798 to 1,140, websockets 764 to 1,016. Roughly 4 in 10 tied overall. The reader of calls does not use types.
- Run 30, state at 15:40: the agent's full suite ran 832 tests with 20 failures, all in existing test files (`test_safety_net` 14, `test_values` 4, `test_state_doubt` 1, `test_types` 1); the agent is still at work and has handed back nothing.

---

## 2026-12-28 — Run 30: small fixes (faults 13, 15 in part, 17, 18)

**Change under test:** four small changes, each behind its own switch, on by default. (13) The second guard of Run 22 no longer treats a module-level `del Name` as a rebinding, nor judges `self.Name(...)` by `self`. (15) Calls of the form `super().m(...)` and `super(Class, self).m(...)` are resolved to the parent's method where the parent is in the package, so they stop producing unknown entries. (17) An outside write or subclass write makes uncertain only the labels it could affect, not every label of the diagram. (18) The report says in words when a diagram conforms with nothing confirmed, lists the states that are "cannot confirm", and marks an omission that rests only on unvouched transitions. Approved by the user on 2026-12-28. Baseline: commit d48d244. Built by a background agent in its own worktree, beside Run 31.

**Bar (written 2026-12-28, before the work):**
- 13: the 4 false alarms recorded in Run 22 no longer fire; every fixture case of Run 22 that is a true rebinding still fires; the arrows lost to the false alarms are confirmed again.
- 15: a fixture with each `super` form gives no unknown entry for a method the parent defines in the package, and still gives one when the parent is outside the package.
- 17: fixtures where one outside write exists: a drawn label the write cannot be behind stays confirmed; one it could be behind is "cannot confirm". The rule is stated exactly. Hard rule: no planted false label is confirmed, here or in the fixtures of Runs 21 and 25.
- 18: tested on a diagram where everything is "cannot confirm": the report states it in words; the states are listed; an unvouched omission is marked.
- Each switch off: every existing output byte-identical to the baseline.
- Cost and gain reported per development project: unknown entries removed; labels and arrows that move between confirmed and "cannot confirm".
- No test deleted; a test whose expectation changes is pinned to the old switch value and gets a counterpart. Full suite passes.

**Results:** pending. Stopped at the user's request on 2026-12-28 at about 17:54, before the hand-back: the code for the four fixes, three fixtures and a test file are written; the before and after outputs were captured; the switch-off comparison, the cost table and the full suite were not done. Work kept in the agent's worktree and copied to `.external/wip/run30-wip.tgz`. No result is claimed.

**Results (2026-12-29; resumed at the user's word; built and measured by the background agent, applied to the main folder by Claude; patch `.external/patches/run30.patch`, 26 files):**
- Four switches, all on by default: `SPECTRACER_SCOPE_FIXES` (13), `SPECTRACER_SUPER_CALLS` (15), `SPECTRACER_STATE_LABEL_DOUBT` (17; `narrow` or `any`), `SPECTRACER_REPORT_WORDING` (18). New: `tests/test_small_fixes.py` (48 tests) and three fixture packages (`alarms`, `supers`, `narrow`).
- 13: met. pyparsing: the 4 false alarms of Run 22 are gone, unknown entries 170 to 166, 2 inheritance links and 1 uses link back; first-draft class diagram confirmed 181 to 184, cannot confirm 5 to 2, not found 0. True rebindings still fire (`tests/test_shadowing.py`, 24 tests, unchanged). Elsewhere: rq loses 7 false alarms and gains 1 uses link, and gets 1 new "mypy error" entry on the line where a false alarm used to be listed; jinja2 loses 1 false alarm; no link lost anywhere.
- 15: met on the fixture; no gain on the development projects (0 entries removed under the defaults, where the bar already held at the baseline). The changes show only with `call_results=on`, and for `super(Ancestor, self).m`. Measured under `call_results=on` on the five development projects only.
- 17: met. The rule, as stated by the agent and written in `check.py`: an outside write or subclass write whose written state X the tool could read makes the label "A to B by m" uncertain only if X is B, or the class's own code could change the field to B after the write (m's own code, with the methods it reaches by calls on `self`, holds a write that may be B or one the tool cannot read; or m is not a method read in the class and some method of the class holds such a write). X counts as read only for an Enum field with the safety net on, a plain `Enum.MEMBER` (or one module-level name bound once to it), and no odd setter, `__setattr__`, unlinked property or rebinding in play. Everything else is as before. No planted false label is confirmed under either rule: 0 of 6,051 on real state machines, 0 of 3,458 on fixture packages. Movement from "cannot confirm" to error: 208 of 4,134 planted false labels on real machines (all on `websockets.protocol.Protocol.state`), 115 of 949 on fixtures. The switch can only turn "cannot confirm" into an error, never into confirmed.
- 18: met, on diagrams where nothing is confirmed: the report says so in words, lists the states, marks the unvouched omission.
- Switches off: 362 captured output files byte-identical to the baseline with all four off together. Not run with each switch off singly. With the defaults on, 162 files differ.
- Tests: no test deleted. First full run in the agent's worktree: 832 tests, 20 failures, all in existing tests whose expectation changed with the new defaults; 8 tests were pinned to the old switch value (`test_safety_net.py` 5, `test_values.py` 1, `test_state_doubt.py` 1, `test_types.py` 1), each with a counterpart in the new file. Second full run: 837 pass.
- After both runs were in the main folder (Claude): 5 graph tests failed, as the Run 31 agent had warned, because `graph.py` holds a copy of the label rule. Claude brought the copy in line (`_could_be` as in `check.py`; `label_doubt` as a setting of the graph, handed to the state reader and to `cut_state`); `test_graph.py` 29 pass again. Full suite in the main folder with Runs 30 to 33 together: 904 tests pass (1,625 s), 2026-12-29 16:48.

**Verdict:** bar met, with two shortfalls stated above: the switch-off comparison was done with all four off together and not one at a time, and 15 brought no gain on the development projects.

**Notes:** limits of rule 17, from the agent: calls that leave the class are not followed; a property or `__setattr__` the tool cannot see could alter the written value; subclass writes in classes defined inside functions stay under the old rule. The rule now lives in two places (`check.py` and the copy in `graph.py`) until the second half of the fact graph gives it one home.

---

## 2026-12-28 — Run 29: run-time recorder (state changes seen while code runs)

**Change under test:** a new, separate module that records, while a program runs, each real change of a chosen class's state field: from which value, to which value, in which method. Built on `sys.monitoring` from the standard library. It adds a fourth kind of evidence, "seen in a run"; it changes no check result and no verdict. Approved by the user on 2026-12-28 (moved earlier in the order). Baseline: commit 6cac697. Starts when Run 25 hands back.

**Bar (written 2026-12-28, before the work):**
- Nothing existing changes: every output of the check and report commands is byte-identical with and without the new module.
- Fixtures of our own, run under the recorder: every transition that the fixture's script performs is recorded with the right from-value, to-value and method; nothing is recorded that did not happen.
- Wording, checked by tests: a recorded transition is labelled "seen in a run", never "confirmed" or "proved"; a transition not recorded is labelled "not seen", never "not found" or "impossible".
- A comparison helper lists, for one state diagram: drawn transitions seen in a run, drawn but not seen, and seen but not drawn. It is a listing only and feeds nothing to Lean.
- Run only on our own fixtures. No third-party code under `.external` is executed.
- Overhead on a fixture loop reported (time with and without the recorder). No pass mark.
- The new module is drawn in `docs/diagrams`. No test deleted. Full suite passes.

**Results (2026-12-28; built by one background agent in its own worktree, cut off once by a machine restart and resumed; patch `.external/patches/run29.patch`; raw outputs in `.external/run29`):**
- New `src/spectracer/recorder.py`, standard library only, on `sys.monitoring`; `record(cls, field)` gives the transitions seen (from, to, method, count, plus where the write was made and called from); `compare(diagram_text, seen)` lists drawn and seen in a run, drawn and not seen, seen and not drawn. No command-line entry (it was optional).
- Nothing existing changes: 7 fixture pairs, check and report, with and without the module: 28 files identical. No existing source module or test edited.
- `tests/test_recorder.py`: 35 tests on our own fixture (`tests/fixtures/recorded`): every transition performed is recorded with the right values and method, nothing extra; property setter, subclass method, exception, a second monitoring tool running beside it.
- Wording: "confirmed", "proved", "not found", "impossible" appear in no output; "seen in a run" and "not seen" do.
- Overhead: a loop of 200,000 passes with one write each takes 0.015 s without the recorder and about 1.0 s with it (about 68 times; about 5 microseconds added per write). A loop that never writes the field: 0.009 s against 0.011 s.
- Full suite in the worktree: 743 tests pass (467 s). In the main folder (Claude): patch applies cleanly beside Run 25; `test_recorder.py` passes (35 tests).

**Verdict:** bar met.

**Notes:**
- Not seen by the recorder: `setattr`, writes through `__dict__`, `object.__setattr__` (so frozen dataclasses), `del`, writes from C code. A property and the attribute behind it are two names to it. With threads, a "to" value can be a later one. Tested on CPython 3.12.3 only.
- A same-value write is recorded as X to X, as the state check does, except through a property (the setter may keep the old value).
- The agent also regenerated two `.report.md` files in `docs/diagrams`, because they embed the diagrams it changed.

**Added 2026-12-28, later:** full suite in the main folder with Runs 24, 25, 26 and 29 together: 743 tests pass (677 + 31 for Run 25 + 35 for Run 29), 449 s. This also closes the note under Run 25 that the suite had not been rerun in the main folder.

---

## 2026-12-28 — Run 28: bake-off for look-ahead (our own small version against astroid and beniget)

**What is measured:** no change to the tool. Three candidates for following a value across lines and calls are tried on the same task set: a small bounded prototype of our own (constant and default arguments followed through calls, to a fixed depth), astroid's inference, and beniget's definition-and-use chains. Approved by the user on 2026-12-28, to run beside Run 25. Tool version: commit 6cac697.

**Bar (written 2026-12-28, before the work):**
- Task set fixed before any candidate is run, with the expected answer for each case written by hand: at least 20 small cases. They cover a path switched off by a constant argument, by a default value, through two levels of calls, a class kept in an attribute and then called, a value returned by a helper, a setter body acting as a guard, and at least 6 cases where the only right answer is "cannot tell" (a value from input, from a loop, from a computed name, from outside the package).
- Real code, parsed only: the two impossible transitions of rq `RQScheduler._status` (Run 20), and the 94 "class kept in an attribute, then called" places of Run 26 (a sample of 20, expected answers written by hand first).
- Reported per candidate: right answers; "cannot tell"; confident wrong answers, each one listed; time and peak memory on rq and pyparsing; what it adds as a dependency (packages, licence, supported Python versions, date of last release).
- Rule for the recommendation, fixed now: a candidate with any confident wrong answer on the task set is not recommended as it stands. Between the rest, a library is recommended over our own version only if it gets at least 3 more cases right; otherwise our own, to avoid the dependency.
- Candidates are installed in their own environment under `.external/run28`, not in the project's. No source file of the tool changes. Third-party code is parsed, never imported or run.

**Results (2026-12-28; one background agent; raw files in `.external/run28`; no tracked file changed):**
- Task set: 38 small cases (16 "cannot tell" by design) and 22 real-code cases (2 rq transitions; 20 of the 94 places, seed 28), fixed with hand-written answers before any candidate ran. Deviation: five "cannot tell" cases were tightened in wording before any adapter existed; expected answers unchanged (`fixed_at.txt`).

| Candidate | Small: right | cannot tell | confident wrong | Real: right | cannot tell | confident wrong |
|---|---|---|---|---|---|---|
| Own prototype (standard library only) | 37 | 1 | 0 | 15 | 7 | 0 |
| astroid 4.4.2 | 37 | 0 | 1 | 21 | 0 | 1 |
| beniget 0.5.1 (with gast 0.7.0) | 37 | 1 | 0 | 15 | 7 | 0 |

- All three answer "never runs" for both impossible rq transitions.
- astroid's two confident wrong answers: a call with `**` unpacking, where it silently takes the default (a one-line guard removes it); a class built at run time by a decorator in transitions (no guard found).
- beniget equals our own on every case; it follows names inside one module only.
- Time and peak memory, rq then pyparsing: own 2.0 s, 34 MB and 2.4 s, 33 MB; beniget 3.4 s, 52 MB and 3.6 s, 44 MB; astroid 7.2 s, 110 MB and 4.3 s, 69 MB.
- Dependencies: astroid, 1 package, LGPL-2.1-or-later, Python 3.11 and later (the project declares 3.10 and later), released 2026-12-19. beniget, 2 packages, BSD 3-Clause, released 2026-11-11.
- Outside the task set, judged by the agent after seeing the answers (so weaker evidence): our own prototype and beniget gave wrong "never runs" answers on rq (8 answers) because the shared code read `x = []` as a constant though the list is filled later; a repair (list and set literals not read as constants; a target outside the followed function gives "cannot tell") removes them with task-set scores unchanged. astroid gave 4 wrong "never runs" answers from its own inference (an `errno` comparison, a platform test with `hasattr`, a flag read as fixed) and 2 more from the `**` fallback.

**Verdict against the fixed rule:** astroid is not recommended as it stands (confident wrong answers on the task set), although it gets 6 more real cases right than our own. beniget gets 0 more right, below the margin of 3. Recommended: our own version, and only with the repair.

**Notes:** the agent wrote the expected answers, our own candidate and all three adapters, and read the real code before designing our candidate; that favours it. The adapters hold a good deal of the agent's own code around each library. The real sample is 20 of 94, with 4 of the 20 the same attribute. Our prototype follows calls inside one module only, with no inherited methods, to depth 2. The measurement shows that a wrong "never runs" is the dangerous answer for look-ahead: it would let the tool call a real transition impossible.

---

## 2026-12-28 — Run 27: the check itself reads or names the code it used to skip (faults 6, 7, 8, 9, 11)

**Change under test:** the finding done by the pre-flight pass (Run 26) is put to use inside the check. Classes inside functions, classes under a module-level `if`/`try` (state side) and the two unusual Enum forms are read; a class kept in an attribute and then called, and a lookup by a computed name, are listed as unknown where they are not already. Each behind a switch, on by default. Asked for by the user on 2026-12-28 ("solved using a grep or find function"). Baseline: the main folder after Runs 24 to 26. Starts only after Runs 25 and 26 are back, because it touches the same files as Run 25.

**Bar (written 2026-12-28, before the work):**
- Fixtures, one per fault: the class inside a function is in the facts; the state field under `if`/`try` gets its state machine; `A = B = 1` and alias members are recognised; the stored-then-called class and the computed-name lookup each give an unknown entry at the right line.
- Hard rule: on every fixture and on the seeded changes of Run 10, nothing false is confirmed; a link the tool only suspects (fault 7, fault 9) is never counted as a link.
- Known real cases: the 8 html5lib classes are in the facts; the anyio classes get their state fields.
- Switches off: every existing output byte-identical to the baseline.
- Cost reported per development project: unknown entries added, and confirmed arrows that become "cannot confirm". No pass mark; stated plainly.
- No test deleted. Full suite passes.

**Route changed before the start (2026-12-28, accepted by the user after Claude's review, PLAN "Review 2026-12-28"):** the faults are not to be fixed one shape at a time. The state side asks mypy what an object, attribute or Enum member is before falling back to matching shapes, and whatever mypy cannot type is listed as unknown. Files are read through one shared, guarded reader. Added to the bar, still before any work:
- Also covered, with a fixture each: `@x.setter` and `super(Class, self)` no longer listed as unknown (fault 15); an outside write whose receiver mypy types counts only against that class, and an untyped receiver stays as today (fault 16); a file that will not parse is named and skipped by the check itself (fault 12); `getattr(x, "name")` with a constant name read as `x.name`.
- mypy's readings stay labelled unproved and pass through the existing guards of Runs 11 and 22; with mypy not installed the state side behaves as the baseline.
- One switch for the route as a whole, on by default; off byte-identical to the baseline.

**Results (2026-12-28; built by one background agent in its own worktree, cut off once by a machine restart and resumed; patch `.external/patches/run27.patch`; raw outputs in `.external/run27`, first `cost.txt`, `compare.txt`, `seeded.txt`):**
- Switch: `SPECTRACER_STATE_TYPES` (`on` default, `off`). New `src/spectracer/reader.py`, the one guarded file reader for `extract`, `modules`, `hiding`, `behaviour`, `mypy_facts` and `summary`. `tests/test_types.py` (44 tests), fixtures `typed` and `typed_broken`.
- Deviation from the accepted route: mypy is asked on the state side only for the receiver of an outside write (fault 16). Enum forms, classes under `if`/`try` and classes inside functions are done by plain reading, not through mypy.

| Bar item | Result |
|---|---|
| 6, classes inside functions | Met. The six html5lib classes are in the facts (html5lib 56 to 96 classes) |
| 7, class kept in an attribute then called | Met. Typed gives the link; untyped gives an unknown entry, never a link |
| 8, state fields under `if`/`try` | Met. anyio `Runner._state` gets its machine |
| 9, `getattr` | Met. Constant name read as the attribute; computed name gives an unknown entry |
| 11, Enum forms | Met. A fixture arrow that was falsely confirmed with the switch off is "not found" with it on |
| 12, unreadable file | Met. Named in the result and report, the rest is read; mopidy is now read apart from one file |
| 15, `@x.setter` and `super(Class, self)` | Partly met. Setter entries gone (55 across the projects); for `super` only the `__init__` call was silenced, other `super().m()` calls stay listed |
| 16, typed outside writes | Met. rq 8 and pybreaker 3 set aside, labelled "mypy (unproved)", read by hand by the agent |
| Hard rule, fixtures and the Run 10 seeded changes | Met. No false link confirmed in 27 cases, both sources, switch on and off |
| Switch off equals the baseline | Met. 322 saved outputs byte-identical |
| No test deleted; suite | Met. 754 tests pass in the worktree. 7 tests pinned to `off`, each with a counterpart |

- Cost, switch off to on, 21 projects, mypy source: classes 1,454 to 1,507; links gained 114, lost 0; unknown entries 3,179 to 3,760 (html5lib alone 368 to 901, of which 491 are calls on an unknown type inside the 40 newly read classes). Extractor source: links gained 111, lost 4 (classes defined once per branch now get "class defined more than once").
- State side: 15 to 16 machines; 11 outside-write entries removed; the 15 existing machines drawn whole give the same verdicts on and off; no confirmed arrow became "cannot confirm".
- Main folder (Claude): the patch applies cleanly on top of Runs 25 and 29. Full suite there with Runs 25, 27 and 29 together: 789 tests pass, 820 s.

**Verdict:** bar met except fault 15 in part (`super` calls other than `__init__`). The route as accepted ("the state side asks mypy first") was carried out only for outside writes; the rest was solved by plain reading, which met the bar items but is not the general mechanism.

**Notes (left undone, from the agent):** mypy is not asked what a state field or an Enum member is; a class with one definition per branch gets no state machine; state fields of classes inside functions get no machine; an Enum alias behind `auto()` is not seen; `setattr(other, "field", v)` as an outside write is unseen; `preflight.py` keeps its own file reader and some of its warnings now describe code the tool reads. The worktree commit carries a Co-Authored-By trailer against instructions; it will not be used for the project's commit.

---

## 2026-12-28 — Run 26: pre-flight pass (warnings about code the tool reads badly, before any check)

**Change under test:** a new, separate command that reads a package and lists the places where the tool's answers will be weak or at risk, as `file:line: message` lines. It changes no check result. Baseline: the main folder after Run 23. Accepted by the user on 2026-12-28. Built by a background agent in its own worktree.

**Bar (written 2026-12-28, before the work):**
- Nothing existing changes: every output of the check and report commands is byte-identical with and without the new module present.
- Kinds covered, at least: a file that cannot be parsed (named, and the pass carries on); a class defined inside a function; a class kept in an attribute and then called; a class with a state-like field under a module-level `if` or `try`; lookups by name (`getattr`, `setattr`, `globals`, `__dict__`); the three setter shapes from the habit survey (`property(get, set)` whose setter ignores the value, a setter that refuses, a `__setattr__` override); `global` rebinding of a class name. Each warning says what is at risk: an answer that could be wrong, a fact silently missing, or more "cannot confirm".
- A fixture with one planted case of each kind: every case warned at the right file and line. A clean fixture written for the purpose: no warning.
- Real code, parsed only, never imported: runs to the end on all 22 survey projects (not httpcore or apscheduler), including mopidy with its newer-syntax file. Counts per kind and per project reported.
- Known cases found: the 8 classes inside functions from the habit audit (html5lib) and the anyio classes under module-level `if`/`try` are all warned.
- Precision: for each kind with real hits, up to 10 are read by the agent; at least 9 in 10 must be real, or the kind is marked unreliable.
- The new module is drawn in `docs/diagrams` so the self-check passes. No test deleted. Full suite passes.

**Results (2026-12-28; built by one background agent in its own worktree; patch `.external/patches/run26.patch`, 13 files, +956 lines; raw outputs in `.external/run26`):**
- New `src/spectracer/preflight.py` (`python -m spectracer.preflight <package-dir>`), standard library only; `tests/test_preflight.py` (21 tests); two fixture packages. 12 kinds of warning ("lookups by name" is split in four).
- Nothing existing changes: check and report on 9 diagram and package pairs, with and without the module: 36 output files byte-identical.
- Planted fixture: 22 expected warnings at the hand-written file and line, all 12 kinds. Clean fixture: none.
- Real code: runs to the end on all 22 projects; mopidy's newer-syntax file is named and the rest of mopidy is read. 416 warnings:

| Kind | Places | Projects |
|---|---|---|
| unreadable-file | 1 | 1 |
| class-in-function | 53 | 7 |
| class-in-attribute-called | 94 | 14 |
| state-field-under-if | 2 | 1 |
| by-name-getattr | 129 | 19 |
| by-name-setattr | 56 | 11 |
| by-name-globals | 16 | 3 |
| by-name-dict | 52 | 14 |
| setter-ignores-value | 0 | 0 |
| setter-refuses | 10 | 5 |
| setattr-override | 3 | 2 |
| global-class-rebinding | 0 | 0 |

- Known cases: the 6 classes inside functions in html5lib `treebuilders/etree.py` are all warned, and both anyio classes. Correction to the bar's wording (2026-12-28): the "8" in the bar is the audit's 8 differences, which sit in those classes; there are 6 classes in that file, not 8.
- Precision, read by the agent that wrote the pass (a limit): every kind with real hits is what its message says (10 of 10, or all hits). As a sign of real harm, three kinds fail 9 in 10 and are marked unreliable: by-name-globals (2 of 10), by-name-dict (6 of 10), by-name-getattr (8 of 10). The 3 `__setattr__` overrides found change no value. Two kinds have no real hit, so their precision is unmeasured on real code.
- Full suite in the worktree: 673 tests pass (1,033 s). In the main folder (Claude): patch applies cleanly; `test_preflight.py` passes (21 tests); on Spec Tracer's own source the pass gives 4 warnings (2 classes inside a function in `mypy_facts.py`, 2 computed `getattr`).

**Verdict:** bar met, with the precision caveat above: three of the four "lookup by name" kinds warn too readily.

**Notes:** `setter-refuses` fires on any setter that raises or returns early, including ordinary validating setters. "State-like" is partly a guess from the field's name. The `.report.md` files in `docs/diagrams` were not regenerated. The full suite has not been rerun in the main folder with Runs 24 and 26 together.

**Added 2026-12-28, later:** full suite in the main folder with Runs 24 and 26 together, at commit 6cac697: 677 tests pass (656 + 21 new), 736 s.

---

## 2026-12-28 — Run 25: safety net for state changes the tool cannot vouch for (faults 1 and 2)

**Change under test:** where a state change depends on logic the tool does not follow, a drawn transition gets "cannot confirm", not "confirmed". Two cases: fault 1, odd setters (the `property(get, set)` call form, an unlinked property whose setter refuses, a `__setattr__` override that alters the value); fault 2, a change on a path that an argument or default value can switch off (seen on rq `RQScheduler._status`). Behind a switch, on by default; off restores the Run 23 state. Baseline: the main folder after Run 23. First step of the order accepted by the user on 2026-12-28. Built by a background agent in its own worktree.

**Bar (written 2026-12-28, before the work):**
- Hard rule: new fixtures holding each of the three setter shapes and an argument-switched path; the transition that cannot happen is confirmed in none of them, and each has an unknown entry that names the reason.
- rq: the 2 transitions of `RQScheduler._status` found impossible in Run 20 are no longer confirmed.
- Switch off: every existing output byte-identical to the baseline.
- Cost, measured on the state machines of the development projects and reported per project: confirmed transitions that become "cannot confirm". No pass mark, but if more than half of all confirmed transitions are lost, that is stated as a failure of usefulness.
- Websockets first draft under defaults: the true omission (CLOSED to CLOSED) is still reported.
- Lean files unchanged. No test deleted; a test whose expectation changes is pinned to the switch's old value and gets a counterpart under the new default. Full suite passes.

**Results (2026-12-28; built by one background agent in its own worktree; patch `.external/patches/run25.patch`; raw outputs in `.external/run25`):**
- Switch: `SPECTRACER_STATE_SAFETY_NET` (`on` default, `off`). No new logic is followed. Three new kinds of unknown entry: `setter-not-read` (a write through a name the class binds to something other than a property that only stores), `setattr-override` (the class or an ancestor in the package defines `__setattr__`), `argument-switched` (a transition reached through a call `self.m(...)` on a path decided by a parameter that the call fixes, by a literal or by leaving the default). A transition is "unvouched" only when every recording of it was in doubt; unvouched transitions are not sent to Lean as facts, so what rests only on them is "cannot confirm". Omissions are reported as before.
- Fixtures (`tests/fixtures/unvouched`, `tests/test_safety_net.py`, 31 tests): each of 11 planted impossible transitions is "cannot confirm" with an unknown entry naming the reason; with the switch off each is confirmed, as before.
- rq `RQScheduler._status`: exactly the two impossible transitions are unvouched; both labels "cannot confirm".
- Switch off: 114 saved outputs byte-identical to the base.
- Websockets first draft under defaults: 4 confirmed, 3 cannot confirm; CLOSED to CLOSED still reported.
- Cost on the 15 real state machines:

| Project | Machines | Arrows confirmed, of which lost | Labels confirmed, of which lost | Cause |
|---|---|---|---|---|
| rq | 4 | 33, 0 | 48, 2 | argument-switched; both truly impossible |
| websockets | 4 | 20, 0 | 46, 5 | argument-switched; the agent reads all 5 as truly impossible (new finds) |
| pymysql | 2 | 8, 1 | 8, 2 | argument-switched; real transitions |
| pybreaker | 1 | 9, 9 | 9, 9 | setter-not-read; real transitions, the setter converts the value |
| doit | 2 | 9, 0 | 22, 0 | none |
| httpie, anyio | 1 each | 1, 0 each | 0, 0 | none |
| Total | 15 | 81, 10 (12%) | 133, 18 (14%) | |

- Existing fixtures lose nothing (230 arrows, 178 labels). Lean files unchanged. No test deleted, none pinned.
- Full suite in the worktree: 683 tests pass (631 s). In the main folder (Claude): patch applies cleanly on top of Runs 24 and 26; `test_safety_net.py` passes (31 tests); the cost table above matches `.external/run25/cost.txt`. Full suite not yet rerun in the main folder.

**Verdict:** bar met. Cost 12% of confirmed arrows and 14% of labels, under the one-half limit.

**Notes:**
- Still able to confirm something false (the agent's own list): a path decided by anything other than a call-fixed parameter read by name (a local computed from it, another field, a global); an argument fixed in fact but not written as a literal; a property or `__setattr__` inherited from outside the package or defined in a subclass; descriptors, metaclasses. These are for the look-ahead and Run 27.
- pybreaker loses all 9 arrows to an ordinary converting setter: the price of not reading setter bodies yet.
- The 5 websockets finds were judged by the agent, not checked by Claude or the user.
- Correction 2026-12-29 (Claude read the code, `websockets/legacy/protocol.py`, version 17.4): 4 of the 5 are truly impossible and 1 is not. `fail_connection` sets CLOSING only when its `code` is not `ABNORMAL_CLOSURE`. `drain` calls it with no argument (the default is `ABNORMAL_CLOSURE`), and `write_frame`, `ping` and `pong` reach it only through `drain`: for these four, "OPEN to CLOSING" cannot happen by that path, as the agent said. `keepalive_ping` calls it with `INTERNAL_ERROR` (line 1260), so its "OPEN to CLOSING" is a real transition, which the safety net now reports as "cannot confirm". That is a cost of the safety net (a true arrow withheld), not a false confirmation; the hard rule is untouched. The table's "5 new finds" should read 4.
- `report.py` does not yet show the unvouched mark on an omission. Under `SPECTRACER_STATE_CANNOT_CONFIRM=arrows` an unvouched label is an error, not "cannot confirm".
- A first version of the rule cost 16 arrows and 49 labels, mostly true transitions, and was narrowed before the hand-back.

---

## 2026-12-28 — Run 24: links through call results (Run 23) off by default

**Change under test:** the default of `SPECTRACER_CALL_RESULTS` goes from `on` to `off`. Decided by the user on 2026-12-28, on Claude's recommendation (the unknown entries roughly doubled in Run 23). The feature stays, one switch away. Baseline: the main folder after Run 23. Done by Claude in the main folder.

**Bar (written 2026-12-28, before the work):**
- Under defaults, the facts equal those of `SPECTRACER_CALL_RESULTS=off` before the change.
- With the switch set to `on`, the Run 23 tests pass unchanged apart from being pinned to `on`.
- No test deleted. Full suite passes.

**Results (2026-12-28, Claude, main folder):**
- Default changed in `mypy_facts.py` (one line, plus the two descriptions of the switch).
- New `tests/test_call_results_default.py` (4 tests): under defaults the facts equal those of `off`; `on` works by argument and by environment variable; by default a link through a helper is "not found".
- `tests/test_helpers.py` (24 tests) pinned as a module to `on`; one assertion in it, which stated that the default was `on`, now states `off`. Passes.
- Full suite: 656 tests pass (652 + 4 new), 1,226 s. It took longer than usual because it shared the machine with two background agents.

**Verdict:** bar met.

**Notes:** the first bar item is shown on the helpers fixture by the new tests, and on the real packages by the six older tests that were pinned to `off` in Run 23 and still pass. README does not yet list the switch.

---

## 2026-12-24 — Habit survey: which common coding habits the tool reads, lists as unknown, or gets wrong

**What is measured:** no change to the tool. Three parts over 20 to 30 well-used Python projects: (1) how often each habit on a checklist appears; (2) the tool's own "unknown" entries, tallied by kind; (3) a hand audit of a random sample of classes against what the tool extracted. Approved by the user on 2026-12-24, to run after the mypy job (Runs 22 and 23), alone. Tool version: the main folder as it stands when the survey starts, recorded with the results.

**Bar (written 2026-12-24, before the work):**
- Projects: the 5 development repos and the 10 survey projects already fetched (not httpcore or apscheduler), plus enough newly fetched ones to reach at least 20; the new ones are named, with versions, before anything is run on them. Third-party code is parsed only, never imported or run. Every project surveyed counts as development data from then on.
- Part 1: the checklist of habits is fixed in the script before it is run on any project. Minimum list: shapes of property setters; ways of defining Enum members; ways a state-like attribute is written; lookups by name (`getattr`, `setattr`, `globals`, `__dict__`); class decorators; dataclasses and similar; `__getattr__`; metaclasses; multiple inheritance and mix-ins; registries filled at import; imports inside functions or under a type-checking guard; re-exports and star imports. Reported per habit: number of projects and number of places. The counter itself is checked: for three habits, 10 hits each are read by hand; at least 9 in 10 must be real, or the count for that habit is marked unreliable.
- Part 2: unknown entries per kind and per project, for class links and for state fields. One project at a time; with available memory under 2000 MB the step waits.
- Part 3: 30 classes drawn at random with a recorded seed from the classes with at least three methods. For each, the inherits and uses links and any state field are written down by hand before the tool's output for that class is looked at. Every difference is classed as: the tool is wrong, the hand list is wrong, or a matter of definition. Reported: silent mistakes by the tool (a wrong or missing fact with no unknown entry to warn of it), each with the habit behind it.
- No tuning: no source file of the tool changes during the survey.
- Output: one ranked table (habit, share of projects, how the tool treats it: read, listed as unknown, wrong) in this entry; raw outputs under `.external`.
- Done when all three parts are reported and the counter check is recorded. The audit is judged by a background agent, not by the user; that limit is stated with the results.

**Results (2026-12-24; run by one background agent, alone, in the main folder; tool version: commit 2d74c5a plus the uncommitted patches run20, run21, loose-default, run22, run23):**
- Projects: 22. The 5 development repos; 10 from the earlier survey (rq, mopidy, html5lib, pybreaker, minigrid, simpy, pymysql, websockets, httpie, doit); 7 new, named with versions before download: flask 3.1.0, click 8.1.8, marshmallow 3.26.1, anyio 4.8.0, transitions 0.9.2, jinja2 3.1.6, h11 0.16.0. httpcore and apscheduler not touched. No tracked file changed (Claude compared the counts: 14 files, +1051 / −73, as before the survey).
- Part 1: a checklist of 171 habit shapes in 13 groups, fixed before any count. Found in all 22 projects: raising an exception class (1,701 places), `except` naming a class (1,309), `isinstance` (1,124), `@property` (428). 19 shapes were found nowhere. One file could not be counted (newer syntax than the Python in use).
- Counter check, with a deviation: two of the three habits named in advance had fewer than 10 hits, so all their hits were read and two more habits were added by a fixed rule. Reliable (at least 9 in 10): dotted-constant state writes (9 of 10) and module-level statements filling a container (10 of 10). Marked unreliable: "setter converts the value" (8 of 10), "setter writes conditionally" (3 of 5 in the strict sense), "module-level dict of classes" (7 of 8). Group C, "state-like attribute", is a name-based guess throughout.
- Part 2, the tool's own unknowns, 21 projects (1,404 classes, 980 inherits links, 2,620 uses links): 4,618 unknown entries for class links, on 596 classes. By reason: call with untyped result 2,348 (51%, the kind added by Run 23; an approximate estimate says about a third are calls that can only return None); call on unknown type 1,923; mypy error 96; unresolved base 79; unresolved name 64 (54 of them a needless entry made by every `@x.setter`); unresolved import 36; the rest under 20 each. Without the Run 23 kind: 2,270. State side: 14 state machines found in 22 projects, 10 with unknown entries (56 entries: outside write 26, unreadable write 23, initial 4, subclass write 2, recursion 1).
- **One whole project is unreadable:** mopidy has one file in Python 3.13 syntax; mypy, our extractor and the state reader all stop with a syntax error and give nothing for the project. Claude reproduced it.
- Part 3, the audit: 30 classes drawn with seed 20261224 from 709; hand lists written and checksummed before the tool ran. 22 classes match exactly. Differences: tool wrong 27 (in 5 classes), hand list wrong 0, matter of definition 4.
  - **Silent, 8 differences in 2 classes:** a class defined inside a function is not listed at all, with all its links, and nothing in the output says so (html5lib). Claude reproduced it: six such classes in one file, none listed. Across the survey 53 class statements inside functions are missing this way (42 outside test files).
  - Loud, 19 differences in 3 classes: the mopidy failure above.
- Silent misses or wrong readings seen outside the audit (by joins or by small probes the agent wrote; probe-only rows are marked in the table file):
  - a class kept in an attribute declared as None or `type`, then called: no link and no unknown (26 places in 2 projects; the habit itself is in 15 projects);
  - state fields of classes defined under a module-level `if`, `else` or `try` are missed, though the link side reads those classes (habit in 9 projects; one real Enum state field missed in anyio);
  - an Enum member kept as a class-level constant, or as a NamedTuple default, gives a state machine that is not one (anyio, silent; httpie, with unknowns);
  - state kept in transition tables, bound methods, objects or flags gets no machine: h11 and transitions, both state-machine libraries, get none. 40 of 55 state-like attributes get no machine and nothing is said; mostly by the tool's definition of a state field;
  - **probe only, rare in the survey, but the hard rule is at stake:** a write through `property(get, set)` whose setter ignores the value, a write through a property that is not linked whose setter refuses the value, and a class whose `__setattr__` changes the value, each give a transition to a state that is never reached, with no unknown entry. A diagram drawing that transition would be confirmed. Places in the survey where the shapes occur: `property(...)` calls 15 in 2 projects; `__setattr__` overrides 3 in 2 projects.
- Noise: every `super(Class, self)` (60 of 76 places) and every `@x.setter` carries a needless unknown; outside writes are matched by attribute name only.
- Ranked table: 171 rows plus 5 found during the survey; 67 read correctly or no difference seen, 42 listed as unknown at least in part, 31 with a silent miss or wrong reading somewhere, 3 mixed, 28 not examined; 65 rows rest on a probe only. The full table is in `.external/habit_survey/ranked_table.txt` (outside the repository). Its head, habits in 15 or more projects with something other than "read": `super()` (21 projects; read, often with a needless unknown); `getattr` with a computed name (19; unknown when the result is called); closure in a method (17; links read, a state write inside is unknown); boolean flag (17; no machine, by definition); import in try/except ImportError (16; unknown); class kept in an attribute then called (15; partly silent); subscripted base (15; type argument not linked, nothing said).
- The agent's five to fix first: (1) classes inside functions: list each as unknown; (2) one unreadable file: skip it, name it as unknown, carry on; (3) a class kept in an attribute, table or patched in, then called: emit an unknown; (4) state fields of classes under module-level `if`/`try`; (5) false state machines from constants: require a write in a method.
- Limits: the audit was judged by the agent, the same kind of model that builds the tool; zero hand-list errors in 30 should be read with that in mind. Two hand lists were written with some prior knowledge of the tool's behaviour (stated by the agent). 65 table rows rest on the agent's own probes, not on surveyed code. Lowest available memory seen by the agent: 6.4 GB; no wait was needed.
- Bar: met, with the counter-check deviation above and Part 2 covering 21 of 22 projects.

---

## 2026-12-24 — After Runs 20 and 21: `loose` becomes the default setter rule (user's decision)

**Change:** the default of `SPECTRACER_STATE_PROPERTIES` goes from `strict` to `loose`. Nothing else changes; `strict` and `off` stay available. Decided by the user after reading the Run 20 and 21 results. No bar was written: the two settings were already built and measured in Runs 20 and 21.

**Results (2026-12-24, Claude, in the main folder):**
- One line of code and three notes in `behaviour.py`. `tests/test_properties.py` (written under `strict`) is pinned to `strict` as a whole; one test in `tests/test_state_doubt.py` is pinned and renamed. New `tests/test_property_default.py` (5 tests) asserts the new default: unset means `loose`; `strict` is one switch away; a setter that also records the change is a plain write; setters that are conditional, convert the value or call a method of the object are still refused; the websockets first-draft diagram under the defaults gives 4 arrows confirmed, 3 cannot confirm, labels 6 confirmed and 2 cannot confirm, 1 omission (true), no checker errors.
- Nine state-related test files pass (172 tests). The full suite has not been run in the main folder yet (it waits for the mypy job to end).
- Saved as `.external/patches/loose-default.patch`, to be its own commit.

---

## 2026-12-24 — Run 23: links through helper functions (mypy's return types)

**Change under test:** one change, in `mypy_facts.py`, on top of Run 22. When code in class A calls a function or method and mypy's type for the result is, or contains, a class B of the analysed package, "A uses B" is counted. Today such a link is missed with no trace (Run 10: "use through a module-level helper function" was silent under both sources). Baseline: the worktree after Run 22.

**Bar (written 2026-12-24, before the work):**
- Reversible: a switch restores the Run 22 results exactly (saved outputs byte-identical on the fixtures and the five repos: itsdangerous, cachetools, tinydb, pyparsing, tenacity); existing tests pass untouched.
- Fixture, expectations written by hand before the tool is run on it, one class per form: helper in the same module returning B; helper in another module; a method of a third class returning B; a result that contains B (`B | None`, `list[B]`); a helper with no annotations. For each: the links found equal the hand list. Where mypy has no type for the result, nothing is counted and the call is listed as unknown, never guessed.
- Hard rule: a drawn arrow A to B is confirmed through a helper only when mypy's type for that call's result names B. The Run 10 removed-link changes still give 0 false arrows confirmed.
- Run 10's seeded "use through a module-level helper function" is now reported.
- Real code, read after the single run, no tuning: links gained on the five repos are counted; up to 20 are read against the code and classed as a real dependency or not. At least 9 in 10 of those read must be real. Every drawn arrow whose outcome changes on the saved diagrams is read.
- `check.py` and Lean are not edited, unless a switch cannot be read anywhere else; any such edit is reported.

**Settings:** Python 3.12.3, mypy 2.5.0 (pure-Python build), lark 1.3.1, Lean 4.37.1, WSL2; own worktree.

**Results (2026-12-24; same background agent, on top of Run 22; Claude applied the patch to the main folder):**
- Change: `mypy_facts.py` (+97 / −14), one line in `hiding.py`, two fixture packages, 24 tests, and 6 existing tests pinned. Switch `SPECTRACER_CALL_RESULTS=off` (and an argument); default on. With it off, 89 saved outputs are byte-identical to Run 22.
- Fixture: 15 tests written before the change passed on the first run.
- **Hard-rule fault found during the run and fixed before the commit:** the first version let four false arrows from Run 22's own fixture be confirmed again, because mypy's type for a call came from its own (wrong) reading of the name. Run 22's tests caught it. Fix: a call that starts from a refused name gives no link, with its own fixture written before the fix ran. This meant a second run on real code; the first is kept. Remaining hole, stated by the agent: a wrong reading that travels through another class is not followed.
- **Not met: existing tests pass untouched.** Six tests on real repos hold only with the switch off and were pinned; new outcomes are asserted in new tests.
- **Not met as written: Run 10's seeded helper change "is now reported".** It went from silent to listed as unknown, not to a reported link: the seeded helper has no annotations, and the bar's own rule says nothing is counted there.
- Removed links (Run 10): 0 confirmed, but weaker: 6 not found and 8 cannot confirm (before: 10 and 4). Cause: calls declared to return `Any` now count as able to hide any link.
- Links gained on the five repos: 19 (pyparsing 18, itsdangerous 1). All read by the agent: 11 clearly real; 1 borderline (true by type, cast away at once in the code); 6 true but redundant (the result is the class's own ancestor, from methods that return self); 1 not real. Against the bar of 9 in 10: 18 of 19 on the agent's reading, 11 of 19 on the strictest.
- Arrows whose outcome changed on the saved diagrams: 3, all pyparsing first draft, cannot confirm to confirmed. Two are true. The third, `pyparsing_test` to `reset_pyparsing_context`, is confirmed on thin evidence: the nested class creates an instance of itself, and the existing nesting rule credits that to the outer class. Claude read the file: the outer class contains the nested one and no method of the outer class refers to it. Not clearly false, but not evidence a reader would accept.
- More omissions reported: itsdangerous corrected diagram 0 to 1 (it no longer conforms, because of the borderline link); itsdangerous first draft 10 to 11; pyparsing first draft 90 to 99; pyparsing published 124 to 132 (Mermaid) and 111 to 119 (PlantUML).
- **Main cost: many more unknown entries**, all "call with untyped result": itsdangerous 2 to 10, cachetools 57 to 98, tinydb 20 to 56, pyparsing 149 to 246, tenacity 11 to 23. On the classes concerned (for example 28 of pyparsing's 105) a false arrow now reads cannot confirm where it read not found. A visible weakness left in: calls to an un-annotated `__init__` are listed although they hand back nothing.
- Agent's choices the bar did not dictate: untyped results are listed only for functions defined in the analysed package (others are counted, not listed); a result that only contains `Any` inside is neither counted nor listed; a result that is the class's own ancestor is marked redundant and not reported as an omission.
- Still silent: the `getattr` by name case.
- Claude's own check in the main folder, with Runs 20 to 23 and the new default applied: **652 tests pass (496 s)**.
- Bar: not met on two items (existing tests untouched; the seeded helper reported as a link). Met on the others, the 9-in-10 item only on the lenient reading. Whether this change should be on by default is open, for the user.

---

## 2026-12-24 — Run 22: second guard against mypy confirming a false arrow

**Change under test:** one change, in `mypy_facts.py`. Today one pattern is guarded (a class name read in a function before the function binds it locally). New: for every name from which mypy gives a class link, our own scope analysis (`symtable`, Run 11) is asked what that name is bound to at that place; where it says the name is not that class there (a local variable, a parameter, a loop or comprehension variable, a rebinding), the link is not counted and the name is listed as unknown. Baseline: commit 2d74c5a.

**Bar (written 2026-12-24, before the work):**
- Reversible: a switch restores today's results exactly (saved outputs byte-identical on the fixtures and the five repos); existing tests pass untouched.
- Fixture of at least six shadowing patterns, each written down with its expected result before the tool is run: a local assignment, a parameter, a loop variable, a comprehension variable, an import inside a function under a class's name, a rebinding at module level after the class. For each: no link is counted from the shadowed name, and a diagram drawing that false arrow gives not found or cannot confirm, never confirmed. Reported for each: what mypy alone (guard off) gives, so we learn how many the guard actually caught.
- Hard rule: Run 10's removed-link changes still give 0 false arrows confirmed.
- Cost, on the five repos with their saved diagrams, one run, no tuning: every drawn arrow whose outcome changes is read against the code. A confirmed arrow that becomes cannot confirm although mypy was right counts as a cost. Not met if such costs exceed 5% of the arrows confirmed before, or if any new false "not found" appears.
- New unknown entries per repo are counted; up to 10 are read and classed as a real disagreement or our scope analysis being wrong.
- `check.py` and Lean are not edited, unless a switch cannot be read anywhere else; any such edit is reported.

**Settings:** as Run 23.

**Results (2026-12-24; built by a background agent in its own worktree, cut off once by a machine restart and resumed; Claude applied the patch to the main folder):**
- Change: `mypy_facts.py` (+318 / −18), a fixture package (7 files), 24 tests. Switch `SPECTRACER_SCOPE_CHECK=off` (and an argument); default on. With it off, 84 saved outputs (mypy facts for 12 fixture packages and the five repos, checks of the 7 saved class diagrams under three settings, 28 seeded copies of itsdangerous) are byte-identical to before. No existing test edited.
- Fixture, expectations committed before the check existed; all held on the first run. Of the six patterns the bar names, mypy alone is already right on five (local assignment, parameter, loop variable, comprehension variable, import inside a function). The sixth, a rebinding at module level, mypy alone confirms (7 false arrows across its variants); with the check: cannot confirm. Two patterns added by the agent (`del` of the name later in a function; a read in a nested function bound later in the enclosing one) are also confirmed by mypy alone and caught by the check.
- Hard rule: Run 10's removed links unchanged: 10 not found, 4 cannot confirm, 0 confirmed.
- **Cost on real code (one run, no tuning): the check fired 4 times on the five repos, all in pyparsing, and all 4 were our scope analysis being wrong.** 3 of 407 confirmed arrows (0.7%) became cannot confirm although mypy was right; no new not found. Two causes: a module-level `del` of an imported name is counted as a rebinding (it can only remove the name, never make it another class); and for `self.Name(...)` the check judged the name `self`, a parameter, when the class is reached through the type of `self`. Both left in, as the bar forbids tuning; both look like small fixes.
- So on real code the guard caught nothing real in this sample; its value so far is on the fixture patterns.
- Agent's choices the bar did not dictate: an assignment to a name declared `global` inside a function is not counted as a rebinding (a known hole, kept because Run 11's tests read it that way); statement order is not followed, so a name bound twice is doubted everywhere; a result made with the check on says so under `facts_source`. The scope code was first put in a new module, which failed the self-check that every module is drawn in `docs/diagrams`; it was moved into `mypy_facts.py`.
- Bar: met on every item (cost 0.7% against a limit of 5%).

---

## 2026-12-24 — Run 21: the state check says "cannot confirm" where the tool knows it did not read everything

**Change under test:** one change, in `check.py` (Lean only if the verdict cannot otherwise be given by Lean), on top of Run 20. Two cases found in Run 19 stop being reported as errors: (a) a drawn state that names an Enum member the tool listed as unread; (b) a method label on a drawn transition, with no fact behind it, when an unknown entry of that state machine could be that method making that transition (for example a write made in a subclass or from outside the class). A label or state with no such doubt is still an error. Baseline: the worktree after Run 20.

**Bar (written 2026-12-24, before the work):**
- Reversible: a switch restores the Run 20 results exactly (saved outputs byte-identical on every fixture and on the websockets first-draft diagram); existing tests pass untouched, or, where a test holds only under the old rule, it is pinned to the old rule and the new outcome is asserted in a new test (as in Run 17).
- The exact rule for which unknown entries can make a label uncertain is written into the module's notes before the tool is run on websockets.
- Fixtures, expectations by hand first: a drawn unread member gives cannot confirm; a drawn state that is no member at all is still an error; a label for a subclass-made transition gives cannot confirm; a wrong label in a class with no unknown entries is still an error; a wrong label where the only unknown entry cannot be that method is still an error.
- Hard rule: no false state, transition or label is reported as confirmed. Every existing false-diagram test still fails its diagram.
- The verdict still comes from Lean. If Lean files change: all theorems still proved, the axiom listing unchanged (at most propext, Classical.choice, Quot.sound), and the build is done only in the job's own worktree.
- Real code, one run: the saved websockets `Protocol.state` first-draft diagram, unchanged. Expected before running: the 2 label errors become cannot confirm; with Run 20 the checker errors go from 5 to 0; the 4 true findings stay (3 cannot confirm, 1 omission). Any other change is read and classed.
- Cost: on the existing fixtures with false labels or states, how many stay errors and how many become cannot confirm.

**Settings:** as Run 23, without mypy.

**Results (2026-12-24; same background agent, on top of Run 20; Claude applied the patch to the main folder):**
- Change: `check.py` (+130 / −10), 2 existing tests pinned, a fixture package, 6 diagrams, 24 tests. Lean not changed and not rebuilt. Switch `SPECTRACER_STATE_CANNOT_CONFIRM` (and an argument): `arrows` (as before) or `all` (default). With `arrows`, 37 saved check results are byte-identical to Run 20.
- Rule, written into the module notes before the websockets run: a label with no fact is cannot confirm when an unknown entry could be that method: an unreadable write, `setattr`, nested write, recursion or property write counts only when it is in the method named; a write from a subclass or from outside the class, or an unlinked property, counts for any label; `initial` and `enum-member` entries never count. A drawn state that is an unread Enum member is cannot confirm; any other missing state is an error.
- Fixtures: all five bar cases behave as required; expectations matched on the first run.
- Two existing tests hold only under the old rule and were pinned to it, with the new outcome asserted in new tests. One of them is a diagram that used to fail and now conforms: a label for a method that assigns a value the tool cannot read is now cannot confirm, not an error. So "every existing false-diagram test still fails" is not met for that one case; the agent's reading is that the label there is possibly true, not false.
- How Lean still decides: labels and "this state exists" are sent on Lean's existing `inherits` channel; unread members are added to the code's list of states sent to Lean, which for state diagrams now means "exists or may exist". Which entries are uncertain is computed in Python, unproved, as in `hiding.py`.
- **Real code: as for Run 20, met only with properties set to `loose`.** With `loose`: 4 arrows confirmed, 3 cannot confirm; labels 6 confirmed, 2 cannot confirm, 0 errors; 1 omission (true). Checker errors on this diagram: 5 after Run 19, now 0; the 4 true findings stay. The two labels were read against the code by the agent and are true (the transitions are made in the client and server subclasses). Under the defaults (`strict`): 0 arrows confirmed, 7 cannot confirm, 8 labels cannot confirm, and the diagram **conforms with nothing confirmed**.
- Cost, false things planted on 57 fixture state machines: of 463 false labels, 397 stay errors and 66 become cannot confirm; of 68 false states, 57 stay errors and 11 become cannot confirm; 0 confirmed.
- Known coarseness: a write from a subclass or from outside makes every label of that field uncertain, wrong ones too. On rq's `RQScheduler` the 10 name-matched outside writes would do that.
- Not done (outside the run's files): `report.py` does not list a cannot-confirm state under its own heading, and its count covers arrows only.
- Tests: full suite in the agent's worktree, once, at the end: 599 pass (422 s), 2 subtests skipped there for a missing link to tenacity, then run and passed separately. Claude's own checks in the main folder: both patches apply cleanly; the new and touched test files pass (108 tests in 4 files); the websockets table reproduced under all six combinations of the two switches. The full suite has not yet been run in the main folder; it waits until the mypy job ends (one heavy process at a time).
- Bar: met, with two exceptions: the real-code expectation holds only with `loose`, and one existing false-diagram test now conforms. A diagram can now "conform" with nothing confirmed; the report should say so plainly (not yet built).

---

## 2026-12-24 — Run 20: state fields behind a property

**Change under test:** one change, in `behaviour.py` only. When a class has a property whose getter does nothing but return one attribute of the object (`return self._state`), the property and that attribute are read as one state field: guards and writes on either name count for it. Run 19: 3 of the 5 checker errors on websockets came from guards on `self._state` behind the `state` property. Baseline: commit 2d74c5a.

**Bar (written 2026-12-24, before the work):**
- Reversible: a switch restores today's results exactly (saved outputs byte-identical on every fixture and on the eight packages of Run 19); existing tests pass untouched.
- Fixture, expectations by hand first, one class per form: getter only, with writes to the attribute; getter and plain setter, with writes through the property; guards on one name and writes on the other, both ways. For each: states, initial state and transitions equal the hand list; a matching diagram conforms and one with a false transition fails. A diagram may name the field by the property or by the attribute.
- No over-reach, each tested: a getter that computes its value is not linked; a setter that does anything besides one plain assignment makes writes through the property unknown, not plain writes; two properties returning the same attribute are not merged silently.
- Unknown writes are never dropped.
- Real code, one run: the saved websockets `Protocol.state` first-draft diagram, unchanged. Expected before running: the 3 false omissions from `_state` disappear; the 4 confirmed transitions and the other findings are unchanged. Fields found before and after on the same eight packages (not httpcore or apscheduler); any new field is read and classed as real state or not.
- Also reported, no code change: whether the 22 transitions the tool gives for rq's `RQScheduler._status` are right, from reading that class.
- `check.py` and Lean are not edited.

**Settings:** as Run 23, without mypy.

**Results (2026-12-24; built by a background agent in its own worktree, cut off once by a machine restart and resumed; Claude applied the patch to the main folder):**
- Change: `behaviour.py` only (+303 / −37), a fixture package (two modules), 6 diagrams, 25 tests. Switch `SPECTRACER_STATE_PROPERTIES` (and an argument): `off`, `strict` (default), `loose`. With `off`, 21 saved outputs (13 fixture packages, 8 real packages) and the websockets check are byte-identical to before.
- Fixture: six classes, one per form; all matched the hand lists on the first run; matching diagrams conform and false ones fail, under either name. Over-reach tests pass (computing getter not linked; setter that does more gives unknown writes; two properties on one attribute not merged, and listed).
- Unknown writes: one kind of entry is no longer listed, by design: a plain setter's own line `self._x = value`. Uses of the setter are read where they are written.
- **Real code: the expectation is not met under the default, and is met under `loose`.** The websockets setter is not one plain assignment (it logs first), so under `strict` every write through the property becomes unknown: 0 arrows confirmed, 7 cannot confirm, 0 omissions, 8 label errors (before: 4 confirmed, 3 cannot confirm, 4 omissions of which 3 false, 2 label errors). Under `loose`, which also accepts a setter whose other statements are plain expressions or `if`s of them that write nothing to the object: 4 confirmed, 3 cannot confirm, 1 omission (the true one), 2 label errors; the 3 false omissions are gone and nothing else changed, as expected.
- `loose` was added by the agent, not asked for in the bar. The agent states that both settings, their tests and its predictions were written before either was run on real code.
- Fields found on the eight packages: unchanged under every setting (rq 4, websockets 4, others 0).
- rq `RQScheduler._status`, read by the agent: the class never tests the field, so every write is possible from every state and all 9 state pairs appear; 20 of the 22 transitions are what the code allows method by method; 2 cannot happen (`work` never reaches `start`, because of an argument value the tool does not follow). The 10 unknown entries are writes to `_status` on other objects in other files, matched by attribute name only.
- Agent's choices the bar did not dictate: a linked field is listed once, and its name is a text value that also compares equal to the other name but hashes as the first only (a workaround because `check.py` could not be edited; a lookup in `check.py` would be cleaner); only the class defining the property is linked; `slice_field` and `effects` still read one name. Two small edits were made to `behaviour.py` after the first real-code run; the agent re-dumped all 63 outputs and reports them unchanged.
- Claude's own checks in the main folder: the patch equals the agent's commit; the 25 new tests pass; the websockets numbers above reproduced under `off`, `strict` and `loose`.
- Bar: met on every item except the real-code expectation, which holds only under the non-default setting. Which setting should be the default is open, for the user.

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

