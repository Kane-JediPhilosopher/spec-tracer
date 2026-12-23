import SpecTracer.Structure

/-!
# State diagrams

A state diagram is checked with the same program as a class diagram. The states take the
place of classes and the transitions take the place of "uses" links; the start marker is
one more state. So the same policy and the same proof apply: every drawn state must be in
the code, every drawn transition must be allowed by the code or be one that could not be
confirmed, and between drawn states every transition the code allows must be drawn.

This file adds what that buys for behaviour. The code side is the list of transitions the
extractor found the methods can make. If the diagram conforms, no drawn transition was left
as "cannot confirm", and no state of the code is left out, then the diagram and the code
allow exactly the same runs.

The condition "no drawn transition was left as cannot confirm" is needed since the three
outcomes were introduced: a conforming diagram may now draw a transition that has no fact
behind it, and a run through that transition is not a run the extracted facts allow.
-/
namespace SpecTracer

/-- `Reach steps s t`: starting in state `s`, some sequence of the given steps ends in `t`. -/
inductive Reach (steps : List Edge) (s : String) : String → Prop where
  | refl : Reach steps s s
  | step {m t : String} : Reach steps s m → (m, t) ∈ steps → Reach steps s t

/-- More steps allow at least the same runs. -/
theorem Reach.mono {a b : List Edge} (h : ∀ e, e ∈ a → e ∈ b) {s t : String}
    (r : Reach a s t) : Reach b s t := by
  induction r with
  | refl => exact Reach.refl
  | step _ hmem ih => exact Reach.step ih (h _ hmem)

/-- Every run the diagram shows is a run the code allows, provided the check listed no
transition as "cannot confirm". -/
theorem diagram_runs_are_code_runs (diagram code : Facts) (uncertain : Uncertain)
    (h : Conforms diagram code uncertain)
    (sure : (check diagram code uncertain).cannotConfirmUses = [])
    {s t : String} (r : Reach diagram.uses s t) : Reach code.uses s t :=
  r.mono (h.uses_of_none_unconfirmed sure)

/-- If the diagram draws every state the code's transitions touch, every run the code
allows is a run the diagram shows. -/
theorem code_runs_are_diagram_runs (diagram code : Facts) (uncertain : Uncertain)
    (h : Conforms diagram code uncertain)
    (all : ∀ e, e ∈ code.uses → e.1 ∈ diagram.classes ∧ e.2 ∈ diagram.classes)
    {s t : String} (r : Reach code.uses s t) : Reach diagram.uses s t :=
  r.mono (fun e he => h.usesClosed e he (all e he).1 (all e he).2)

/-- A conforming diagram that leaves no state out, and in which no transition was left as
"cannot confirm", allows exactly the runs the code allows. -/
theorem same_runs (diagram code : Facts) (uncertain : Uncertain)
    (h : Conforms diagram code uncertain)
    (sure : (check diagram code uncertain).cannotConfirmUses = [])
    (all : ∀ e, e ∈ code.uses → e.1 ∈ diagram.classes ∧ e.2 ∈ diagram.classes)
    (s t : String) : Reach diagram.uses s t ↔ Reach code.uses s t :=
  ⟨diagram_runs_are_code_runs diagram code uncertain h sure,
    code_runs_are_diagram_runs diagram code uncertain h all⟩

/-- The same, stated with the stronger condition that nothing about the state field was
uncertain (the extractor reported no "unknown" entry for it). Since Run 17 the input can
also list single links that could be hiding; a state diagram never lists any, and the
condition says so (`nonePairs`). -/
theorem same_runs_of_nothing_uncertain (diagram code : Facts) (uncertain : Uncertain)
    (h : Conforms diagram code uncertain) (none : uncertain.uses = [])
    (nonePairs : uncertain.usesPairs = [])
    (all : ∀ e, e ∈ code.uses → e.1 ∈ diagram.classes ∧ e.2 ∈ diagram.classes)
    (s t : String) : Reach diagram.uses s t ↔ Reach code.uses s t :=
  same_runs diagram code uncertain h
    (cannotConfirmUses_eq_nil diagram code uncertain none nonePairs) all s t

end SpecTracer
