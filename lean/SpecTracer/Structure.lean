/-!
# Structural conformance of a class diagram to code

Both sides arrive as plain facts: which classes exist, which class inherits from which,
and which class uses which. This file defines what it means for the diagram to conform
to the code, a program that checks it, and a proof that the program is right.

Policy ("closed inside, open outside"):
* everything the diagram draws must exist in the code;
* between two classes the diagram draws, every link in the code must be drawn;
* classes the diagram does not draw are ignored.

A drawn link has one of three outcomes:
* confirmed: the code has a matching fact;
* cannot confirm: no matching fact, but both ends exist in the code and the element the
  link starts from is "uncertain" for this kind of link (the extractor met a name, a call
  or an import there that it could not resolve, so the link could be hiding);
* not found: no matching fact, and the link cannot be hiding.
Only "not found" is an error. "Cannot confirm" is listed apart and is never called checked.
-/
namespace SpecTracer

/-- A directed link `(from, to)` between two classes. -/
abbrev Edge := String × String

/-- Structural facts about one side (the diagram or the code). -/
structure Facts where
  classes : List String
  inherits : List Edge
  uses : List Edge

/-- Where the extractor could not read everything: for each kind of link, the elements
whose outgoing links of that kind may be incomplete. -/
structure Uncertain where
  inherits : List String
  uses : List String

/-- The items of `xs` that do not appear in `ys`. -/
def missing {α : Type} [BEq α] (xs ys : List α) : List α :=
  xs.filter (fun x => !ys.contains x)

/-- The links whose two ends are both among `named`. -/
def inside (named : List String) (es : List Edge) : List Edge :=
  es.filter (fun e => named.contains e.1 && named.contains e.2)

/-- A link that has no matching fact could still be real: both of its ends exist in the
code, and the element it starts from is uncertain for this kind of link. -/
def CouldHide (classes uncertain : List String) (e : Edge) : Prop :=
  e.1 ∈ classes ∧ e.2 ∈ classes ∧ e.1 ∈ uncertain

/-- The program for `CouldHide`. -/
def couldHide (classes uncertain : List String) (e : Edge) : Bool :=
  classes.contains e.1 && classes.contains e.2 && uncertain.contains e.1

/-- The three outcomes for a drawn link. -/
inductive Outcome where
  | confirmed
  | notFound
  | cannotConfirm
  deriving DecidableEq

/-- The outcome for one drawn link, given the links of its kind found in the code. -/
def outcome (facts : List Edge) (classes uncertain : List String) (e : Edge) : Outcome :=
  if facts.contains e then .confirmed
  else if couldHide classes uncertain e then .cannotConfirm
  else .notFound

/-- The drawn links that have outcome `o`. -/
def withOutcome (o : Outcome) (drawn facts : List Edge) (classes uncertain : List String) :
    List Edge :=
  drawn.filter (fun e => outcome facts classes uncertain e == o)

/-- Everything the check can report. -/
structure Findings where
  /-- Drawn but not in the code ("not found"). These are errors. -/
  hallucinatedClasses : List String
  hallucinatedInherits : List Edge
  hallucinatedUses : List Edge
  /-- Drawn, no matching fact, but the link could be hiding. Unverified; not an error. -/
  cannotConfirmInherits : List Edge
  cannotConfirmUses : List Edge
  /-- Drawn, and a matching fact exists. -/
  confirmedInherits : List Edge
  confirmedUses : List Edge
  /-- In the code between drawn classes, but not drawn. These are errors. -/
  omittedInherits : List Edge
  omittedUses : List Edge

/-- Compare a diagram with the code. -/
def check (diagram code : Facts) (uncertain : Uncertain) : Findings where
  hallucinatedClasses := missing diagram.classes code.classes
  hallucinatedInherits :=
    withOutcome .notFound diagram.inherits code.inherits code.classes uncertain.inherits
  hallucinatedUses := withOutcome .notFound diagram.uses code.uses code.classes uncertain.uses
  cannotConfirmInherits :=
    withOutcome .cannotConfirm diagram.inherits code.inherits code.classes uncertain.inherits
  cannotConfirmUses :=
    withOutcome .cannotConfirm diagram.uses code.uses code.classes uncertain.uses
  confirmedInherits :=
    withOutcome .confirmed diagram.inherits code.inherits code.classes uncertain.inherits
  confirmedUses := withOutcome .confirmed diagram.uses code.uses code.classes uncertain.uses
  omittedInherits := missing (inside diagram.classes code.inherits) diagram.inherits
  omittedUses := missing (inside diagram.classes code.uses) diagram.uses

/-- No error at all. Links that could not be confirmed are not errors and do not count. -/
def Findings.clean (f : Findings) : Bool :=
  f.hallucinatedClasses.isEmpty && f.hallucinatedInherits.isEmpty && f.hallucinatedUses.isEmpty
    && f.omittedInherits.isEmpty && f.omittedUses.isEmpty

/-- What "the diagram conforms to the code" means, given where the extractor was uncertain.
A drawn link must either have a matching fact or be one that could be hiding. -/
structure Conforms (diagram code : Facts) (uncertain : Uncertain) : Prop where
  classes : ∀ c, c ∈ diagram.classes → c ∈ code.classes
  inherits : ∀ e, e ∈ diagram.inherits →
    e ∈ code.inherits ∨ CouldHide code.classes uncertain.inherits e
  uses : ∀ e, e ∈ diagram.uses → e ∈ code.uses ∨ CouldHide code.classes uncertain.uses e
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

theorem couldHide_iff (classes uncertain : List String) (e : Edge) :
    couldHide classes uncertain e = true ↔ CouldHide classes uncertain e := by
  simp [couldHide, CouldHide, and_assoc]

/-- "Confirmed" means exactly that a matching fact exists. -/
theorem outcome_confirmed_iff (facts : List Edge) (classes uncertain : List String) (e : Edge) :
    outcome facts classes uncertain e = .confirmed ↔ e ∈ facts := by
  unfold outcome
  by_cases hf : e ∈ facts
  · simp [hf]
  · by_cases hc : couldHide classes uncertain e = true <;> simp [hf, hc]

/-- "Cannot confirm" means exactly: no matching fact, and the link could be hiding. -/
theorem outcome_cannotConfirm_iff (facts : List Edge) (classes uncertain : List String)
    (e : Edge) :
    outcome facts classes uncertain e = .cannotConfirm ↔
      e ∉ facts ∧ CouldHide classes uncertain e := by
  rw [← couldHide_iff]
  unfold outcome
  by_cases hf : e ∈ facts
  · simp [hf]
  · by_cases hc : couldHide classes uncertain e = true <;> simp [hf, hc]

/-- "Not found" means exactly: no matching fact, and the link cannot be hiding. -/
theorem outcome_notFound_iff (facts : List Edge) (classes uncertain : List String) (e : Edge) :
    outcome facts classes uncertain e = .notFound ↔
      e ∉ facts ∧ ¬ CouldHide classes uncertain e := by
  rw [← couldHide_iff]
  unfold outcome
  by_cases hf : e ∈ facts
  · simp [hf]
  · by_cases hc : couldHide classes uncertain e = true <;> simp [hf, hc]

theorem mem_withOutcome (o : Outcome) (drawn facts : List Edge) (classes uncertain : List String)
    (e : Edge) :
    e ∈ withOutcome o drawn facts classes uncertain ↔
      e ∈ drawn ∧ outcome facts classes uncertain e = o := by
  simp [withOutcome, List.mem_filter]

/-- No drawn link is "not found" exactly when each has a fact or could be hiding. -/
theorem notFound_eq_nil_iff (drawn facts : List Edge) (classes uncertain : List String) :
    withOutcome .notFound drawn facts classes uncertain = [] ↔
      ∀ e, e ∈ drawn → e ∈ facts ∨ CouldHide classes uncertain e := by
  rw [List.eq_nil_iff_forall_not_mem]
  constructor
  · intro h e he
    by_cases hf : e ∈ facts
    · exact Or.inl hf
    · by_cases hc : CouldHide classes uncertain e
      · exact Or.inr hc
      · exact absurd ((mem_withOutcome ..).mpr ⟨he, (outcome_notFound_iff ..).mpr ⟨hf, hc⟩⟩) (h e)
  · intro h e hmem
    have ⟨he, ho⟩ := (mem_withOutcome ..).mp hmem
    have ⟨hf, hc⟩ := (outcome_notFound_iff ..).mp ho
    cases h e he with
    | inl h => exact hf h
    | inr h => exact hc h

/-- The check reports no error exactly when the diagram conforms. -/
theorem check_clean_iff (diagram code : Facts) (uncertain : Uncertain) :
    (check diagram code uncertain).clean = true ↔ Conforms diagram code uncertain := by
  simp only [Findings.clean, check, Bool.and_eq_true, List.isEmpty_iff, missing_eq_nil_iff,
    mem_inside, notFound_eq_nil_iff]
  constructor
  · intro ⟨⟨⟨⟨h1, h2⟩, h3⟩, h4⟩, h5⟩
    exact ⟨h1, h2, h3, fun e he ha hb => h4 e ⟨he, ha, hb⟩, fun e he ha hb => h5 e ⟨he, ha, hb⟩⟩
  · intro h
    exact ⟨⟨⟨⟨h.classes, h.inherits⟩, h.uses⟩, fun e ⟨he, ha, hb⟩ => h.inheritsClosed e he ha hb⟩,
      fun e ⟨he, ha, hb⟩ => h.usesClosed e he ha hb⟩

/-- A link is listed as confirmed only when it is drawn and a matching fact exists. -/
theorem mem_confirmedInherits (diagram code : Facts) (uncertain : Uncertain) (e : Edge) :
    e ∈ (check diagram code uncertain).confirmedInherits ↔
      e ∈ diagram.inherits ∧ e ∈ code.inherits := by
  simp [check, mem_withOutcome, outcome_confirmed_iff]

theorem mem_confirmedUses (diagram code : Facts) (uncertain : Uncertain) (e : Edge) :
    e ∈ (check diagram code uncertain).confirmedUses ↔ e ∈ diagram.uses ∧ e ∈ code.uses := by
  simp [check, mem_withOutcome, outcome_confirmed_iff]

/-- A link is listed as "cannot confirm" exactly when it is drawn, has no matching fact,
and could be hiding. In particular both of its ends exist in the code. -/
theorem mem_cannotConfirmInherits (diagram code : Facts) (uncertain : Uncertain) (e : Edge) :
    e ∈ (check diagram code uncertain).cannotConfirmInherits ↔
      e ∈ diagram.inherits ∧ e ∉ code.inherits ∧ CouldHide code.classes uncertain.inherits e := by
  simp [check, mem_withOutcome, outcome_cannotConfirm_iff]

theorem mem_cannotConfirmUses (diagram code : Facts) (uncertain : Uncertain) (e : Edge) :
    e ∈ (check diagram code uncertain).cannotConfirmUses ↔
      e ∈ diagram.uses ∧ e ∉ code.uses ∧ CouldHide code.classes uncertain.uses e := by
  simp [check, mem_withOutcome, outcome_cannotConfirm_iff]

/-- If the diagram conforms and the check lists no "uses" link as "cannot confirm",
every drawn "uses" link has a matching fact. -/
theorem Conforms.uses_of_none_unconfirmed {diagram code : Facts} {uncertain : Uncertain}
    (h : Conforms diagram code uncertain)
    (sure : (check diagram code uncertain).cannotConfirmUses = []) :
    ∀ e, e ∈ diagram.uses → e ∈ code.uses := by
  intro e he
  by_cases hf : e ∈ code.uses
  · exact hf
  · cases h.uses e he with
    | inl h => exact h
    | inr hc =>
      have : e ∈ (check diagram code uncertain).cannotConfirmUses :=
        (mem_cannotConfirmUses ..).mpr ⟨he, hf, hc⟩
      rw [sure] at this
      exact absurd this (List.not_mem_nil)

/-- When no element is uncertain for "uses" links, none is listed as "cannot confirm". -/
theorem cannotConfirmUses_eq_nil (diagram code : Facts) (uncertain : Uncertain)
    (none : uncertain.uses = []) : (check diagram code uncertain).cannotConfirmUses = [] := by
  rw [List.eq_nil_iff_forall_not_mem]
  intro e he
  have ⟨_, _, _, _, hu⟩ := (mem_cannotConfirmUses ..).mp he
  rw [none] at hu
  exact absurd hu (List.not_mem_nil)

end SpecTracer
