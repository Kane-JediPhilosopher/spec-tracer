# REQUIREMENTS — Spec Tracer

Status: **confirmed** = stated by the user as a requirement. **provisional** = a user leaning not yet confirmed, or proposed/inferred by Claude. Changes are added as new dated rows or notes; old wording stays.

## Scope

| ID | Requirement | Status | Set by / when | How measured |
|---|---|---|---|---|
| R-S1 | A framework/agent verifies whether a codebase matches a higher-level representation of it | confirmed | User, 2026-12-21 | Not yet defined |
| R-S2 | The main higher-level representation is AI-generated (LLM-drawn) UML diagrams | confirmed | User, 2026-12-21 | Not yet defined |
| R-S3 | A given spec list is a secondary representation to verify against | confirmed | User, 2026-12-21 | Not yet defined |
| R-S4 | The framework uses UML diagrams and Lean | confirmed | User, 2026-12-21 | Not yet defined |
| R-S5 | LLM-drawn diagrams are verified through deterministic code (a text notation such as PlantUML or Mermaid) and Lean | confirmed (stated as the user's hope) | User, 2026-12-21 | Not yet defined |
| R-S6 | It works with Python codebases | confirmed | User, 2026-12-21 | Not yet defined |
| R-S7 | Behaviour is the main interest; structure is the low-hanging fruit | provisional (user leaning) | User, 2026-12-21 | n/a |
| R-S9 | Diagrams drawn by developers are also checked against their codebase, so that the two stay in step (an extension of the original aim, which was inconsistencies between LLM-drawn diagrams and code) | provisional (the user: "this could be extended") | User, 2026-12-29 | Not yet defined |
| R-S8 | The approach must stay feasible for large enterprise codebases | provisional (inferred by Claude from the user's remarks on the Rust idea and on run cost) | Claude, 2026-12-21 | Not yet defined |

## Verification approach

| ID | Requirement | Status | Set by / when | How measured |
|---|---|---|---|---|
| R-V1 | Behaviour checks from recorded runs are left to human review, because end-to-end runs are costly at system scale | provisional (user leaning) | User, 2026-12-21 | n/a |
| R-V2 | LLMs are used to infer behaviour from code | provisional (user leaning) | User, 2026-12-21 | Not yet defined |
| R-V3 | No LLM output is trusted without a check: diagram parsing and code extraction are deterministic | provisional | Claude, 2026-12-21 | Not yet defined |
| R-V4 | Every reported claim is labelled proved, statically checked, or unverified; unverified is never shown as verified | provisional | Claude, 2026-12-21 | Not yet defined |
| R-V5 | Omissions follow "closed inside, open outside" and results are reported as match / hallucination / omission | provisional (user unsure how to handle omissions, 2026-12-21) | Claude, 2026-12-21 | Not yet defined |
| R-V5 (update) | R-V5 is accepted as written | confirmed | User, 2026-12-21 | Not yet defined |
| R-V6 | The proof tier translates Python to Lean directly; the Rust route is not used | confirmed (tool not chosen) | User, 2026-12-21 | Not yet defined |
| R-V7 | Build order: structure first, then behaviour | confirmed | User, 2026-12-21 | n/a |
| R-V8 | Behaviour is inferred by an LLM that cites the code location behind each arrow; a deterministic tool checks the citations, and a human reviews what stays unverified | confirmed | User, 2026-12-21 | Not yet defined |
| R-V9 | Both orders of work are covered: design-first (diagram approved before code) and code-first (diagram derived from code, then reviewed). Each diagram records which order was used | confirmed | User, 2026-12-21 | Not yet defined |
| R-V10 | v2: check tests against approved diagrams | confirmed as a v2 item | User, 2026-12-21 | Not yet defined |
| R-V11 | Notation: Mermaid first, PlantUML as a second parser into the same common format; diagram types in order class, state, sequence (v2); own strict parser | confirmed | User, 2026-12-21 | Not yet defined |
| R-V12 | Shape: deterministic core (Python package, command-line tool, Lean checker), separate harness package, Claude Code skill as first integration. Python extracts and parses; Lean alone decides conformance | confirmed | User, 2026-12-21 | Not yet defined |
| R-V13 | Own extractor on Python's ast; no dependency on Archify; Archify used as an eval baseline | confirmed | User, 2026-12-21 | Not yet defined |
| R-V14 | Scaling defaults: v1 one package up to about 10k lines; components are top-level packages by folder; unresolvable links labelled "unknown"; diagrams capped at about 15 to 20 elements | confirmed | User, 2026-12-21 | Not yet defined |
| R-V15 | Hard rule: no false claim is ever labelled proved or statically checked | confirmed | User, 2026-12-21 | Planted-error runs |
| R-V16 | No GUI in v1: Markdown reports with Mermaid diagrams plus CI output | confirmed | User, 2026-12-21 | n/a |
| R-D3 (update) | Spec skill design accepted: template (ID, one checkable statement, type, verbatim quote and location, status), deterministic checks, human approval; lives in the harness layer | confirmed | User, 2026-12-21 | Not yet defined |
| R-V17 | Expand the set of supported diagrams to be as comprehensive as possible, "maybe all of the supported PlantUML diagrams" | confirmed as a direction; extent not final | User, 2026-12-21 | Not yet defined |
| R-S6 (update) | Python stays the first target. Other languages (C++, Java, JavaScript and others) are a later direction: the fact format and Lean checker are kept language-neutral, behaviour on Python is finished first, TypeScript or Java is the second language, and the proof tier stays Python-only | confirmed | User, 2026-12-22 | Not yet defined |
| R-V18 | Reports state coverage: how many of the package's classes appear in some diagram | confirmed | User, 2026-12-22 | Not yet defined |
| R-V19 | A coupling analyzer based on established software-engineering metrics | confirmed as a wish; scope not final (scope set the same day, see R-V19 update) | User, 2026-12-22 | Not yet defined |
| R-V19 (update) | Coupling analyzer scope: incoming and outgoing dependencies per class and module, instability per module, dependency cycles, propagation cost; values and change against the approved baseline are reported, with no pass/fail thresholds by default; LCOM skipped; change coupling a later add-on | confirmed | User, 2026-12-22 | Not yet defined |
| R-V20 | Behaviour is inferred by proposal plus check (LLM proposes, deterministic code checks). Evidence from test runs is optional, never required, because not every cloned repo can be run on the machine | confirmed | User, 2026-12-22 | Not yet defined |
| R-V21 | Program slicing around state fields: show the LLM and the reviewer only the code that can affect a chosen state field | confirmed | User, 2026-12-22 | Not yet defined |
| R-V22 | Parser built on lark | confirmed | User, 2026-12-22 | Not yet defined |
| R-V23 | Effect summary per method (fields read and written, calls made), produced deterministically before any LLM drawing | confirmed | User, 2026-12-22 | Not yet defined |
| R-V24 | Module- and function-level facts (imports, calls) in addition to class facts | confirmed | User, 2026-12-22 | Not yet defined |
| R-V25 | Up-front summary per package of how much is checkable | confirmed | User, 2026-12-22 | Not yet defined |
| R-V26 | Sequence diagrams checked against the call graph | confirmed | User, 2026-12-22 | Not yet defined |
| R-V27 | Report transitions the code allows but the state diagram omits | confirmed | User, 2026-12-22 | Not yet defined |
| R-V28 | Spec sheet items carry a structured claim next to the quote; functional items are listed as "functional, not checked in v1" and counted in coverage; approvals record a fingerprint so changed items are marked "needs re-review" | confirmed | User, 2026-12-22 | Not yet defined |
| R-V13 (update) | Archify: credited in the README and kept as eval baseline; optional adapters after state diagrams; its licence read before any of its code or format is adopted. Still no core dependency | confirmed | User, 2026-12-22 | Not yet defined |
| R-V17 (update) | Diagram coverage: only types whose claims code can confirm. Built: class, module, state. Next, in order: sequence, component, object, activity (in part). Use case, deployment and timing diagrams are rejected with a message. Mermaid and PlantUML for the supported types | confirmed | User, 2026-12-22 | Not yet defined |
| R-V29 | A drawn arrow has three outcomes: confirmed, not found, cannot confirm. "Cannot confirm" is labelled unverified and is not an error | confirmed | User, 2026-12-23 | Run Log, Run 8 |
| R-V30 | Class links come from mypy by default (pinned version), with our extractor as the switchable alternative and cross-check | confirmed | User, 2026-12-23 | Run Log, Runs 13 and 15 |
| R-V31 | PlantUML class and state diagrams are accepted; a solid arrow between classes is an association and is refused until associations can be checked | confirmed | User, 2026-12-23 | Run Log, Runs 14 and 16 |

## Documentation

| ID | Requirement | Status | Set by / when | How measured |
|---|---|---|---|---|
| R-D1 | The framework has documentation abilities | confirmed | User, 2026-12-21 | Not yet defined |
| R-D2 | The documentation capabilities include a separate glossary | confirmed | User, 2026-12-21 | Not yet defined |
| R-D2a | Reading of R-D2: a generated glossary of the target codebase's own terms, each linked to the code that implements it | provisional (Claude's reading, unconfirmed) | Claude, 2026-12-21 | Not yet defined |
| R-D2a (update) | R-D2a is confirmed: Claude's reading of the separate glossary is correct | confirmed | User, 2026-12-21 | Not yet defined |
| R-D3 | An agentic skill parses user requirements into a predefined template, or standardizes provided spec sheets | provisional (user: "I'm thinking of") | User, 2026-12-21 | Not yet defined |
| R-D4 | Descriptive documentation can be generated from approved diagrams, labelled as derived from the code and never as requirements | confirmed | User, 2026-12-22 | Not yet defined |

## Working practice

| ID | Requirement | Status | Set by / when | How measured |
|---|---|---|---|---|
| R-W1 | Every conversational reply ends with a brief glossary of only the terms esoteric enough to need a definition | confirmed | User, 2026-12-21 (replaces the same day's first setup, which kept a running file) | `glossary` skill and its hook |
| R-W2 | The project runs on the masterfile system and its standing rules (see `CONTEXT.md`) | confirmed | User, 2026-12-21 | `masterfile-review` skill and reminder hooks |
| R-W4 | The GitHub repo, when created, uses the MITNC-1.0 licence | confirmed; exact text to be checked at that time | User, 2026-12-22 | Not yet defined |
| R-W3 | Spec Tracer's own ideas are applied to this project as it is built (its own diagrams are checked by its own checker), and intermediate UML diagrams are kept where the user can review them | confirmed | User, 2026-12-22 | Not yet defined |

## Questions for the user
See the open questions table in `docs/PLAN.md` (Q1 to Q10).

## Questions for stakeholders
None recorded. No stakeholders have been named.
