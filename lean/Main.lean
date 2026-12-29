import SpecTracer.Structure
import SpecTracer.Complete
import Lean.Data.Json

open Lean SpecTracer

deriving instance FromJson for Facts

/-- "usesPairs" may be left out, and then no single link is listed: the coarse rule. So an
input written before Run 17 is read as it always was. -/
instance : FromJson Uncertain where
  fromJson? j := do
    let inherits ← j.getObjValAs? (List String) "inherits"
    let uses ← j.getObjValAs? (List String) "uses"
    let usesPairs ← match j.getObjVal? "usesPairs" with
      | .ok pairs => fromJson? (α := List Edge) pairs
      | .error _ => pure []
    pure { inherits, uses, usesPairs }
deriving instance ToJson for Findings

/-- "required" may be left out, and then the rule is the one of `Structure.lean` and the
output is what it always was. When it is given (Run 34), the stricter rule of
`Complete.lean` decides: the output gains "notDrawn", and "conforms" also needs it empty. -/
structure Input where
  diagram : Facts
  code : Facts
  uncertain : Uncertain
  required : Option (List String) := none

instance : FromJson Input where
  fromJson? j := do
    let diagram ← j.getObjValAs? Facts "diagram"
    let code ← j.getObjValAs? Facts "code"
    let uncertain ← j.getObjValAs? Uncertain "uncertain"
    let required ← match j.getObjVal? "required" with
      | .ok r => (fromJson? (α := List String) r).map some
      | .error _ => pure none
    pure { diagram, code, uncertain, required }

partial def readAll (h : IO.FS.Stream) (acc : String := "") : IO String := do
  let line ← h.getLine
  if line.isEmpty then pure acc else readAll h (acc ++ line)

/-- Reads `{"diagram": Facts, "code": Facts, "uncertain": Uncertain}` on stdin ("uncertain" is
`{"inherits": [...], "uses": [...]}` and, optionally, `"usesPairs": [[from, to], ...]`), prints the
findings as JSON. Exit code 0: conforms (links that could not be confirmed do not change
this). 1: at least one error. 2: unreadable input. -/
def main : IO UInt32 := do
  let text ← readAll (← IO.getStdin)
  match Json.parse text >>= fromJson? (α := Input) with
  | .error e =>
    IO.eprintln s!"spectracer-check: cannot read input: {e}"
    return 2
  | .ok input =>
    let findings := check input.diagram input.code input.uncertain
    match input.required with
    | none =>
      let out := (toJson findings).setObjVal! "conforms" (toJson findings.clean)
      IO.println out.compress
      return (if findings.clean then 0 else 1)
    | some required =>
      let ok := cleanComplete input.diagram input.code input.uncertain required
      let out := ((toJson findings).setObjVal! "notDrawn"
        (toJson (notDrawn required input.diagram))).setObjVal! "conforms" (toJson ok)
      IO.println out.compress
      return (if ok then 0 else 1)
