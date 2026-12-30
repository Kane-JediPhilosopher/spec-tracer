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

Tuned on 2026-12-28 after the user's feedback:

- The user knows common computer-science and software vocabulary: commit, push, dependency, parser, property, attribute, field, literal, call, branch, enum. Do not spend glossary entries on these.
- This list is a guess and will keep being corrected; do not treat it as complete. The user often knows a concept without the short name for it: they knew get() and set() methods well but had not met the word "setter" (corrected by the user on 2026-12-28). So when a name is shorthand for a familiar idea, tie it to that idea in the parentheses: "setter (the set() method of a property)". When unsure whether a word is known, add the few words in parentheses; it costs little.
- When the user says a term was unfamiliar, or that one was too obvious to define, record it here so the list improves.
- What needs defining is this project's own coinage and niche terms: "state field", "safety net", "look-ahead", "unknown entry", "cannot confirm", "unvouched", "pre-flight", "fact graph", "hard rule", "bar", run numbers used as names, and formal-methods or static-analysis terms. The user said they could only infer what "state field" meant.
- Define a new term where it first appears, in parentheses right after it, in a few plain words: "the state field (the one attribute that holds an object's current state, such as `self.status`)". The end-of-reply glossary then repeats only the terms the reply leans on most; the parentheses come first.
- A sentence can be confusing even when every word in it is known. "A property and the field behind it count as two names" confused the user. When a sentence describes a relationship between code elements, show it with a two- or three-line code example instead of compressing it into one abstract sentence.
- Tuned on 2026-12-30 after the user's feedback: "cut functions" was used several times before it was explained, and its glossary entry ("the part of the fact graph that extracts just the facts one diagram needs") still left the user asking what it meant. A name taken from the code (`cut_class`, "cut function", "encoding", "payload") is project coinage too. Do not use it as the handle for an idea. Say what the thing does in plain words first ("the code that turns the facts into the lists Lean reads"), and give the code name at most once, in parentheses. If two pieces of code do the same job, say "the same job is written twice, in file A and file B", not a name for each copy.
- Phrases about how code is wired are also unclear to the user: "go through the same code", "calls into", "one home". Say who does what: "both settings would use the one copy".

- Keep it brief: usually one to five entries, one sentence each. If more than five terms qualify, the reply itself is probably too dense; simplify the wording first, then define what remains.
- Define what the term means in this project's context, in everyday words. Do not define a term using another undefined esoteric term.
- A term defined in an earlier reply of this conversation does not need repeating, unless this reply hinges on it or it was last defined long ago.
- When no term in the reply qualifies, leave the glossary out entirely. Do not pad it with common words to have something to show.
- The user asked for extra care with dynamic language features and why they make code hard to analyse. When one of those comes up, give the entry a short Python example.

## Related, but separate

- `GLOSSARY.md` at the repo root is an earlier seed list of definitions. It is not updated each turn. It can be consulted to keep wording consistent with what the user has already read.
- The framework being built is meant to produce a glossary of its own as part of its documentation output. That is a product feature, designed and tracked with the rest of the project, and is not what this skill maintains.
