---
name: glossary
description: End each reply in this project with a brief glossary of the esoteric terms that reply used. Applies on every conversational turn; a UserPromptSubmit hook triggers it.
---

# End-of-reply glossary

This project (Spec Tracer) checks whether a codebase matches higher-level representations such as UML diagrams, using deterministic extraction and Lean. The conversation draws on vocabulary from formal methods, static analysis, programming-language theory, UML and Lean. The user programs in Python and is building fluency in that vocabulary as the project goes. They asked for a short glossary at the end of every reply so they can follow it without looking terms up.

## What to do each turn

After writing the reply, look back over it for terms esoteric enough to warrant a definition, and close the reply with a section like this:

```markdown
**Glossary**
- **Term:** one plain sentence saying what it is.
- **Other term:** one plain sentence, with a tiny example if the idea is abstract.
```

The glossary is the last thing in the reply. Nothing is written to a file for it.

## Which terms qualify

The bar is "esoteric": a capable Python engineer from outside formal methods would likely not know the term, or would know the word but not the meaning it has here. Refinement, soundness, shallow embedding and reflexion model qualify. So do niche tool names the reply relies on. Ordinary engineering words such as parser, test suite, CI or enum do not.

- Keep it brief: usually one to five entries, one sentence each. If more than five terms qualify, the reply itself is probably too dense; simplify the wording first, then define what remains.
- Define what the term means in this project's context, in everyday words. Do not define a term using another undefined esoteric term.
- A term defined in an earlier reply of this conversation does not need repeating, unless this reply hinges on it or it was last defined long ago.
- When no term in the reply qualifies, leave the glossary out entirely. Do not pad it with common words to have something to show.
- The user asked for extra care with dynamic language features and why they make code hard to analyse. When one of those comes up, give the entry a short Python example.

## Related, but separate

- `GLOSSARY.md` at the repo root is an earlier seed list of definitions. It is not updated each turn. It can be consulted to keep wording consistent with what the user has already read.
- The framework being built is meant to produce a glossary of its own as part of its documentation output. That is a product feature, designed and tracked with the rest of the project, and is not what this skill maintains.
