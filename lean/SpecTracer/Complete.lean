import SpecTracer.Structure

/-!
# The stricter rule: everything read in the code must be drawn

The policy of `Structure.lean` is "closed inside, open outside": what a diagram leaves out is
ignored. This file adds a second, stricter rule for callers that ask for it (Run 34): the
caller hands over a list of `required` elements, the classes, modules or states it read in
the code, and a diagram that does not draw one of them is not clean.

Nothing in `Structure.lean` changes. The stricter rule is the old check plus one more list,
`notDrawn`. Which elements are required is worked out by the caller (Python) and is not
proved here; this file proves what the check does with the list it is given.
-/
namespace SpecTracer

/-- The required elements that the diagram does not draw. -/
def notDrawn (required : List String) (diagram : Facts) : List String :=
  missing required diagram.classes

/-- No error under the stricter rule: no error as before, and nothing required is left out. -/
def cleanComplete (diagram code : Facts) (uncertain : Uncertain) (required : List String) :
    Bool :=
  (check diagram code uncertain).clean && (notDrawn required diagram).isEmpty

/-- What "the diagram conforms to the code and is complete" means. -/
structure ConformsComplete (diagram code : Facts) (uncertain : Uncertain)
    (required : List String) : Prop where
  conforms : Conforms diagram code uncertain
  complete : ∀ x, x ∈ required → x ∈ diagram.classes

/-- An element is listed as not drawn exactly when it is required and the diagram lacks it. -/
theorem mem_notDrawn (required : List String) (diagram : Facts) (x : String) :
    x ∈ notDrawn required diagram ↔ x ∈ required ∧ x ∉ diagram.classes := by
  simp [notDrawn, missing, List.mem_filter]

/-- Nothing is listed as not drawn exactly when every required element is drawn. -/
theorem notDrawn_eq_nil_iff (required : List String) (diagram : Facts) :
    notDrawn required diagram = [] ↔ ∀ x, x ∈ required → x ∈ diagram.classes := by
  simp [notDrawn, missing_eq_nil_iff]

/-- The stricter check reports no error exactly when the diagram conforms as before and
draws every required element. -/
theorem cleanComplete_iff (diagram code : Facts) (uncertain : Uncertain)
    (required : List String) :
    cleanComplete diagram code uncertain required = true ↔
      ConformsComplete diagram code uncertain required := by
  simp only [cleanComplete, Bool.and_eq_true, List.isEmpty_iff, notDrawn_eq_nil_iff,
    check_clean_iff]
  exact ⟨fun ⟨h1, h2⟩ => ⟨h1, h2⟩, fun h => ⟨h.conforms, h.complete⟩⟩

/-- With nothing required, the stricter rule is the rule as it was. -/
theorem cleanComplete_nil (diagram code : Facts) (uncertain : Uncertain) :
    cleanComplete diagram code uncertain [] = (check diagram code uncertain).clean := by
  simp [cleanComplete, notDrawn, missing]

/-- The stricter rule never passes a diagram that the rule as it was does not pass. -/
theorem clean_of_cleanComplete (diagram code : Facts) (uncertain : Uncertain)
    (required : List String) (h : cleanComplete diagram code uncertain required = true) :
    (check diagram code uncertain).clean = true := by
  simp only [cleanComplete, Bool.and_eq_true] at h
  exact h.1

end SpecTracer
