# Spec sheet template (draft)

Status: draft by Claude, 2026-12-23, for the user's review. Nothing here is built. It follows R-D3 and R-V28 in `REQUIREMENTS.md`.

## What the sheet is for

A requirements document is prose. The spec sheet restates it as a list of items, each tied to the exact words it came from. An LLM fills the sheet in; deterministic code checks its form; a person approves it. Approved items that carry a structured claim can then be compared with a diagram and with the code, using the same check as everything else.

## Format

One TOML file per requirements document (TOML because Python reads it with its standard library). Decided by the user, 2026-12-23: TOML is the source, with a Markdown rendering generated from it for human review. The Markdown is output only: it is never edited by hand or read back, and it carries the fingerprint of the TOML it was made from, so a stale copy can be detected.

```toml
[sheet]
source = "docs/requirements-orders.md"      # the document the items were taken from
source_fingerprint = "sha256:..."           # of the whole source file when the sheet was made

[[item]]
id = "ORD-001"                               # unique in the sheet, never reused
statement = "An order can only be shipped after it has been paid."
type = "behaviour"                           # structure | behaviour | functional | constraint | not-a-requirement
quote = "Orders must be paid before they are shipped."   # verbatim from the source
location = "lines 14-14"                     # where the quote is in the source
claim = { kind = "transition", subject = "Order.status", from = "NEW", to = "SHIPPED", allowed = false }
status = "proposed"                          # proposed | approved | rejected | needs-re-review
approved_fingerprint = ""                    # stamped by the tool after a person sets status to approved: sha256 of statement + quote + claim
duplicate_of = ""                            # optional: id of an earlier item this passage repeats; never merged
```

## Kinds of structured claim

| kind | fields | compared with |
|---|---|---|
| `inherits` | `child`, `parent`, `holds` (true or false) | class facts |
| `uses` | `from`, `to`, `holds` | class facts |
| `imports` | `from`, `to`, `holds` | module facts |
| `transition` | `subject` (Class.field), `from`, `to`, `allowed` | state machine of that field |
| `exists` | `element` (a class, module or state) | the matching fact list |

`holds = false` and `allowed = false` express "must never", which a diagram alone cannot.

An item whose type is `functional` or `constraint` and has no claim that fits is kept with `claim = {}`. It is listed in reports as "not checked" and counted in coverage, never dropped.

## What deterministic code checks (no LLM)

1. Schema: every field present, values from the allowed lists, claim fields match the claim kind.
2. IDs are unique.
3. Every `quote` is found word for word at its `location` in the source.
4. Coverage: every paragraph of the source is quoted by at least one item, or by an item of type `not-a-requirement`. Uncovered paragraphs are listed.
5. Fingerprints: if the source or an approved item changed since approval, the item becomes `needs-re-review`.

## Known risk: one claim per item (flagged by the user, 2026-12-23)

One claim per item is enforced. The user expects this may cause bugs later or force a rethink of assumptions about verification. Claude's reading of how (not yet tested):
- Splitting changes meaning when the parts are joined by more than "and". "A or B before shipping", "if X then Y", and "A and B together" are not the same as two separate claims.
- The claim kinds are single yes-or-no facts. They cannot say "either", "only if" or "unless", so such requirements either get forced into a claim that is too strong or too weak, or are left as "not checked".
- A confirmed verdict on each part can read as a confirmed verdict on the whole requirement, which it is not.
Guard for now: an item whose quote contains a connective of this kind ("or", "unless", "only if", "if ... then", "either") gets a warning for the approver, and split items record the id of the items they were split with (`split_with`). To be measured when the skill is built: how many items in a real requirements document carry such a warning.

## What it cannot check

Whether `statement` and `claim` say what `quote` means. That is the judgement the person approving the sheet makes, and it is why each item shows the quote beside the claim.

## Outcomes for an approved claim

The same three as for a drawn arrow: confirmed, not found, cannot confirm. A report also says which approved items no diagram mentions.

## Open questions for the user

1. Answered 2026-12-23 (User): TOML, with a generated Markdown rendering for review.
2. Answered 2026-12-23 (User): no. One quote per item. A passage that repeats an earlier item is its own item with `duplicate_of = "<id>"`; the tool never merges passages. Reason given: an LLM might merge statements that are similar but not equivalent.
3. Answered 2026-12-23 (User): one claim per item is enforced; more than one sentence in `statement` is a warning only. Flagged by the user as a possible source of errors (see "Known risk" above).
4. Answered 2026-12-23 (User): a person approves by editing `status` in the TOML (locally or in GitHub's web editor, or through a suggested change in a pull request); the tool then stamps the fingerprint; git history, or the pull request review, is the record of who approved and when. No approve command, no buttons, no separate UI. The Markdown rendering is committed beside the TOML and a check fails if it is out of date.
5. Still open (Claude's proposal, not yet confirmed by the user): items that are not approved are still checked, with each result labelled "against an unapproved claim", and the report states how many items are approved.
