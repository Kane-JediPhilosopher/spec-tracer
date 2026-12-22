# Glossary

Plain-language definitions of the jargon used in this project. Maintained by the `glossary` skill; entries are added as terms come up.

## Dynamic features and static analysis

### AST (abstract syntax tree)
The tree a parser builds from source code: one node per construct (a function definition, a call, an assignment). Tools read the tree instead of raw text.

*Why it matters here:* the code-side extractor walks the AST to find classes, imports and calls, which is what makes it deterministic.

### Call graph
A map of which function can call which. Nodes are functions, arrows are possible calls.

*Why it matters here:* sequence diagrams and dependency arrows are claims about the call graph, so the checker needs one extracted from the code.

### Dependency injection
A style where an object is handed the things it needs instead of creating them itself, often by a framework reading configuration.

*Example:*
~~~python
class OrderService:
    def __init__(self, payments):   # which payments class? decided elsewhere, maybe in a config file
        self.payments = payments
~~~

*Why it matters here:* the link between `OrderService` and the real payment class is not written in this file, so an extractor reading only the code can miss it.

### Duck typing
Python does not check an object's class before using it; if the object has the method being called, the call works. "If it walks like a duck..."

*Example:*
~~~python
def save(target, data):
    target.write(data)   # a file? a socket? a test double? anything with .write
~~~

*Why it matters here:* without type hints, a tool cannot tell which `write` this line reaches, so it cannot confirm an arrow in a diagram.

### Dynamic dispatch
Which function actually runs is decided while the program runs, from the real type of the object, and is not spelled out in the source.

*Example:*
~~~python
def notify(channel, msg):
    channel.send(msg)   # EmailChannel.send or SmsChannel.send? decided at run time
~~~

*Why it matters here:* a diagram arrow "notify calls EmailChannel" can be neither confirmed nor ruled out from this line alone.

### Dynamic features
Umbrella term for language features whose effect is only known when the program runs: dynamic dispatch, duck typing, reflection, monkey patching, dependency injection, `eval`. Python has all of them.

*Why it matters here:* they are the main reason a structure or behaviour extracted by reading code can be incomplete or over-cautious. See "Over-approximation and under-approximation".

### Instrumentation
Extra code added to a program so that it records what it does while running, for example a log line each time an order changes state.

*Example:*
~~~python
def ship(order):
    log_event("order", order.id, "PAID -> SHIPPED")   # instrumentation
    order.status = Status.SHIPPED
~~~

*Why it matters here:* checking behaviour from recorded runs needs instrumentation; it can ride on an existing test suite instead of a full system run.

### Monkey patching
Replacing a function or method on an existing class or module while the program runs.

*Example:*
~~~python
import billing
billing.charge = fake_charge   # every later call to billing.charge now runs fake_charge
~~~

*Why it matters here:* the source of `billing` no longer describes what runs, so any model extracted from it is wrong for that program.

### Over-approximation and under-approximation
Two ways an analysis can be inexact. Over-approximating means listing everything that *might* happen, including things that never do (false alarms, but nothing missed). Under-approximating means listing only what it is sure of (no false alarms, but things are missed).

*Example:* for `channel.send(msg)` an over-approximating tool adds an arrow to every class with a `send` method; an under-approximating tool adds none.

*Why it matters here:* a verdict of "the code has no forbidden dependency" is only trustworthy from an over-approximating extractor. A verdict of "the diagram's arrow really exists" is only trustworthy from an under-approximating one.

### Reflection
Code that inspects or picks parts of the program by name at run time.

*Example:*
~~~python
handler = getattr(self, "handle_" + event.kind)   # method name built from data
handler(event)
~~~

*Why it matters here:* the method called depends on data, so a static tool sees a call to "something" and cannot name it.

### Sound and complete (of an analysis)
A *sound* analysis never misses a real case (it over-approximates). A *complete* analysis never reports a case that is not real. For real languages no tool is both.

*Why it matters here:* any "proof" about a codebase inherits the soundness of the extractor that fed it.

### Static analysis
Learning facts about a program by reading its code without running it. The opposite, *dynamic analysis*, watches the program run.

*Why it matters here:* static analysis can speak about all possible runs but struggles with dynamic features; dynamic analysis sees the truth but only for the runs it watched.

### Type hints
Optional annotations in Python that state the expected types, such as `def notify(channel: EmailChannel)`. Checkers like mypy and pyright verify them.

*Why it matters here:* a hint turns an unresolvable call into a resolvable one, so well-annotated code can be checked far more precisely.

## Verification and proof

### Bounded model checking
Model checking that explores program behaviour only up to a chosen limit (for example, loops unrolled 10 times). It finds real bugs within the limit and says nothing beyond it.

*Why it matters here:* this is how ESBMC-Python works, so its "no violation found" is not a full proof.

### Certificate
A piece of evidence, produced alongside an answer, that a small trusted program can check independently.

*Why it matters here:* a Lean proof term is a certificate; the verdict "this diagram conforms" can ship with one.

### Contract (precondition and postcondition)
A statement attached to a function saying what must be true before it is called and what it guarantees afterwards.

*Example:* "given a non-empty list, returns its largest element".

*Why it matters here:* a spec list is mostly a list of contracts; tools like Nagini and CrossHair check them.

### Decidable
A question is decidable when a program can always answer it yes or no in finite time. "Is there an import from module A to module B?" is decidable. "Does this function ever return a negative number?" is not, in general.

*Why it matters here:* structural conformance is decidable, so Lean can settle it by computation; behavioural questions usually need a human or AI to find a proof.

### Differential testing
Running two implementations on the same inputs and comparing outputs. Agreement on many inputs is evidence, not proof, that they behave the same.

*Why it matters here:* it is the realistic way to check a Rust or Lean translation against the original Python.

### Formal model
A description of a system written in a language with exact mathematical meaning, so that statements about it can be proved.

*Why it matters here:* Lean proves things about the formal model of the code, never about the code text itself, so how the model is produced decides what the proof is worth.

### Formal semantics
A mathematical definition of what every construct of a language means. With it, "this program does X" becomes a statement that can be proved.

*Why it matters here:* Lean can only reason about Python if Python's meaning has been defined inside Lean, and that exists only for subsets.

### Model checking
Automatically exploring every state a (finite) model can reach, to confirm a property always holds or to produce a counterexample.

*Why it matters here:* the traditional way to verify state machines; an alternative to writing proofs in Lean.

### Model-based testing (stateful testing)
Testing where a tool generates random sequences of operations and compares the real system against a simple model after each step.

*Why it matters here:* a state diagram can serve as the model; Hypothesis's stateful testing does this for Python.

### Proof assistant (theorem prover)
Software in which you state a claim precisely and build a proof that the software checks step by step. Lean, Rocq (formerly Coq) and Isabelle are proof assistants.

### Refinement
A relation between a detailed system and an abstract one: every behaviour of the detailed system is allowed by the abstract one.

*Example:* a state diagram allows Paid to Shipped. Code refines it if no run of the code ever goes from Paid to anything the diagram does not allow.

*Why it matters here:* "the code follows the state diagram" means, precisely, "the code refines the diagram".

### Runtime verification
Checking a running program against a specification by watching the events it produces. A *monitor* is the watcher.

*Why it matters here:* it works on any Python code, dynamic features included, at the price of covering only the runs observed.

### Shallow embedding
Translating a program into the proof assistant's own functions and types (a Python `def` becomes a Lean `def`), as opposed to a *deep embedding*, which represents the program as data plus an interpreter.

*Why it matters here:* PastaLean uses a shallow embedding, which makes proofs easier but relies on the translator preserving meaning.

### SMT solver
A program that decides whether a logical formula over numbers, strings, arrays and so on can be made true. Z3 and cvc5 are the common ones.

*Why it matters here:* most automatic verifiers (Nagini, CrossHair, Strata) turn code questions into formulas and hand them to an SMT solver.

### Symbolic execution
Running a program with placeholders instead of concrete inputs, so one run stands for many, and asking a solver which inputs reach each branch.

*Why it matters here:* CrossHair uses it to search for inputs that break a contract.

### Trace
The recorded sequence of events from one run of a program, for example "order created, paid, shipped".

### Trace validation
Checking that each recorded trace is a path the specification allows.

*Why it matters here:* the practical way to compare Python behaviour with a state diagram without a formal semantics of Python.

### Transpiler
A translator from one programming language to another. *Deterministic* means the same input always gives the same output, with no LLM involved.

### Trust gap and trusted computing base
The *trusted computing base* is everything that must be correct for a proof to mean what it claims: the Lean kernel, the code extractor, the diagram parser. The *trust gap* is any step in that chain that is not checked.

*Why it matters here:* an LLM may sit anywhere its output is checked, and nowhere in the trusted computing base.

## Lean

### Lean
A programming language and proof assistant. Programs and proofs live in the same language.

### Lean kernel
The small core of Lean that checks every proof. Everything else, including AI-written proofs, is untrusted until the kernel accepts it.

*Why it matters here:* it is why an LLM can write proofs safely: a wrong proof is rejected.

## UML and diagrams

### Class diagram
A UML diagram of classes and their relationships: inheritance, composition, dependency. A *structural* diagram.

### Guard
A condition written on a state-machine arrow; the transition can only happen when it is true, for example `[balance >= amount]`.

*Why it matters here:* PlantUML and Mermaid store guards as free text, so the framework needs its own rule for how they are written.

### Intermediate representation (IR)
A neutral data format that sits between an input notation and the tool that processes it.

*Why it matters here:* both diagram notations and the code extractor should produce the same IR, so Lean only ever sees one format.

### Mermaid
A text notation for diagrams that renders in GitHub and many editors. LLMs produce it by default.

### PlantUML
A text notation for UML diagrams, older and more complete than Mermaid.

### Sequence diagram
A UML diagram showing messages passed between participants in order. A *behavioural* diagram.

### State machine diagram
A UML diagram of the states something can be in and the transitions between them. A *behavioural* diagram.

### UML
Unified Modeling Language: a standard family of 14 diagram types for describing software, split into structural diagrams (what exists) and behavioural diagrams (what happens).

## Conformance checking

### Closed world and open world
Two readings of a diagram's silence. Closed world: anything not drawn is forbidden. Open world: anything not drawn is simply not discussed.

*Why it matters here:* it decides whether an extra dependency in the code is a violation or is ignored.

### Conformance
The code and the higher-level description agree, under a stated definition of "agree".

### Convergence, divergence, absence
The three outcomes when comparing a diagram with code. *Convergence:* in both. *Divergence:* in the code but not the diagram. *Absence:* in the diagram but not the code. The terms come from *reflexion models*, a 1995 technique for comparing an architect's intended design with the real code.

*Why it matters here:* for an LLM-drawn diagram, absence is a hallucination and divergence is an omission.

### Drift
Code and its documentation or design gradually ceasing to match as the code changes.

### Living documentation
Documentation that is generated from, or automatically re-checked against, the code, so it cannot go stale without someone being told.

*Why it matters here:* the framework's diagrams are documentation whose every arrow carries a check result.

### Traceability link
A recorded pointer from a statement in a higher-level description to the exact place in the code that makes it true, such as "transition PAID to SHIPPED: `orders/service.py:142`". A *traceability matrix* is the table of all such links.

*Why it matters here:* an LLM that must cite a code location for every arrow it draws turns a vague claim into one a deterministic tool can check.

## Tools and projects

### Aeneas, Charon, hax
Aeneas translates safe Rust into Lean so it can be proved correct; Charon is the front half that reads the Rust. hax is a related toolchain whose Lean backend uses Aeneas since version 0.4. As of 2026 the Lean route is under active development.

### ArchUnit, import-linter, PyTestArch
Tools that enforce architecture rules ("module A must not import module B") as tests. ArchUnit is for Java; import-linter and PyTestArch are for Python.

### astroid
The code-reading library underneath pylint and pyreverse. It parses Python into a tree and can often work out what a name refers to.

### CrossHair
A Python tool that searches for inputs violating a function's contract, using symbolic execution and Z3. It finds counterexamples; it does not prove their absence.

### Datalog
A small query language for facts and rules ("A depends on C if A depends on B and B depends on C"). Well suited to graph questions about code.

### ESBMC-Python
A bounded model checker for Python that relies on type annotations.

### grimp
The Python library underneath import-linter. It builds the graph of which module imports which.

### Hypothesis
A Python property-based testing library; its stateful testing mode does model-based testing.

### LeanInteract, PyPantograph, LeanDojo
Python libraries for driving Lean from a Python program, which is how an agent would submit proofs and read results.

### lp2
A small PyPI tool that converts type-hinted Python functions to Lean 4 definitions and back.

### mypy and pyright
Type checkers for Python: they read type hints and report where the code contradicts them. They can also tell another tool what type an expression has.

*Why it matters here:* asking a type checker "what is `channel` here?" resolves many calls that are otherwise unknown.

### Nagini
A verifier for statically typed Python 3, built on the Viper verification infrastructure from ETH Zurich. Checks contracts, termination and more.

### PastaLean
A deterministic Python-to-Lean transpiler for verification (arXiv, October 2026), using a shallow embedding.

### PyCG and Jarvis
Static call-graph generators for Python. Published measurements show they miss a noticeable share of real calls.

### PyMOP and PyContract
Runtime verification tools for Python whose specifications are state machines.

### pyreverse and py2puml
Tools that read Python code and emit class and package diagrams. pyreverse (part of pylint) outputs both PlantUML and Mermaid.

### PySem
An executable specification of a subset of Python 3.13 written in Lean 4 (arXiv, December 2026).

### Strata
An AWS open-source framework in Lean for defining languages and verifying programs in them. Has a Python front-end covering a fragment of Python.

### TLA+
A specification language for describing systems as state machines, with a model checker (TLC). Widely used for trace validation.
