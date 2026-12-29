import SpecTracer

/-!
Prints what each theorem depends on. Run from the lean directory:

    lake build SpecTracer && lake env lean Axioms.lean

Every line should list nothing beyond propext, Classical.choice and Quot.sound.
-/
open SpecTracer

#print axioms check_clean_iff
#print axioms mem_confirmedInherits
#print axioms mem_confirmedUses
#print axioms mem_cannotConfirmInherits
#print axioms mem_cannotConfirmUses
#print axioms mem_hallucinatedUses
#print axioms couldHide_nil_iff
#print axioms mem_cannotConfirmUses_of_no_pairs
#print axioms CouldHide.coarser
#print axioms hallucinatedUses_finer
#print axioms Conforms.uses_of_none_unconfirmed
#print axioms cannotConfirmUses_eq_nil
#print axioms Reach.mono
#print axioms diagram_runs_are_code_runs
#print axioms code_runs_are_diagram_runs
#print axioms same_runs
#print axioms same_runs_of_nothing_uncertain
#print axioms mem_notDrawn
#print axioms cleanComplete_iff
#print axioms cleanComplete_nil
#print axioms clean_of_cleanComplete
