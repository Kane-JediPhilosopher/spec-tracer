/-!
# Structural conformance of a class diagram to code

Both sides arrive as plain facts: which classes exist, which class inherits from which,
and which class uses which. This file defines what it means for the diagram to conform
to the code, a program that checks it, and a proof that the program is right.

Policy ("closed inside, open outside"):
* everything the diagram draws must exist in the code;
* between two classes the diagram draws, every link in the code must be drawn;
* classes the diagram does not draw are ignored.
-/
namespace SpecTracer

/-- A directed link `(from, to)` between two classes. -/
abbrev Edge := String × String

/-- Structural facts about one side (the diagram or the code). -/
structure Facts where
  classes : List String
  inherits : List Edge
  uses : List Edge

/-- The items of `xs` that do not appear in `ys`. -/
def missing {α : Type} [BEq α] (xs ys : List α) : List α :=
  xs.filter (fun x => !ys.contains x)

/-- The links whose two ends are both among `named`. -/
def inside (named : List String) (es : List Edge) : List Edge :=
  es.filter (fun e => named.contains e.1 && named.contains e.2)

/-- Everything the check can report. -/
structure Findings where
  /-- Drawn but not in the code. -/
  hallucinatedClasses : List String
  hallucinatedInherits : List Edge
  hallucinatedUses : List Edge
  /-- In the code between drawn classes, but not drawn. -/
  omittedInherits : List Edge
  omittedUses : List Edge

/-- Compare a diagram with the code. -/
def check (diagram code : Facts) : Findings where
  hallucinatedClasses := missing diagram.classes code.classes
  hallucinatedInherits := missing diagram.inherits code.inherits
  hallucinatedUses := missing diagram.uses code.uses
  omittedInherits := missing (inside diagram.classes code.inherits) diagram.inherits
  omittedUses := missing (inside diagram.classes code.uses) diagram.uses

/-- No findings at all. -/
def Findings.clean (f : Findings) : Bool :=
  f.hallucinatedClasses.isEmpty && f.hallucinatedInherits.isEmpty && f.hallucinatedUses.isEmpty
    && f.omittedInherits.isEmpty && f.omittedUses.isEmpty

/-- What "the diagram conforms to the code" means. -/
structure Conforms (diagram code : Facts) : Prop where
  classes : ∀ c, c ∈ diagram.classes → c ∈ code.classes
  inherits : ∀ e, e ∈ diagram.inherits → e ∈ code.inherits
  uses : ∀ e, e ∈ diagram.uses → e ∈ code.uses
  inheritsClosed : ∀ e, e ∈ code.inherits → e.1 ∈ diagram.classes → e.2 ∈ diagram.classes →
    e ∈ diagram.inherits
  usesClosed : ∀ e, e ∈ code.uses → e.1 ∈ diagram.classes → e.2 ∈ diagram.classes →
    e ∈ diagram.uses

theorem missing_eq_nil_iff {α : Type} [BEq α] [LawfulBEq α] (xs ys : List α) :
    missing xs ys = [] ↔ ∀ x, x ∈ xs → x ∈ ys := by
  simp [missing, List.filter_eq_nil_iff]

theorem mem_inside (named : List String) (es : List Edge) (e : Edge) :
    e ∈ inside named es ↔ e ∈ es ∧ e.1 ∈ named ∧ e.2 ∈ named := by
  simp [inside, List.mem_filter]

/-- The check reports nothing exactly when the diagram conforms. -/
theorem check_clean_iff (diagram code : Facts) :
    (check diagram code).clean = true ↔ Conforms diagram code := by
  simp only [Findings.clean, check, Bool.and_eq_true, List.isEmpty_iff, missing_eq_nil_iff,
    mem_inside]
  constructor
  · intro ⟨⟨⟨⟨h1, h2⟩, h3⟩, h4⟩, h5⟩
    exact ⟨h1, h2, h3, fun e he ha hb => h4 e ⟨he, ha, hb⟩, fun e he ha hb => h5 e ⟨he, ha, hb⟩⟩
  · intro h
    exact ⟨⟨⟨⟨h.classes, h.inherits⟩, h.uses⟩, fun e ⟨he, ha, hb⟩ => h.inheritsClosed e he ha hb⟩,
      fun e ⟨he, ha, hb⟩ => h.usesClosed e he ha hb⟩

end SpecTracer
