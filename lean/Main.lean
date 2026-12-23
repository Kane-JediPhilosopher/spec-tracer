import SpecTracer.Structure
import Lean.Data.Json

open Lean SpecTracer

deriving instance FromJson for Facts
deriving instance FromJson for Uncertain
deriving instance ToJson for Findings

structure Input where
  diagram : Facts
  code : Facts
  uncertain : Uncertain
  deriving FromJson

partial def readAll (h : IO.FS.Stream) (acc : String := "") : IO String := do
  let line ← h.getLine
  if line.isEmpty then pure acc else readAll h (acc ++ line)

/-- Reads `{"diagram": Facts, "code": Facts, "uncertain": Uncertain}` on stdin, prints the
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
    let out := (toJson findings).setObjVal! "conforms" (toJson findings.clean)
    IO.println out.compress
    return (if findings.clean then 0 else 1)
